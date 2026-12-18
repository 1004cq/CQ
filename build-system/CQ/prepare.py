#!/usr/bin/env python3
"""Generate CQ build configuration and validate distribution profiles without logging secrets."""
import argparse
import base64
import datetime
import hashlib
import json
import os
import pathlib
import plistlib
import re
import subprocess

from branding import prepare_branding

BUNDLE = "je.cq.tg"
PROFILE_SUFFIXES = {
    "MAIN": "", "SHARE": ".Share", "NOTIFICATION_CONTENT": ".NotificationContent",
    "NOTIFICATION_SERVICE": ".NotificationService", "INTENTS": ".SiriIntents",
    "WIDGET": ".Widget", "BROADCAST_UPLOAD": ".BroadcastUpload",
}

def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"Missing required environment variable: {name}")
    return value

def matches(name, pattern):
    value = required(name)
    if not re.fullmatch(pattern, value):
        raise SystemExit(f"Invalid format for {name}")
    return value

def configuration(mode, target):
    simulator = mode == "simulator"
    config = {
        "bundle_id": BUNDLE,
        "api_id": "1" if simulator else matches("CQ_API_ID", r"[1-9][0-9]*"),
        "api_hash": "0" * 32 if simulator else matches("CQ_API_HASH", r"[a-fA-F0-9]{32}"),
        "team_id": "0000000000" if simulator else matches("CQ_TEAM_ID", r"[A-Z0-9]{10}"),
        "is_internal_build": "true" if mode in ("simulator", "adhoc") else "false",
        "is_appstore_build": "true" if mode == "testflight" else "false",
        "appstore_id": "0" if simulator else matches("CQ_APPSTORE_ID", r"[1-9][0-9]*"),
        "app_specific_url_scheme": "cq",
        "premium_iap_product_id": "",
        "enable_siri": False,
        "enable_icloud": False,
    }
    # The simulator credentials are intentionally nonfunctional and must not be used to log in.
    target.write_text(json.dumps(config, indent=2) + "\n")
    target.chmod(0o600)
    return config

def decode_profile(path):
    result = subprocess.run(["security", "cms", "-D", "-i", str(path)], capture_output=True, check=True)
    return plistlib.loads(result.stdout)


def validate_profile(profile, config, suffix, key, mode="testflight", device_hash=None):
    entitlements = profile["Entitlements"]
    if entitlements.get("application-identifier") != config["team_id"] + "." + BUNDLE + suffix:
        raise SystemExit(f"{key} does not match the CQ bundle or team")
    if entitlements.get("get-task-allow") or profile.get("ProvisionsAllDevices"):
        raise SystemExit(f"{key} must be a restricted distribution profile")
    devices = profile.get("ProvisionedDevices")
    if mode == "adhoc":
        if not isinstance(devices, list) or len(devices) != 1 or not isinstance(devices[0], str):
            raise SystemExit(f"{key} must contain exactly one authorized device")
        actual_hash = hashlib.sha256(devices[0].strip().upper().encode()).hexdigest()
        if not device_hash or actual_hash != device_hash.lower():
            raise SystemExit(f"{key} does not match the authorized test device")
    elif devices:
        raise SystemExit(f"{key} must be an App Store distribution profile")
    if profile["ExpirationDate"].replace(tzinfo=datetime.timezone.utc) <= datetime.datetime.now(datetime.timezone.utc):
        raise SystemExit(f"{key} is expired")
    if not suffix and (entitlements.get("aps-environment") != "production" or
                       "group." + BUNDLE not in entitlements.get("com.apple.security.application-groups", [])):
        raise SystemExit(f"{key} needs production Push Notifications and group.{BUNDLE}")


def select_codemagic_profiles(config, source_dir, mode="testflight", device_hash=None):
    # Codemagic installs the signing certificate into its keychain and downloads
    # profiles. Pick only unexpired, mode-matching profiles for the exact CQ app IDs,
    # and require one installed distribution identity common to all seven.
    result = subprocess.run(["security", "find-identity", "-v", "-p", "codesigning"],
                            capture_output=True, text=True, check=True)
    identities = set(re.findall(r"^\s*\d+\)\s+([A-Fa-f0-9]{40})\s+\"Apple Distribution:", result.stdout, re.M))
    identities = {fingerprint.upper() for fingerprint in identities}
    if not identities:
        raise SystemExit("No usable Apple Distribution identity in Codemagic's keychain")
    expected = {config["team_id"] + "." + BUNDLE + suffix: name
                for name, suffix in PROFILE_SUFFIXES.items()}
    candidates = {name: [] for name in PROFILE_SUFFIXES}
    for path in sorted(source_dir.glob("*.mobileprovision")):
        profile = decode_profile(path)
        name = expected.get(profile.get("Entitlements", {}).get("application-identifier"))
        if name is None:
            continue
        try:
            validate_profile(profile, config, PROFILE_SUFFIXES[name], name, mode, device_hash)
        except SystemExit:
            continue
        supported = identities.intersection(
            hashlib.sha1(cert).hexdigest().upper() for cert in profile.get("DeveloperCertificates", []))
        if supported:
            candidates[name].append((profile["ExpirationDate"], path, supported))
    for fingerprint in sorted(identities):
        selection = {}
        for name, entries in candidates.items():
            valid = [item for item in entries if fingerprint in item[2]]
            if valid:
                selection[name] = max(valid, key=lambda item: (item[0], str(item[1])))[1]
        if len(selection) == len(PROFILE_SUFFIXES):
            return selection
    missing = [name for name, entries in candidates.items() if not entries]
    raise SystemExit("Missing valid profiles: " + ", ".join(missing) if missing
                     else "No single installed Apple Distribution identity covers all seven profiles")


def profiles(config, signing, source_dir=None, mode="testflight", device_hash=None):
    dest = signing / "profiles"
    dest.mkdir(parents=True, exist_ok=True)
    selected = select_codemagic_profiles(config, source_dir, mode, device_hash) if source_dir is not None else None
    for name, suffix in PROFILE_SUFFIXES.items():
        key = "CQ_PROFILE_" + name
        path = dest / (name + ".mobileprovision")
        if selected is not None:
            path.write_bytes(selected[name].read_bytes())
        else:
            try:
                path.write_bytes(base64.b64decode("".join(required(key).split()), validate=True))
            except ValueError:
                raise SystemExit(f"Invalid Base64 for {key}")
        path.chmod(0o600)
        validate_profile(decode_profile(path), config, suffix, key, mode, device_hash)
    print(f"Validated seven CQ {mode} profiles.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["simulator", "testflight", "adhoc"])
    parser.add_argument("--config", type=pathlib.Path, required=True)
    parser.add_argument("--signing-dir", type=pathlib.Path)
    parser.add_argument("--profiles-dir", type=pathlib.Path, help="Codemagic-installed distribution profiles")
    args = parser.parse_args()
    args.config.parent.mkdir(parents=True, exist_ok=True)
    config = configuration(args.mode, args.config)
    prepare_branding(pathlib.Path(__file__).resolve().parents[2])
    if args.mode in ("testflight", "adhoc"):
        if args.signing_dir is None:
            parser.error("--signing-dir is required for device builds")
        if args.mode == "adhoc" and args.profiles_dir is None:
            parser.error("--profiles-dir is required for adhoc")
        device_hash = matches("CQ_ADHOC_DEVICE_SHA256", r"[a-fA-F0-9]{64}") if args.mode == "adhoc" else None
        profiles(config, args.signing_dir, args.profiles_dir, args.mode, device_hash)
    print("Prepared CQ configuration (bundle ID: " + BUNDLE + ").")

if __name__ == "__main__":
    main()

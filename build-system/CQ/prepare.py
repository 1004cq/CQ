#!/usr/bin/env python3
"""Generate CQ build configuration and validate App Store profiles without logging secrets."""
import argparse
import base64
import datetime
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
        raise SystemExit(f"Missing GitHub secret: {name}")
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
        "is_internal_build": "true" if simulator else "false",
        "is_appstore_build": "false" if simulator else "true",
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

def profiles(config, signing):
    dest = signing / "profiles"
    dest.mkdir(parents=True, exist_ok=True)
    for name, suffix in PROFILE_SUFFIXES.items():
        key = "CQ_PROFILE_" + name
        path = dest / (name + ".mobileprovision")
        try:
            path.write_bytes(base64.b64decode("".join(required(key).split()), validate=True))
        except ValueError:
            raise SystemExit(f"Invalid Base64 for {key}")
        path.chmod(0o600)
        # macOS verifies/decodes the CMS profile. Do not print its contents.
        result = subprocess.run(["security", "cms", "-D", "-i", str(path)], capture_output=True, check=True)
        profile = plistlib.loads(result.stdout)
        entitlements = profile["Entitlements"]
        if entitlements.get("application-identifier") != config["team_id"] + "." + BUNDLE + suffix:
            raise SystemExit(f"{key} does not match the CQ bundle or team")
        if entitlements.get("get-task-allow") or profile.get("ProvisionedDevices") or profile.get("ProvisionsAllDevices"):
            raise SystemExit(f"{key} must be an App Store distribution profile")
        if profile["ExpirationDate"].replace(tzinfo=datetime.timezone.utc) <= datetime.datetime.now(datetime.timezone.utc):
            raise SystemExit(f"{key} is expired")
        if not suffix and (entitlements.get("aps-environment") != "production" or
                           "group." + BUNDLE not in entitlements.get("com.apple.security.application-groups", [])):
            raise SystemExit(f"{key} needs production Push Notifications and group.{BUNDLE}")
    print("Validated seven CQ App Store profiles.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["simulator", "testflight"])
    parser.add_argument("--config", type=pathlib.Path, required=True)
    parser.add_argument("--signing-dir", type=pathlib.Path)
    args = parser.parse_args()
    args.config.parent.mkdir(parents=True, exist_ok=True)
    config = configuration(args.mode, args.config)
    prepare_branding(pathlib.Path(__file__).resolve().parents[2])
    if args.mode == "testflight":
        if args.signing_dir is None:
            parser.error("--signing-dir is required for testflight")
        profiles(config, args.signing_dir)
    print("Prepared CQ configuration (bundle ID: " + BUNDLE + ").")

if __name__ == "__main__":
    main()

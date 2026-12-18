#!/usr/bin/env python3
"""Verify the final main and extension profiles before exposing an Ad Hoc artifact."""
import pathlib
import plistlib
import sys
from prepare import BUNDLE, PROFILE_SUFFIXES, decode_profile, matches, validate_profile

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Pass the extracted signed CQ application directory")
    app = pathlib.Path(sys.argv[1])
    team = matches("CQ_TEAM_ID", r"[A-Z0-9]{10}")
    device_hash = matches("CQ_ADHOC_DEVICE_SHA256", r"[A-Fa-f0-9]{64}")
    suffixes = {BUNDLE + suffix: suffix for suffix in PROFILE_SUFFIXES.values()}
    bundles = [app, *sorted(app.glob("PlugIns/*.appex"))]
    observed = set()
    for bundle in bundles:
        with (bundle / "Info.plist").open("rb") as f:
            identifier = plistlib.load(f).get("CFBundleIdentifier")
        if identifier not in suffixes or identifier in observed:
            raise SystemExit("Unexpected or duplicate signed app bundle")
        validate_profile(decode_profile(bundle / "embedded.mobileprovision"),
                         {"team_id": team}, suffixes[identifier], identifier,
                         "adhoc", device_hash)
        observed.add(identifier)
    if observed != set(suffixes):
        raise SystemExit("Signed IPA does not contain all seven required profiles")
    print("All seven signed app bundles match the authorized device; IPA ready for private testing.")

if __name__ == "__main__":
    main()

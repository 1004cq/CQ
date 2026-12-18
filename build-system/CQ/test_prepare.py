"""Profile mode and device-binding regression tests; no Apple credentials."""
import datetime
import hashlib
import unittest

from prepare import BUNDLE, validate_profile

TEAM = "TESTTEAM01"
DEVICE = "TEST-DEVICE"
HASH = hashlib.sha256(DEVICE.encode()).hexdigest()

def sample():
    return {
        "Entitlements": {
            "application-identifier": TEAM + "." + BUNDLE,
            "aps-environment": "production",
            "com.apple.security.application-groups": ["group." + BUNDLE],
        },
        "ExpirationDate": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1),
    }

class ProfileValidationTests(unittest.TestCase):
    def check(self, profile, mode, digest=HASH):
        validate_profile(profile, {"team_id": TEAM}, "", "MAIN", mode, digest)

    def test_appstore_accepts_no_devices(self):
        self.check(sample(), "testflight")

    def test_appstore_rejects_adhoc(self):
        profile = sample()
        profile["ProvisionedDevices"] = [DEVICE]
        with self.assertRaises(SystemExit):
            self.check(profile, "testflight")

    def test_adhoc_accepts_one_expected_device(self):
        profile = sample()
        profile["ProvisionedDevices"] = [DEVICE.lower()]
        self.check(profile, "adhoc")

    def test_adhoc_rejects_missing_wrong_and_multiple(self):
        for devices in (None, [], ["OTHER"], [DEVICE, "OTHER"]):
            with self.subTest(devices=devices):
                profile = sample()
                if devices is not None:
                    profile["ProvisionedDevices"] = devices
                with self.assertRaises(SystemExit):
                    self.check(profile, "adhoc")

    def test_rejects_development_and_enterprise(self):
        for key in ("get-task-allow", "ProvisionsAllDevices"):
            profile = sample()
            profile["ProvisionedDevices"] = [DEVICE]
            if key == "get-task-allow":
                profile["Entitlements"][key] = True
            else:
                profile[key] = True
            with self.assertRaises(SystemExit):
                self.check(profile, "adhoc")

    def test_rejects_expired_bundle_and_missing_entitlement(self):
        for problem in ("expired", "bundle", "entitlement"):
            profile = sample()
            profile["ProvisionedDevices"] = [DEVICE]
            if problem == "expired":
                profile["ExpirationDate"] = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)
            elif problem == "bundle":
                profile["Entitlements"]["application-identifier"] = TEAM + ".other"
            else:
                del profile["Entitlements"]["aps-environment"]
            with self.assertRaises(SystemExit):
                self.check(profile, "adhoc")

if __name__ == "__main__":
    unittest.main()

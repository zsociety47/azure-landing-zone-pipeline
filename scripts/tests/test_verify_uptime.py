import importlib.util
import pathlib
import unittest

PATH = pathlib.Path(__file__).resolve().parents[1] / "verify-uptime.py"
SPEC = importlib.util.spec_from_file_location("verify_uptime", PATH)
verify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify)


class VerifyUptimeTest(unittest.TestCase):
    def test_local_auth_reads_resource_property(self):
        self.assertTrue(verify.local_auth_off({"properties": {"DisableLocalAuth": True}}))
        self.assertFalse(verify.local_auth_off({"properties": {"DisableLocalAuth": False}}))
        self.assertFalse(verify.local_auth_off({"properties": {}}))
        self.assertFalse(verify.local_auth_off(None))

    def test_reader_is_allowed_for_the_plan_identity_only(self):
        plan = [{"roleDefinitionName": "Reader", "principalId": "plan"}]
        other = [{"roleDefinitionName": "Reader", "principalId": "someone"}]
        self.assertEqual(verify.extra_roles(plan, "plan"), [])
        self.assertEqual(verify.extra_roles(other, "plan"), ["Reader"])
        self.assertEqual(verify.extra_roles(plan, None), ["Reader"])


if __name__ == "__main__":
    unittest.main()

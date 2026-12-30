#!/usr/bin/env python3
"""Unit tests for .github/workflows/lab.yml. No Azure calls. Stdlib only."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
LAB = (ROOT / ".github/workflows/lab.yml").read_text()
TEARDOWN = (ROOT / ".github/workflows/lab-teardown.yml").read_text()

# YAML 1.1 treats unquoted off/on as booleans. GitHub then rejects
# `-f firewall=off`. Quoted values stay the strings off and on.
YAML11_FALSE = {"off", "no", "false"}
YAML11_TRUE = {"on", "yes", "true"}


def yaml11_scalar(token):
    raw = token.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
        return raw[1:-1]
    lowered = raw.lower()
    if lowered in YAML11_FALSE:
        return False
    if lowered in YAML11_TRUE:
        return True
    return raw


def firewall_choice(text):
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == "firewall:")
    options = []
    default = None
    in_options = False
    for line in lines[start + 1 :]:
        stripped = line.strip()
        if stripped.endswith(":") and not stripped.startswith("-") and not line.startswith("        "):
            break
        if stripped == "options:":
            in_options = True
            continue
        if in_options and stripped.startswith("- "):
            options.append(yaml11_scalar(stripped[2:]))
            continue
        if stripped.startswith("default:"):
            default = yaml11_scalar(stripped.split(":", 1)[1])
            break
        if in_options and stripped and not stripped.startswith("- "):
            in_options = False
    return options, default


class LabWorkflowTest(unittest.TestCase):
    def test_dispatch_only(self):
        self.assertIn("workflow_dispatch:", LAB)
        self.assertNotIn("\n  push:", LAB)
        self.assertNotIn("\n  schedule:", LAB)
        self.assertNotIn("pull_request:", LAB)

    def test_main_only_check(self):
        self.assertIn('if [ "${{ github.ref }}" != "refs/heads/main" ]; then', LAB)

    def test_environment_names_use_lab_input(self):
        self.assertIn("environment: lab-plan-${{ inputs.lab }}", LAB)
        self.assertIn("environment: lab-apply-${{ inputs.lab }}", LAB)

    def test_apply_guarded_by_mode(self):
        self.assertIn("if: inputs.mode == 'apply'", LAB)

    def test_concurrency_matches_teardown(self):
        self.assertIn("group: lab-${{ inputs.lab }}", LAB)
        self.assertIn("group: lab-${{ matrix.lab }}", TEARDOWN)
        self.assertNotIn("lab-teardown-${{ matrix.lab }}", TEARDOWN)

    def test_no_pull_request_target(self):
        self.assertNotIn("pull_request_target", LAB)

    def test_no_plan_file_upload(self):
        self.assertNotIn("upload-artifact", LAB)
        self.assertNotIn("actions/upload-artifact", LAB)

    def test_teardown_verify_runs_after_destroy_only(self):
        self.assertIn("name: Azure login for teardown checks", TEARDOWN)
        self.assertIn("name: Verify teardown", TEARDOWN)
        self.assertIn(
            "if: steps.folder.outputs.present == 'true' && env.MODE == 'destroy'",
            TEARDOWN,
        )
        self.assertIn(
            "azure/login@dd104cccd42cbd608de2c6d3d0c5822097a29b4e # v3.1.1",
            TEARDOWN,
        )
        self.assertIn("client-id: ${{ secrets.AZURE_TEARDOWN_CLIENT_ID }}", TEARDOWN)
        self.assertIn("tenant-id: ${{ secrets.AZURE_TENANT_ID }}", TEARDOWN)
        self.assertIn("subscription-id: ${{ secrets.AZURE_SUBSCRIPTION_ID }}", TEARDOWN)
        self.assertIn("LAB: ${{ matrix.lab }}", TEARDOWN)
        self.assertIn('python3 scripts/verify-teardown.py "$LAB"', TEARDOWN)
        self.assertNotIn("python3 scripts/verify-teardown.py ${{ matrix.lab }}", TEARDOWN)
        plan_at = TEARDOWN.index("name: Plan destroy")
        login_at = TEARDOWN.index("name: Azure login for teardown checks")
        verify_at = TEARDOWN.index("name: Verify teardown")
        self.assertLess(plan_at, login_at)
        self.assertLess(login_at, verify_at)
        drop_at = TEARDOWN.index("name: Drop Logic App children and static website from state")
        self.assertLess(drop_at, plan_at)
        self.assertIn("env.MODE == 'destroy'", TEARDOWN)
        smart_at = TEARDOWN.index("name: Delete leftover Smart Detection action group")
        self.assertLess(login_at, smart_at)
        self.assertLess(smart_at, verify_at)
        self.assertIn('action_group_name="Application Insights Smart Detection"', TEARDOWN)
        self.assertIn("GH_REPO: ${{ github.repository }}", TEARDOWN)
        self.assertIn('["gh", "issue", "create", "--repo", os.environ["REPO"], "--title", title, "--body", body]', TEARDOWN)
        self.assertIn("# schedule:", TEARDOWN)
        self.assertNotIn("\n  schedule:", TEARDOWN)

    def test_alert_email_on_plan_apply_and_teardown(self):
        top, _, jobs = LAB.partition("\njobs:\n")
        check, _, rest = jobs.partition("\n  plan:\n")
        plan, _, apply = rest.partition("\n  apply:\n")
        line = "TF_VAR_alert_email: ${{ secrets.ALERT_EMAIL }}"
        self.assertNotIn("TF_VAR_alert_email", top)
        self.assertNotIn("TF_VAR_alert_email", check)
        self.assertIn(line, plan)
        self.assertIn(line, apply)
        self.assertIn(line, TEARDOWN)

    def test_alert_phone_on_plan_apply_and_teardown(self):
        line = "TF_VAR_alert_phone: ${{ secrets.ALERT_PHONE }}"
        self.assertIn(line, LAB)
        self.assertIn(line, TEARDOWN)

    def test_uptime_publish_runs_after_apply(self):
        apply_at = LAB.index("name: Plan again, then apply if the list matches")
        publish_at = LAB.index("name: Publish uptime function code")
        self.assertLess(apply_at, publish_at)
        self.assertIn("if: inputs.lab == 'uptime'", LAB)

    def test_inventory_setup_runs_after_apply_and_always_removes_firewall(self):
        apply_at = LAB.index("name: Plan again, then apply if the list matches")
        setup_at = LAB.index("name: Create inventory schema and database user")
        remove_at = LAB.index("name: Remove temporary inventory SQL firewall rule")
        self.assertLess(apply_at, setup_at)
        self.assertLess(setup_at, remove_at)
        self.assertIn("if: always() && inputs.lab == 'inventory'", LAB)
        self.assertIn("secrets.WEB_APP_CLIENT_ID", LAB)
        self.assertIn("secrets.AZURE_SQL_ADMIN_CLIENT_ID", LAB)
        start = LAB.index("name: Azure login for inventory SQL admin")
        end = LAB.index("name: Create inventory schema and database user")
        block = LAB[start:end]
        self.assertIn("allow-no-subscriptions: true", block)
        self.assertNotIn("subscription-id:", block)

    def test_replan_uses_plan_identity_after_apply(self):
        self.assertIn("name: replan", LAB)
        self.assertIn("needs: apply", LAB)
        self.assertIn("environment: lab-plan-${{ inputs.lab }}", LAB)
        self.assertIn("terraform plan -detailed-exitcode -lock=false", LAB)
        self.assertIn("scripts/terraform-public.py\" addresses", LAB)
        self.assertNotIn("upload-artifact", LAB)
        apply_at = LAB.index("\n  apply:\n")
        replan_at = LAB.index("\n  replan:\n")
        self.assertLess(apply_at, replan_at)

    def test_firewall_choice_defaults_off_and_is_shown(self):
        self.assertIn("firewall:", LAB)
        self.assertIn("Firewall: ${FIREWALL}", LAB)
        self.assertEqual(LAB.count("name: Firewall variable"), 3)
        self.assertNotIn("TF_VAR_firewall_enabled", TEARDOWN)

    def test_firewall_choice_options_are_the_strings_off_and_on(self):
        options, default = firewall_choice(LAB)
        self.assertEqual(options, ["off", "on"])
        self.assertEqual(default, "off")
        self.assertIsInstance(options[0], str)
        self.assertIsInstance(options[1], str)
        self.assertIsInstance(default, str)



if __name__ == "__main__":
    unittest.main()

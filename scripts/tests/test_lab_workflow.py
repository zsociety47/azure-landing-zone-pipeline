#!/usr/bin/env python3
"""Unit tests for .github/workflows/lab.yml. No Azure calls. Stdlib only."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
LAB = (ROOT / ".github/workflows/lab.yml").read_text()
TEARDOWN = (ROOT / ".github/workflows/lab-teardown.yml").read_text()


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


if __name__ == "__main__":
    unittest.main()

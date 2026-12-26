#!/usr/bin/env python3
"""Text checks for the inventory lab Terraform. No Azure calls."""
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
SQL = (ROOT / "infra/labs/inventory/sql.tf").read_text()
BUS = (ROOT / "infra/labs/inventory/servicebus.tf").read_text()
FUNCTION = (ROOT / "infra/labs/inventory/function.tf").read_text()
WEB = (ROOT / "infra/labs/inventory/web.tf").read_text()
OPENAI = (ROOT / "infra/labs/inventory/openai.tf").read_text()
LOGIC = (ROOT / "infra/labs/inventory/logic.tf").read_text()
ALERTS = (ROOT / "infra/labs/inventory/alerts.tf").read_text()
STORAGE = (ROOT / "infra/labs/inventory/storage.tf").read_text()
VARIABLES = (ROOT / "infra/labs/inventory/variables.tf").read_text()
LOCALS = (ROOT / "infra/labs/inventory/locals.tf").read_text()
VERIFY = (ROOT / "scripts/verify-inventory.py").read_text()
LOAD = (ROOT / "scripts/load-inventory-sales.py").read_text()
LAB = (ROOT / ".github/workflows/lab.yml").read_text()
SCHEMA = (ROOT / "scripts/inventory-schema.sql").read_text()
SETUP = (ROOT / "scripts/setup-inventory-db.py").read_text()


class InventoryLabTest(unittest.TestCase):
    def test_sql_is_entra_only_with_azure_services_firewall(self):
        self.assertIn("azuread_authentication_only = true", SQL)
        self.assertIn('sku_name  = "Basic"', SQL)
        self.assertIn('start_ip_address = "0.0.0.0"', SQL)
        self.assertIn("id-sqladmin-inventory", (ROOT / "infra/labs/inventory/data.tf").read_text())
        self.assertIn("location                      = var.data_location", SQL)
        self.assertIn('sql_server_name           = "sql-inventory-zeon02"', LOCALS)
        self.assertIn('SQL = "sql-inventory-zeon02"', VERIFY)
        self.assertIn('SERVER = "sql-inventory-zeon02"', SETUP)
        self.assertIn("sql-inventory-zeon02.database.windows.net", LOAD)
        old_sql_name = "sql-inventory-" + "zeon01"
        self.assertNotIn(old_sql_name, LOCALS)
        self.assertNotIn(old_sql_name, VERIFY)
        self.assertNotIn(old_sql_name, SETUP)
        self.assertNotIn(old_sql_name, LOAD)

    def test_sql_and_web_use_westus3_and_the_function_stays_in_the_group_region(self):
        self.assertIn('default     = "westus3"', VARIABLES)
        self.assertIn("location            = var.data_location", WEB)
        self.assertEqual(WEB.count("location            = var.data_location"), 2)
        self.assertIn("location            = data.azurerm_resource_group.lab.location", FUNCTION)
        self.assertNotIn("var.data_location", FUNCTION)
        self.assertIn('DATA_LOCATION = "westus3"', VERIFY)
        self.assertIn("is in {DATA_LOCATION}", VERIFY)

    def test_queue_dead_letters_after_three_tries(self):
        self.assertIn('sku                 = "Basic"', BUS)
        self.assertIn("local_auth_enabled  = false", BUS)
        self.assertIn("max_delivery_count = 3", BUS)

    def test_function_uses_identity_and_python_313(self):
        self.assertIn('storage_authentication_type       = "UserAssignedIdentity"', FUNCTION)
        self.assertIn('runtime_version                                = "3.13"', FUNCTION)
        self.assertIn("ServiceBusConnection__credential", FUNCTION)
        self.assertIn("LOGIC_APP_CALLBACK_URL", FUNCTION)
        self.assertIn("uami-inventory", (ROOT / "infra/labs/inventory/data.tf").read_text())

    def test_web_app_excludes_health_and_uses_no_client_secret_file(self):
        self.assertIn('sku_name            = "F1"', WEB)
        self.assertIn('excluded_paths         = ["/health"]', WEB)
        self.assertIn("OVERRIDE_USE_MI_FIC_ASSERTION_CLIENTID", WEB)
        self.assertIn("var.web_app_client_id", WEB)
        self.assertNotIn("client_secret ", WEB)
        self.assertIn('SCM_DO_BUILD_DURING_DEPLOYMENT            = "true"', WEB)
        self.assertNotIn("WEBSITE_RUN_FROM_PACKAGE", WEB)
        self.assertIn("--error-logfile -", WEB)

    def test_openai_is_mini_data_zone_and_local_auth_off(self):
        self.assertIn("local_auth_enabled    = false", OPENAI)
        self.assertIn('name    = "gpt-5.4-mini"', OPENAI)
        self.assertIn('name     = "DataZoneStandard"', OPENAI)

    def test_logic_app_emails_the_trigger_body(self):
        self.assertIn("logic-inventory", LOGIC)
        self.assertIn("triggerBody()?['body']", LOGIC)
        self.assertIn("var.alert_email", LOGIC)

    def test_deadletter_alert_uses_platform_action_group(self):
        self.assertIn("DeadletteredMessages", ALERTS)
        self.assertIn("local.platform_action_group_id", ALERTS)
        self.assertIn('aggregation      = "Maximum"', ALERTS)

    def test_shared_keys_off(self):
        self.assertIn("shared_access_key_enabled       = false", STORAGE)

    def test_schema_keeps_sale_id_unique_and_stock_non_negative(self):
        self.assertIn("sale_id NVARCHAR(64) NOT NULL PRIMARY KEY", SCHEMA)
        self.assertIn("CHECK (stock >= 0)", SCHEMA)
        self.assertIn("TYPE = E", SETUP)
        self.assertIn("firewall-remove", SETUP)

    def test_lab_code_has_no_role_assignments(self):
        folder = ROOT / "infra/labs/inventory"
        text = "\n".join(path.read_text() for path in path_list(folder))
        self.assertNotIn("azurerm_role_assignment", text)

    def test_workflow_runs_inventory_steps_after_apply(self):
        apply_at = LAB.index("name: Plan again, then apply if the list matches")
        setup_at = LAB.index("name: Create inventory schema and database user")
        remove_at = LAB.index("name: Remove temporary inventory SQL firewall rule")
        publish_at = LAB.index("name: Publish inventory code")
        self.assertLess(apply_at, setup_at)
        self.assertLess(setup_at, remove_at)
        self.assertLess(remove_at, publish_at)
        self.assertIn("if: always() && inputs.lab == 'inventory'", LAB)
        self.assertIn("AZURE_SQL_ADMIN_CLIENT_ID", LAB)

    def test_empty_web_app_client_id_is_refused(self):
        variables = (ROOT / "infra/labs/inventory/variables.tf").read_text()
        self.assertIn("length(trimspace(var.web_app_client_id)) > 0", variables)
        self.assertIn("web_app_client_id is empty", variables)

    def test_sql_admin_login_allows_no_subscription(self):
        start = LAB.index("name: Azure login for inventory SQL admin")
        end = LAB.index("name: Create inventory schema and database user")
        block = LAB[start:end]
        self.assertIn("allow-no-subscriptions: true", block)
        self.assertNotIn("subscription-id:", block)

    def test_check_17_reads_v2_sign_in_and_rejects_flat_or_open_settings(self):
        spec = importlib.util.spec_from_file_location(
            "verify_inventory", ROOT / "scripts/verify-inventory.py"
        )
        verify = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verify)
        v2 = {
            "properties": {
                "platform": {"enabled": True},
                "globalValidation": {
                    "requireAuthentication": True,
                    "unauthenticatedClientAction": "RedirectToLoginPage",
                    "excludedPaths": ["/health"],
                },
            }
        }
        self.assertTrue(verify.sign_in_ok(v2))
        self.assertFalse(verify.sign_in_ok({
            "enabled": True,
            "unauthenticatedClientAction": "RedirectToLoginPage",
            "excludedPaths": ["/health"],
        }))
        off = {
            "properties": {
                "platform": {"enabled": False},
                "globalValidation": {
                    "requireAuthentication": True,
                    "unauthenticatedClientAction": "RedirectToLoginPage",
                    "excludedPaths": ["/health"],
                },
            }
        }
        self.assertFalse(verify.sign_in_ok(off))
        missing_health = {
            "properties": {
                "platform": {"enabled": True},
                "globalValidation": {
                    "requireAuthentication": True,
                    "unauthenticatedClientAction": "RedirectToLoginPage",
                    "excludedPaths": [],
                },
            }
        }
        self.assertFalse(verify.sign_in_ok(missing_health))
        self.assertFalse(verify.sign_in_ok(None))
        self.assertIn("authsettingsV2/list?api-version=2023-12-01", VERIFY)
        self.assertNotIn('az("webapp", "auth", "show"', VERIFY)

    def test_page_shows_product_id_column(self):
        source = (ROOT / "infra/labs/inventory/web/app.py").read_text()
        self.assertIn("<th>ID</th><th>Product</th><th>Stock</th><th>Minimum</th>", source)
        self.assertIn("{{ item.product_id }}", source)

    def test_web_zip_imports_app_from_unpacked_folder_only(self):
        spec = importlib.util.spec_from_file_location(
            "publish_inventory", ROOT / "scripts/publish-inventory.py"
        )
        publish = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(publish)
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            package = folder / "web.zip"
            unpacked = folder / "unpacked"
            libs = folder / "libs"
            unpacked.mkdir()
            publish.zip_folder(publish.WEB_SOURCE, package)
            with zipfile.ZipFile(package) as archive:
                names = archive.namelist()
                archive.extractall(unpacked)
            self.assertIn("app.py", names)
            self.assertIn("requirements.txt", names)
            self.assertNotIn("stock.py", names)
            source = (unpacked / "app.py").read_text()
            self.assertNotIn("../src", source)
            self.assertNotIn("from stock import", source)
            installed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "install",
                    "--quiet",
                    "--target",
                    str(libs),
                    "flask==3.1.3",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(installed.returncode, 0, installed.stderr)
            env = os.environ.copy()
            env["PYTHONPATH"] = str(libs)
            imported = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import sys\n"
                        "sys.path.insert(0, sys.argv[1])\n"
                        "import app\n"
                        "client = app.app.test_client()\n"
                        "assert client.get('/health').status_code == 200\n"
                        "bad = client.post('/products', data={'name': 'x'}, "
                        "headers={'Origin': 'https://other.example'})\n"
                        "assert bad.status_code == 403\n"
                        "app.list_products = lambda: [{"
                        "'product_id': 1, 'name': 'Test bandages', "
                        "'stock': 8, 'minimum': 3}]\n"
                        "page = client.get('/').get_data(as_text=True)\n"
                        "assert '<th>ID</th><th>Product</th><th>Stock</th><th>Minimum</th>' in page\n"
                        "assert '>1</td>' in page and 'Test bandages' in page\n"
                        "print(app.app.name)\n"
                    ),
                    str(unpacked),
                ],
                cwd=str(unpacked),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(imported.returncode, 0, imported.stderr)
            self.assertIn("app", imported.stdout)


def path_list(folder):
    return list(folder.glob("*.tf"))


if __name__ == "__main__":
    unittest.main()

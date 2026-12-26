#!/usr/bin/env python3
"""Reads the live inventory root after apply and prints PASS or FAIL.

Needs: az signed in. Output: numbered lines. Exit 0 if all pass, 1 otherwise.
Side effects: none. Does not print addresses, account ids, keys, or email.
"""
import json
import subprocess
import sys

SUFFIX = "zeon01"
GROUP = f"rg-inventory-{SUFFIX}"
HOST = f"stinventoryhost{SUFFIX}"
FUNCTION = f"func-inventory-{SUFFIX}"
FUNCTION_PLAN = f"asp-inventory-{SUFFIX}"
WEB = f"app-inventory-{SUFFIX}"
WEB_PLAN = f"asp-inventory-web-{SUFFIX}"
INSIGHTS = f"appi-inventory-{SUFFIX}"
SQL = "sql-inventory-zeon02"
DATABASE = "sqldb-inventory"
NAMESPACE = f"sbns-inventory-{SUFFIX}"
QUEUE = "sbq-sales"
OPENAI = f"oai-inventory-{SUFFIX}"
DEPLOYMENT = "gpt-54-mini"
LOGIC = "logic-inventory"
ALERT = "alert-inventory-deadletter"
PLAN_IDENTITY = "id-plan-inventory"
TEARDOWN_IDENTITY = "id-teardown"
SQL_ADMIN = "id-sqladmin-inventory"
APP_SETTINGS_ROLE = "Lab App Settings Read (zeon01)"
CALLBACK_ROLE = "Lab Callback URL (zeon01)"
DATA_LOCATION = "westus3"
TAGS = {"owner", "project", "expires-on"}
VENDED_ROLES = {
    "Contributor",
    "Azure Service Bus Data Sender",
    "Azure Service Bus Data Receiver",
    "Cognitive Services OpenAI User",
    "Storage Blob Data Owner",
    "Monitoring Metrics Publisher",
    "Lab Teardown (zeon01)",
}

failed = False


def az(*args):
    run = subprocess.run(["az", *args, "-o", "json"], capture_output=True, text=True)
    if run.returncode != 0 or not run.stdout.strip():
        return None
    try:
        return json.loads(run.stdout)
    except json.JSONDecodeError:
        return None


def check(number, label, ok, found="nothing or not as declared"):
    global failed
    print(f"{number:02d}  {label}: " + ("PASS" if ok else f"FAIL (found {found})"))
    failed = failed or not ok


def location_key(value):
    return "".join(str(value or "").lower().split())


def auth_properties(auth):
    if not isinstance(auth, dict):
        return {}
    props = auth.get("properties")
    if isinstance(props, dict):
        return props
    return auth


def sign_in_ok(auth):
    props = auth_properties(auth)
    platform = props.get("platform") or {}
    validation = props.get("globalValidation") or {}
    excluded = validation.get("excludedPaths") or []
    return (
        platform.get("enabled") is True
        and validation.get("requireAuthentication") is True
        and validation.get("unauthenticatedClientAction") == "RedirectToLoginPage"
        and "/health" in excluded
    )


def read_auth_v2(web_id):
    if not web_id:
        return None
    return az(
        "rest",
        "--method",
        "get",
        "--url",
        f"{web_id}/config/authsettingsV2/list?api-version=2023-12-01",
    )


def extra_roles(assignments, plan_principal, teardown_principal=None):
    extra = set()
    allowed_settings = {principal for principal in (plan_principal, teardown_principal) if principal}
    for item in assignments:
        role = item.get("roleDefinitionName")
        principal = item.get("principalId")
        if role in VENDED_ROLES:
            continue
        if role == "Reader" and plan_principal and principal == plan_principal:
            continue
        if role == APP_SETTINGS_ROLE and principal in allowed_settings:
            continue
        if role == CALLBACK_ROLE and principal in allowed_settings:
            continue
        extra.add(role)
    return sorted(extra)


def main():
    global failed
    failed = False
    if az("account", "show") is None:
        sys.exit("SKIP all: az is not signed in.")

    host = az("storage", "account", "show", "-g", GROUP, "-n", HOST) or {}
    check(1, f"{HOST} exists in {GROUP}", host.get("name") == HOST, host.get("name"))
    check(2, "host shared keys are off", host.get("allowSharedKeyAccess") is False,
          host.get("allowSharedKeyAccess"))
    tags = set((host.get("tags") or {}))
    check(3, "host tags include owner, project, expires-on", TAGS <= tags, sorted(tags))

    sql = az("sql", "server", "show", "-g", GROUP, "-n", SQL) or {}
    check(4, f"{SQL} exists", sql.get("name") == SQL, sql.get("name"))
    check(5, "SQL password sign-in is off",
          sql.get("administrators", {}).get("azureAdOnlyAuthentication") is True
          or (sql.get("azureAdOnlyAuthentication") is True),
          "Entra-only flag missing")
    check(6, f"{SQL} is in {DATA_LOCATION}",
          location_key(sql.get("location")) == DATA_LOCATION,
          sql.get("location"))

    database = az("sql", "db", "show", "-g", GROUP, "-s", SQL, "-n", DATABASE) or {}
    check(7, f"{DATABASE} is Basic",
          (database.get("sku") or {}).get("name") == "Basic"
          or database.get("currentSku", {}).get("name") == "Basic",
          (database.get("sku") or {}).get("name"))

    rules = az("sql", "server", "firewall-rule", "list", "-g", GROUP, "-s", SQL) or []
    azure_rule = [
        item for item in rules
        if item.get("startIpAddress") == "0.0.0.0" and item.get("endIpAddress") == "0.0.0.0"
    ]
    check(8, "SQL firewall allows Azure services", bool(azure_rule), "rule missing")

    namespace = az("servicebus", "namespace", "show", "-g", GROUP, "-n", NAMESPACE) or {}
    check(9, f"{NAMESPACE} is Basic",
          (namespace.get("sku") or {}).get("name") == "Basic",
          (namespace.get("sku") or {}).get("name"))
    check(10, "Service Bus local auth is off",
          namespace.get("disableLocalAuth") is True,
          namespace.get("disableLocalAuth"))

    queue = az("servicebus", "queue", "show", "-g", GROUP,
               "--namespace-name", NAMESPACE, "-n", QUEUE) or {}
    check(11, f"{QUEUE} dead-letters after 3 tries",
          queue.get("maxDeliveryCount") == 3, queue.get("maxDeliveryCount"))

    function_plan = az("appservice", "plan", "show", "-g", GROUP, "-n", FUNCTION_PLAN) or {}
    check(12, f"{FUNCTION_PLAN} is Flex Consumption FC1",
          (function_plan.get("sku") or {}).get("name") == "FC1",
          (function_plan.get("sku") or {}).get("name"))

    web_plan = az("appservice", "plan", "show", "-g", GROUP, "-n", WEB_PLAN) or {}
    check(13, f"{WEB_PLAN} is Linux F1",
          (web_plan.get("sku") or {}).get("name") == "F1",
          (web_plan.get("sku") or {}).get("name"))

    function = az("functionapp", "show", "-g", GROUP, "-n", FUNCTION) or {}
    check(14, f"{FUNCTION} exists", function.get("name") == FUNCTION, function.get("name"))

    web = az("webapp", "show", "-g", GROUP, "-n", WEB) or {}
    check(15, f"{WEB} exists", web.get("name") == WEB, web.get("name"))
    check(16, f"{WEB} is in {DATA_LOCATION}",
          location_key(web.get("location")) == DATA_LOCATION,
          web.get("location"))
    auth = read_auth_v2(web.get("id"))
    check(17, "web app sign-in is on and /health is excluded",
          sign_in_ok(auth),
          "auth settings unreadable" if auth is None else "sign-in settings not as declared")

    openai = az("cognitiveservices", "account", "show", "-g", GROUP, "-n", OPENAI) or {}
    check(18, f"{OPENAI} exists", openai.get("name") == OPENAI, openai.get("name"))
    props = openai.get("properties") or openai
    check(19, "OpenAI local auth is off",
          props.get("disableLocalAuth") is True, props.get("disableLocalAuth"))

    deployment = az("cognitiveservices", "account", "deployment", "show",
                    "-g", GROUP, "-n", OPENAI, "--deployment-name", DEPLOYMENT) or {}
    sku = (deployment.get("sku") or {}).get("name")
    check(20, f"{DEPLOYMENT} is DataZoneStandard", sku == "DataZoneStandard", sku)

    logic = az("logic", "workflow", "show", "-g", GROUP, "-n", LOGIC) or {}
    check(21, f"{LOGIC} exists", logic.get("name") == LOGIC, logic.get("name"))

    alert = az("monitor", "metrics", "alert", "show", "-g", GROUP, "-n", ALERT) or {}
    check(22, f"{ALERT} exists", alert.get("name") == ALERT, alert.get("name"))

    insights = az("monitor", "app-insights", "component", "show",
                  "-g", GROUP, "-a", INSIGHTS) or {}
    check(23, f"{INSIGHTS} exists", insights.get("name") == INSIGHTS, insights.get("name"))

    roles = az("role", "assignment", "list", "-g", GROUP)
    if not isinstance(roles, list):
        check(24, "lab group role list is readable", False, "assignment list unreadable")
    else:
        identities = az("identity", "list") or []
        plan_principal = next((item.get("principalId") for item in identities
                               if item.get("name") == PLAN_IDENTITY), None)
        teardown_principal = next((item.get("principalId") for item in identities
                                   if item.get("name") == TEARDOWN_IDENTITY), None)
        extra = extra_roles(roles, plan_principal, teardown_principal)
        check(24, "no unexpected extra role names on the inventory group",
              extra == [], extra)
        sql_admin = next((item for item in identities if item.get("name") == SQL_ADMIN), None)
        sql_admin_roles = []
        if sql_admin:
            sql_admin_roles = [
                item.get("roleDefinitionName")
                for item in (az("role", "assignment", "list",
                                "--assignee", sql_admin.get("principalId")) or [])
            ]
        check(25, "SQL admin identity holds no Azure role",
              sql_admin is not None and sql_admin_roles == [],
              sql_admin_roles or "identity missing")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

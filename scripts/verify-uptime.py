#!/usr/bin/env python3
"""Reads the live uptime root after apply and prints PASS or FAIL.

Needs: az signed in. Output: numbered lines. Exit 0 if all pass, 1 otherwise.
Side effects: none. Does not print addresses, account ids, keys, email, or phone.
"""
import json
import subprocess
import sys

SUFFIX = "zeon01"
GROUP = f"rg-uptime-{SUFFIX}"
HOST = f"stuptimehost{SUFFIX}"
PAGE = f"stuptimepage{SUFFIX}"
FUNCTION = f"func-uptime-{SUFFIX}"
PLAN = f"asp-uptime-{SUFFIX}"
INSIGHTS = f"appi-uptime-{SUFFIX}"
ACTION = f"ag-uptime-{SUFFIX}"
PAGE_DOWN = "alert-uptime-page-down"
CHECKS_STOPPED = "alert-uptime-checks-stopped"
WEB_TEST = "webtest-uptime-page"
PLAN_IDENTITY = "id-plan-uptime"
TEARDOWN_IDENTITY = "id-teardown"
APP_SETTINGS_ROLE = "Lab App Settings Read (zeon01)"
TAGS = {"owner", "project", "expires-on"}
VENDED_ROLES = {
    "Contributor",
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


def local_auth_off(resource):
    """True only when the Application Insights resource says local sign-in is off."""
    return ((resource or {}).get("properties") or {}).get("DisableLocalAuth") is True


def extra_roles(assignments, plan_principal, teardown_principal=None):
    """Role names on the group that nothing declares.

    Reader is for the plan identity only. The app settings read role is
    for the plan and teardown identities only.
    """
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
        extra.add(role)
    return sorted(extra)


def scm_basic_auth_off(policy):
    """True only when SCM publishing basic authentication is off."""
    return ((policy or {}).get("properties") or {}).get("allow") is False


def setting_names(app):
    settings = az("functionapp", "config", "appsettings", "list", "-g", GROUP, "-n", app)
    if not isinstance(settings, list):
        return set()
    return {item.get("name") for item in settings if item.get("name")}


def main():
    global failed
    failed = False
    if az("account", "show") is None:
        sys.exit("SKIP all: az is not signed in.")

    host = az("storage", "account", "show", "-g", GROUP, "-n", HOST) or {}
    page = az("storage", "account", "show", "-g", GROUP, "-n", PAGE) or {}
    check(1, f"{HOST} exists in {GROUP}", host.get("name") == HOST, host.get("name"))
    check(2, f"{PAGE} exists in {GROUP}", page.get("name") == PAGE, page.get("name"))
    check(3, "host shared keys are off", host.get("allowSharedKeyAccess") is False,
          host.get("allowSharedKeyAccess"))
    check(4, "page shared keys are off", page.get("allowSharedKeyAccess") is False,
          page.get("allowSharedKeyAccess"))
    check(5, "host public blob access is off", host.get("allowBlobPublicAccess") is False,
          host.get("allowBlobPublicAccess"))
    check(6, "page public blob access is off", page.get("allowBlobPublicAccess") is False,
          page.get("allowBlobPublicAccess"))
    tags = set((host.get("tags") or {}))
    check(7, "host tags include owner, project, expires-on", TAGS <= tags, sorted(tags))

    blob = az("storage", "account", "blob-service-properties", "show",
              "--account-name", PAGE, "-g", GROUP) or {}
    website = blob.get("staticWebsite") or {}
    check(8, "page static website is on", website.get("enabled") is True,
          website.get("enabled"))

    box = az("storage", "container-rm", "show", "--storage-account", HOST,
             "-n", "deployment", "-g", GROUP)
    check(9, "deployment container exists", box is not None)

    plan = az("appservice", "plan", "show", "-g", GROUP, "-n", PLAN) or {}
    check(10, f"{PLAN} is Flex Consumption FC1",
          (plan.get("sku") or {}).get("name") == "FC1",
          (plan.get("sku") or {}).get("name"))

    function = az("functionapp", "show", "-g", GROUP, "-n", FUNCTION) or {}
    check(11, f"{FUNCTION} exists", function.get("name") == FUNCTION, function.get("name"))
    identity = function.get("identity") or {}
    identity_ids = identity.get("userAssignedIdentities") or {}
    check(12, "function runs as a user-assigned identity",
          identity.get("type") in ("UserAssigned", "SystemAssigned, UserAssigned")
          and len(identity_ids) >= 1,
          identity.get("type"))

    names = setting_names(FUNCTION)
    wanted = {
        "AzureWebJobsStorage__accountName",
        "AzureWebJobsStorage__credential",
        "AzureWebJobsStorage__clientId",
        "APPLICATIONINSIGHTS_AUTHENTICATION_STRING",
        "UPTIME_TARGETS",
    }
    check(13, "function settings use identity storage and list targets",
          wanted <= names, sorted(wanted - names) if names else "settings unreadable")
    check(14, "function has no storage account key setting",
          "AzureWebJobsStorage" not in names and "DEPLOYMENT_STORAGE_CONNECTION_STRING" not in names,
          "a connection-string setting is present")

    insights = az("monitor", "app-insights", "component", "show",
                  "-g", GROUP, "-a", INSIGHTS) or {}
    check(15, f"{INSIGHTS} exists", insights.get("name") == INSIGHTS, insights.get("name"))
    workspace = str(insights.get("workspaceResourceId") or "")
    check(16, "Application Insights is linked to log-platform",
          workspace.lower().endswith("/workspaces/log-platform-" + SUFFIX),
          "workspace link missing")
    component = az("resource", "show", "-g", GROUP, "-n", INSIGHTS,
                   "--resource-type", "microsoft.insights/components")
    check(17, "Application Insights local authentication is off",
          local_auth_off(component),
          ((component or {}).get("properties") or {}).get("DisableLocalAuth"))

    action = az("monitor", "action-group", "show", "-g", GROUP, "-n", ACTION) or {}
    receivers = action.get("smsReceivers") or action.get("sms_receivers") or []
    emails = action.get("emailReceivers") or action.get("email_receivers") or []
    check(18, f"{ACTION} has email and text receivers",
          action.get("name") == ACTION and len(emails) >= 1 and len(receivers) >= 1,
          "action group or receivers missing")

    page_down = az("monitor", "scheduled-query", "show", "-g", GROUP, "-n", PAGE_DOWN) or {}
    stopped = az("monitor", "scheduled-query", "show", "-g", GROUP, "-n", CHECKS_STOPPED) or {}
    page_scopes = page_down.get("scopes") or []
    stopped_scopes = stopped.get("scopes") or []
    check(19, f"{PAGE_DOWN} is scoped to {INSIGHTS}",
          any(INSIGHTS.lower() in str(scope).lower() for scope in page_scopes),
          "not scoped to Application Insights")
    check(20, f"{CHECKS_STOPPED} is scoped to {INSIGHTS}",
          any(INSIGHTS.lower() in str(scope).lower() for scope in stopped_scopes),
          "not scoped to Application Insights")

    web_test = az("monitor", "app-insights", "web-test", "show",
                  "-g", GROUP, "-n", WEB_TEST)
    check(21, "Azure web test is off unless a later apply turns it on",
          web_test is None, "web test is present")

    roles = az("role", "assignment", "list", "-g", GROUP)
    if not isinstance(roles, list):
        check(22, "lab group role list is readable", False, "assignment list unreadable")
    else:
        identities = az("identity", "list") or []
        plan_principal = next((item.get("principalId") for item in identities
                               if item.get("name") == PLAN_IDENTITY), None)
        teardown_principal = next((item.get("principalId") for item in identities
                                   if item.get("name") == TEARDOWN_IDENTITY), None)
        extra = extra_roles(roles, plan_principal, teardown_principal)
        check(22, "no unexpected extra role names on the uptime group",
              extra == [], extra)

    policy = az("resource", "show", "-g", GROUP,
                "--namespace", "Microsoft.Web",
                "--resource-type", "basicPublishingCredentialsPolicies",
                "--name", "scm",
                "--parent", f"sites/{FUNCTION}")
    check(23, "function publishing password sign-in is off",
          scm_basic_auth_off(policy),
          ((policy or {}).get("properties") or {}).get("allow"))

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Reads the live Azure side of the labs root and prints PASS or FAIL.

Needs: az signed in to the right subscription (az login).
Output: numbered lines. Exit 0 if every check passes, 1 otherwise.
Side effects: none. Does not print subscription, tenant, client or principal ids.
An empty lab list still runs the orphan-group check and can pass.
"""
import json
import pathlib
import subprocess
import sys

SUFFIX = "zeon01"
PLATFORM_RG = f"rg-platform-{SUFFIX}"
STATE_RG = f"rg-tfstate-{SUFFIX}"
LAB_STATE_RG = f"rg-labstate-{SUFFIX}"
STATIC_WEB_RG = f"rg-staticweb-poc-{SUFFIX}"  # first project, permanent (DESIGN decision 43), not part of this lab
LAB_ACCOUNT = f"stlabstate{SUFFIX}"
OWNER = "zeon"
PROJECT = "azure-landing-zone-pipeline"
REPO = "repo:zsociety47@122703085/azure-landing-zone-pipeline@1491779275"
TEARDOWN_ROLE = f"Lab Teardown ({SUFFIX})"
CALLBACK_ROLE = f"Lab Callback URL ({SUFFIX})"
APP_SETTINGS_ROLE = f"Lab App Settings Read ({SUFFIX})"
PLATFORM_LINKS_ROLE = f"Lab Platform Links ({SUFFIX})"
NETWORK_TEARDOWN_ROLE = f"Lab Network Teardown ({SUFFIX})"
KEEP_GROUPS = {PLATFORM_RG, STATE_RG, LAB_STATE_RG, STATIC_WEB_RG}
LABS_FILE = pathlib.Path(__file__).resolve().parent.parent / "infra/environments/labs/labs.auto.tfvars.json"
COST_UP_NAMES = (
    "logic-cost",
    "logic-cost-daily",
    "ag-cost-logic",
    "alert-logic-cost-failed",
    "alert-logic-cost-daily-failed",
)
WORKBOOK_TYPE = "microsoft.insights/workbooks"

failed = False


def az(*args):
    """Read one thing as JSON. Returns None if it is missing or unreadable."""
    run = subprocess.run(["az", *args, "-o", "json"], capture_output=True, text=True)
    if run.returncode != 0 or not run.stdout.strip():
        return None
    return json.loads(run.stdout)


def check(number, label, ok, found="nothing or not as declared"):
    global failed
    print(f"{number:02d}  {label}: " + ("PASS" if ok else f"FAIL (found {found})"))
    failed = failed or not ok


def load_labs():
    try:
        data = json.loads(LABS_FILE.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    labs = data.get("labs")
    return labs if isinstance(labs, dict) else None


def cost_lab_state(resources):
    """Return whether the cost lab is up, down, or only partly applied."""
    names = {item.get("name") for item in resources if item.get("name")}
    workbook_count = sum(
        1 for item in resources
        if (item.get("type") or "").lower() == WORKBOOK_TYPE
    )
    present = [name for name in COST_UP_NAMES if name in names]
    if not present and workbook_count == 0:
        return "down", {"missing": [], "workbooks": 0}
    missing = [name for name in COST_UP_NAMES if name not in names]
    if missing or workbook_count != 1:
        return "partial", {"missing": missing, "workbooks": workbook_count}
    return "up", {"missing": [], "workbooks": 1}


def uami_role_wants(spec):
    """Exact subscription, workspace, and group roles uami-<lab> must hold."""
    roles = spec.get("subscription_roles") or []
    workspace_roles = spec.get("workspace_roles") or []
    group_roles = spec.get("group_roles") or []
    want = [(role, "subscription") for role in roles]
    want.extend((role, "platform workspace") for role in workspace_roles)
    want.extend((role, "lab group") for role in group_roles)
    return sorted(want)


def main():
    global failed
    failed = False

    account = az("account", "show")
    if account is None:
        sys.exit("SKIP all: az is not signed in.")
    SUB = f"/subscriptions/{account['id']}"

    labs = load_labs()
    check(1, "labs.auto.tfvars.json has a labs map", labs is not None, "missing or unreadable")
    if labs is None:
        sys.exit(1)

    assignments = az("role", "assignment", "list", "--all") or []
    groups = az("group", "list") or []
    number = 2

    for lab, spec in labs.items():
        group_name = f"rg-{lab}-{SUFFIX}"
        container = f"lab-{lab}"
        group_id = f"{SUB}/resourceGroups/{group_name}"
        container_id = (
            f"{SUB}/resourceGroups/{LAB_STATE_RG}/providers/Microsoft.Storage/"
            f"storageAccounts/{LAB_ACCOUNT}/blobServices/default/containers/{container}"
        )
        want_tags = {
            "owner": OWNER,
            "project": PROJECT,
            "expires-on": spec.get("expires_on"),
        }
        group = az("group", "show", "-n", group_name) or {}
        check(number, f"{group_name} exists with owner, project, and expires-on tags",
              group.get("tags") == want_tags, group.get("tags", "missing"))
        number += 1

        principals = {}
        identity_subjects = [
            (f"id-plan-{lab}", f"{REPO}:environment:lab-plan-{lab}"),
            (f"id-workload-{lab}", f"{REPO}:environment:lab-apply-{lab}"),
            (f"uami-{lab}", None),
        ]
        if spec.get("sql_admin") is True:
            identity_subjects.append(
                (f"id-sqladmin-{lab}", f"{REPO}:environment:lab-apply-{lab}")
            )
        for identity, subject in identity_subjects:
            found = az("identity", "show", "-n", identity, "-g", group_name) or {}
            principals[identity] = found.get("principalId")
            creds = az("identity", "federated-credential", "list",
                       "--identity-name", identity, "-g", group_name) or []
            if subject is None:
                ok = found.get("name") == identity and creds == []
                label = f"{identity} exists with no GitHub sign-in"
            else:
                ok = (found.get("name") == identity and len(creds) == 1
                      and creds[0].get("subject") == subject
                      and creds[0].get("issuer") == "https://token.actions.githubusercontent.com"
                      and creds[0].get("audiences") == ["api://AzureADTokenExchange"])
                label = f"{identity} exists with exactly one GitHub sign-in, the expected one"
            check(number, label, ok)
            number += 1

        box = az("storage", "container-rm", "show", "--storage-account", LAB_ACCOUNT,
                 "-n", container, "-g", LAB_STATE_RG)
        check(number, f"container {container} exists on {LAB_ACCOUNT}", box is not None)
        number += 1

        def held(principal_id, scopes):
            where = {scope.lower(): label for scope, label in scopes.items()}
            return sorted(
                (a["roleDefinitionName"], where.get(a["scope"].lower(), "another scope"))
                for a in assignments
                if principal_id and a["principalId"] == principal_id
            )

        callback = spec.get("callback_url_access") is True
        app_settings = spec.get("app_settings_read") is True
        copies_group = spec.get("copies_group") is True
        copies_name = f"rg-{lab}copies-{SUFFIX}"
        copies_id = f"{SUB}/resourceGroups/{copies_name}"
        plan_want = [("Reader", "lab group"), ("Storage Blob Data Reader", "lab container")]
        plan_scopes = {
            group_id: "lab group",
            container_id: "lab container",
        }
        if callback:
            plan_want.append((CALLBACK_ROLE, "lab group"))
        if app_settings:
            plan_want.append((APP_SETTINGS_ROLE, "lab group"))
        if copies_group:
            plan_want.append(("Reader", "copies group"))
            plan_scopes[copies_id] = "copies group"
        plan_got = held(principals.get(f"id-plan-{lab}"), plan_scopes)
        plan_label = f"id-plan-{lab} holds exactly Reader on the group and Blob Data Reader on its container"
        extra_plan_roles = [role for flag, role in ((callback, CALLBACK_ROLE), (app_settings, APP_SETTINGS_ROLE)) if flag]
        if extra_plan_roles:
            plan_label = (
                f"id-plan-{lab} holds exactly Reader and {', '.join(extra_plan_roles)} "
                f"on the group and Blob Data Reader on its container"
            )
        if copies_group:
            plan_label = f"{plan_label}, and Reader on {copies_name}"
        check(number, plan_label,
              principals.get(f"id-plan-{lab}") is not None and plan_got == sorted(plan_want), plan_got)
        number += 1

        links = spec.get("platform_links") is True
        action_group_id = (
            f"{SUB}/resourceGroups/{PLATFORM_RG}/providers/microsoft.insights/"
            f"actionGroups/ag-platform-{SUFFIX}"
        )
        connection_id = (
            f"{SUB}/resourceGroups/{PLATFORM_RG}/providers/Microsoft.Web/"
            f"connections/outlook-platform-{SUFFIX}"
        )
        workload_want = [("Contributor", "lab group"), ("Storage Blob Data Contributor", "lab container")]
        workload_scopes = {
            group_id: "lab group",
            container_id: "lab container",
        }
        workload_label = f"id-workload-{lab} holds exactly Contributor on the group and Blob Data Contributor on its container"
        if links:
            workload_want.extend([
                (PLATFORM_LINKS_ROLE, "platform action group"),
                (PLATFORM_LINKS_ROLE, "platform connection"),
            ])
            workload_scopes[action_group_id] = "platform action group"
            workload_scopes[connection_id] = "platform connection"
            workload_label = (
                f"id-workload-{lab} holds exactly Contributor on the group, Blob Data Contributor "
                f"on its container, and {PLATFORM_LINKS_ROLE} on the platform action group and connection"
            )
        workload_got = held(principals.get(f"id-workload-{lab}"), workload_scopes)
        check(number, workload_label,
              principals.get(f"id-workload-{lab}") is not None and workload_got == sorted(workload_want),
              workload_got)
        number += 1

        workspace_id = (
            f"{SUB}/resourceGroups/{PLATFORM_RG}/providers/Microsoft.OperationalInsights/"
            f"workspaces/log-platform-{SUFFIX}"
        )
        uami_want = uami_role_wants(spec)
        uami_got = held(principals.get(f"uami-{lab}"), {
            SUB: "subscription",
            workspace_id: "platform workspace",
            group_id: "lab group",
        })
        check(number, f"uami-{lab} holds exactly the listed subscription, workspace, and group roles",
              principals.get(f"uami-{lab}") is not None and uami_got == uami_want, uami_got)
        number += 1

        if spec.get("sql_admin") is True:
            sql_admin_id = principals.get(f"id-sqladmin-{lab}")
            sql_admin_got = sorted(
                a["roleDefinitionName"]
                for a in assignments
                if sql_admin_id and a["principalId"] == sql_admin_id
            )
            check(number, f"id-sqladmin-{lab} holds no role assignment anywhere",
                  sql_admin_id is not None and sql_admin_got == [], sql_admin_got)
            number += 1

        teardown = az("identity", "show", "-n", "id-teardown", "-g", PLATFORM_RG) or {}
        teardown_id = teardown.get("principalId")
        teardown_on_lab = sorted(
            (a["roleDefinitionName"],
             "lab group" if a["scope"].lower() == group_id.lower()
             else "lab container" if a["scope"].lower() == container_id.lower()
             else "another scope")
            for a in assignments
            if teardown_id and a["principalId"] == teardown_id
            and a["scope"].lower() in {group_id.lower(), container_id.lower()}
        )
        network_teardown = spec.get("network_teardown") is True
        teardown_want = [(TEARDOWN_ROLE, "lab group"), ("Storage Blob Data Contributor", "lab container")]
        if callback:
            teardown_want.append((CALLBACK_ROLE, "lab group"))
        if app_settings:
            teardown_want.append((APP_SETTINGS_ROLE, "lab group"))
        if network_teardown:
            teardown_want.append((NETWORK_TEARDOWN_ROLE, "lab group"))
        teardown_label = f"id-teardown holds Lab Teardown on {group_name} and Blob Data Contributor on {container}"
        extra_teardown_roles = [role for flag, role in ((callback, CALLBACK_ROLE), (app_settings, APP_SETTINGS_ROLE), (network_teardown, NETWORK_TEARDOWN_ROLE)) if flag]
        if extra_teardown_roles:
            teardown_label = (
                f"id-teardown holds Lab Teardown and {', '.join(extra_teardown_roles)} "
                f"on {group_name} and Blob Data Contributor on {container}"
            )
        check(number, teardown_label,
              teardown_id is not None and teardown_on_lab == sorted(teardown_want), teardown_on_lab)
        number += 1

        if copies_group:
            copies = az("group", "show", "-n", copies_name) or {}
            check(number, f"{copies_name} exists with owner, project, and expires-on tags",
                  copies.get("tags") == want_tags, copies.get("tags", "missing"))
            number += 1
            teardown_on_copies = sorted(
                a["roleDefinitionName"]
                for a in assignments
                if teardown_id and a["principalId"] == teardown_id
                and a["scope"].lower() == copies_id.lower()
            )
            check(number, f"id-teardown holds Lab Teardown on {copies_name}",
                  teardown_id is not None and teardown_on_copies == [TEARDOWN_ROLE], teardown_on_copies)
            number += 1

        if lab == "cost":
            resources = az("resource", "list", "-g", group_name) or []
            state, found = cost_lab_state(resources)
            check(
                number,
                "cost lab Logic Apps, alerts, and workbook are all present or all gone",
                state in {"up", "down"},
                found if state == "partial" else state,
            )
            number += 1

    allowed = set(KEEP_GROUPS)
    allowed.update(f"rg-{lab}-{SUFFIX}" for lab in labs)
    allowed.update(
        f"rg-{lab}copies-{SUFFIX}"
        for lab, spec in labs.items()
        if spec.get("copies_group") is True
    )
    orphans = sorted(
        g["name"] for g in groups
        if g.get("name", "").startswith("rg-") and g["name"].endswith(f"-{SUFFIX}")
        and g["name"] not in allowed
    )
    check(number, "no extra rg-*-zeon01 resource groups exist", orphans == [], orphans)

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

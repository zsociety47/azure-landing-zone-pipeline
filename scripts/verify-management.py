#!/usr/bin/env python3
"""Reads the live Azure side of stage 2 (management root) and prints PASS or FAIL.

Needs: az signed in to the right subscription (az login).
Output: numbered lines. Exit 0 if every check passes, 1 otherwise.
Side effects: none. Does not print subscription, tenant, client or principal ids,
or the alert email.
"""
import json
import pathlib
import subprocess
import sys

# Change these in one place.
SUFFIX = "zeon01"
PLATFORM_RG = f"rg-platform-{SUFFIX}"
WORKSPACE = f"log-platform-{SUFFIX}"
DIAGNOSTIC = f"diag-activity-{SUFFIX}"
OLD_DIAGNOSTIC = "diag-cost-zeon01"
ACTION_GROUP = f"ag-platform-{SUFFIX}"
BUDGET = f"budget-platform-{SUFFIX}"
LAB_GROUPS_FILE = (
    pathlib.Path(__file__).resolve().parent.parent
    / "infra/environments/management/lab-action-groups.auto.tfvars.json"
)
TAGS = {"owner": "zeon", "project": "azure-landing-zone-pipeline"}
LOG_CATEGORIES = {
    "administrative", "security", "servicehealth", "alert",
    "recommendation", "policy", "autoscale", "resourcehealth",
}
ALERT_OPERATIONS = (
    "Microsoft.Authorization/roleAssignments/write",
    "Microsoft.Authorization/roleAssignments/delete",
    "Microsoft.Authorization/policyAssignments/write",
    "Microsoft.Authorization/policyAssignments/delete",
    "Microsoft.Authorization/locks/delete",
)
BUDGET_THRESHOLDS = (25, 50, 80, 100)
# az consumption budget list uses an API version that leaves out thresholdType.
BUDGETS_URL = ("https://management.azure.com/subscriptions/{subscriptionId}"
               "/providers/Microsoft.Consumption/budgets?api-version=2023-11-01")
# Azure reports these two as Standard on every check, but they are not paid plans.
NO_CHARGE_PLANS = {"discovery", "foundationalcspm"}
# Keep in step with the tag_policy_effect default in variables.tf.
TAG_EFFECT = "Deny"
EXCLUDED_GROUPS = (
    f"rg-platform-{SUFFIX}",
    f"rg-tfstate-{SUFFIX}",
    f"rg-labstate-{SUFFIX}",
)
STATIC_ACCOUNT = f"ststaticwebpoc{SUFFIX}"
POLICY_ASSIGNMENTS = (
    {
        "name": f"audit-locations-{SUFFIX}",
        "definition": "e56962a6-4747-49cd-b67b-bf8b01975c4c",
        "effect": "Audit",
        "excluded": EXCLUDED_GROUPS,
        "regions": ("eastus",),
    },
    {
        "name": f"audit-storage-public-{SUFFIX}",
        "definition": "b2982f36-99f2-4db5-8eff-283140c09693",
        "effect": "Audit",
        "excluded": EXCLUDED_GROUPS + (STATIC_ACCOUNT,),
    },
    {
        "name": f"audit-keyvault-public-{SUFFIX}",
        "definition": "405c5871-3e91-4644-8a63-58e19d68ff5b",
        "effect": "Audit",
        "excluded": EXCLUDED_GROUPS,
    },
    {
        "name": f"audit-lab-tags-{SUFFIX}",
        "definition": f"lab-tags-{SUFFIX}",
        "effect": TAG_EFFECT,
        "excluded": (),
    },
)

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


def as_list(value):
    if value is None:
        return None
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in ("value", "items"):
            if isinstance(value.get(key), list):
                return value[key]
        if value.get("name"):
            return [value]
    return []


def field(obj, *names):
    if not isinstance(obj, dict):
        return None
    props = obj.get("properties") if isinstance(obj.get("properties"), dict) else {}
    for name in names:
        if name in obj and obj[name] is not None:
            return obj[name]
        if name in props and props[name] is not None:
            return props[name]
    return None


def resource_name(resource_id):
    if not isinstance(resource_id, str) or "/" not in resource_id:
        return ""
    return resource_id.rstrip("/").rsplit("/", 1)[-1]


def quota_gb(workspace):
    raw = field(workspace, "dailyQuotaGb", "daily_quota_gb")
    if raw is None:
        capping = field(workspace, "workspaceCapping", "workspace_capping") or {}
        raw = capping.get("dailyQuotaGb") if isinstance(capping, dict) else None
    return raw


def workspace_found(workspace):
    if not workspace:
        return "missing"
    problems = []
    cap = quota_gb(workspace)
    try:
        cap_ok = abs(float(cap) - 0.1) < 1e-6
    except (TypeError, ValueError):
        cap_ok = False
    if not cap_ok:
        problems.append(f"cap {cap}")
    retention = field(workspace, "retentionInDays", "retention_in_days")
    try:
        retention_ok = int(retention) == 30
    except (TypeError, ValueError):
        retention_ok = False
    if not retention_ok:
        problems.append(f"retention {retention}")
    if field(workspace, "tags") != TAGS:
        problems.append("tags differ")
    return ", ".join(problems)


def enabled_categories(setting):
    """Lower-cased enabled categories. None when a listed log is disabled."""
    enabled = set()
    for item in field(setting, "logs") or []:
        if not isinstance(item, dict):
            continue
        if item.get("enabled") is False:
            return None
        for key in ("category", "categoryGroup"):
            if item.get(key):
                enabled.add(str(item[key]).lower())
    return enabled


def condition_equals(alert, wanted_field):
    condition = field(alert, "condition") or {}
    for item in condition.get("allOf") or condition.get("all_of") or []:
        if not isinstance(item, dict):
            continue
        name = (item.get("field") or "").lower().replace("_", "")
        if name == wanted_field:
            return item.get("equals") or ""
    return ""


def subscription_scope(alert):
    scopes = field(alert, "scopes") or []
    if len(scopes) != 1 or not isinstance(scopes[0], str):
        return False
    scope = scopes[0].rstrip("/")
    return scope.lower().startswith("/subscriptions/") and scope.count("/") == 2


def linked_to_action_group(alert):
    actions = field(alert, "actions") or {}
    groups = actions.get("actionGroups") or actions.get("action_groups") or []
    for group in groups:
        if isinstance(group, str):
            name = resource_name(group)
        elif isinstance(group, dict):
            name = resource_name(group.get("actionGroupId") or group.get("action_group_id") or "")
        else:
            continue
        if name.lower() == ACTION_GROUP.lower():
            return True
    return False


def alert_found(alerts):
    if alerts is None:
        return "unreadable"
    found_ops = set()
    problems = []
    for alert in alerts:
        operation = condition_equals(alert, "operationname")
        if operation not in ALERT_OPERATIONS:
            continue
        found_ops.add(operation)
        short = "/".join(operation.split("/")[-2:])
        if field(alert, "enabled") is False:
            problems.append(f"{short} disabled")
        if condition_equals(alert, "category").lower() != "administrative":
            problems.append(f"{short} category")
        if condition_equals(alert, "status") != "Succeeded":
            problems.append(f"{short} status")
        if not subscription_scope(alert):
            problems.append(f"{short} scope")
        if not linked_to_action_group(alert):
            problems.append(f"{short} action group")
        if field(alert, "tags") != TAGS:
            problems.append(f"{short} tags")
    missing = ["/".join(op.split("/")[-2:]) for op in ALERT_OPERATIONS if op not in found_ops]
    if missing:
        problems.append("missing " + ", ".join(missing))
    return ", ".join(problems)


def note_destination(note):
    emails = note.get("contactEmails") or note.get("contact_emails") or []
    groups = note.get("contactGroups") or note.get("contact_groups") or []
    roles = note.get("contactRoles") or note.get("contact_roles") or []
    return bool(emails or groups or roles)


def load_lab_action_groups():
    """Return [(lab, group name), ...] or None if the file is unreadable."""
    try:
        data = json.loads(LAB_GROUPS_FILE.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    entries = data.get("lab_action_groups") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return None
    parsed = []
    for entry in entries:
        if not isinstance(entry, str) or entry.count("/") != 1:
            return None
        lab, name = entry.split("/", 1)
        if not lab or not name:
            return None
        parsed.append((lab, name))
    return parsed


def contact_group_names(note):
    groups = note.get("contactGroups") or note.get("contact_groups") or []
    if not isinstance(groups, list):
        return None
    names = []
    for item in groups:
        if isinstance(item, str):
            names.append(resource_name(item))
        elif isinstance(item, dict):
            names.append(resource_name(item.get("id") or item.get("actionGroupId") or ""))
        else:
            return None
    return sorted(name for name in names if name)


def budget_contact_groups_problem(budget, want_names):
    if budget is None:
        return "unreadable"
    notes = budget_notifications(budget)
    if not notes:
        return "no notifications"
    want = sorted(want_names)
    for note in notes:
        if note.get("enabled") is False:
            continue
        found = contact_group_names(note)
        if found is None:
            return "contact groups unreadable"
        if found != want:
            return "contact groups " + (", ".join(found) if found else "none")
    return ""


def budget_notifications(budget):
    raw = field(budget, "notifications") or {}
    if isinstance(raw, dict):
        return [item for item in raw.values() if isinstance(item, dict)]
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    return []


def budget_found(budgets):
    if budgets is None:
        return "unreadable"
    budget = next((item for item in budgets if item.get("name") == BUDGET), None)
    if budget is None:
        return "missing"
    problems = []
    amount = field(budget, "amount")
    try:
        amount_ok = float(amount) == 25.0
    except (TypeError, ValueError):
        amount_ok = False
    if not amount_ok:
        problems.append(f"amount {amount}")
    grain = str(field(budget, "timeGrain", "time_grain") or "").lower()
    if grain != "monthly":
        problems.append(f"grain {grain or 'missing'}")
    got = set()
    for note in budget_notifications(budget):
        if note.get("enabled") is False:
            continue
        if not note_destination(note):
            problems.append("notification has no destination")
            continue
        try:
            threshold = int(float(note.get("threshold")))
        except (TypeError, ValueError):
            problems.append("threshold missing")
            continue
        operator = str(note.get("operator") or "").lower()
        kind = str(note.get("thresholdType") or note.get("threshold_type") or "").lower()
        got.add((threshold, operator, kind))
    want = {(threshold, "greaterthanorequalto", "actual") for threshold in BUDGET_THRESHOLDS}
    if got != want:
        shown = sorted(got)
        problems.append(f"thresholds {shown}")
    return ", ".join(problems)


def pricing_tier(plan):
    return str(field(plan, "pricingTier", "pricing_tier") or "")


def paid_plans(plans):
    if plans is None:
        return None
    names = []
    for plan in plans:
        if pricing_tier(plan).lower() == "free":
            continue
        if str(plan.get("name") or "").lower() in NO_CHARGE_PLANS:
            continue
        names.append(plan.get("name") or resource_name(plan.get("id") or "") or "unknown")
    return sorted(names)


def parameter(assignment, name):
    params = field(assignment, "parameters") or {}
    if not isinstance(params, dict):
        return None
    raw = params.get(name)
    if isinstance(raw, dict) and "value" in raw:
        return raw["value"]
    return raw


def exclusion_names(assignment):
    """Resource names only. Full ids stay out of the printed line."""
    raw = field(assignment, "notScopes", "not_scopes")
    if raw is None:
        return []
    if not isinstance(raw, list):
        return None
    names = []
    for item in raw:
        if not isinstance(item, str) or not item:
            return None
        names.append(resource_name(item))
    return sorted(names)


def at_subscription(assignment):
    ident = assignment.get("id") if isinstance(assignment.get("id"), str) else ""
    scope = field(assignment, "scope") or ""
    if "/providers/Microsoft.Authorization/policyAssignments/" not in ident:
        return False
    if "/resourceGroups/" in ident or "/resourceGroups/" in str(scope):
        return False
    return True


def assignment_problem(assignment, expect):
    if assignment is None:
        return "missing"
    problems = []
    if not at_subscription(assignment):
        problems.append("not at subscription scope")
    effect = parameter(assignment, "effect")
    if effect != expect["effect"]:
        problems.append(f"effect {effect}")
    found = exclusion_names(assignment)
    expected = sorted(expect["excluded"])
    if found is None:
        problems.append("exclusions unreadable")
    elif found != expected:
        problems.append("exclusions " + (", ".join(found) or "none"))
    definition = resource_name(field(assignment, "policyDefinitionId", "policy_definition_id") or "")
    if definition != expect["definition"]:
        problems.append("definition differs")
    if "regions" in expect:
        regions = parameter(assignment, "listOfAllowedLocations")
        found_regions = list(regions) if isinstance(regions, list) else None
        if found_regions is None or sorted(found_regions) != sorted(expect["regions"]):
            problems.append("regions " + (", ".join(found_regions) if found_regions else "none"))
    return ", ".join(problems)


def activity_count(result):
    """Row count from a summarize query. None when the query did not run."""
    if result is None:
        return None
    if isinstance(result, list) and result and isinstance(result[0], dict) and "rows" not in result[0]:
        row = result[0]
        for key in ("Count", "count"):
            if key in row:
                return int(float(row[key]))
        for value in row.values():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return int(value)
        return 0
    tables = result.get("tables") if isinstance(result, dict) else result
    for table in tables or []:
        if not isinstance(table, dict):
            continue
        rows = table.get("rows") or []
        if rows and rows[0]:
            return int(float(rows[0][0]))
    return 0


if az("account", "show") is None:
    sys.exit("SKIP all: az is not signed in.")

workspace = az("monitor", "log-analytics", "workspace", "show", "-g", PLATFORM_RG, "-n", WORKSPACE)
workspace_problem = workspace_found(workspace)
check(1, f"{WORKSPACE}: daily cap 0.1 GB, 30-day retention, owner and project tags",
      workspace_problem == "", workspace_problem)

settings = as_list(az("monitor", "diagnostic-settings", "subscription", "list"))
setting = next((item for item in settings or [] if item.get("name") == DIAGNOSTIC), None)
categories = enabled_categories(setting) if setting else set()
workspace_ok = resource_name(field(setting, "workspaceId", "workspace_id") or "").lower() == WORKSPACE.lower()
categories_ok = categories is not None and (LOG_CATEGORIES <= categories or "alllogs" in categories)
diag_ok = (settings is not None and setting is not None and DIAGNOSTIC != OLD_DIAGNOSTIC
           and workspace_ok and categories_ok)
if settings is None:
    diag_found = "unreadable"
elif setting is None:
    diag_found = "missing"
elif not workspace_ok:
    diag_found = "workspace " + (resource_name(field(setting, "workspaceId", "workspace_id") or "") or "missing")
elif categories is None:
    diag_found = "a log category is disabled"
else:
    diag_found = "categories " + ", ".join(sorted(categories))
check(2, f"{DIAGNOSTIC} sends enabled activity logs to {WORKSPACE}", diag_ok, diag_found)

group = az("monitor", "action-group", "show", "-n", ACTION_GROUP, "-g", PLATFORM_RG)
receivers = field(group, "emailReceivers", "email_receivers") or []
receiver_count = 0
has_email = False
for receiver in receivers:
    if not isinstance(receiver, dict):
        continue
    receiver_count += 1
    address = receiver.get("emailAddress") or receiver.get("email_address") or ""
    if "@" in address:
        has_email = True
group_problems = []
if group is None:
    group_problems.append("missing")
else:
    if field(group, "tags") != TAGS:
        group_problems.append("tags differ")
    if receiver_count != 1 or not has_email:
        group_problems.append(f"receiver count {receiver_count}")
check(3, f"{ACTION_GROUP} has one email receiver and the owner and project tags",
      not group_problems, ", ".join(group_problems))

alerts = as_list(az("monitor", "activity-log", "alert", "list", "-g", PLATFORM_RG))
alert_problem = alert_found(alerts)
check(4, "activity log alerts watch roleAssignments/write, roleAssignments/delete, policyAssignments/write, policyAssignments/delete and locks/delete",
      alert_problem == "", alert_problem)

budgets = as_list(az("rest", "--method", "get", "--url", BUDGETS_URL))
budget_problem = budget_found(budgets)
check(5, f"{BUDGET} is 25 a month with actual spend alerts at 25, 50, 80 and 100 percent",
      budget_problem == "", budget_problem)

paid = paid_plans(as_list(az("security", "pricing", "list")))
check(6, "no Defender for Cloud plan is on a paid tier",
      paid == [], "unreadable" if paid is None else paid)

customer = field(workspace, "customerId", "customer_id") if workspace else None
query = "AzureActivity | summarize Count = count()"
result = None
if customer:
    result = az("monitor", "log-analytics", "query", "-w", customer,
                "--analytics-query", query, "--timespan", "P30D")
count = activity_count(result) if customer else None
if not customer:
    activity_found = "workspace missing"
    activity_ok = False
elif count is None:
    activity_found = "query failed"
    activity_ok = False
else:
    activity_found = "0 rows"
    activity_ok = count > 0
check(7, f"AzureActivity has rows in {WORKSPACE}", activity_ok, activity_found)

listed = as_list(az("policy", "assignment", "list"))
by_name = {}
if listed is not None:
    for item in listed:
        if isinstance(item, dict) and item.get("name"):
            by_name[item["name"]] = item
for number, expect in enumerate(POLICY_ASSIGNMENTS, start=8):
    if listed is None:
        problem = "unreadable"
    else:
        problem = assignment_problem(by_name.get(expect["name"]), expect)
    effect = expect["effect"]
    if expect["excluded"]:
        tail = "excludes " + ", ".join(expect["excluded"])
    else:
        tail = "excludes nothing"
    if "regions" in expect:
        label = f"{expect['name']} is {effect} for {', '.join(expect['regions'])} at subscription scope and {tail}"
    else:
        label = f"{expect['name']} is {effect} at subscription scope and {tail}"
    check(number, label, problem == "", problem)

lab_groups = load_lab_action_groups()
missing_groups = []
want_group_names = []
if lab_groups is None:
    groups_found = "list unreadable"
    groups_ok = False
else:
    for lab, name in lab_groups:
        want_group_names.append(name)
        shown = az("monitor", "action-group", "show", "-g", f"rg-{lab}-{SUFFIX}", "-n", name)
        if shown is None:
            missing_groups.append(name)
    groups_ok = not missing_groups
    groups_found = ", ".join(missing_groups) if missing_groups else "none"
check(12, "each listed lab action group exists",
      groups_ok, groups_found)

budget = None
if budgets is not None:
    budget = next((item for item in budgets if item.get("name") == BUDGET), None)
contact_problem = (
    "list unreadable" if lab_groups is None
    else budget_contact_groups_problem(budget, want_group_names)
)
want_label = ", ".join(want_group_names) if want_group_names else "none"
check(13, f"{BUDGET} notifications contact groups are {want_label}",
      contact_problem == "", contact_problem)

sys.exit(1 if failed else 0)

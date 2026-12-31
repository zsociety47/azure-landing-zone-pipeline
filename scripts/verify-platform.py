#!/usr/bin/env python3
"""Reads the live Azure side of the platform root and prints PASS or FAIL.

Stage 1 checks, plus the stage 4 labs container and id-labs.

Needs: az signed in to the right subscription (az login).
Output: numbered lines. Exit 0 if every check passes, 1 otherwise.
Side effects: none. Does not print subscription, tenant, client or principal ids.
"""
import json
import pathlib
import subprocess
import sys

# Change these in one place.
SUFFIX = "zeon01"
PLATFORM_RG = f"rg-platform-{SUFFIX}"
LAB_RG = f"rg-labstate-{SUFFIX}"
LAB_ACCOUNT = f"stlabstate{SUFFIX}"
STATE_RG = f"rg-tfstate-{SUFFIX}"
STATE_ACCOUNT = f"sttfstate{SUFFIX}"
STATE_CONTAINER = "tfstate-landingzone"
MANAGEMENT_CONTAINER = "tfstate-management"
LABS_CONTAINER = "tfstate-labs"
REPO = "repo:zsociety47@122703085/azure-landing-zone-pipeline@1491779275"
TAGS = {"owner": "zeon", "project": "azure-landing-zone-pipeline"}
GRANTABLE = ["Reader", "Contributor", "Storage Blob Data Reader",
             "Storage Blob Data Contributor", "Storage Blob Data Owner",
             "Cost Management Reader", "Log Analytics Reader",
             "Log Analytics Data Reader", "Monitoring Reader",
             "Monitoring Metrics Publisher", "Azure Service Bus Data Sender",
             "Azure Service Bus Data Receiver", "Cognitive Services OpenAI User"]
DISK_BACKUP_ROLES = ["Disk Backup Reader", "Disk Snapshot Contributor", "Disk Restore Operator"]
TEARDOWN_ROLE = f"Lab Teardown ({SUFFIX})"
CALLBACK_ROLE = f"Lab Callback URL ({SUFFIX})"
APP_SETTINGS_ROLE = f"Lab App Settings Read ({SUFFIX})"
PLATFORM_LINKS_ROLE = f"Lab Platform Links ({SUFFIX})"
NETWORK_TEARDOWN_ROLE = f"Lab Network Teardown ({SUFFIX})"
CONNECTION_NAME = f"outlook-platform-{SUFFIX}"
LABS_FILE = pathlib.Path(__file__).resolve().parent.parent / "infra/environments/labs/labs.auto.tfvars.json"
LABS_VENDING_ROLE = f"Labs Vending ({SUFFIX})"
LABS_VENDING_STATE_ROLE = f"Labs Vending State ({SUFFIX})"
NOT_ACTIONS = {"Microsoft.Resources/subscriptions/resourceGroups/delete",
               "Microsoft.Authorization/*/delete", "Microsoft.Authorization/*/write",
               "Microsoft.ManagedIdentity/*/delete", "Microsoft.Consumption/budgets/delete"}
LABS_VENDING_ACTIONS = {
    "*/read",
    "Microsoft.Resources/subscriptions/resourceGroups/read",
    "Microsoft.Resources/subscriptions/resourceGroups/write",
    "Microsoft.Resources/subscriptions/resourceGroups/delete",
    "Microsoft.ManagedIdentity/userAssignedIdentities/read",
    "Microsoft.ManagedIdentity/userAssignedIdentities/write",
    "Microsoft.ManagedIdentity/userAssignedIdentities/delete",
    "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials/read",
    "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials/write",
    "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials/delete",
}
LABS_VENDING_STATE_ACTIONS = {
    "Microsoft.Storage/storageAccounts/blobServices/containers/read",
    "Microsoft.Storage/storageAccounts/blobServices/containers/write",
    "Microsoft.Storage/storageAccounts/blobServices/containers/delete",
}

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


account = az("account", "show")
if account is None:
    sys.exit("SKIP all: az is not signed in.")
SUB = f"/subscriptions/{account['id']}"
CONTAINER_ID = (f"{SUB}/resourceGroups/{STATE_RG}/providers/Microsoft.Storage/"
                f"storageAccounts/{STATE_ACCOUNT}/blobServices/default/containers/{STATE_CONTAINER}")
MANAGEMENT_CONTAINER_ID = (f"{SUB}/resourceGroups/{STATE_RG}/providers/Microsoft.Storage/"
                           f"storageAccounts/{STATE_ACCOUNT}/blobServices/default/containers/{MANAGEMENT_CONTAINER}")
LABS_CONTAINER_ID = (f"{SUB}/resourceGroups/{STATE_RG}/providers/Microsoft.Storage/"
                     f"storageAccounts/{STATE_ACCOUNT}/blobServices/default/containers/{LABS_CONTAINER}")
LAB_ACCOUNT_ID = (f"{SUB}/resourceGroups/{LAB_RG}/providers/Microsoft.Storage/"
                  f"storageAccounts/{LAB_ACCOUNT}")

for number, name in ((1, PLATFORM_RG), (2, LAB_RG)):
    group = az("group", "show", "-n", name) or {}
    check(number, f"{name} exists with owner and project tags", group.get("tags") == TAGS)

sa = az("storage", "account", "show", "-n", LAB_ACCOUNT, "-g", LAB_RG) or {}
check(3, "lab state account: no keys, no public blobs, TLS 1.2, HTTPS only, no local users",
      sa.get("allowSharedKeyAccess") is False and sa.get("allowBlobPublicAccess") is False
      and sa.get("minimumTlsVersion") == "TLS1_2" and sa.get("enableHttpsTrafficOnly") is True
      and sa.get("isLocalUserEnabled") is False)

blob = az("storage", "account", "blob-service-properties", "show",
          "--account-name", LAB_ACCOUNT, "-g", LAB_RG) or {}
kept = [blob.get(k) or {} for k in ("deleteRetentionPolicy", "containerDeleteRetentionPolicy")]
check(4, "lab state account: versioning on, 7-day soft delete",
      blob.get("isVersioningEnabled") is True
      and all(p.get("enabled") and p.get("days") == 7 for p in kept))

principals = {}
for number, name, subject in ((5, "id-platform", f"{REPO}:environment:platform-apply"),
                              (6, "id-platform-plan", f"{REPO}:ref:refs/heads/main"),
                              (7, "id-teardown", f"{REPO}:environment:lab-teardown"),
                              (14, "id-labs", f"{REPO}:environment:labs-apply")):
    identity = az("identity", "show", "-n", name, "-g", PLATFORM_RG) or {}
    principals[name] = identity.get("principalId")
    creds = az("identity", "federated-credential", "list",
               "--identity-name", name, "-g", PLATFORM_RG) or []
    check(number, f"{name} exists with exactly one GitHub sign-in, the expected one",
          len(creds) == 1 and creds[0].get("subject") == subject
          and creds[0].get("issuer") == "https://token.actions.githubusercontent.com"
          and creds[0].get("audiences") == ["api://AzureADTokenExchange"])

roles = az("role", "definition", "list", "--name", TEARDOWN_ROLE) or []
perms = roles[0]["permissions"][0] if len(roles) == 1 else {}
check(8, "teardown custom role: read and delete only, with the five exclusions",
      set(perms.get("actions", [])) == {"*/read", "*/delete"}
      and set(perms.get("notActions", [])) == NOT_ACTIONS and not perms.get("dataActions"))

assignments = az("role", "assignment", "list", "--all") or []


LABS = json.loads(LABS_FILE.read_text())["labs"]


def held(name):
    """(role name, where) for one identity, with ids replaced by labels."""
    where = {
        SUB.lower(): "subscription",
        CONTAINER_ID.lower(): "state container",
        MANAGEMENT_CONTAINER_ID.lower(): "management state container",
        LABS_CONTAINER_ID.lower(): "labs state container",
        LAB_ACCOUNT_ID.lower(): "lab state account",
    }
    for lab, spec in LABS.items():
        where[f"{SUB}/resourceGroups/rg-{lab}-{SUFFIX}".lower()] = f"rg-{lab}-{SUFFIX}"
        where[f"{LAB_ACCOUNT_ID}/blobServices/default/containers/lab-{lab}".lower()] = f"lab-{lab}"
        if spec.get("copies_group") is True:
            copies_name = f"rg-{lab}copies-{SUFFIX}"
            where[f"{SUB}/resourceGroups/{copies_name}".lower()] = copies_name
    return sorted((a["roleDefinitionName"], where.get(a["scope"].lower(), "another scope"))
                  for a in assignments if principals[name] and a["principalId"] == principals[name])


expected = {
    "id-platform": [("Contributor", "subscription"),
                    ("Resource Policy Contributor", "subscription"),
                    ("Role Based Access Control Administrator", "subscription"),
                    ("Storage Blob Data Contributor", "management state container"),
                    ("Storage Blob Data Contributor", "state container")],
    "id-platform-plan": [("Reader", "subscription"),
                         ("Storage Blob Data Reader", "labs state container"),
                         ("Storage Blob Data Reader", "management state container"),
                         ("Storage Blob Data Reader", "state container")],
    # Nothing on the platform. Only what vending gives it for each listed lab.
    "id-teardown": [
        grant
        for lab, spec in LABS.items()
        for grant in [
            (TEARDOWN_ROLE, f"rg-{lab}-{SUFFIX}"),
            ("Storage Blob Data Contributor", f"lab-{lab}"),
        ] + ([(CALLBACK_ROLE, f"rg-{lab}-{SUFFIX}")] if spec.get("callback_url_access") is True else [])
        + ([(APP_SETTINGS_ROLE, f"rg-{lab}-{SUFFIX}")] if spec.get("app_settings_read") is True else [])
        + ([(NETWORK_TEARDOWN_ROLE, f"rg-{lab}-{SUFFIX}")] if spec.get("network_teardown") is True else [])
        + ([(TEARDOWN_ROLE, f"rg-{lab}copies-{SUFFIX}")] if spec.get("copies_group") is True else [])
    ],
}
for number, (name, want) in enumerate(expected.items(), start=9):
    got = held(name)
    check(number, f"{name} holds exactly its {len(want)} role(s), no more",
          principals[name] is not None and got == sorted(want), got)

condition = next((a.get("condition") or "" for a in assignments
                  if a["principalId"] == principals["id-platform"]
                  and a["roleDefinitionName"] == "Role Based Access Control Administrator"), "")
guids = [r["name"] for n in GRANTABLE + [TEARDOWN_ROLE]
         for r in (az("role", "definition", "list", "--name", n) or [])]
listed = {g.strip() for part in condition.split("GuidEquals {")[1:]
          for g in part.split("}")[0].split(",")}
check(12, "role granting is limited to the allow-list and to app identities, on add and remove",
      len(guids) == len(GRANTABLE) + 1 and listed == set(guids)
      and condition.count("'ServicePrincipal'") == 2
      and "roleAssignments/write" in condition and "roleAssignments/delete" in condition)

state = az("storage", "account", "show", "-n", STATE_ACCOUNT, "-g", STATE_RG) or {}
box = az("storage", "container-rm", "show", "--storage-account", STATE_ACCOUNT,
         "-n", STATE_CONTAINER, "-g", STATE_RG)
check(13, "platform state container exists on an account with keys off",
      box is not None and state.get("allowSharedKeyAccess") is False)

labs_box = az("storage", "container-rm", "show", "--storage-account", STATE_ACCOUNT,
              "-n", LABS_CONTAINER, "-g", STATE_RG)
check(15, "labs state container exists on the shared state account",
      labs_box is not None)

for number, role_name, want_actions in (
        (16, LABS_VENDING_ROLE, LABS_VENDING_ACTIONS),
        (17, LABS_VENDING_STATE_ROLE, LABS_VENDING_STATE_ACTIONS)):
    roles = az("role", "definition", "list", "--name", role_name) or []
    perms = roles[0]["permissions"][0] if len(roles) == 1 else {}
    check(number, f"{role_name}: only the declared actions",
          set(perms.get("actions", [])) == want_actions
          and not perms.get("notActions") and not perms.get("dataActions"),
          perms.get("actions", "missing"))

labs_condition = next((a.get("condition") or "" for a in assignments
                       if principals.get("id-labs")
                       and a["principalId"] == principals["id-labs"]
                       and a["roleDefinitionName"] == "Role Based Access Control Administrator"), "")
labs_guids = [r["name"] for n in GRANTABLE + [TEARDOWN_ROLE, CALLBACK_ROLE, PLATFORM_LINKS_ROLE, APP_SETTINGS_ROLE, NETWORK_TEARDOWN_ROLE] + DISK_BACKUP_ROLES
              for r in (az("role", "definition", "list", "--name", n) or [])]
labs_listed = {g.strip() for part in labs_condition.split("GuidEquals {")[1:]
               for g in part.split("}")[0].split(",")}
callback_guids = {r["name"] for r in (az("role", "definition", "list", "--name", CALLBACK_ROLE) or [])}
platform_links_guids = {r["name"] for r in (az("role", "definition", "list", "--name", PLATFORM_LINKS_ROLE) or [])}
app_settings_guids = {r["name"] for r in (az("role", "definition", "list", "--name", APP_SETTINGS_ROLE) or [])}
network_teardown_guids = {r["name"] for r in (az("role", "definition", "list", "--name", NETWORK_TEARDOWN_ROLE) or [])}
disk_backup_guids = {r["name"] for n in DISK_BACKUP_ROLES
                     for r in (az("role", "definition", "list", "--name", n) or [])}
check(18, "id-labs role granting is the platform allow-list plus the callback URL, platform links, app settings read, network teardown, and three disk backup roles, and only to app identities",
      len(labs_guids) == len(GRANTABLE) + 8 and labs_listed == set(labs_guids)
      and labs_condition.count("'ServicePrincipal'") == 2
      and "roleAssignments/write" in labs_condition and "roleAssignments/delete" in labs_condition
      and callback_guids.isdisjoint(listed) and platform_links_guids.isdisjoint(listed)
      and app_settings_guids.isdisjoint(listed) and network_teardown_guids.isdisjoint(listed)
      and disk_backup_guids.isdisjoint(listed)
      and condition != "")

labs_state_on_main = any(
    a["principalId"] == principals.get("id-labs")
    and a["roleDefinitionName"] == LABS_VENDING_STATE_ROLE
    and STATE_ACCOUNT.lower() in a["scope"].lower()
    for a in assignments)
check(19, "Labs Vending State is not assigned on the main state account",
      principals.get("id-labs") is not None and not labs_state_on_main)

labs_want = [(LABS_VENDING_ROLE, "subscription"),
             (LABS_VENDING_STATE_ROLE, "lab state account"),
             ("Role Based Access Control Administrator", "subscription"),
             ("Storage Blob Data Contributor", "labs state container")]
labs_got = held("id-labs")
check(20, "id-labs holds exactly its 4 roles, no more",
      principals.get("id-labs") is not None and labs_got == sorted(labs_want), labs_got)

connection = az("resource", "show", "-g", PLATFORM_RG, "-n", CONNECTION_NAME,
                "--resource-type", "Microsoft.Web/connections") or {}
connection_props = connection.get("properties") or {}
connection_statuses = connection_props.get("statuses") or []
connection_status = ""
if connection_statuses and isinstance(connection_statuses[0], dict):
    connection_status = connection_statuses[0].get("status") or ""
if not connection_status:
    connection_status = connection_props.get("overallStatus") or ""
locks = az("lock", "list", "--resource", CONNECTION_NAME, "--resource-type", "Microsoft.Web/connections",
           "-g", PLATFORM_RG) or []
has_delete_lock = any(lock.get("level") == "CanNotDelete" for lock in locks)
check(21, f"{CONNECTION_NAME} exists, reads Connected, and has a delete lock",
      bool(connection) and connection_status == "Connected" and has_delete_lock,
      "missing" if not connection else f"status {connection_status or 'unknown'}, delete lock {has_delete_lock}")

app_settings_roles = az("role", "definition", "list", "--name", APP_SETTINGS_ROLE) or []
app_settings_perms = app_settings_roles[0]["permissions"][0] if len(app_settings_roles) == 1 else {}
check(22, f"{APP_SETTINGS_ROLE}: only Microsoft.Web/sites/config/list/action",
      set(app_settings_perms.get("actions", [])) == {"Microsoft.Web/sites/config/list/action"}
      and not app_settings_perms.get("notActions") and not app_settings_perms.get("dataActions"),
      app_settings_perms.get("actions", "missing"))

network_teardown_roles = az("role", "definition", "list", "--name", NETWORK_TEARDOWN_ROLE) or []
network_teardown_perms = network_teardown_roles[0]["permissions"][0] if len(network_teardown_roles) == 1 else {}
check(23, f"{NETWORK_TEARDOWN_ROLE}: subnet write, security group and route table join, NAT gateway write and join, public IP join",
      set(network_teardown_perms.get("actions", [])) == {
          "Microsoft.Network/virtualNetworks/subnets/write",
          "Microsoft.Network/networkSecurityGroups/join/action",
          "Microsoft.Network/routeTables/join/action",
          "Microsoft.Network/natGateways/write",
          "Microsoft.Network/natGateways/join/action",
          "Microsoft.Network/publicIPAddresses/join/action",
      }
      and not network_teardown_perms.get("notActions") and not network_teardown_perms.get("dataActions"),
      network_teardown_perms.get("actions", "missing"))

sys.exit(1 if failed else 0)

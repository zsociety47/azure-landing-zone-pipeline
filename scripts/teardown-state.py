#!/usr/bin/env python3
"""Print addresses that teardown should drop from state before destroy.

Reads terraform show -json (state). Prints a Logic App trigger or action
address only when the resource type starts with azurerm_logic_app_trigger_
or azurerm_logic_app_action_, and its logic_app_id matches (ignore case) the
id of an azurerm_logic_app_workflow in the same state. Also prints every
azurerm_storage_account_static_website address. Deleting the storage account
removes the website, and the teardown role cannot turn the website off.
Walks child modules. Prints addresses only, never ids or values. Empty state
prints nothing.
"""
import json
import pathlib
import sys

TRIGGER_PREFIX = "azurerm_logic_app_trigger_"
ACTION_PREFIX = "azurerm_logic_app_action_"
WORKFLOW_TYPE = "azurerm_logic_app_workflow"
STATIC_WEBSITE_TYPE = "azurerm_storage_account_static_website"


def load_state(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def walk_resources(module):
    if not isinstance(module, dict):
        return
    for resource in module.get("resources") or []:
        if isinstance(resource, dict):
            yield resource
    for child in module.get("child_modules") or []:
        yield from walk_resources(child)


def resource_id(resource):
    values = resource.get("values")
    if not isinstance(values, dict):
        return None
    value = values.get("id")
    return value if isinstance(value, str) and value else None


def logic_app_id(resource):
    values = resource.get("values")
    if not isinstance(values, dict):
        return None
    value = values.get("logic_app_id")
    return value if isinstance(value, str) and value else None


def is_child_type(resource_type):
    return isinstance(resource_type, str) and (
        resource_type.startswith(TRIGGER_PREFIX) or resource_type.startswith(ACTION_PREFIX)
    )


def addresses(state):
    values = state.get("values") if isinstance(state, dict) else None
    root = values.get("root_module") if isinstance(values, dict) else None
    resources = list(walk_resources(root))
    workflow_ids = set()
    for resource in resources:
        if resource.get("mode") == "data":
            continue
        if resource.get("type") != WORKFLOW_TYPE:
            continue
        workflow_id = resource_id(resource)
        if workflow_id:
            workflow_ids.add(workflow_id.lower())
    found = []
    for resource in resources:
        if resource.get("mode") == "data":
            continue
        if not is_child_type(resource.get("type")):
            continue
        parent = logic_app_id(resource)
        address = resource.get("address")
        if parent and parent.lower() in workflow_ids and isinstance(address, str) and address:
            found.append(address)
    for resource in resources:
        if resource.get("mode") == "data":
            continue
        if resource.get("type") != STATIC_WEBSITE_TYPE:
            continue
        address = resource.get("address")
        if isinstance(address, str) and address:
            found.append(address)
    return sorted(found)


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("Usage: teardown-state.py <state.json>\n")
        return 1
    state = load_state(argv[1])
    if state is None:
        sys.stderr.write("Could not read the state. Raw state was not printed.\n")
        return 1
    lines = addresses(state)
    if lines:
        sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

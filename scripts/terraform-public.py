#!/usr/bin/env python3
"""Print Terraform addresses and redacted errors. Never prints values.

addresses <plan.json>   "address: actions" lines for real changes.
errors <file>           Redacted error lines from a failed init or plan.
apply                   Filter apply stdout. Address lines and redacted errors.
same <file>             Exit 1 when the file differs from the PLANNED env var.
"""
import json
import os
import re
import sys

PROGRESS = (
    "Creating...",
    "Destroying...",
    "Modifying...",
    "Still creating...",
    "Still destroying...",
    "Still modifying...",
    "Creation complete",
    "Destruction complete",
    "Modifications complete",
)

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
GUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
ARM_SUB = re.compile(r"/subscriptions/[^/\s\"']+")
RESOURCE_ID = re.compile(r"\s*\[id=.*$")
JWT = re.compile(r"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+")
BEARER = re.compile(r"(?i)(bearer\s+)\S+")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def redact(line):
    line = ANSI.sub("", line)
    line = RESOURCE_ID.sub("", line)
    line = ARM_SUB.sub("/subscriptions/[redacted]", line)
    line = GUID.sub("[redacted]", line)
    line = EMAIL.sub("[redacted]", line)
    line = JWT.sub("[redacted]", line)
    line = BEARER.sub(r"\1[redacted]", line)
    return line


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def addresses(path):
    try:
        raw = read_text(path)
        plan = json.loads(raw)
    except (OSError, json.JSONDecodeError):
        sys.stderr.write("Could not read the plan. Raw plan output was not printed.\n")
        return 1
    if not isinstance(plan, dict):
        sys.stderr.write("Could not read the plan. Raw plan output was not printed.\n")
        return 1
    lines = []
    for change in plan.get("resource_changes") or []:
        if not isinstance(change, dict):
            continue
        actions = (change.get("change") or {}).get("actions") or []
        if list(actions) in (["no-op"], ["read"]):
            continue
        address = change.get("address") or ""
        if address:
            lines.append(f"{address}: {', '.join(actions)}")
    if lines:
        sys.stdout.write("\n".join(sorted(lines)) + "\n")
    return 0


def error_lines(text):
    kept = []
    for line in text.splitlines():
        if "Error:" in line or line.startswith("Error"):
            kept.append(redact(line))
    if not kept:
        kept.append("Terraform failed. Raw plan output was not printed.")
    return kept


def errors(path):
    try:
        text = read_text(path)
    except OSError:
        text = ""
    sys.stdout.write("\n".join(error_lines(text)) + "\n")
    return 0


def is_progress(line):
    if ": " not in line:
        return False
    _address, rest = line.split(": ", 1)
    return rest.startswith(PROGRESS)


def keep_apply_line(line):
    if is_progress(line) or line.startswith("Apply complete! Resources:"):
        return True
    if "Error:" in line or line.startswith("Error"):
        return True
    if " with azurerm_" in line or line.strip().startswith("with azurerm_"):
        return True
    return ".tf line" in line


def apply_log():
    for raw in sys.stdin:
        line = raw.rstrip("\n")
        if keep_apply_line(line):
            sys.stdout.write(redact(line) + "\n")
    return 0


def normalize(text):
    return "\n".join(sorted(line.strip() for line in text.splitlines() if line.strip()))


def same(path):
    try:
        current = normalize(read_text(path))
    except OSError:
        sys.stdout.write("Could not read this job's address list. Apply stopped.\n")
        return 1
    planned = normalize(os.environ.get("PLANNED", ""))
    if current == planned:
        return 0
    sys.stdout.write("The address and action list differs from the plan job. Apply stopped.\n")
    sys.stdout.write("Plan job:\n")
    sys.stdout.write((planned or "(none)") + "\n")
    sys.stdout.write("This job:\n")
    sys.stdout.write((current or "(none)") + "\n")
    return 1


def main(argv):
    if len(argv) < 2 or argv[1] not in ("addresses", "errors", "apply", "same"):
        sys.stderr.write("usage: terraform-public.py addresses|errors|apply|same [file]\n")
        return 2
    command = argv[1]
    path = argv[2] if len(argv) > 2 else ""
    if command == "addresses":
        return addresses(path)
    if command == "errors":
        return errors(path)
    if command == "apply":
        return apply_log()
    return same(path)


if __name__ == "__main__":
    sys.exit(main(sys.argv))

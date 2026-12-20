#!/usr/bin/env python3
"""Pick lab names for teardown from labs.auto.tfvars.json.

manual --lab NAME   Print a JSON list with that lab if it is in the file.
scheduled           Print labs whose expires_on is before today (UTC).
A missing or unparseable date is skipped. Skipped names go to --skipped.
Never prints a name that is not in the file, or a name that starts with
platform, or a name that fails the module rule.
"""
import argparse
import datetime
import json
import pathlib
import re
import sys

NAME = re.compile(r"^[a-z0-9]{3,12}$")
DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
DEFAULT_FILE = pathlib.Path(__file__).resolve().parent.parent / "infra/environments/labs/labs.auto.tfvars.json"


def load_labs(path):
    try:
        data = json.loads(pathlib.Path(path).read_text())
    except (OSError, json.JSONDecodeError):
        return None
    labs = data.get("labs") if isinstance(data, dict) else None
    return labs if isinstance(labs, dict) else None


def valid_name(name):
    return isinstance(name, str) and NAME.fullmatch(name) and not name.startswith("platform")


def parse_date(value):
    if not isinstance(value, str) or not DATE.fullmatch(value):
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def pick(mode, labs, lab=None, today=None):
    skipped = []
    targets = []
    if mode == "manual":
        if lab not in labs or not valid_name(lab):
            return None, skipped
        return [lab], skipped
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    for name, spec in labs.items():
        if not valid_name(name):
            continue
        spec = spec if isinstance(spec, dict) else {}
        expires = parse_date(spec.get("expires_on"))
        if expires is None:
            skipped.append(name)
            continue
        if expires < today:
            targets.append(name)
    return sorted(targets), sorted(skipped)


def main(argv):
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("mode", choices=("manual", "scheduled"))
    parser.add_argument("--lab", default="")
    parser.add_argument("--file", default=str(DEFAULT_FILE))
    parser.add_argument("--skipped", default="")
    args = parser.parse_args(argv[1:])

    labs = load_labs(args.file)
    if labs is None:
        sys.stderr.write("labs.auto.tfvars.json is missing or unreadable.\n")
        return 1

    targets, skipped = pick(args.mode, labs, lab=args.lab or None)
    if targets is None:
        sys.stderr.write(f"Lab {args.lab} is not in labs.auto.tfvars.json.\n")
        return 1

    if args.skipped:
        pathlib.Path(args.skipped).write_text(json.dumps(skipped) + "\n")
    sys.stdout.write(json.dumps(targets) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

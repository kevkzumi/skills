#!/usr/bin/env python3
"""Prepare a bake-off in this project."""
import argparse
import json
import sys

sys.dont_write_bytecode = True
from bake_off import preflight


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    preview = commands.add_parser("preflight")
    start = commands.add_parser("start", allow_abbrev=False)
    for command in (preview, start):
        command.add_argument("--brief", required=True)
        command.add_argument("--approve", required=command is start,
                             help="Digest of the inputs the user explicitly approved")
    start.add_argument("--model", action="append", default=[], help="Explicit provider:model choice")
    start.add_argument("--authorize-spend", action="store_true")
    args = parser.parse_args()
    package = preflight.prepare(args.brief, args.approve)
    if args.command == "start":
        package.update(preflight.authorize(package["brief"], args.model, args.authorize_spend))
    elif package["approved"]:
        package.update(preflight.inventory(package["brief"]))
    return package


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2))
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(2)

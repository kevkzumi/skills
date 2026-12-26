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
    preview.add_argument("--brief", required=True)
    preview.add_argument("--approve", help="Digest of the inputs the user explicitly approved")
    args = parser.parse_args()
    return preflight.prepare(args.brief, args.approve)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2))
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(2)

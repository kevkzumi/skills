#!/usr/bin/env python3
"""Run an approved bake-off or browse past sessions."""
import argparse
import json
import os
import sys

sys.dont_write_bytecode = True
from bake_off import preflight, session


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
    commands.add_parser("list")
    show = commands.add_parser("show", allow_abbrev=False)
    show.add_argument("--session")
    resume = commands.add_parser("resume", allow_abbrev=False)
    resume.add_argument("--session")
    resume.add_argument("--preflight", action="store_true", help="Recheck providers without dispatching")
    resume.add_argument("--retry", action="append", default=[], metavar="SLOT")
    resume.add_argument("--replace", action="append", nargs=2, default=[], metavar=("SLOT", "MODEL"))
    resume.add_argument("--pause", action="store_true")
    resume.add_argument("--cancel", action="store_true")
    resume.add_argument("--continue", dest="drop_failed", action="store_true")
    synthesis = commands.add_parser("synthesize", allow_abbrev=False)
    synthesis.add_argument("--session", required=True)
    synthesis.add_argument("--preflight", action="store_true", help="Check providers without dispatching")
    synthesis.add_argument("--finish", metavar="ID", help="Resolve an interrupted synthesis locally")
    synthesis.add_argument("--model")
    synthesis.add_argument("--base", help="Stable entry ID")
    synthesis.add_argument("--include", action="append", default=[], help="Additional original to share")
    synthesis.add_argument("--ideas")
    synthesis.add_argument("--instructions")
    for command in (start, resume, synthesis):
        command.add_argument("--authorize-spend", action="store_true")
    args = parser.parse_args()
    if args.command in ("list", "show"):
        return session.browse(args)
    if args.command == "synthesize":
        return session.synthesize(args)
    if args.command == "resume":
        return session.resume(args)
    package = preflight.prepare(args.brief, args.approve)
    if args.command == "start":
        package.update(preflight.authorize(package["brief"], args.model, args.authorize_spend))
        return session.start(package)
    elif package["approved"]:
        package.update(preflight.inventory(package["brief"]))
    return package


if __name__ == "__main__":
    os.umask(0o077)
    try:
        result = main()
        print(json.dumps(result, indent=2))
        if "failures" in result:
            sys.exit(2)
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(2)

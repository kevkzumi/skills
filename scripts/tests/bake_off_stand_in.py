"""Offline provider CLIs for the bake-off launcher tests."""
import json
from pathlib import Path
import sys


tool = Path(sys.argv[0]).name
log = Path(__file__).parent / "log"
args = sys.argv[1:]
if args == (["exec", "--help"] if tool == "codex" else ["--help"]):
    print("--model --json-schema --output-format --output-schema --output-last-message "
          "--safe-mode --restricted --tools --strict-mcp-config --mcp-config --permission-mode "
          "--disable-slash-commands --no-session-persistence --print --ignore-user-config "
          "--ignore-rules --no-read-memories --no-subagents --ephemeral --skip-git-repo-check "
          "--web-search --sandbox --verbose 'opus' 'sonnet'")
    if not (log / "no-json").exists():
        print("--json")
    if not (log / "no-image").exists():
        print("--image --input-format stream-json")
    sys.exit()
if tool == "codex" and args == ["login", "status"]:
    if (log / "logged-out").exists():
        print("Not logged in", file=sys.stderr)
        sys.exit(1)
    if (log / "metered").exists():
        print("Logged in using an API key - sk-secret", file=sys.stderr)
        sys.exit()
    print("Logged in using ChatGPT", file=sys.stderr)
    sys.exit()
if tool == "claude" and args == ["auth", "status", "--json"]:
    if (log / "logged-out").exists():
        print('{"loggedIn":false}')
        sys.exit(1)
    status = dict(loggedIn=True, authMethod="claude.ai", email="secret@example.com")
    if (log / "metered").exists():
        status["extraUsageEnabled"] = True
    elif (log / "overages-disabled").exists():
        status["extraUsageEnabled"] = False
    print(json.dumps(status))
    sys.exit()
(log / "called").touch()
sys.exit(1)

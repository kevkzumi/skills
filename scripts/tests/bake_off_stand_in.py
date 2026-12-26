"""Offline provider CLIs for the bake-off launcher tests."""
import json
import os
import time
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
    if not (log / "no-disable").exists():
        print("--disable")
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
model = args[args.index("-m" if tool == "codex" else "--model") + 1]
prompt = json.load(sys.stdin)
stage = prompt["stage"]
log_path = log / f"{stage}-{model}-{os.getpid()}.json"
inherited = any(os.getenv(k) for k in ("CODEX_THREAD_ID", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "PWD"))
schema = (json.loads(Path(args[args.index("--output-schema") + 1]).read_text()) if tool == "codex"
          else json.loads(args[args.index("--json-schema") + 1]))
log_path.write_text(json.dumps(dict(prompt=prompt, model=model, cwd=os.getcwd(), tool=tool,
                                    args=args, schema=schema, inherited=inherited)))
deadline = time.monotonic() + 5
while len(list(log.glob(stage + "-*.json"))) < int(os.getenv("EXPECT_CONCURRENT", "1")):
    if time.monotonic() > deadline:
        sys.exit(1)
    time.sleep(.02)
if stage == "judge":
    labels = list(prompt["evidence"])
    if os.getenv("PREFER_SQLITE"):
        labels.sort(key=lambda k: "SQLite" not in prompt["evidence"][k])
    criteria = prompt["brief"]["criteria"]
    sqlite = next((k for k in labels if "SQLite" in prompt["evidence"][k]), labels[0])
    answer = dict(ranking=labels,
                  reviews={k: dict(critique={c: "private vote" for c in criteria},
                                   borrow="Use transactions." if k == sqlite else "None") for k in labels},
                  nominations={c: dict(choice=sqlite if c == "Resilience" else labels[0],
                                       reason="Supports offline edits.") for c in criteria})
else:
    idea = {"first": "SQLite", "third": "Log"}.get(model, "Files")
    answer = dict(submission=f"Author: {model}\n## Approach\nUse {idea}.\n## Conflict resolution\nMerge.\n"
                             "## Tradeoffs\nRequires disk.")
fault = log / f"fault-{stage}-{model}"
if fault.exists():
    answer = json.loads(fault.read_text())


def response(value):
    raw = json.dumps(value)
    if stage == "judge" and os.getenv("DUPLICATE_NOMINATION"):
        raw = raw.replace('"nominations": {', '"nominations": {"Cost": {"choice":"2","reason":"extra"},')
    return raw


usage = {"input_tokens": 54}
if tool == "codex":
    Path(args[args.index("--output-last-message") + 1]).write_text(response(answer))
    print(json.dumps({"type": "turn.completed", "usage": usage}))
else:
    print(response({"type": "result", "subtype": "success", "is_error": False, "usage": usage,
                    "structured_output": answer, "modelUsage": {"resolved-" + model: {}}}))

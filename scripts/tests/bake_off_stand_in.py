"""Offline provider CLIs for the bake-off launcher tests."""
import base64
import hashlib
import json
import struct
import os
import time
from pathlib import Path
import sys


tool = Path(sys.argv[0]).name
log = Path(__file__).parent / "log"
args = sys.argv[1:]
if tool == "agy":
    if args == ["--help"]:
        print("--model --no-server --mode --sandbox --disable-slash-commands "
              "--json-schema --input-format --output-format stream-json")
        if not (log / "no-settings").exists():
            print("--settings")
        sys.exit()
    if args == ["models"]:
        if not (log / "no-models").exists():
            print("third\tThird")
        sys.exit()
    if args == ["usage", "--json"]:
        if (log / "logged-out").exists():
            print('{"status":"ERROR"}')
            sys.exit(1)
        print(json.dumps(dict(status="SUCCESS", response="secret",
                              command=dict(data=json.loads(os.getenv("AGY_QUOTA", "{}"))))))
        sys.exit()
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
if tool == "agy":
    assert prompt["event"] == "user"
    prompt = json.loads(prompt["message"]["content"])
images = []
if tool == "codex":
    for i, arg in enumerate(args):
        if arg == "--image":
            path = Path(args[i + 1])
            assert path.resolve() == Path.cwd() / f"{len(images) + 1}.png"
            assert not path.stat().st_mode & 0o222
            images.append(path.read_bytes())
if tool == "claude" and "--input-format" in args:
    assert "--verbose" in args
    for flag in ("--input-format", "--output-format"):
        assert args[args.index(flag) + 1] == "stream-json"
    assert prompt["type"] == prompt["message"]["role"] == "user"
    blocks = prompt["message"]["content"]
    prompt = json.loads(blocks[0]["text"])
    for block in blocks[1:]:
        assert block["type"] == "image"
        source = block["source"]
        assert source["type"] == "base64" and source["media_type"] == "image/png"
        images.append(base64.b64decode(source["data"], validate=True))
stage = prompt["stage"]
log_path = log / f"{stage}-{model}-{os.getpid()}.json"
inherited = any(os.getenv(k) for k in ("CODEX_THREAD_ID", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "PWD"))
schema = (json.loads(Path(args[args.index("--output-schema") + 1]).read_text()) if tool == "codex"
          else json.loads(args[args.index("--json-schema") + 1]))
log_path.write_text(json.dumps(dict(prompt=prompt, model=model, cwd=os.getcwd(), tool=tool,
                                    screens=[struct.unpack(">II", data[16:24]) for data in images],
                                    hashes=[hashlib.sha256(data).hexdigest() for data in images],
                                    args=args, schema=schema, inherited=inherited)))
if os.getenv("BLOCK") == f"{stage}-{model}":
    Path("debug.log").write_text("temporary")
    parent = os.getppid()
    deadline = time.monotonic() + 60
    while os.getppid() == parent and time.monotonic() < deadline:
        if (log / "release").exists():
            break
        time.sleep(.02)
    else:
        sys.exit(1)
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
    sqlite = (next((k for k in labels if "SQLite" in prompt["evidence"][k]), labels[0])
              if prompt["brief"]["mode"] == "written" else None)
    answer = dict(ranking=labels,
                  reviews={k: dict(critique={c: "private vote" for c in criteria},
                                   borrow="Use transactions." if k == sqlite else "None") for k in labels},
                  nominations={c: dict(choice=sqlite if c == "Resilience" else labels[0],
                                       reason="Supports offline edits.") for c in criteria})
elif prompt.get("brief", {}).get("mode") == "ui" and stage == "generate":
    answer = dict(submission=f"<html><body>Initial {model}</body></html>")
elif prompt.get("brief", {}).get("mode") == "ui":
    size = {"first": 18, "second": 24, "third": 30, "fourth": 36}[model]
    icon = prompt["brief"]["context"].split()[-1]
    answer = dict(submission=f"""<!doctype html><html><!-- private source {model} -->
        <meta http-equiv="Content-Type" content="text/html; charset=utf-8">
        <style>body {{ display:none }}
        @media (prefers-color-scheme:dark) and (prefers-reduced-motion:reduce) {{
          body {{display:block;background:#222;color:white;font-size:{size}px}}
        }}</style><body><a href="/settings" style="background:url(&quot;{icon}&quot;)">Settings</a>
        <h1>Hosts</h1><img src="{icon}">Oak 2 sessions<br>Pine 0</body></html>""")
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
problem = log / f"error-{stage}-{model}"
if problem.exists():
    if os.getenv("METER_AFTER_ERROR"):
        (log / "metered").touch()
    diagnostic = problem.read_text()
    message = diagnostic + " private diagnostic"
    if diagnostic.startswith("{"):
        print(diagnostic)
    elif tool == "codex":
        print(json.dumps({"type": "turn.failed", "error": {"message": message}}))
    elif tool == "claude":
        print(json.dumps(dict(type="result", subtype="success", is_error=True, result=message, usage=usage)))
    else:
        print(message, file=sys.stderr)
    sys.exit(1)
if tool == "codex":
    raw = "invalid" if os.getenv("BAD_MESSAGE") == f"{stage}-{model}" else response(answer)
    Path(args[args.index("--output-last-message") + 1]).write_text(raw)
    print(json.dumps({"type": "turn.completed", "usage": dict(input_tokens=503) if raw == "invalid" else usage}))
elif tool == "agy":
    if stage == "generate":
        answer["submission"] += "\nGenerated by Gemini\nProvider: Google Antigravity"
    fault = os.getenv("AGY_FAULT")
    if fault == "timeout":
        time.sleep(5)
    print(json.dumps({"event": "init", "init": {"model": "other" if fault == "changed" else model}}))
    if fault == "denied":
        error = dict(type="PERMISSION_DENIED", message="private sentinel")
        print(json.dumps(dict(event="step_update", step_update=dict(step_type="tool", state="DONE",
                              tool_info=dict(name="view_file", error=error)))))
    if fault == "stderr":
        print("Permission denied for view_file private sentinel", file=sys.stderr)
    if fault == "extra":
        print('{"event":"result","result":{"status":"ERROR"}}')
    result = dict(status="SUCCESS", usage=usage, structured_output=answer, num_turns=1)
    if fault == "error":
        result.update(status="ERROR", error="private failure")
    print(response(dict(event="result", result=result)))
else:
    if "--input-format" in args:
        print('{"type":"system","subtype":"init"}')
    print(response({"type": "result", "subtype": "success", "is_error": False, "usage": usage,
                    "structured_output": answer, "modelUsage": {"resolved-" + model: {}}}))

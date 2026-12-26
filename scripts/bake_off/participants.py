"""Fresh structured calls using only approved prompts and anonymous evidence."""
import json
import os
from pathlib import Path
import re
import tempfile

import provider_cli


TIMEOUT = dict(generate=900, judge=600)
TEXT = {"type": "string"}


def record(properties):
    return dict(type="object", properties=properties, required=list(properties), additionalProperties=False)


def request(state, stage, task):
    prompt = dict(stage=stage, brief=state["brief"])
    if stage == "judge":
        labels = task["labels"]
        prompt["instructions"] = state["judge_instructions"]
        prompt["evidence"] = {label: state["entries"][key]["proposal"] for label, key in labels.items()}
        choice = dict(TEXT, enum=list(labels))
        return prompt, record(dict(ranking=dict(type="array", items=choice),
                                   reviews=record(dict.fromkeys(labels, TEXT))))
    prompt["instructions"] = state["instructions"]
    return prompt, record(dict(submission=TEXT))


def flags(tool):
    if tool == "codex":
        disabled = ("shell_tool", "unified_exec", "hooks", "plugins", "apps", "browser_use",
                    "computer_use", "image_generation", "view_image", "multi_agent_v2")
        return ["-a", "never", *[arg for name in disabled for arg in ("--disable", name)],
                "exec", "--ignore-user-config", "--ignore-rules", "--no-read-memories",
                "--no-subagents", "--web-search", "disabled", "--ephemeral", "--skip-git-repo-check",
                "-s", "read-only"]
    return ["--print", "--safe-mode", "--restricted", "--tools", "", "--strict-mcp-config",
            "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands", "--no-session-persistence",
            "--permission-mode", "dontAsk"]


def call(model, stage, prompt, schema):
    tool, name = model.split(":")
    env = {key: value for key, value in os.environ.items()
           if key not in ("CODEX_THREAD_ID", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "PWD", "OLDPWD")}
    with tempfile.TemporaryDirectory(prefix="bake-off-") as workspace:
        directory = Path(workspace)
        command = provider_cli.command(tool, flags(tool), directory, schema, "response", name)
        status, out, err = provider_cli.run(command, directory, json.dumps(prompt), TIMEOUT[stage], env=env)
        if status != 0:
            raise ValueError("Timeout." if status is None else "Provider failure.")
        return provider_cli.parse(tool, out, directory, "response", name)


def anonymize(source, sections):
    text = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", source.strip(), flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"(?im)^[ \t*_#>]*(?:(?:author|model|provider)[*_ \t]*:|"
                  r"(?:generated|written|submitted|authored|prepared) by\b|by [\w ._/-]+[*_]*$).*",
                  "", text).strip()
    headings = list(re.finditer(r"(?m)^ {0,3}##[ \t]+(.*)$", text))
    if not text.startswith("## ") or [m[1].strip() for m in headings] != sections:
        raise ValueError("Expected the approved Markdown headings.")
    for i, heading in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        if not text[heading.end():end].strip():
            raise ValueError("Empty proposal section.")
    if re.search(r"(?m)^ {0,3}#[ \t]+", text):
        raise ValueError("Unexpected proposal title.")
    return text

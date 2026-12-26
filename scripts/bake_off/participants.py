"""Fresh structured calls using only approved prompts and anonymous evidence."""
import json
import os
from pathlib import Path
import tempfile

import provider_cli


TIMEOUT = dict(generate=900, judge=600)
TEXT_SCHEMA = {"type": "string"}


def object_schema(properties):
    return dict(type="object", properties=properties, required=list(properties), additionalProperties=False)


def request(state, stage, task):
    prompt = dict(stage=stage, brief=state["brief"])
    if stage == "judge":
        labels = task["labels"]
        prompt["instructions"] = state["judge_instructions"]
        prompt["evidence"] = {label: state["entries"][key]["proposal"] for label, key in labels.items()}
        choice = dict(TEXT_SCHEMA, enum=list(labels))
        criteria = state["brief"]["criteria"]
        critiques = object_schema(dict.fromkeys(criteria, TEXT_SCHEMA))
        review = object_schema(dict(critique=critiques, borrow=TEXT_SCHEMA))
        nomination = object_schema(dict(choice=choice, reason=TEXT_SCHEMA))
        return prompt, object_schema(dict(ranking=dict(type="array", items=choice),
                                          reviews=object_schema(dict.fromkeys(labels, review)),
                                          nominations=object_schema(dict.fromkeys(criteria, nomination))))
    prompt["instructions"] = state["instructions"]
    return prompt, object_schema(dict(submission=TEXT_SCHEMA))


def flags(tool):
    if tool == "codex":
        disabled = ("shell_tool", "unified_exec", "hooks", "plugins", "apps", "browser_use",
                    "computer_use", "image_generation", "view_image", "multi_agent_v2")
        return ["-a", "never", *[arg for name in disabled for arg in ("--disable", name)],
                "exec", "--ignore-user-config", "--ignore-rules", "--no-read-memories",
                "--no-subagents", "--web-search", "disabled", "--ephemeral", "--skip-git-repo-check",
                "--sandbox", "read-only"]
    return ["--print", "--safe-mode", "--restricted", "--tools", "", "--strict-mcp-config",
            "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands", "--no-session-persistence",
            "--permission-mode", "dontAsk"]


def unique_fields(pairs):
    # A repeated criterion or choice would otherwise silently overwrite a vote.
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON field.")
    return obj


def call(tool, name, stage, prompt, schema):
    env = {key: value for key, value in os.environ.items()
           if key not in ("CODEX_THREAD_ID", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "PWD", "OLDPWD")}
    with tempfile.TemporaryDirectory(prefix="bake-off-") as workspace:
        directory = Path(workspace)
        command = provider_cli.command(tool, flags(tool), directory, schema, "response", name)
        status, out, err = provider_cli.run(command, directory, json.dumps(prompt), TIMEOUT[stage], env=env)
        if status != 0:
            raise ValueError("Timeout." if status is None else "Provider failure.")
        return provider_cli.parse(tool, out, directory, "response", name,
                                  object_pairs_hook=unique_fields if stage == "judge" else None)

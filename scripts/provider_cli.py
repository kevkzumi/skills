"""Transport for one fresh structured CLI turn. Callers supply policy and judge the answer."""
import json
import os
import signal
import subprocess


OUTPUT_FLAGS = {
    "codex": ("--json", "--output-schema", "--output-last-message"),
    "claude": ("--output-format", "--json-schema"),
}


def command(tool, flags, directory, schema, name, model):
    if tool == "codex":
        path = directory / (name + "-schema.json")
        path.write_text(json.dumps(schema))
        event_flag, schema_flag, message_flag = OUTPUT_FLAGS[tool]
        command = [tool, *flags, event_flag, schema_flag, str(path),
                   message_flag, str(directory / (name + "-last-message.json"))]
        if model is not None:
            command.extend(["-m", model])
        return command + ["-"]
    if tool != "claude":
        raise ValueError("Unsupported provider.")
    format_flag, schema_flag = OUTPUT_FLAGS[tool]
    command = [tool, *flags, format_flag, "json", schema_flag, json.dumps(schema)]
    if model is not None:
        command.extend(["--model", model])
    return command


def run(command, directory, payload, timeout, *, env=None):
    process = subprocess.Popen(command, cwd=directory, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        stdout, stderr = process.communicate(payload, timeout=timeout)
        return process.returncode, stdout, stderr
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
        return None, stdout, stderr


def identity(tool, model, resolved=()):
    return dict(tool=tool, requested_model=model if model is not None else "configured default",
                resolved_models=list(resolved), model_identity="verified" if resolved else "unknown")


def parse(tool, stdout, directory, name, model, *, object_pairs_hook=None):
    if tool == "codex":
        events = [json.loads(line) for line in stdout.splitlines() if line.strip()]
        if not events or not all(isinstance(event, dict) for event in events):
            raise ValueError("Missing provider events.")
        turns = [event for event in events if event.get("type") == "turn.completed"]
        if not turns or any(event.get("type") in ("error", "turn.failed") for event in events):
            raise ValueError("Codex did not return a successful completed turn.")
        message = (directory / (name + "-last-message.json")).read_text()
        # Codex JSON events do not expose a verified resolved model identity.
        answer = json.loads(message, object_pairs_hook=object_pairs_hook)
        return answer, dict(identity(tool, model), usage=turns[-1].get("usage"))
    if tool != "claude":
        raise ValueError("Unsupported provider.")
    envelope = json.loads(stdout, object_pairs_hook=object_pairs_hook)
    if (not isinstance(envelope, dict) or envelope.get("type") != "result"
            or envelope.get("subtype") != "success" or envelope.get("is_error") is not False):
        raise ValueError("Reviewer did not return a successful result envelope.")
    model_usage = envelope.get("modelUsage")
    resolved = [key for key in model_usage if key.strip()] if isinstance(model_usage, dict) else []
    metadata = identity(tool, model, resolved)
    metadata.update(usage=envelope.get("usage"), model_usage=model_usage)
    return envelope.get("structured_output"), metadata

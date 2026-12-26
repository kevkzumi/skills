"""Transport for one fresh structured CLI turn. Callers supply policy and judge the answer."""
import base64
import json
import os
import signal
import subprocess


OUTPUT_FLAGS = {
    "codex": ("--json", "--output-schema", "--output-last-message"),
    "agy": ("--input-format", "--output-format", "--json-schema"),
    "claude": ("--output-format", "--json-schema"),
}
IMAGE_FLAGS = {
    "codex": ("--image",),
    "claude": ("--input-format", "stream-json", "--verbose"),
}


def command(tool, flags, directory, schema, name, model, *, stream=False):
    if tool == "codex":
        path = directory / (name + "-schema.json")
        path.write_text(json.dumps(schema))
        event_flag, schema_flag, message_flag = OUTPUT_FLAGS[tool]
        command = [tool, *flags, event_flag, schema_flag, str(path),
                   message_flag, str(directory / (name + "-last-message.json"))]
        if model is not None:
            command.extend(["-m", model])
        return command + ["-"]
    if tool == "agy":
        input_flag, format_flag, schema_flag = OUTPUT_FLAGS[tool]
        return [tool, *flags, input_flag, "stream-json", format_flag, "stream-json",
                schema_flag, json.dumps(schema), "--model", model]
    if tool != "claude":
        raise ValueError("Unsupported provider.")
    format_flag, schema_flag = OUTPUT_FLAGS[tool]
    if stream:
        flags = [*flags, *IMAGE_FLAGS[tool]]
    output = "stream-json" if stream else "json"
    command = [tool, *flags, format_flag, output, schema_flag, json.dumps(schema)]
    if model is not None:
        command.extend(["--model", model])
    return command


def run(command, directory, payload, timeout, *, env=None, images=()):
    if command[0] == "agy" and OUTPUT_FLAGS["agy"][0] in command:
        payload = json.dumps(dict(event="user", message=dict(content=payload))) + "\n"
    elif command[0] == "claude" and images:
        content = [dict(type="text", text=payload)]
        for image in images:
            data = base64.b64encode(image.read_bytes()).decode()
            content.append(dict(type="image", source=dict(type="base64", media_type="image/png", data=data)))
        payload = json.dumps(dict(type="user", message=dict(role="user", content=content))) + "\n"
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


class ProviderError(ValueError):
    """A safe diagnostic and optional usage, without raw provider output."""
    def __init__(self, message, metadata=None):
        super().__init__(message)
        self.metadata = metadata or {}


def parse_antigravity_events(events, model):
    result = events[-1].get("result")
    if (events[-1].get("event") != "result" or not isinstance(result, dict)
            or any(e.get("event") in ("result", "error") for e in events[:-1])):
        raise ProviderError("Expected one Antigravity turn.")
    init = events[0].get("init")
    active = init.get("model") if isinstance(init, dict) else None
    if active and active != model:
        raise ProviderError("Antigravity reported a different model.")
    metadata = dict(identity("agy", model, [active] if active else []), usage=result.get("usage"))
    if result.get("status") != "SUCCESS" or result.get("error") or result.get("num_turns", 1) != 1:
        raise ProviderError("Antigravity turn failed.", metadata)
    for event in events:
        step = event.get("step_update", {})
        if not isinstance(step, dict):
            raise ProviderError("Invalid Antigravity step.", metadata)
        if step.get("step_type") == "tool" or "tool_info" in step or "subagent_info" in step:
            metadata["tool_attempted"] = True
    return result.get("structured_output"), metadata


def parse(tool, stdout, directory, name, model, *, stream=False, object_pairs_hook=None):
    if tool in ("codex", "agy"):
        events = [json.loads(line, object_pairs_hook=object_pairs_hook) for line in stdout.splitlines() if line.strip()]
        if not events or not all(isinstance(event, dict) for event in events):
            raise ValueError("Missing provider events.")
        if tool == "agy":
            return parse_antigravity_events(events, model)
        turns = [event for event in events if event.get("type") == "turn.completed"]
        # Codex JSON events do not expose a verified resolved model identity.
        metadata = dict(identity(tool, model), usage=turns[-1].get("usage") if turns else None)
        if not turns or any(event.get("type") in ("error", "turn.failed") for event in events):
            raise ProviderError("Codex did not return a successful completed turn.", metadata)
        try:
            message = (directory / (name + "-last-message.json")).read_text()
            answer = json.loads(message, object_pairs_hook=object_pairs_hook)
        except (OSError, ValueError):
            raise ProviderError("Missing or invalid Codex response.", metadata) from None
        return answer, metadata
    if tool != "claude":
        raise ValueError("Unsupported provider.")
    if stream:
        # The final stream event carries the same result envelope as JSON output.
        stdout = stdout.strip().rpartition("\n")[2]
    envelope = json.loads(stdout, object_pairs_hook=object_pairs_hook)
    if not isinstance(envelope, dict) or envelope.get("type") != "result":
        raise ValueError("Claude Code did not return a successful result envelope.")
    model_usage = envelope.get("modelUsage")
    resolved = [key for key in model_usage if key.strip()] if isinstance(model_usage, dict) else []
    metadata = identity(tool, model, resolved)
    metadata.update(usage=envelope.get("usage"), model_usage=model_usage)
    if envelope.get("subtype") != "success" or envelope.get("is_error") is not False:
        raise ProviderError("Claude Code did not return a successful result envelope.", metadata)
    return envelope.get("structured_output"), metadata

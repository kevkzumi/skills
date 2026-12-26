"""Freeze independent entries before a blind vote in user-local storage."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time
import uuid

import provider_cli

from . import participants, visual, voting


def root():
    project = Path.cwd().resolve()
    storage = Path(os.getenv("XDG_STATE_HOME", Path.home() / ".local/state"))
    sessions = storage / "bake-off" / hashlib.sha256(os.fsencode(project)).hexdigest()
    if any(path.resolve().is_relative_to(project) for path in (sessions, Path(tempfile.gettempdir()))):
        raise ValueError("Choose XDG_STATE_HOME and TMPDIR outside the project.")
    return sessions


def save(directory, state):
    temp = directory / "state.tmp"
    temp.write_text(json.dumps(state))
    temp.replace(directory / "state.json")


def anonymize(source, identity):
    text = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", source.strip(), flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    start = r"^[ \t#>]*"
    prefix = start + r"(?:(?:[-+*]|\d+[.)])[ \t]+)?[*_]*"
    author = participants.AUTHOR
    signature = participants.SIGNATURE
    known = participants.known_identity(identity)
    header, separator, body = text.partition("## ")
    header = re.sub(prefix + signature + ".*", "", header, flags=re.I | re.M)
    # List items and generated content can describe steps. Require a known identity for those too.
    attribution = rf"(?:{start}[*_]*{author}|{prefix}{author}{known})"
    grouped = rf"{participants.GENERATED}.*(?=\n{attribution})"
    byline = rf"(?:{attribution}|{prefix}(?:{grouped}|{signature}{known})).*"
    return re.sub(byline, "", header + separator + body, flags=re.I | re.M).strip()


def validate_proposal(text, sections):
    if not text.startswith("## "):
        raise ValueError("Expected the approved Markdown headings.")
    headings = []
    fence = None
    filled = False
    for line in text.splitlines():
        if fence:
            if fence.fullmatch(line):
                fence = None
            continue
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            token = marker[1]
            fence = re.compile(r" {0,3}" + token + token[0] + r"*[ \t]*")
        if re.match(r"^ {0,3}#[ \t]+", line):
            raise ValueError("Unexpected proposal title.")
        heading = re.match(r"^ {0,3}##[ \t]+(.*)", line)
        if heading:
            if headings and not filled:
                raise ValueError("Empty proposal section.")
            headings.append(heading[1].strip())
            filled = False
        elif line.strip():
            filled = True
    if headings != sections:
        raise ValueError("Expected the approved Markdown headings.")
    if not filled:
        raise ValueError("Empty proposal section.")


def accept(directory, state, key, task, answer, identity):
    if state["stage"] == "judge":
        voting.validate(answer, task["labels"], state["brief"]["criteria"])
        task["ballot"] = answer
        return
    source = answer.get("submission") if isinstance(answer, dict) else None
    if state["brief"]["mode"] == "ui":
        source = source if isinstance(source, str) else ""
        feedback, png = visual.capture(source, state["brief"], identity)
        if source and len(answer) != 1:
            feedback["errors"].append("Return only the submission field.")
        task["feedback"] = feedback
        if state["stage"] == "generate":
            task["original"] = source
            if png:
                task["initial_screenshot"] = key + "-initial.png"
                (directory / task["initial_screenshot"]).write_bytes(png)
            return
        if feedback["errors"]:
            raise ValueError(" ".join(feedback["errors"]))
        task.update(source=key + ".html.txt", screenshot=key + ".png")
        (directory / task["source"]).write_text(source, encoding="utf-8")
        (directory / task["screenshot"]).write_bytes(png)
        if "initial_screenshot" in task:
            (directory / task.pop("initial_screenshot")).unlink(missing_ok=True)
        del task["original"]
        return
    if not isinstance(source, str) or len(answer) != 1:
        raise ValueError("Missing submission.")
    proposal = anonymize(source, identity)
    validate_proposal(proposal, state["brief"]["sections"])
    task["proposal"] = proposal
    task["source"] = key + ".md"
    (directory / task["source"]).write_text(source, encoding="utf-8")


def phase(directory, state, tasks):
    stage = state["stage"]
    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        running = {}
        for key, task in tasks.items():
            model = task["judge"] if stage == "judge" else task["model"]
            prompt, schema = participants.request(state, stage, task)
            tool, name = model.split(":")
            attempt = dict(provider_cli.identity(tool, name), slot=key, stage=stage, usage=None,
                           started=time.time())
            state["attempts"].append(attempt)
            images = []
            if stage == "judge" and state["brief"]["mode"] == "ui":
                images = [directory / state["entries"][entry]["screenshot"] for entry in task["labels"].values()]
            elif stage == "refine" and "initial_screenshot" in task:
                images = [directory / task["initial_screenshot"]]
            future = pool.submit(participants.call, tool, name, stage, prompt, schema, images)
            running[future] = attempt
        for future in as_completed(running):
            attempt = running[future]
            key = attempt["slot"]
            task = tasks[key]
            attempt["seconds"] = round(time.time() - attempt["started"], 3)
            try:
                answer, metadata = future.result()
                attempt.update(metadata)
            except provider_cli.ProviderError as error:
                attempt.update(error.metadata)
                task["error"] = attempt["error"] = str(error)
            except (ValueError, OSError):
                task["error"] = attempt["error"] = "Provider failure."
            else:
                try:
                    accept(directory, state, key, task, answer, metadata)
                except ValueError as error:
                    task["error"] = attempt["error"] = str(error)
            save(directory, state)
    return {key: task["error"] for key, task in tasks.items() if "error" in task}


def start(package):
    directory = root() / uuid.uuid4().hex
    directory.mkdir(parents=True)
    entries = {f"E{i}": dict(model=model) for i, model in enumerate(package["roster"], 1)}
    state = dict(package, entries=entries, session=directory.name, stage="generate", attempts=[])
    save(directory, state)
    failures = phase(directory, state, entries)
    if not failures and state["brief"]["mode"] == "ui":
        state["stage"] = "refine"
        save(directory, state)
        failures = phase(directory, state, entries)
    if failures:
        return dict(session=directory.name, stage=state["stage"], failures=failures)
    authors = {key: task["model"] for key, task in entries.items()}
    slots = voting.schedule(authors)
    state.update(stage="judge", slots=dict(zip(entries, slots)))
    save(directory, state)
    failures = phase(directory, state, state["slots"])
    if failures:
        return dict(session=directory.name, stage=state["stage"], failures=failures)
    state["stage"] = "complete"
    save(directory, state)
    result = dict(voting.tally(authors, slots, state["brief"]["criteria"]), authors=authors,
                  entries=entries, brief=state["brief"], attempts=state["attempts"], session=state["session"])
    path = directory / "results.json"
    path.write_text(json.dumps(result, indent=2))
    return dict(stage="complete", session=state["session"], winners=result["winners"], authors=authors,
                json=str(path))

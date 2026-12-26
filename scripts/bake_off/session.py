"""Freeze independent entries before a blind vote in user-local storage."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import uuid

import provider_cli

from . import participants, voting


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


def accept(directory, state, key, task, answer):
    if state["stage"] == "judge":
        voting.validate(answer, task["labels"])
        task["ballot"] = answer
        return
    if (not isinstance(answer, dict) or set(answer) != {"submission"}
            or not isinstance(answer["submission"], str)):
        raise ValueError("Missing submission.")
    source = answer["submission"]
    task["proposal"] = participants.anonymize(source, state["brief"]["sections"])
    task["source"] = key + ".md"
    (directory / task["source"]).write_text(source, encoding="utf-8")


def phase(directory, state, tasks):
    stage = state["stage"]
    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        running = {}
        for key, task in tasks.items():
            model = task["judge"] if stage == "judge" else task["model"]
            prompt, schema = participants.request(state, stage, task)
            attempt = dict(provider_cli.identity(*model.split(":")), slot=key, stage=stage, usage=None,
                           started=time.time())
            state["attempts"].append(attempt)
            future = pool.submit(participants.call, model, stage, prompt, schema)
            running[future] = attempt
        for future in as_completed(running):
            attempt = running[future]
            key = attempt["slot"]
            task = tasks[key]
            attempt["seconds"] = round(time.time() - attempt["started"], 3)
            try:
                answer, metadata = future.result()
                attempt.update(metadata)
            except (ValueError, OSError):
                task["error"] = attempt["error"] = "Provider failure."
            else:
                try:
                    accept(directory, state, key, task, answer)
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
    result = dict(voting.tally(authors, slots), authors=authors, entries=entries, brief=state["brief"],
                  attempts=state["attempts"], session=state["session"])
    path = directory / "results.json"
    path.write_text(json.dumps(result, indent=2))
    return dict(stage="complete", session=state["session"], winners=result["winners"], authors=authors,
                json=str(path))

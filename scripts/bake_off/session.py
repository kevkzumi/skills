"""Freeze independent entries before a blind vote in user-local storage."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import uuid

import provider_cli

from . import participants, preflight, visual, voting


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
        task.pop("initial_screenshot", None)
        del task["original"]
        return
    if not isinstance(source, str) or len(answer) != 1:
        raise ValueError("Missing submission.")
    proposal = anonymize(source, identity)
    validate_proposal(proposal, state["brief"]["sections"])
    task["proposal"] = proposal
    task["source"] = key + ".md"
    (directory / task["source"]).write_text(source, encoding="utf-8")


def finalize(directory, state, key, task):
    attempt = next(a for a in reversed(state["attempts"]) if a["slot"] == key)
    try:
        accept(directory, state, key, task, task.pop("pending"), attempt)
    except ValueError as error:
        task["error"] = attempt["error"] = str(error)
    save(directory, state)


def phase(directory, state, tasks, scratch):
    stage = state["stage"]
    for key, task in tasks.items():
        if "pending" in task:
            finalize(directory, state, key, task)
    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        running = {}
        for key, task in tasks.items():
            if ("error" in task or "source" in task or "ballot" in task
                    or stage == "generate" and "original" in task):
                continue
            model = task["judge"] if stage == "judge" else task["model"]
            prompt, schema = participants.request(state, stage, task)
            tool, name = model.split(":")
            attempt = dict(provider_cli.identity(tool, name), slot=key, stage=stage, usage=None,
                           started=time.time())
            state["attempts"].append(attempt)
            save(directory, state)
            images = []
            if stage == "judge" and state["brief"]["mode"] == "ui":
                images = [directory / state["entries"][entry]["screenshot"] for entry in task["labels"].values()]
            elif stage == "refine" and "initial_screenshot" in task:
                images = [directory / task["initial_screenshot"]]
            future = pool.submit(participants.call, tool, name, stage, prompt, schema, images, scratch=scratch)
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
                task["pending"] = answer
            save(directory, state)
            # Collect every UI response before starting slow local renders.
            if "pending" in task and (stage == "judge" or state["brief"]["mode"] == "written"):
                finalize(directory, state, key, task)
    for key, task in tasks.items():
        if "pending" in task:
            finalize(directory, state, key, task)
    return {key: task["error"] for key, task in tasks.items() if "error" in task}


@contextmanager
def locked(directory):
    handle = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("This session is active in another process.") from None
        yield
    finally:
        os.close(handle)


def start(package):
    directory = root() / uuid.uuid4().hex
    directory.mkdir(parents=True)
    entries = {f"E{i}": dict(model=model) for i, model in enumerate(package["roster"], 1)}
    state = dict(package, entries=entries, session=directory.name, stage="generate", attempts=[],
                 project=str(Path.cwd().resolve()), scratch=uuid.uuid4().hex)
    with locked(directory):
        save(directory, state)
        return advance(directory, state)


def advance(directory, state):
    # Keep disposable participant inputs away from session records and the target project.
    scratch = directory.parents[2] / "bake-off-work" / uuid.UUID(hex=state["scratch"]).hex
    if scratch.resolve().is_relative_to(Path.cwd().resolve()):
        raise ValueError("Keep participant workspaces outside the project.")
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    entries = state["entries"]
    authors = {key: task["model"] for key, task in entries.items()}
    try:
        while True:
            failures = phase(directory, state, state.get("slots", entries), scratch)
            if failures:
                return status(state)
            if state["stage"] == "judge":
                break
            if state["stage"] == "generate" and state["brief"]["mode"] == "ui":
                state["stage"] = "refine"
            else:
                state.update(stage="judge", slots=dict(zip(entries, voting.schedule(authors))))
            save(directory, state)
    finally:
        shutil.rmtree(scratch)
    for draft in directory.glob("*-initial.png"):
        draft.unlink()
    slots = state["slots"].values()
    result = dict(voting.tally(authors, slots, state["brief"]["criteria"]), authors=authors,
                  entries=entries, brief=state["brief"], attempts=state["attempts"], session=state["session"])
    path = directory / "results.json"
    temp = directory / "results.tmp"
    temp.write_text(json.dumps(result, indent=2))
    temp.replace(path)
    state["stage"] = "complete"
    save(directory, state)
    return dict(stage="complete", session=state["session"], winners=result["winners"], authors=authors,
                json=str(path))


def status(state):
    entries = state["entries"]
    ui = state["brief"]["mode"] == "ui"
    slots = state.get("slots", {})
    completed = dict(generate=sum("source" in e or "original" in e for e in entries.values()),
                     refine=sum("source" in e for e in entries.values()) if ui else 0,
                     judge=sum("ballot" in s for s in slots.values()))
    failures = {key: task["error"] for key, task in (slots or entries).items() if "error" in task}
    remaining = {stage: count - completed[stage] for stage, count in state["calls"].items()}
    pending = sum("pending" in task for task in (slots or entries).values())
    remaining[state["stage"]] -= pending
    operation = "validate" if pending else next((stage for stage, count in remaining.items() if count), "publish")
    if failures:
        operation = "resolve failures"
    return dict(session=state["session"], stage=state["stage"], objective=state["brief"]["objective"],
                models=state["roster"], completed=completed, remaining=remaining,
                pending_validation=pending, next=operation, failures=failures)


def resume(session, spend):
    if session:
        directory = root() / uuid.UUID(hex=session).hex
        with locked(directory):
            state = json.loads((directory / "state.json").read_text())
            if state["stage"] == "complete":
                raise ValueError("Session already complete.")
            if state["stage"] == "judge":
                outstanding = [slot["judge"] for slot in state["slots"].values()
                               if not ("ballot" in slot or "pending" in slot or "error" in slot)]
                if outstanding:
                    preflight.authorize(state["brief"], state["roster"], spend, outstanding_judges=outstanding)
            else:
                report = preflight.authorize(state["brief"], state["roster"], spend)
                if "renderer" in report and report["renderer"] != state["renderer"]:
                    raise ValueError("Resume with the original Chromium version and capture settings.")
            for attempt in state["attempts"]:
                if "seconds" not in attempt:
                    attempt.update(error="interrupted", seconds=None)
            save(directory, state)
            return advance(directory, state)
    if spend:
        raise ValueError("Choose an incomplete session in this project.")
    sessions = []
    for path in sorted(root().glob("*/state.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        if path.parent.is_symlink() or path.is_symlink():
            continue
        state = json.loads(path.read_text())
        if state["stage"] != "complete":
            sessions.append(status(state))
    return {"sessions": sessions}

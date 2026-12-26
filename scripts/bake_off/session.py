"""Freeze independent entries before a blind vote in user-local storage."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack, contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import sys
import tempfile
import time
import uuid

import provider_cli

from . import participants, preflight, reports, visual, voting


def storage_root():
    return Path(os.getenv("XDG_STATE_HOME", Path.home() / ".local/state"))


def session_files(base, pattern="*"):
    paths = (p for p in base.glob(f"{pattern}/state.json")
             if not (p.is_symlink() or p.parent.is_symlink() or p.parent.parent.is_symlink()))
    return sorted(paths, key=lambda p: p.stat().st_mtime, reverse=True)


def matching_sessions(session):
    selected = uuid.UUID(hex=session).hex if session is not None else "*"
    matches = session_files(storage_root() / "bake-off", f"*/{selected}")
    if session is not None and not matches:
        raise ValueError("Session not found. Choose an ID from /bake-off list.")
    return matches


def browse(args):
    matches = {}
    for path in matching_sessions(None if args.command == "list" else args.session):
        directory, saved = path.parent, json.loads(path.read_text())
        matches[directory] = dict(session=saved["session"], project=saved.get("project", directory.parent.name),
                                  stage=saved["stage"], objective=saved["brief"]["objective"])
    if not matches:
        return dict(sessions=[], message="No saved sessions. Start with /bake-off <objective>.")
    if args.command == "list" or len(matches) > 1:
        return dict(sessions=list(matches.values()), message="Choose a session, then use show --session ID.")
    directory, summary = matches.popitem()
    if summary["stage"] == "complete":
        result = json.loads((directory / "results.json").read_text())
        return dict(summary, **completion_summary(directory, result, saved))
    if summary["stage"] == "cancelled":
        return summary
    return dict(summary, message="Use /bake-off resume from the original project root to continue.")


def synthesize(args):
    matches = matching_sessions(args.session)
    if len(matches) != 1:
        raise ValueError("Choose a unique session ID from /bake-off list.")
    path, = matches
    with locked(path.parent):
        return run_synthesis(path.parent, json.loads(path.read_text()), args)


def run_synthesis(directory, state, args):
    if state["stage"] != "complete":
        raise ValueError("Only a complete bake-off can be synthesized.")
    if args.preflight:
        return preflight.inventory(state["brief"])
    history = state.setdefault("syntheses", {})
    _, work = roots(Path(state["project"]) if "project" in state else None)
    if args.finish is not None:
        key = args.finish
        task = history.get(key)
        if not task or "source" in task or "error" in task:
            raise ValueError("Choose an unfinished synthesis from show.")
        with workspace(state, work):
            if "pending" in task:
                if state["brief"]["mode"] == "ui":
                    visual.environment(state["brief"])
                finalize(directory, state, key, task)
            else:
                task["error"] = "Synthesis interrupted without a saved response."
                mark_interrupted(state, key)
                save(directory, state)
    else:
        keys = [args.base, *args.include]
        if len(set(keys)) != len(keys) or not set(keys).issubset(state["entries"]):
            raise ValueError("Select distinct originals by entry ID.")
        if not args.model or not (args.ideas or "").strip() or args.instructions is None:
            raise ValueError("Choose a model, ideas and any extra instructions.")
        report = preflight.authorize(state["brief"], [args.model], args.authorize_spend, synthesis=True)
        selection = dict(base=args.base, include=args.include, ideas=args.ideas, instructions=args.instructions)
        key = f"S{len(history) + 1}"
        task = history[key] = dict(model=args.model, selection=selection)
        with workspace(state, work) as scratch:
            phase(directory, state, {key: task}, scratch, synthesis_report=report)
    result = json.loads((directory / "results.json").read_text())
    summary = completion_summary(directory, result, state)
    if "error" in task:
        summary["failures"] = {key: task["error"]}
    return summary


def roots(project=None):
    project = (project or Path.cwd()).resolve()
    storage = storage_root()
    sessions = storage / "bake-off" / hashlib.sha256(os.fsencode(project)).hexdigest()
    work = storage / "bake-off-work"
    if any(path.resolve().is_relative_to(project) for path in (sessions, work, Path(tempfile.gettempdir()))):
        raise ValueError("Choose XDG_STATE_HOME and TMPDIR outside the project.")
    return sessions, work


def save(directory, state, name="state", *, indent=None):
    path = directory / (name + ".json")
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=indent))
    temp.replace(path)


def anonymize(source, identity):
    text = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", source.strip(), flags=re.S)
    # Keep examples literal while removing prose comments, including multiline ones.
    examples = {}
    lines = text.splitlines()
    for i, (line, code) in enumerate(participants.proposal_lines(lines)):
        if code:
            lines[i] = uuid.uuid4().hex
            examples[lines[i]] = line
    text = re.sub(r"<!--.*?-->", "", "\n".join(lines), flags=re.S)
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
    text = re.sub(byline, "", header + separator + body, flags=re.I | re.M)
    return "\n".join(examples.get(line, line) for line in text.splitlines()).strip()


def accept(directory, state, key, task, answer, identity):
    if identity["stage"] == "judge":
        voting.validate(answer, task["labels"], state["brief"]["criteria"])
        task["ballot"] = answer
        return
    source = answer.get("submission") if isinstance(answer, dict) else None
    if state["brief"]["mode"] == "ui":
        source = source if isinstance(source, str) else ""
        feedback, png = visual.capture(source, state["brief"], identity)
        if source and len(answer) != 1:
            feedback["errors"].append("Return only the submission field.")
        if identity["stage"] == "generate":
            task["feedback"] = feedback
            task["original"] = source
            if png:
                task["initial_screenshot"] = key + "-initial.png"
                (directory / task["initial_screenshot"]).write_bytes(png)
            return
        if feedback["errors"]:
            raise ValueError(" ".join(feedback["errors"]))
        task.update(source=key + ".html.txt", screenshot=key + ".png", feedback=feedback)
        (directory / task["source"]).write_text(source, encoding="utf-8")
        (directory / task["screenshot"]).write_bytes(png)
        task.pop("initial_screenshot", None)
        task.pop("original", None)
        return
    if not isinstance(source, str) or len(answer) != 1:
        raise ValueError("Missing submission.")
    proposal = anonymize(source, identity)
    participants.parse_proposal(proposal, state["brief"]["sections"])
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


def is_complete(stage, task):
    if stage == "judge":
        return "ballot" in task
    return "source" in task or stage == "generate" and "original" in task


def needs_call(stage, task):
    return "pending" not in task and "error" not in task and not is_complete(stage, task)


def phase(directory, state, tasks, scratch, *, synthesis_report=None):
    stage = "synthesize" if synthesis_report else state["stage"]
    while True:
        dispatch(directory, state, tasks, scratch, stage)
        retries = [task for task in tasks.values() if task.get("retrying")]
        if not retries:
            return
        approval = dict(state, providers=synthesis_report["providers"]) if synthesis_report else state
        preflight.recheck(approval, retries)
        save(directory, state)


def dispatch(directory, state, tasks, scratch, stage):
    interrupted = False

    def stop(signum, frame):
        nonlocal interrupted
        interrupted = True
        action = "show" if stage == "synthesize" else "resume"
        print(f"Saving in-flight calls before pausing. Use {action} to check progress.", file=sys.stderr)

    with ExitStack() as stack, ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        previous = signal.signal(signal.SIGINT, stop)
        stack.callback(signal.signal, signal.SIGINT, previous)
        running = {}
        for key, task in tasks.items():
            if interrupted:
                break
            if not needs_call(stage, task):
                continue
            model = participants.model_for(task)
            prompt, schema = participants.request(state, stage, task, directory)
            tool, name = model.split(":")
            attempt = dict(provider_cli.identity(tool, name), slot=key, stage=stage, usage=None,
                           started=time.time())
            state["attempts"].append(attempt)
            save(directory, state)
            images = []
            if stage in ("judge", "synthesize") and state["brief"]["mode"] == "ui":
                order = task["labels"].values() if stage == "judge" else prompt["originals"]
                images = [directory / state["entries"][entry]["screenshot"] for entry in order]
            elif stage == "refine" and "initial_screenshot" in task:
                images = [directory / task["initial_screenshot"]]
            future = pool.submit(participants.call, tool, name, stage, prompt, schema, images, scratch=scratch)
            running[future] = attempt
        for future in as_completed(running):
            attempt = running[future]
            key = attempt["slot"]
            task = tasks[key]
            attempt["seconds"] = round(time.time() - attempt["started"], 3)
            retried = task.pop("retrying", False)
            try:
                answer, metadata = future.result()
                attempt.update(metadata)
            except provider_cli.ProviderError as error:
                attempt.update(error.metadata)
                attempt["error"] = str(error)
                if not retried and attempt["error"] in participants.RETRYABLE:
                    task["retrying"] = True
                else:
                    task["error"] = attempt["error"]
                    if attempt["error"] in participants.NEEDS_DECISION:
                        print(stage, key, attempt["error"], file=sys.stderr, flush=True)
            except (ValueError, OSError):
                task["error"] = attempt["error"] = "Provider failure."
            else:
                task["pending"] = answer
            save(directory, state)
            # Collect every UI response before starting slow local renders.
            if "pending" in task and (stage == "judge" or state["brief"]["mode"] == "written"):
                finalize(directory, state, key, task)
    if interrupted:
        raise SystemExit(130)
    for key, task in tasks.items():
        if "pending" in task:
            finalize(directory, state, key, task)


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
    sessions, work = roots()
    directory = sessions / uuid.uuid4().hex
    directory.mkdir(parents=True)
    entries = {f"E{i}": dict(model=model) for i, model in enumerate(package["roster"], 1)}
    state = dict(package, entries=entries, session=directory.name, stage="generate", attempts=[],
                 scratch=uuid.uuid4().hex, project=str(Path.cwd().resolve()))
    with locked(directory):
        save(directory, state)
        return advance(directory, state, work)


@contextmanager
def workspace(state, work):
    # Keep disposable participant inputs away from session records and the target project.
    scratch = work / uuid.UUID(hex=state["scratch"]).hex
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    try:
        yield scratch
    finally:
        shutil.rmtree(scratch)


def advance(directory, state, work):
    entries = state["entries"]
    authors = {key: task["model"] for key, task in entries.items()}
    with workspace(state, work) as scratch:
        while True:
            tasks = state.get("slots", entries)
            phase(directory, state, tasks, scratch)
            if any("error" in task for task in tasks.values()):
                return status(state)
            if state["stage"] == "judge":
                break
            if state["stage"] == "generate" and state["brief"]["mode"] == "ui":
                state["stage"] = "refine"
                preflight.recheck(state, [task for task in entries.values() if needs_call("refine", task)])
            else:
                state.update(stage="judge", slots=dict(zip(entries, voting.schedule(authors))))
                preflight.recheck(state, state["slots"].values())
            save(directory, state)
    for draft in directory.glob("*-initial.png"):
        draft.unlink()
    slots = state["slots"].values()
    result = dict(voting.tally(authors, slots, state["brief"]["criteria"]), authors=authors,
                  entries=entries, brief=state["brief"], attempts=state["attempts"], session=state["session"],
                  changes=state.get("changes", []))
    save(directory, result, "results", indent=2)
    html, markdown = reports.render(result)
    summary = completion_summary(directory, result, state)
    Path(summary["html"]).write_text(html, encoding="utf-8")
    Path(summary["markdown"]).write_text(markdown, encoding="utf-8")
    state["stage"] = "complete"
    save(directory, state)
    return summary


def completion_summary(directory, result, state):
    entries = {key: {field: str(directory / entry[field]) for field in ("source", "screenshot") if field in entry}
               for key, entry in result["entries"].items()}
    syntheses = {}
    for key, task in state.get("syntheses", {}).items():
        item = syntheses[key] = dict(model=task["model"], selection=task["selection"],
                                     attempts=[a for a in state["attempts"] if a["slot"] == key])
        if "error" in task:
            item["error"] = task["error"]
        elif "source" in task:
            item["source"] = str(directory / task["source"])
            if "screenshot" in task:
                item.update(screenshot=str(directory / task["screenshot"]), feedback=task["feedback"])
        else:
            item["pending_validation"] = "pending" in task
    winners = result["winners"]
    return dict(stage="complete", session=result["session"], winners=winners, authors=result["authors"],
                suggested_model=result["authors"][winners[0]] if len(winners) == 1 else None, syntheses=syntheses,
                entries=entries, json=str(directory / "results.json"), html=str(directory / "report.html"),
                markdown=str(directory / "report.md"))


def status(state):
    if state["stage"] == "cancelled":
        return dict(session=state["session"], stage="cancelled", objective=state["brief"]["objective"])
    entries = state["entries"]
    ui = state["brief"]["mode"] == "ui"
    slots = state.get("slots", {})
    completed = dict(generate=sum(is_complete("generate", e) for e in entries.values()),
                     refine=sum(is_complete("refine", e) for e in entries.values()) if ui else 0,
                     judge=sum(is_complete("judge", s) for s in slots.values()))
    failures = {key: task["error"] for key, task in (slots or entries).items() if "error" in task}
    remaining = {stage: count - completed[stage] for stage, count in state["calls"].items()}
    pending = sum("pending" in task for task in (slots or entries).values())
    remaining[state["stage"]] -= pending
    operation = "validate" if pending else next((stage for stage, count in remaining.items() if count), "publish")
    if failures:
        operation = "resolve failures"
    return dict(session=state["session"], stage=state["stage"], objective=state["brief"]["objective"],
                models=state["roster"], completed=completed, remaining=remaining,
                pending_validation=pending, next=operation, failures=failures,
                outstanding_contestants={key: e["model"] for key, e in entries.items()
                                         if not slots and needs_call(state["stage"], e)},
                outstanding_judges={key: s["judge"] for key, s in slots.items() if needs_call("judge", s)},
                failed_models={key: participants.model_for((slots or entries)[key]) for key in failures})


def recover(state, tasks, failures, *, retry, replace, drop_failed):
    changes = state.setdefault("changes", [])
    # An interrupted participant can become unavailable before reporting a failure.
    replacements = {key for key, _ in replace}
    failures = failures + [key for key, task in tasks.items()
                           if (drop_failed or key in replacements) and needs_call(state["stage"], task)]
    if drop_failed:
        if not failures:
            raise ValueError("No failed contestants to drop. Resume without --continue.")
        if sum(is_complete(state["stage"], e) for e in tasks.values()) < 2:
            raise ValueError("At least two successful contestants required.")
        for key in failures:
            changes.append(dict(action="drop", slot=key, model=tasks.pop(key)["model"]))
        return
    choices = retry + [key for key, model in replace]
    if state["stage"] == "judge" and replace:
        substitutes = [c["after"] for c in changes if c.get("stage") == "judge" and c["action"] == "replace"]
        preflight.distinct_choices(state["roster"] + substitutes + [model for _, model in replace])
    if sorted(choices) != sorted(failures):
        raise ValueError("Choose once for each failed participant.")
    for key in retry:
        del tasks[key]["error"]
        changes.append(dict(action="retry", slot=key))
    for key, model in replace:
        previous = participants.model_for(tasks[key])
        if model.casefold() == previous.casefold():
            raise ValueError("Choose a different replacement.")
        change = dict(action="replace", slot=key, before=previous, after=model)
        if state["stage"] == "judge":
            change["stage"] = "judge"
            tasks[key]["judge"] = model
            tasks[key].pop("error", None)
            tasks[key].pop("retrying", None)
        else:
            tasks[key] = dict(model=model)
            state["stage"] = "generate"
        changes.append(change)


def mark_interrupted(state, slot=None):
    for attempt in state["attempts"]:
        if "seconds" not in attempt and (slot is None or attempt["slot"] == slot):
            attempt.update(error="interrupted", seconds=None)


def resume(args):
    base, work = roots()
    spend = args.authorize_spend
    actions = sum([bool(args.retry or args.replace), args.pause, args.cancel, args.drop_failed, args.preflight])
    if actions > 1:
        raise ValueError("Run preflight, retry or replacement, continuation, pause or cancellation separately.")
    if args.session:
        directory = base / uuid.UUID(hex=args.session).hex
        with locked(directory):
            state = json.loads((directory / "state.json").read_text())
            if state["stage"] == "complete":
                raise ValueError("Session already complete.")
            if state["stage"] == "cancelled":
                return status(state)
            if args.preflight:
                return preflight.inventory(state["brief"])
            judging = state["stage"] == "judge"
            if judging and (args.retry or args.drop_failed or args.cancel):
                raise ValueError("Replace each failed judge or pause.")
            if args.pause or args.cancel:
                if args.cancel:
                    state["stage"] = "cancelled"
                else:
                    state.setdefault("changes", []).append(dict(action="pause", stage=state["stage"]))
                save(directory, state)
                return status(state)
            tasks = state.get("slots", state["entries"])
            failures = [key for key, task in tasks.items() if "error" in task]
            # Validate interrupted responses under their original stage before replacing anyone.
            if any("pending" in task for task in tasks.values()):
                if (not judging and state["brief"]["mode"] == "ui"
                        and visual.environment(state["brief"]) != state["renderer"]):
                    raise ValueError("Resume with the original Chromium version and capture settings.")
                for key, task in tasks.items():
                    if "pending" in task:
                        finalize(directory, state, key, task)
                if any("error" in task and key not in failures for key, task in tasks.items()):
                    return status(state)
            if failures and not actions:
                return status(state)
            recover(state, tasks, failures, retry=args.retry, replace=args.replace, drop_failed=args.drop_failed)
            models = [participants.model_for(task) for task in tasks.values()]
            outstanding = [participants.model_for(task) for task in tasks.values() if needs_call(state["stage"], task)]
            if not judging or outstanding:
                report = preflight.authorize(state["brief"], models, spend, outstanding=outstanding, judging=judging)
                if "renderer" in report and report["renderer"] != state["renderer"]:
                    raise ValueError("Resume with the original Chromium version and capture settings.")
                state.update(report)
            mark_interrupted(state)
            save(directory, state)
            return advance(directory, state, work)
    if spend or actions:
        raise ValueError("Choose an incomplete session in this project.")
    saved = (json.loads(path.read_text()) for path in session_files(base))
    sessions = [status(state) for state in saved if state["stage"] not in ("complete", "cancelled")]
    return {"sessions": sessions}

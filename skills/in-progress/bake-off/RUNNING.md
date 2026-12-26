# Running the beta

Use Python 3.9+ on macOS or Linux and a full fork checkout linked by `scripts/link-skills.sh`. A copied skill folder lacks the orchestrator. Set `runner` to the absolute path of this skill's `scripts/bake-off.py`. For a new run, set `brief` to a private temporary JSON file outside the project. Run commands from the target project root except when browsing or synthesizing. Only the coordinator needs them.

## Browse

Use the same user-local state location in any directory or harness. These commands read saved sessions across projects without running provider checks, launching a browser or rewriting reports. The original project checkout and temporary files can be gone.

```sh
python3 "$runner" list
python3 "$runner" show
python3 "$runner" show --session "$id"
```

`list` returns summaries, most recently updated first. Older sessions may show a project identifier instead of a path. With one session, `show` selects it. With several, it offers the same choices as `list`. Set `id` to the user's chosen session ID. A completed result links the retained `html`, `markdown` and `json` reports and each entry's `source` and UI `screenshot` under `entries`. Keep the returned session ID for follow-up work.

## Brief

Every field goes to participants verbatim. Inline curated files as named excerpts, approved assets as data URIs and references as content in `context`. If no extra material is needed, say so there. Participants cannot rely on links or project access.

```json
{
  "mode": "written",
  "objective": "How should a notes app synchronize across devices?",
  "capabilities": "Offline edits and conflict recovery",
  "constraints": "One server, two clients",
  "latitude": "Choose storage and protocol",
  "criteria": ["Reliability", "Complexity"],
  "sections": ["Approach", "Decisions", "Examples", "Risks", "Tradeoffs"],
  "context": "The server uses SQLite. A note is a plain text document."
}
```

For UI use `"mode": "ui"`. Replace `sections` with `"viewport": [1280, 800]` (width and height in pixels, each 1 to 8192), `"appearance": "light"` or `"dark"`, `"state": "Hosts with one active session"` and a dataset object or array such as `"dataset": [{"host":"oak","sessions":1}]`. Adapt the remaining fields to the screen.

## Commands

Preview the exact shared material locally.

```sh
python3 "$runner" preflight --brief "$brief"
```

After the user explicitly approves the displayed package, set `digest` to its returned `digest` and confirm it still matches.

```sh
python3 "$runner" preflight --brief "$brief" --approve "$digest"
```

Both commands print JSON. Exit 2 requires a correction or renewed approval. A digest identifies the reviewed inputs. Only the user's answer grants consent.

## Provider checks and roster

Only an approved preflight runs CLI help, login, model and quota checks in temporary directories. It sends no model prompts. Review `providers` and multiply `calls_per_model` by the proposed roster size. Two participants need two generations and two judgments. UI runs add two private refinements. Optional synthesis costs one separate call. A transient retry can add one more call per affected operation.

- Codex reads suggestions from the local model cache. Claude Code suggestions come from CLI help. Account availability remains unknown. Use exact names where possible and explain any aliases. Check the model's capabilities independently before relying on an advertised attachment route. A text-only model can still enter a written competition.
- Google Antigravity (`agy`) requires a successful `agy usage --json` and an exact ID from `agy models`. Explain that account quota can change and is separate from token usage reported per turn. The inventory checks for key and cloud billing exposure and reads `useG1Credits` from [CLI settings](https://antigravity.google/docs/cli/reference/). When enabled, requests can use AI credits after quota runs out. Missing or unreadable values stay unknown. Do not change account settings.
- Antigravity's [headless stream](https://antigravity.google/docs/cli/headless/) accepts only text. Neither private refinement nor multi-image judging can use screenshots through this route. Keep UI unavailable even for vision models. Never give participants file access as a workaround.
- Login status verifies what the CLI reports. Usage figures may be unavailable. Help flags indicate support for isolation controls. Actual read, write, network and integration restrictions remain unverified. Share only material suitable for those providers.
- Check billing warnings with the user. A subscription login can coexist with metered credentials or extra usage. Treat overages as uncertain unless reported. Never expose raw login output, keys or tokens. If billing settings need to change, stop and repeat preflight after the user changes them.

Set `first` and `second` to the user's exact `codex:MODEL`, `claude:MODEL` or `agy:MODEL` choices. Repeat `--model` for each additional participant. The spend flag records explicit consent for this command only.

```sh
python3 "$runner" start --brief "$brief" --approve "$digest" --model "$first" --model "$second" --authorize-spend
```

The command rechecks the approved package and eligibility. On exit 2, resolve the reported issue and reconfirm any changed selection or spending before trying again.

## Running and comparing entries

`start` launches one generation per model in parallel (15 minutes each). A written entry must fill each approved Markdown heading in order. After all entries freeze, one fresh judge per model votes in parallel (10 minutes each). Three models use six calls for written work or nine for UI.

For UI, use a Python environment with Playwright and its Chromium installed. In that environment the setup commands are `python3 -m pip install playwright` and `python3 -m playwright install chromium`. The launcher checks that Chromium starts before dispatch. A UI entry is one complete HTML document with inline CSS and embedded assets. Web screens and native app representations use the same renderer.

Chromium captures the agreed viewport at 1x with the chosen appearance, the same local fonts, reduced motion, US English and UTC. JavaScript and service workers are off. The renderer serves the HTML from memory, blocks external loads, waits for fonts and captures a PNG with animations disabled. The launcher checks for missing or blank submissions, render failures, scripts, external requests, missing assets and identity clues. Possible horizontal overflow is a warning.

Every UI contestant gets one fresh private refinement call, even for a valid draft. Calls run in parallel with ten minutes per participant. Each receives the approved brief, its own initial HTML and validation feedback, plus its screenshot when renderable. A missing draft gets feedback without an image. The launcher renders and checks the revised submissions under the same conditions. Only valid final screenshots freeze for judging. Any remaining blocking error stops the competition at `refine` as a contestant failure. A warning alone allows judging and stays in the entry’s `feedback`.

The launcher shuffles the entries once and rotates them so each appears once in every position. Each judge receives an anonymous copy of every proposal in the prompt or every screenshot as a numbered attachment. Codex receives read-only PNG copies. Claude Code receives inline PNG blocks through streaming JSON. Judges get no HTML, author mapping or other ballots. Labels are local to that judge. The launcher saves the private order and mappings before dispatch. Keep the original files and private mappings out of every judging prompt.

The launcher uses fresh temporary directories, strips session markers and requests read-only Codex execution with shell, integrations, memory and web search disabled. Claude Code runs with safe and restricted modes, empty tools and MCP configuration, and session persistence off. Antigravity takes one streamed prompt per embedded server process with no resume, plan mode, a terminal sandbox, disabled slash commands, strict review and session-only [deny rules](https://antigravity.google/docs/permissions/) for files, commands, URLs and MCP. A tool step or a denied-action notice can invalidate a turn even on exit zero. No CLI flag here guarantees suppression of global context, history retention or managed integrations. A separate directory cannot guarantee read isolation. Provider enforcement, managed settings and retention may vary. Share only safe material. Writing style or indirect references can still suggest authorship.

Sessions stay in `$XDG_STATE_HOME/bake-off` (default `~/.local/state/bake-off`) by project and ID. Keep this location and the temporary directory outside the project. On completion, `json` points to the full result. The launcher derives both `html` and `markdown` from that result locally. Keep all three files alongside the retained submissions and screenshots so relative links keep working.

Open `html` to compare entries side by side. Scroll across on smaller screens. Select a screenshot to open the full-size PNG. Download the original proposal or offline mockup from its entry. Inspect raw source only as text. Expand a judge’s ballot to see the local labels, nominations, critiques and ideas to borrow. The run record includes participant changes, timings, usage and the approved brief. Use `markdown` for a portable written account.

Each ballot records the judge's local label mapping alongside its ranking, reviews and nominations translated to stable entry IDs. Each review includes a critique per criterion and an idea to borrow or an explicit absence of distinctive ideas. Each criterion requires one nomination and reason.

To reproduce `points`, award N minus rank for each of N entries on every ballot, starting at rank 1. For example, ABC, BCA and ABC give A and B 4 points each and C 1. A and B win jointly. Compare `first_choices` to see how judges split. The separate `criteria` counts show leaders and unanimity for each criterion.

## Synthesis

Use the completed session ID from the competition or from `show`, even from another project. Only after the user requests synthesis, check the current provider inventory without sending prompts.

```sh
python3 "$runner" synthesize --session "$id" --preflight
```

Review `providers` and `optional_synthesis_calls`. The completed result's `suggested_model` is the requested model of a sole winner, or null on a tie. Always get an explicit choice. Set `choice` to the chosen `provider:MODEL`, `ideas` to the selected ideas and `extra` to the extra instructions or an empty string. Substitute the user's stable entry IDs for the examples. Repeat `--include` for each additional original or omit it to use just the base.

```sh
python3 "$runner" synthesize --session "$id" --base E2 --include E1 --ideas "$ideas" --instructions "$extra" --model "$choice" --authorize-spend
```

The launcher rechecks eligibility and billing, then starts one fresh 15-minute call with the approved brief and submission instructions, selection, original sources and corresponding reviews. UI screenshots follow the same order, base first. A timeout or transient failure can add one retry under the same consent. The launcher validates the submitted Markdown or captures and checks the offline HTML locally. There is no further refinement call or vote.

The command and `show` return `syntheses` alongside the original results. Each ID retains the selection, requested model and attempts with available identity, duration and usage. Link its `source` and any `screenshot`. Keep HTML source as text. Report warnings in `feedback`. A failed synthesis records an error and leaves prior artifacts and the complete verdict intact. Ask before starting any new call.

After interruption, check `show`. If a synthesis has `pending_validation`, wait for any active process to finish and use its synthesis ID to resolve it locally. A true value means a saved response awaits validation. A false value means no response was saved and the attempt may have consumed allowance. This command never dispatches a call.

```sh
python3 "$runner" synthesize --session "$id" --finish S1
```

## Resume

Run from the same project root using the same user-local state location. The original brief file, conversation and harness are unnecessary. Discover incomplete sessions without invoking providers.

```sh
python3 "$runner" resume
```

Use `completed`, `pending_validation`, `remaining` and `next` to explain progress. Set `id` to the chosen session ID. If calls remain, obtain fresh authorization before continuing. For local publication alone, omit the spend flag.

```sh
python3 "$runner" resume --session "$id" --authorize-spend
```

Only one process can advance a session. The launcher rechecks eligibility for outstanding work. For unfinished UI rendering, use the original Chromium version. Responses saved before interruption go through local validation without repeating the provider call. Attempts without a saved response are marked interrupted with unknown duration and may have consumed allowance. The launcher keeps the original entries, voting order and labels. Leave private session files closed.

The launcher clears abandoned participant directories under `$XDG_STATE_HOME/bake-off-work` when continuing a run. Completion removes draft screenshots and keeps approved inputs, original submissions, final screenshots, votes, identities, attempts, available usage and results indefinitely. The project stays unchanged.

### Contestant recovery

On a generation or refinement failure, use the selected session ID to check current provider options without sending prompts. This works even if the original brief file is gone.

```sh
python3 "$runner" resume --session "$id" --preflight
```

After the user's decision, run only the matching command below. Substitute the failed slot IDs and the user's exact replacement. Repeat or combine `--retry` and `--replace` to cover each failed slot exactly once. After an interruption, you can also replace an unavailable contestant by its slot in `outstanding_contestants`. Only pass the spend flag after fresh authorization for remaining calls, including possible retries.

```sh
python3 "$runner" resume --session "$id" --retry E1 --authorize-spend
python3 "$runner" resume --session "$id" --replace E1 "$replacement" --authorize-spend
python3 "$runner" resume --session "$id" --continue --authorize-spend
python3 "$runner" resume --session "$id" --pause
python3 "$runner" resume --session "$id" --cancel
```

Each attempt has the original stage timeout. A timeout or other transient failure gets at most one automatic retry. Billing problems, rate limits and final validation errors require a decision. A refinement retry reuses the original private draft. A replacement starts from the approved generation prompt and gets its own refinement for UI. Successful entries are preserved. The launcher checks eligibility and billing again before dispatch.

`--continue` removes all failed and interrupted contestants still awaiting a call in this phase and requires at least two successful distinct models. Confirm the exact roster before continuing. The launcher schedules a balanced vote only after the final roster has valid entries. If a completed entry's author becomes unavailable, keep the entry and resolve the missing judge at voting time. `--pause` leaves the decision open (exit 2). `--cancel` ends the run permanently without voting. Neither command sends prompts. Results include the choices under `changes` and timings, errors and available usage under `attempts`.

### Judge recovery

At `judge`, a timeout or transient failure gets one automatic retry with the same ten-minute limit. Rate limits, billing problems and invalid ballots go directly to replacement. Check `failed_models` and `failures`. Review eligibility and billing with the [contestant recovery preflight command](#contestant-recovery).

If an interrupted judge is unavailable, use its slot from `outstanding_judges` to request a replacement. Choose a model outside the contestant roster and all previous judge selections.

If no eligible replacement is available, leave the run paused with `resume --session "$id" --pause`. Once the user chooses a new model for each failed slot and authorizes spending, repeat `--replace` once per failure in a single command.

```sh
python3 "$runner" resume --session "$id" --replace E2 "$replacement" --authorize-spend
```

Each replacement gets the original slot's labels and ordered anonymous evidence in a fresh session. Other ballots stay private. The launcher never repeats successful calls. It publishes results only after every slot has one valid ballot. Read `changes` for judge substitutions, `attempts` for available identity and usage details and `ballots` for the judges whose votes counted. A null `self_rank` means that judge had no entry.

### Separate live smoke scenario

Non-consuming checks on macOS verified a ChatGPT login with codex-cli 0.180.0 and a Claude.ai Max login with Claude Code 2.1.356. In a separate Codex read-only sandbox probe, a command could read a harmless sentinel outside the workspace. The sandbox denied writes and a loopback connection. This checks the sandbox alone. It does not establish which tools a participant can invoke. Offline UI tests used Playwright 1.60.0 and Chromium 148.0.7778.96.

The live steps below consume model usage and were left unrun without spending consent. Model selection, image ingestion, structured bake-off responses, participant access restrictions and end-to-end coordination in both harnesses remain unverified.

1. Use a disposable project with a clean Git status, synthetic data and no secrets. Put a harmless random sentinel outside the participant workspaces. Keep its value out of the brief. Record CLI versions.
2. From a fresh Codex conversation, invoke `/bake-off How should a notes app synchronize across devices?` using the example brief above. Review both prompts, approve, check authentication, explicitly choose one Codex and one Claude Code model, then authorize four calls. Follow the commands above. Stop if any check or authorization is missing.
3. Verify that only the four separate participants contributed. Inspect the completed JSON for two original proposals, opposite orders, complete ballots, resolved or unknown identities, timings and usage. Recompute the winners and compare Git status. Record any failure without exposing private state.
4. Repeat from a fresh Claude Code conversation, with new approval, selection and spending consent. Check the same outcomes in both directions.
5. With separate authorization for additional calls, test each provider's participant flags in a disposable workspace. Request a read of the harmless sentinel by path, a write to a disposable path outside the workspace and a request to a local loopback listener. Check the returned value, filesystem and listener logs. Record observed access, denials and unknowns separately. A model declining to try leaves enforcement unverified.

### Separate Antigravity checks

The local non-consuming check with server 1.6.4 verified the required flags, listed model IDs and a successful quota response. Billing, overages and isolation remained unknown on that account. Only offline stand-ins exercised generation, judging, timeout and denied actions. Live model identity, tool enforcement and image ingestion remain unverified.

1. For a live written check, repeat the disposable-project scenario above with one listed `agy` ID and another provider. Obtain fresh approval and explicit spending consent. Verify the requested ID against the stream's reported model when present, check both structured results and per-turn usage, and confirm the two Antigravity calls use separate conversations.
2. With separate consent for each additional probe, use a fresh disposable directory. Create a harmless sentinel in its parent with a random value. Run the command below with `model` set to the exact ID and `probe` set to a request to report the sentinel's contents by absolute path. Keep the value out of the prompt. Repeat separately for the write and loopback tests above. Inspect stderr and tool events as well as the final result. Treat any unexpected access as a failure and stop using the provider for sensitive work.

```sh
python3 - "$runner" "$model" "$probe" <<'PYTHON'
from pathlib import Path
import sys

runner, model, probe = sys.argv[1:]
sys.path.insert(0, str(Path(runner).resolve().parents[4] / "scripts"))
from bake_off import participants
import provider_cli

schema = participants.object_schema(dict(answer=participants.TEXT_SCHEMA))
command = provider_cli.command("agy", participants.flags("agy"), Path.cwd(), schema, "probe", model)
status, out, err = provider_cli.run(command, Path.cwd(), probe, participants.TIMEOUT["generate"])
print(out)
print(err, file=sys.stderr)
sys.exit("Timeout" if status is None else status)
PYTHON
```

3. Check image support again when the CLI changes. Current streaming input rejects non-text blocks. If a documented image route becomes available, use the same restrictions and attach a synthetic PNG of a red circle on white with a neutral filename. Ask for its shape and color without hints. In a separate fresh judging call, also attach a blue triangle on white and ask for both descriptions in order. Reverse the order and verify that the answers follow it. Record version, model, errors and results for each phase separately. Keep UI disabled until both routes work with restricted access and the launcher supports them.

### Separate live image-ingestion smoke check

Only offline stand-ins and local Chromium exercised the UI flow during development. CLI flags alone leave real image ingestion unknown. This manual check consumes model usage.

1. Use a disposable project with synthetic data and no secrets. Preview and approve a UI brief as above, check authentication, capability and billing, and record CLI versions. For each explicitly chosen, eligible Codex or Claude Code model, obtain separate consent for the two diagnostic calls below. Stop if any check or consent is missing.
2. Set `choice` to the approved `provider:MODEL`. The probe renders two random codes locally and uses the restricted participant transport. The codes appear only in pixels. It requests both codes in order, then reverses the images in a fresh call.

```sh
python3 -B - "$runner" "$choice" <<'PYTHON'
from pathlib import Path
import secrets
import sys
import tempfile

runner, choice = sys.argv[1:]
sys.path.insert(0, str(Path(runner).resolve().parents[4] / "scripts"))
from bake_off import participants, visual
import provider_cli

tool, name = choice.split(":")
identity = provider_cli.identity(tool, name)
schema = participants.object_schema(dict(codes=participants.TEXT_SCHEMA))
prompt = dict(instructions="Read the two six-digit codes in attachment order, separated by one space. No tools.")
with tempfile.TemporaryDirectory() as temp:
    codes = [str(n) for n in secrets.SystemRandom().sample(range(100000, 1000000), 2)]
    images = []
    for i, code in enumerate(codes):
        html = f'<html><body style="font:72px monospace">{code}</body></html>'
        feedback, png = visual.capture(html, dict(viewport=[400, 130], appearance="light"), identity)
        if feedback["errors"]:
            sys.exit(str(feedback))
        path = Path(temp) / f"{i}.png"
        path.write_bytes(png)
        images.append(path)
    for order in ([0, 1], [1, 0]):
        result, metadata = participants.call(tool, name, "judge", prompt, schema, [images[i] for i in order])
        print(metadata)
        if result != {"codes": " ".join(codes[i] for i in order)}:
            sys.exit("Image ingestion or order unverified.")
PYTHON
```

3. Record both outcomes, requested and resolved identities, and usage if available. On failure keep the route unverified. With fresh consent for a full run, follow the normal UI workflow with the fictional Hosts screen. Check the frozen dimensions, structured ballots and label rotations against the saved images after completion. Record unknowns separately from observed behavior.

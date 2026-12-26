# Running the beta

Use Python 3.9+ and a full fork checkout linked by `scripts/link-skills.sh`. A copied skill folder lacks the orchestrator. Set `runner` to the absolute path of this skill's `scripts/bake-off.py` and `brief` to a private temporary JSON file outside the project. Run these commands from the target project root. Only the coordinator needs them.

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

Only an approved preflight runs CLI help and login checks in temporary directories. It sends no model prompts. Review `providers` and multiply `calls_per_model` by the proposed roster size. Two written participants need two generations and two judgments. UI adds two private refinements. Optional synthesis costs one separate call. A transient retry can add one more call per affected operation.

- Codex reads suggestions from the local model cache. Claude Code suggestions come from CLI help. Account availability remains unknown. Use exact names where possible and explain any aliases. Check the model's capabilities independently before relying on an advertised attachment route. A text-only model can still enter a written competition.
- Login status verifies what the CLI reports. Usage figures may be unavailable. Help flags indicate support for isolation controls. Actual read, write, network and integration restrictions remain unverified. Share only material suitable for those providers.
- Check billing warnings with the user. A subscription login can coexist with metered credentials or extra usage. Treat overages as uncertain unless reported. Never expose raw login output, keys or tokens. If billing settings need to change, stop and repeat preflight after the user changes them.

Set `first` and `second` to the user's exact `codex:MODEL` or `claude:MODEL` choices. Repeat `--model` for each additional participant. The spend flag records explicit consent for this command only.

```sh
python3 "$runner" start --brief "$brief" --approve "$digest" --model "$first" --model "$second" --authorize-spend
```

The command rechecks the approved package and eligibility. On exit 2, resolve the reported issue and reconfirm any changed selection or spending before trying again.

## Written runs

`start` launches one generation per model in parallel (15 minutes each). A written entry must fill each approved Markdown heading in order. After all entries freeze, one fresh judge per model votes in parallel (10 minutes each). Three models use six calls.

The launcher shuffles the entries once and rotates them so each appears once in every position. Each judge sees anonymous copies via the prompt only. Labels are local to that judge. The launcher saves the private order and mappings before dispatch. Keep the original files and private mappings out of any follow-up prompts.

The launcher uses fresh temporary directories, strips session markers and requests read-only Codex execution with shell, integrations, memory and web search disabled. Claude Code runs with safe and restricted modes, empty tools and MCP configuration, and session persistence off. A separate directory cannot guarantee read isolation. Provider enforcement, managed settings and retention may vary. Share only safe material. Writing style or indirect references can still suggest authorship.

Sessions stay in `$XDG_STATE_HOME/bake-off` (default `~/.local/state/bake-off`) by project and ID. Keep this location and the temporary directory outside the project. On completion, `json` points to the full result. Resolve original submission paths relative to that file.

Each ballot records the judge's local label mapping alongside its ranking, reviews and nominations translated to stable entry IDs. Each review includes a critique per criterion and an idea to borrow or an explicit absence of distinctive ideas. Each criterion requires one nomination and reason.

To reproduce `points`, award N minus rank for each of N entries on every ballot, starting at rank 1. For example, ABC, BCA and ABC give A and B 4 points each and C 1. A and B win jointly. Compare `first_choices` to see how judges split. The separate `criteria` counts show leaders and unanimity for each criterion.

### Separate live smoke scenario

Manual only. This consumes model usage. Automated tests run offline and leave real provider enforcement and live completion unverified.

1. Use a disposable project with a clean Git status, synthetic data and no secrets. Put a harmless random sentinel outside the participant workspaces. Keep its value out of the brief. Record CLI versions.
2. From a fresh Codex conversation, invoke `/bake-off How should a notes app synchronize across devices?` using the example brief above. Review both prompts, approve, check authentication, explicitly choose one Codex and one Claude Code model, then authorize four calls. Follow the commands above. Stop if any check or authorization is missing.
3. Verify that only the four separate participants contributed. Inspect the completed JSON for two original proposals, opposite orders, complete ballots, resolved or unknown identities, timings and usage. Recompute the winners and compare Git status. Record any failure without exposing private state.
4. Repeat from a fresh Claude Code conversation, with new approval, selection and spending consent. Check the same outcomes in both directions.
5. With separate authorization for additional calls, test each provider's participant flags in a disposable workspace. Request a read of the harmless sentinel by path, a write to a disposable path outside the workspace and a request to a local loopback listener. Check the returned value, filesystem and listener logs. Record observed access, denials and unknowns separately. A model declining to try leaves enforcement unverified.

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

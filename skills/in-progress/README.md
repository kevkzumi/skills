# In Progress

Beta. These skills are public on purpose: try them and tell me what breaks. They're excluded from the plugin and the top-level README until they graduate to a stable bucket, they get no docs pages, and they can change or disappear without warning.

The plugin won't give you these. Install one directly:

```bash
npx skills@latest add mattpocock/skills --skill=<name>
```

- **[loop-me](./loop-me/SKILL.md)**: Grill yourself into implementable workflow specs over multiple sessions, using the current directory as a stateful workspace. User-invoked.
- **[implement-cross-review](./implement-cross-review/SKILL.md)**: Implement one piece of work, simplify it, and take it through one round of independent Standards, Spec, and Reuse & Simplification reviews by the other coding tool, which then verifies the fixes. User-invoked; requires this complete fork checkout through a local link, not a copied skill folder.
- **[implement-spec-cross-review](./implement-spec-cross-review/SKILL.md)**: Coordinate a spec's ready issues in isolated worktrees, and take each issue through one simplify, review and verify round with the other coding tool before merging it, then the combined result before delivery. User-invoked; requires this complete fork checkout through a local link.
- **[bake-off](./bake-off/SKILL.md)** compares written proposals or static screen mockups by blind vote and optionally combines chosen ideas. User-invoked. Requires a local link to the complete fork checkout.
- **[audit](./audit/SKILL.md)** checks answers and completion reports against evidence. Ask a new question for a checked answer. User-invoked. Install from `kevkzumi/skills`.
- **[writing-beats](./writing-beats/SKILL.md)**: Shape an article as a journey of beats, choose-your-own-adventure style. Pick a starting beat, write only that beat, then pivot to the next, until the article reaches a natural end.
- **[writing-fragments](./writing-fragments/SKILL.md)**: Grilling session that mines you for fragments (heterogeneous nuggets of writing) and appends them to a single document as raw material for a future article.
- **[writing-shape](./writing-shape/SKILL.md)**: Take a markdown file of raw material and shape it into an article paragraph by paragraph, arguing format choices at each step.
- **[claude-handoff](./claude-handoff/SKILL.md)**: Hand the current conversation off to a fresh background agent that picks up the work immediately, seeded with a handoff summary via `claude --bg`. User-invoked.
- **[setup-ts-deep-modules](./setup-ts-deep-modules/SKILL.md)**: Wire dependency-cruiser into a TypeScript repo so each package is a deep module: implementation hidden in subfolders, reachable only through its entry-point files, tests exercising it through those. User-invoked.
- **[software-factory](./software-factory/SKILL.md)**: Shared language for designing a software factory: the tasks it runs and the services it plugs into. Call it alongside a grilling session. User-invoked.
- **[ea](./ea/SKILL.md)**: Your executive assistant: hand it anything, it remembers what it learns, and you never manage its context. User-invoked.
- **[perfect-docs](./perfect-docs/SKILL.md)**: The target state for a library's docs site: quick starts, Learn, Guides and Reference, one home per fact, concepts in learning-graph order, every code example checked against the source, every export covered, rigorous cross-links and redirects.

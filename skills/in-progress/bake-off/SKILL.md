---
name: bake-off
description: Prepare a shared brief for independent static mockups or written proposals.
disable-model-invocation: true
---

# Bake-off

The user chooses the problem and the final direction. You coordinate, investigate and explain. Never submit or judge in this conversation. The same model may compete in a separate session. Start every participant and any subagent with a fresh context window.

Use the [local launcher](RUNNING.md) from the target project root in any compatible harness. This beta requires a local link to the complete fork checkout. Keep the brief and other temporary material outside the project.

## Prepare and approve

1. Take the user's own words after `/bake-off` as the objective. Infer UI for a single static screen, written for an architecture, API or other proposal. If the objective is missing, ask for it.
2. Read project instructions, glossary, relevant decisions, examples and constraints. Use the project's vocabulary. Investigate before asking about unresolved product decisions. Offer deeper clarification for an ambiguous question. If accepted, call the Skill tool with "grilling".
3. Draft one concrete question using the example in RUNNING.md. Agree on required capabilities, constraints, creative latitude and named evaluation criteria. Give every contestant the same instructions and freedom to explore alternatives.
   - For a web or native screen, agree on one viewport, appearance, screen state and fictional dataset. Require a self-contained static offline HTML/CSS document.
   - For written work, adapt the default Markdown headings to the question. Ask contestants to consider alternatives and critique their choice.
4. Curate the smallest useful context. Include only shareable excerpts, data, references and assets inline. Remove secrets, private paths and conversation history. Run `preflight` locally. Show the user the **complete returned brief and instructions**, including every excerpt, example, output requirement and criterion. Show inline assets for inspection. Explain exactly what external contestants and judges would receive.
5. Ask for explicit approval to share these inputs. Stop on refusal or missing information. After any change, repeat the preview and ask again. Only after approval pass that preview's digest to `preflight --approve`. Confirm that the result says `approved: true`. This step ends with the approved brief and makes no model calls.

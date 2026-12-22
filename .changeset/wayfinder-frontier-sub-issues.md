---
"mattpocock-skills": patch
---

`setup-matt-pocock-skills`' GitHub frontier query now reads the map's sub-issues through the API, instead of `gh issue list`, which can't scope to a map and stops at 30 issues ([#1490](https://github.com/mattpocock/skills/issues/1490)). For both sub-issues and task lists, it checks native dependencies and any blockers in the issue body before selecting work. Thanks to @mfroembgen.

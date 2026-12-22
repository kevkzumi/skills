# Reference

Reference describes what each public export does, for a reader who already understands the library. It is written by hand, as native pages of the docs site: it cross-links freely and takes whatever shape serves the reader. It is never generated from doc comments.

## Entries

Each public export has exactly one **entry**: a heading whose anchor is the export's name. An entry holds:

1. **The signature**, as a checked code block (see [`examples.md`](examples.md)). When the signature changes, the build fails until the entry is updated.
2. **What it does**: parameters, the return value, and the errors it raises.
3. **Links to Learn**: at least one, to the concept behind the export.

An entry describes. The why and the teaching live in Learn, behind a link.

Things with no export (configuration files, CLI flags, environment variables) get hand-written entries too. Each needs a coverage check against the place its options are defined.

## The coverage check

List public exports from the package's entry points using the compiler or module graph. List configuration options, CLI flags and environment variables from their respective definitions. Check each list against entries of the same type in both directions.

- Fail for a public item with a missing or duplicate entry.
- Fail for an entry with no matching item in its source, catching stale entries after renames and deletions.

"Public" means what the package exposes to its users, not every symbol in the source. The check reads the code's exports, never its comments.

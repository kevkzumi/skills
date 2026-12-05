# Standards

Check the change against the supplied engineering standards. Reuse & Simplification owns duplication, reuse and related simplification, including documented rules on those subjects. Cite the standards file and rule for every other documented breach, and identify the affected hunk.

Apply the remaining Fowler smell baseline (_Refactoring_, ch. 3) even when the repository documents no standards. For each possible smell, name it, quote the hunk, and explain the improvement. A documented standard takes precedence. Treat smells as judgement calls and skip checks already enforced by tooling.

- **Mysterious Name**. Rename a function, variable or type to reveal its purpose.
- **Feature Envy**. Move a method closer to the object whose data it mostly uses.
- **Data Clumps**. Consider a type for fields or parameters that consistently travel together.
- **Primitive Obsession**. Give a domain concept represented by a primitive its own type when that clarifies its rules.
- **Divergent Change**. Separate responsibilities when a module changes for unrelated reasons.
- **Message Chains**. Hide a navigation path that makes callers depend on an object's internal structure.
- **Refused Bequest**. Consider composition when a subclass ignores or overrides most of its inherited behavior.

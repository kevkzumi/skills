# Spec

Check the change for missing, partial, incorrect or unrequested behavior. Quote the relevant spec text for every finding and point to the code, tests or missing path that supports it. An explicit requirement to share a particular implementation belongs in this check too.

Report only gaps between this change and its requirements. A defect that predates the change belongs to its own issue. Back each finding with the code path or concrete scenario where the behavior is missing, wrong or unrequested. A clean report is valid.

For an issue review, use the issue's acceptance criteria and the parent spec as context. For an integrated feature review, check every parent requirement, including requirements omitted from the issue split. Trace main user flows across issue boundaries, checking that producers and consumers agree. Summarize the flows checked.

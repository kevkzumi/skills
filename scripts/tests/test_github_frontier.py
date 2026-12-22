"""Exercise the GitHub setup template's candidate query without a live tracker."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest


TEMPLATE = Path(__file__).resolve().parents[2] / "skills/engineering/setup-matt-pocock-skills/issue-tracker-github.md"


@unittest.skipUnless(shutil.which("jq"), "The GitHub query test requires jq")
class GitHubFrontierTests(unittest.TestCase):
    def test_open_unassigned_children_keep_native_and_body_blocker_evidence_in_map_order(self):
        query = re.search(r"/sub_issues --jq '([^']+)'", TEMPLATE.read_text()).group(1)
        child = {"state": "open", "assignees": [], "body": "", "title": "Decision"}
        children = [
            dict(child, number=7, body="Blocked by: #42", issue_dependencies_summary={"blocked_by": 0}),
            dict(child, number=2, state="closed"),
            dict(child, number=9, assignees=[{"login": "owner"}]),
            dict(child, number=5),
            dict(child, number=3, issue_dependencies_summary={"blocked_by": 1}),
        ]
        output = subprocess.check_output(["jq", "-c", query], text=True, input=json.dumps(children))
        candidates = [json.loads(line) for line in output.splitlines()]
        self.assertEqual(candidates, [
            {"number": 7, "title": "Decision", "blocked_by": 0, "body": "Blocked by: #42"},
            {"number": 5, "title": "Decision", "blocked_by": None, "body": ""},
            {"number": 3, "title": "Decision", "blocked_by": 1, "body": ""},
        ])

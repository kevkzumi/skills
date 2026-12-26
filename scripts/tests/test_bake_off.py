"""Exercise the linked beta from a separate project without live participants."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[2] / "skills/in-progress/bake-off"


class BakeOffTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        link = self.root / "bake-off"
        link.symlink_to(SKILL, target_is_directory=True)
        self.entry = link / "scripts/bake-off.py"
        self.env = dict(os.environ, PATH=str(self.root), HOME=str(self.root))
        self.brief = self.root / "brief.json"
        self.plan = dict(mode="written", objective="How should a notes app sync across devices?",
                         capabilities="Offline edits and conflict recovery", constraints="One server",
                         latitude="Choose storage and protocol", criteria=["Cost", "Resilience"],
                         context="Glossary excerpt: a note is a plain text document.",
                         sections=["Approach", "Conflict resolution", "Tradeoffs"])

    def cli(self, *args, expected=0):
        p = subprocess.run([sys.executable, self.entry, *args], cwd=self.project,
                           env=self.env, capture_output=True, text=True, timeout=90)
        self.assertEqual(p.returncode, expected, p.stdout + p.stderr)
        return json.loads(p.stdout)

    def preview(self, *args, expected=0):
        self.brief.write_text(json.dumps(self.plan))
        return self.cli("preflight", "--brief", self.brief, *args, expected=expected)

    def test_preview_exposes_only_curated_architecture_inputs_and_adapted_format(self):
        (self.project / "private.md").write_text("private note")
        preview = self.preview()
        self.assertFalse(preview["approved"])
        self.assertEqual(preview["brief"], self.plan)
        self.assertNotIn("private note", json.dumps(preview))
        self.assertIn("Markdown", preview["instructions"])
        self.assertIn("self-critique", preview["instructions"])
        self.assertIn("independently", preview["instructions"])

    def test_rejection_and_changes_to_shared_context_require_new_approval(self):
        for tool in ("codex", "claude", "agy"):
            cli = self.root / tool
            cli.write_text('#!/bin/sh\necho called > "$HOME/called"\n')
            cli.chmod(0o755)
        original = self.preview()
        self.assertIn("approval", self.preview("--approve", "declined", expected=2)["error"])
        self.plan["context"] += " Example: edit note 12 on two offline devices."
        self.assertIn("approval", self.preview("--approve", original["digest"], expected=2)["error"])
        self.assertFalse((self.root / "called").exists())
        revised = self.preview()
        self.assertFalse(revised["approved"])
        accepted = self.preview("--approve", revised["digest"])
        self.assertTrue(accepted["approved"])
        self.assertEqual(accepted["brief"], self.plan)
        self.assertEqual(accepted["instructions"], revised["instructions"])

    def test_incomplete_or_unexpected_material_cannot_be_approved(self):
        for field, value in [("mode", "video"), ("objective", " "), ("capabilities", []),
                             ("constraints", None), ("latitude", ""), ("context", ""),
                             ("criteria", ["Cost", "Cost"]), ("sections", []),
                             ("sections", ["Approach\nTechnical"]), ("private_notes", "secret")]:
            with self.subTest(field=field, value=value):
                self.brief.write_text(json.dumps({**self.plan, field: value}))
                result = self.cli("preflight", "--brief", self.brief, expected=2)
                self.assertIn(field, result["error"])
                self.assertNotIn("digest", result)

    def hosts(self):
        self.plan = dict(mode="ui", objective="Redesign the SSH Hosts screen",
                         capabilities="Find a host and open a session", constraints="One macOS window",
                         latitude="Choose hierarchy and navigation", criteria=["Density", "Clarity"],
                         context="Icon asset: data:image/svg+xml,%3Csvg%2F%3E",
                         state="Oak selected", appearance="dark", viewport=[1280, 800],
                         dataset=[{"host": "oak", "sessions": 2}, {"host": "pine", "sessions": 0}])

    def test_hosts_preview_binds_the_screen_state_and_sample_data_to_the_offline_format(self):
        self.hosts()
        preview = self.preview()
        self.assertEqual(preview["brief"], self.plan)
        self.assertIn("offline static HTML", preview["instructions"])
        self.assertIn("CSS", preview["instructions"])
        self.assertIn("independently", preview["instructions"])
        self.plan["dataset"][0]["sessions"] = 1
        self.assertIn("approval", self.preview("--approve", preview["digest"], expected=2)["error"])

    def test_hosts_requires_one_valid_viewport_appearance_state_and_dataset(self):
        self.hosts()
        for field, value in [("viewport", [[1280, 800], [320, 480]]), ("viewport", [True, 480]),
                             ("appearance", ["light", "dark"]), ("state", " "), ("dataset", None)]:
            with self.subTest(field=field, value=value):
                self.brief.write_text(json.dumps({**self.plan, field: value}))
                error = self.cli("preflight", "--brief", self.brief, expected=2)["error"]
                self.assertIn(field, error)

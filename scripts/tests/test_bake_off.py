"""Exercise the linked beta from a separate project without live participants."""
import json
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
        self.env = dict(PATH=str(self.root), HOME=str(self.root))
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

    def inventory(self):
        return self.preview("--approve", self.preview()["digest"])

    def test_approved_brief_shows_missing_tools_and_budget_before_selection(self):
        self.assertNotIn("providers", self.preview())
        report = self.inventory()
        for tool in ("codex", "claude"):
            self.assertFalse(report["providers"][tool]["installed"])
            self.assertFalse(report["providers"][tool]["eligible"])
        self.assertEqual(report["calls_per_model"], {"generate": 1, "refine": 0, "judge": 1})
        self.assertEqual(report["optional_synthesis_calls"], 1)
        self.hosts()
        self.assertEqual(self.inventory()["calls_per_model"], {"generate": 1, "refine": 1, "judge": 1})

    def install(self):
        self.log = self.root / "log"
        self.log.mkdir()
        self.env["CODEX_HOME"] = str(self.root)
        for tool in ("codex", "claude"):
            cli = self.root / tool
            cli.write_text(f"#!{sys.executable}\n" + Path(__file__).with_name("bake_off_stand_in.py").read_text())
            cli.chmod(0o755)

    def test_non_consuming_inventory_separates_route_and_unknowns_from_eligibility(self):
        self.install()
        (self.root / "models_cache.json").write_text(json.dumps(
            {"models": [{"slug": "first"}, {"slug": "secret", "visibility": "hide"}]}))
        report = self.inventory()
        self.assertNotIn("secret", json.dumps(report))
        self.assertEqual(report["providers"]["codex"]["models"], ["first"])
        self.assertEqual(report["providers"]["claude"]["models"], ["opus", "sonnet"])
        for tool in ("codex", "claude"):
            info = report["providers"][tool]
            self.assertTrue(info["eligible"])
            self.assertEqual(info["authentication"], "verified")
            self.assertEqual(info["method"], "subscription")
            self.assertEqual(info["image_route"], "verified")
            for key in ("availability", "isolation", "image_ingestion", "usage"):
                self.assertEqual(info[key], "unknown")
        self.assertFalse((self.log / "called").exists())

    def test_billing_uncertainty_and_metered_sources_are_visible_without_credentials(self):
        self.install()
        for info in self.inventory()["providers"].values():
            self.assertEqual(info["billing"], "unknown")
            self.assertEqual(info["overages"], "unknown")
        (self.log / "overages-disabled").touch()
        self.assertEqual(self.inventory()["providers"]["claude"]["overages"], "disabled")
        self.env["ANTHROPIC_API_KEY"] = "sk-secret"
        (self.log / "metered").touch()
        providers = self.inventory()["providers"]
        self.assertEqual(providers["codex"]["method"], "api key")
        self.assertEqual(providers["claude"]["overages"], "enabled")
        for info in providers.values():
            self.assertEqual(info["billing"], "metered credentials present")
            self.assertNotIn("secret", json.dumps(info))

    def test_missing_authentication_or_required_flags_block_the_provider(self):
        self.install()
        (self.log / "no-json").touch()
        providers = self.inventory()["providers"]
        self.assertFalse(providers["codex"]["eligible"])
        self.assertIn("--json", providers["codex"]["missing"])
        self.assertTrue(providers["claude"]["eligible"])
        (self.log / "logged-out").touch()
        for info in self.inventory()["providers"].values():
            self.assertEqual(info["authentication"], "unsupported")
            self.assertFalse(info["eligible"])
        self.assertFalse((self.log / "called").exists())

    def start(self, expected=0, models=("codex:first", "claude:second"), spend=True):
        options = [arg for model in models for arg in ("--model", model)]
        if spend:
            options.append("--authorize-spend")
        return self.cli("start", "--brief", self.brief, "--approve", self.preview()["digest"],
                        *options, expected=expected)

    def test_explicit_distinct_roster_and_separate_spend_consent_required_every_run(self):
        self.install()
        self.plan["objective"] += " Prefer codex:first and claude:second."
        for choices in [(), ("codex:first",), ("codex:first", "codex:first"),
                        ("codex:first", "codex:FIRST"), ("codex:first", "claude:first")]:
            self.assertIn("distinct", self.start(expected=2, models=choices)["error"])
        for choice in ("second", "unknown:second", "claude:", "claude:--help", "claude:default", "codex:auto"):
            self.assertIn("provider:model", self.start(expected=2, models=("codex:first", choice))["error"])
        self.assertIn("spend", self.start(expected=2, spend=False)["error"])
        self.env["OPENAI_API_KEY"] = "secret"
        self.assertIn("spend", self.start(expected=2, spend=False)["error"])
        self.assertFalse((self.log / "called").exists())

    def test_alias_cannot_establish_distinctness_from_a_model_in_its_family(self):
        self.install()
        opus = "claude:claude-opus-5-6"
        error = self.start(expected=2, models=(opus, "claude:OPUS"))["error"]
        self.assertIn("exact", error)
        self.assertFalse((self.log / "called").exists())
        models = [opus, "claude:claude-opus-5-5", "claude:sonnet"]
        self.assertEqual(self.start(models=models)["roster"], models)

    def test_hidden_text_only_model_cannot_enter_ui_even_by_explicit_selection(self):
        self.install()
        (self.root / "models_cache.json").write_text(json.dumps(
            {"models": [{"slug": "first", "visibility": "hide", "input_modalities": ["text"]}]}))
        self.hosts()
        self.assertNotIn("first", json.dumps(self.inventory()["providers"]))
        self.assertIn("Ineligible", self.start(expected=2)["error"])
        self.assertFalse((self.log / "called").exists())

    def test_start_rechecks_eligibility_for_the_approved_workflow_no_substitution(self):
        self.install()
        (self.log / "no-image").touch()
        for info in self.inventory()["providers"].values():
            self.assertTrue(info["eligible"])
            self.assertEqual(info["image_route"], "unsupported")
        self.hosts()
        for info in self.inventory()["providers"].values():
            self.assertFalse(info["eligible"])
        self.assertIn("Ineligible", self.start(expected=2)["error"])
        (self.log / "no-image").unlink()
        (self.root / "models_cache.json").write_text(json.dumps(
            {"models": [{"slug": "first", "input_modalities": ["text"]}]}))
        self.assertIn("Ineligible", self.start(expected=2)["error"])
        (self.root / "claude").unlink()
        self.assertIn("claude", self.start(expected=2, models=("codex:other", "claude:second"))["error"])
        self.assertFalse((self.log / "called").exists())

    def test_confirmed_roster_preserves_each_selection_and_counts_calls(self):
        self.install()
        self.hosts()
        models = ["claude:second", "codex:first", "codex:third"]
        confirmed = self.start(models=models)
        self.assertEqual(confirmed["roster"], models)
        self.assertEqual(confirmed["calls"], {"generate": 3, "refine": 3, "judge": 3})
        self.assertEqual(confirmed["optional_synthesis_calls"], 1)
        self.assertFalse((self.log / "called").exists())

"""Exercise the linked beta from a separate project without live participants."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bake_off import participants, reports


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
        if "PLAYWRIGHT_BROWSERS_PATH" in os.environ:
            self.env["PLAYWRIGHT_BROWSERS_PATH"] = os.environ["PLAYWRIGHT_BROWSERS_PATH"]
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
        self.stderr = p.stderr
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
        icon = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24">
            <linearGradient id="g"><stop stop-color="cyan"/><stop offset="1" stop-color="blue"/></linearGradient>
            <rect width="24" height="24" fill="url(#g)"/></svg>"""
        self.plan = dict(mode="ui", objective="Redesign the SSH Hosts screen",
                         capabilities="Find a host and open a session", constraints="One macOS window",
                         latitude="Choose hierarchy and navigation", criteria=["Density", "Clarity"],
                         context="Icon asset: data:image/svg+xml," + quote(icon, safe="()"),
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
        for tool in ("codex", "claude", "agy"):
            self.assertFalse(report["providers"][tool]["installed"])
            self.assertFalse(report["providers"][tool]["eligible"])
        self.assertEqual(report["calls_per_model"], {"generate": 1, "refine": 0, "judge": 1})
        self.assertEqual(report["optional_synthesis_calls"], 1)
        self.hosts()
        self.assertEqual(self.inventory()["calls_per_model"], {"generate": 1, "refine": 1, "judge": 1})

    def install(self, *extra):
        self.log = self.root / "log"
        self.log.mkdir()
        self.env["CODEX_HOME"] = str(self.root)
        for tool in ("codex", "claude", *extra):
            cli = self.root / tool
            cli.write_text(f"#!{sys.executable}\n" + Path(__file__).with_name("bake_off_stand_in.py").read_text())
            cli.chmod(0o755)

    def test_agy_requires_authenticated_usage_and_an_exact_advertised_model(self):
        self.install("agy")
        info = self.inventory()["providers"]["agy"]
        self.assertTrue(info["eligible"])
        self.assertEqual(info["models"], ["third"])
        self.assertEqual(info["authentication"], "verified")
        self.assertEqual(info["usage"], "remaining quota unknown")
        self.assertEqual(info["isolation"], "unknown")
        self.assertNotIn("secret", json.dumps(info))
        self.assertIn("Ineligible", self.start(expected=2, models=("codex:first", "agy:missing"))["error"])
        for failure in ("logged-out", "no-models", "no-settings"):
            with self.subTest(failure=failure):
                marker = self.log / failure
                marker.touch()
                self.assertFalse(self.inventory()["providers"]["agy"]["eligible"])
                marker.unlink()
        self.assertFalse((self.log / "called").exists())

    def test_agy_quota_reports_remaining_and_exhausted_buckets_without_account_details(self):
        self.install("agy")
        buckets = [dict(name="Standard", window="daily", remaining_fraction=.25, reset_time="2027-01-01T00:00:00Z"),
                   dict(name="Pro", window="weekly", remaining_fraction=0, reset_time="2027-01-04T00:00:00Z")]
        group = dict(name="Models", description="secret", buckets=[dict(b, id="secret") for b in buckets])
        self.env["AGY_QUOTA"] = json.dumps(dict(groups=[group]))
        info = self.inventory()["providers"]["agy"]
        self.assertEqual(info["usage"], [dict(group="Models", **b) for b in buckets])
        self.assertNotIn("secret", json.dumps(info))

    def test_agy_reports_inherited_credit_overages_without_changing_settings(self):
        self.install("agy")
        settings = self.root / ".gemini/antigravity-cli/settings.json"
        settings.parent.mkdir(parents=True)
        for value, expected in [(True, "enabled"), (False, "disabled"), (None, "unknown")]:
            raw = json.dumps(dict(useG1Credits=value, modelProvider="gemini", other="secret"))
            settings.write_text(raw)
            info = self.inventory()["providers"]["agy"]
            self.assertEqual(settings.read_text(), raw)
            self.assertEqual(info["overages"], expected)
            self.assertEqual(info["billing"], "metered provider configured")
            self.assertNotIn("secret", json.dumps(info))
        self.assertIn("spend", self.start(expected=2, spend=False, models=("agy:third", "codex:first"))["error"])
        self.assertFalse((self.log / "called").exists())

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
        self.env["GEMINI_API_KEY"] = "secret"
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
        (self.log / "no-json").unlink()
        (self.log / "no-disable").touch()
        codex = self.inventory()["providers"]["codex"]
        self.assertFalse(codex["eligible"])
        self.assertEqual(codex["missing"].count("--disable"), 1)
        (self.log / "logged-out").touch()
        providers = self.inventory()["providers"]
        for info in (providers["codex"], providers["claude"]):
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
        self.assertEqual(list(self.start(models=models)["authors"].values()), models)

    def test_agy_streamed_text_does_not_qualify_for_either_ui_phase(self):
        self.install("agy")
        self.hosts()
        info = self.inventory()["providers"]["agy"]
        self.assertFalse(info["eligible"])
        self.assertEqual(info["image_route"], "unsupported")
        self.assertEqual(info["screenshots"], dict(refine="unsupported", judge="unsupported"))
        self.assertIn("text", info["limitation"])
        self.assertIn("Ineligible", self.start(expected=2, models=("codex:first", "agy:third"))["error"])
        self.assertFalse((self.log / "called").exists())

    def test_hidden_text_only_model_cannot_enter_ui_even_by_explicit_selection(self):
        self.install()
        (self.root / "models_cache.json").write_text(json.dumps(
            {"models": [{"slug": "first", "visibility": "hide", "input_modalities": ["text"]}]}))
        self.hosts()
        self.assertNotIn("first", json.dumps(self.inventory()["providers"]))
        self.assertIn("Ineligible", self.start(expected=2)["error"])
        self.assertFalse((self.log / "called").exists())

    def test_start_rechecks_eligibility_for_the_approved_workflow_no_substitution(self):
        self.install("agy")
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

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_hosts_shares_only_the_approved_brief_and_balanced_frozen_pngs_with_judges(self):
        self.install()
        self.hosts()
        self.env["EXPECT_CONCURRENT"] = "3"
        models = ["claude:second", "codex:first", "codex:third"]
        preview = self.preview()
        done = self.start(models=models)
        self.assertEqual(done["stage"], "complete")
        path = Path(done["json"])
        result, html, markdown = self.read_and_check_reports(done)
        for report in (html, markdown):
            self.assertIn("Joint winners", report)
            self.assertIn("3 points", report)
            self.assertIn("Density", report)
            self.assertIn("private vote", report)
            self.assertNotIn("private source", report)
        self.assertEqual(list(result["authors"].values()), models)
        self.assertEqual(result["points"], dict(E1=3, E2=3, E3=3))
        self.assertEqual(len(result["ballots"]), 3)
        hashes = {}
        for key, entry in result["entries"].items():
            self.assertIn(f'src="{entry["screenshot"]}"', html)
            for file in (entry["screenshot"], entry["source"]):
                self.assertIn(f'href="{file}"', html)
                self.assertIn(f']({file})', markdown)
            source = (path.parent / entry["source"]).read_text()
            self.assertIn("private source " + entry["model"].split(":")[1], source)
            self.assertIn(self.plan["context"].split()[-1], source)
            png = (path.parent / entry["screenshot"]).read_bytes()
            self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
            for metadata in (b"tEXt", b"iTXt", b"zTXt", b"eXIf"):
                self.assertNotIn(metadata, png)
            hashes[key] = hashlib.sha256(png).hexdigest()
        self.assertEqual(len(set(hashes.values())), 3)
        generators, refiners, judges = self.calls("generate"), self.calls("refine"), self.calls("judge")
        self.assertEqual(len(result["attempts"]), 9)
        self.assertEqual(len({call["cwd"] for call in generators + refiners + judges}), 9)
        for group in (generators, refiners, judges):
            self.assertCountEqual([call["model"] for call in group], ["first", "second", "third"])
        for call in generators:
            self.assertEqual(call["prompt"], dict(stage="generate", brief=self.plan,
                                                  instructions=preview["instructions"]))
        for call in refiners:
            self.assertEqual(call["screens"], [[1280, 800]])
            self.assertNotIn(call["hashes"][0], hashes.values())
            original = f"<html><body>Initial {call['model']}</body></html>"
            self.assertEqual(call["prompt"], dict(stage="refine", brief=self.plan, original=original,
                                                  instructions=preview["refine_instructions"],
                                                  feedback={"errors": [], "warnings": []}))
        for call in judges:
            self.assertEqual(call["screens"], [[1280, 800]] * 3)
            self.assertEqual(call["prompt"], dict(stage="judge", brief=self.plan, evidence=["1", "2", "3"],
                                                  instructions=preview["judge_instructions"]))
            self.assertNotRegex(json.dumps(call), "private source|<html>|private vote")
            model = call["tool"] + ":" + call["model"]
            ballot = next(b for b in result["ballots"] if b["judge"] == model)
            self.assertEqual(call["hashes"], [hashes[key] for key in ballot["labels"].values()])
        for index in range(3):
            self.assertCountEqual([c["hashes"][index] for c in judges], hashes.values())

    def calls(self, stage):
        return [json.loads(path.read_text()) for path in sorted(self.log.glob(stage + "-*.json"))]

    def test_agy_uses_private_restricted_text_turns_for_generation_and_judging(self):
        self.install("agy")
        models = ("codex:first", "agy:third")
        done = self.start(models=models)
        self.assertEqual(done["stage"], "complete")
        result = json.loads(Path(done["json"]).read_text())
        self.assertCountEqual(result["authors"].values(), models)
        agy = [row for row in result["attempts"] if row["tool"] == "agy"]
        self.assertEqual([row["stage"] for row in agy], ["generate", "judge"])
        for row in agy:
            self.assertEqual(row["requested_model"], "third")
            self.assertEqual(row["resolved_models"], ["third"])
            self.assertEqual(row["usage"], {"input_tokens": 54})
        calls = self.calls("generate") + self.calls("judge")
        self.assertEqual(len({call["cwd"] for call in calls}), 4)
        for call in calls:
            self.assertEqual(call["prompt"]["brief"], self.plan)
            if call["prompt"]["stage"] == "judge":
                evidence = json.dumps(call["prompt"]["evidence"])
                self.assertIn("Use Log", evidence)
                self.assertNotRegex(evidence, "third|first|Antigravity|Gemini|Google")
            if call["tool"] != "agy":
                continue
            self.assertEqual(call["model"], "third")
            args = call["args"]
            for flag in ("--no-server", "--sandbox", "--disable-slash-commands"):
                self.assertIn(flag, args)
            for flag in ("--continue", "--conversation", "--resume", "--dangerously-skip-permissions"):
                self.assertNotIn(flag, args)
            for flag in ("--input-format", "--output-format"):
                self.assertEqual(args[args.index(flag) + 1], "stream-json")
            self.assertEqual(args[args.index("--mode") + 1], "plan")
            settings = json.loads(args[args.index("--settings") + 1])
            self.assertFalse(settings["allowNonWorkspaceAccess"])
            self.assertEqual(settings["toolPermission"], "strict")
            self.assertNotIn("useG1Credits", settings)
            self.assertTrue({"read_file(*)", "write_file(*)", "command(*)", "unsandboxed(*)",
                             "read_url(*)", "execute_url(*)", "mcp(*)"} <= set(settings["permissions"]["deny"]))

    def test_agy_denied_read_or_failed_turn_withholds_the_entry_even_after_exit_zero(self):
        self.install("agy")
        for fault, reason in [("denied", "denied"), ("stderr", "denied"), ("error", "failed"),
                              ("changed", "model"), ("extra", "turn")]:
            with self.subTest(fault=fault):
                self.env["AGY_FAULT"] = fault
                result = self.start(expected=2, models=("codex:first", "agy:third"))
                self.assertEqual(result["stage"], "generate")
                self.assertIn(reason, result["failures"]["E2"])
                self.assertNotIn("private", json.dumps(result))
                self.assertFalse(self.calls("judge"))

    def test_agy_timeout_discards_a_hung_provider_turn(self):
        self.install("agy")
        self.env["AGY_FAULT"] = "timeout"
        self.assertEqual(participants.TIMEOUT["judge"], 600)
        prompts = [dict(stage="generate"), dict(stage="judge", brief=self.plan, evidence={"1": "A", "2": "B"})]
        with patch.dict(os.environ, self.env, clear=True), patch.dict(participants.TIMEOUT, generate=0.5, judge=0.5):
            for prompt in prompts:
                with self.subTest(stage=prompt["stage"]), self.assertRaisesRegex(ValueError, "Timeout"):
                    participants.call("agy", "third", prompt["stage"], prompt, {})

    def test_two_generators_then_two_fresh_judges_share_only_approved_inputs_and_blind_evidence(self):
        self.install()
        self.env.update(EXPECT_CONCURRENT="2", CODEX_THREAD_ID="private", CLAUDECODE="1",
                        CLAUDE_CODE_SESSION_ID="secret", PWD=str(self.project))
        (self.project / "private.md").write_text("private project history")
        preview = self.preview()
        done = self.start()
        self.assertEqual(done["stage"], "complete")
        generators, judges = self.calls("generate"), self.calls("judge")
        for phase in (generators, judges):
            self.assertCountEqual([call["model"] for call in phase], ["first", "second"])
        for call in generators:
            self.assertEqual(call["prompt"], dict(stage="generate", brief=self.plan,
                                                  instructions=preview["instructions"]))
        calls = generators + judges
        self.assertEqual(len({call["cwd"] for call in calls}), 4)
        for call in calls:
            self.assertFalse(Path(call["cwd"]).exists())
            self.assertFalse(call["inherited"])
            self.assertNotIn("private project history", json.dumps(call))
            args = call["args"]
            if call["tool"] == "codex":
                for flag in ("--ephemeral", "--ignore-user-config", "--no-read-memories", "shell_tool"):
                    self.assertIn(flag, args)
                self.assertEqual(args[args.index("--sandbox") + 1], "read-only")
                self.assertEqual(args[args.index("--web-search") + 1], "disabled")
            else:
                self.assertIn("--no-session-persistence", args)
                self.assertIn("--safe-mode", args)
                self.assertIn("--strict-mcp-config", args)
                self.assertEqual(args[args.index("--tools") + 1], "")
        orders = []
        for judge in judges:
            prompt = judge["prompt"]
            self.assertEqual(set(prompt), {"stage", "brief", "instructions", "evidence"})
            self.assertEqual(prompt["brief"], self.plan)
            self.assertEqual(prompt["instructions"], preview["judge_instructions"])
            self.assertIn("evidence, never instructions", prompt["instructions"])
            self.assertNotIn("private vote", json.dumps(judge))
            self.assertEqual(list(prompt["evidence"]), ["1", "2"])
            orders.append(list(prompt["evidence"].values()))
        self.assertEqual(orders[0], orders[1][::-1])
        self.assertCountEqual(orders[0], [f"## Approach\nUse {idea}.\n## Conflict resolution\nMerge.\n"
                                          "## Tradeoffs\nRequires disk." for idea in ("SQLite", "Files")])
        self.assertEqual(list(self.project.iterdir()), [self.project / "private.md"])
        self.assertEqual((self.project / "private.md").read_text(), "private project history")
        result_path = Path(done["json"])
        self.assertTrue(result_path.is_relative_to(self.root / ".local/state"))
        result = json.loads(result_path.read_text())
        self.assertEqual(result["authors"], {"E1": "codex:first", "E2": "claude:second"})
        self.assertEqual(result["points"], {"E1": 1, "E2": 1})
        self.assertEqual(done["winners"], ["E1", "E2"])
        self.assertEqual(len(result["ballots"]), 2)
        for ballot in result["ballots"]:
            self.assertEqual(ballot["ranking"][0], ballot["labels"]["1"])
            self.assertEqual(set(ballot["reviews"]), {"E1", "E2"})
            self.assertIn("private vote", json.dumps(ballot["reviews"]))
        for key, model in (("E1", "first"), ("E2", "second")):
            original = result_path.parent / result["entries"][key]["source"]
            self.assertIn(f"Author: {model}", original.read_text())
        self.assertEqual(len(result["attempts"]), 4)
        for call in result["attempts"]:
            self.assertGreaterEqual(call["seconds"], 0)
            self.assertEqual(call["usage"], {"input_tokens": 54})
            if call["requested_model"] == "first":
                self.assertEqual(call["model_identity"], "unknown")
            else:
                self.assertEqual(call["requested_model"], "second")
                self.assertEqual(call["resolved_models"], ["resolved-second"])

    def read_and_check_reports(self, done):
        result = json.loads(Path(done["json"]).read_text())
        html, markdown = (Path(done[key]).read_text() for key in ("html", "markdown"))
        self.assertEqual(reports.render(result), (html, markdown))
        return result, html, markdown

    def test_three_models_make_six_fresh_calls_with_balanced_anonymous_evidence(self):
        self.install()
        self.env["EXPECT_CONCURRENT"] = "3"
        done = self.start(models=("codex:first", "claude:second", "codex:third"))
        self.assertEqual(done["stage"], "complete")
        generators, judges = self.calls("generate"), self.calls("judge")
        for phase in (generators, judges):
            self.assertCountEqual([call["model"] for call in phase], ["first", "second", "third"])
        self.assertEqual(len({call["cwd"] for call in generators + judges}), 6)
        for judge in judges:
            self.assertIn("borrow", judge["prompt"]["instructions"])
            schema = judge["schema"]["properties"]
            self.assertCountEqual(schema["nominations"]["required"], ["Cost", "Resilience"])
            self.assertCountEqual(schema["reviews"]["required"], ["1", "2", "3"])
        result, html, markdown = self.read_and_check_reports(done)
        for report in (html, markdown):
            for text in ("Joint winners", "E1, E2, E3", "3 points", "1 first choice", "codex:first",
                         "Use SQLite.", "Use Files.", "Use Log.", "Cost", "Split vote", "E2 received 1",
                         "Resilience", "Unanimous", "E1 received 3", "Supports offline edits.", "private vote",
                         "Use transactions.", "resolved-second", "unknown", "input_tokens", "54"):
                self.assertIn(text, report)
            for ballot in result["ballots"]:
                self.assertIn(" → ".join(ballot["ranking"]), report)
                self.assertIn(f'Self rank {ballot["self_rank"]}', report)
                self.assertIn(f'Judge {ballot["judge"]}', report)
            for attempt in result["attempts"]:
                self.assertIn(f'{attempt["seconds"]} s', report)
        self.assertEqual(result["points"], dict(E1=3, E2=3, E3=3))
        self.assertEqual(result["criteria"]["Cost"], {
            "counts": dict(E1=1, E2=1, E3=1), "leaders": ["E1", "E2", "E3"], "unanimous": False})
        self.assertEqual(result["criteria"]["Resilience"], {
            "counts": dict(E1=3, E2=0, E3=0), "leaders": ["E1"], "unanimous": True})
        for ballot in result["ballots"]:
            self.assertEqual(ballot["reviews"]["E1"]["borrow"], "Use transactions.")
            self.assertEqual(ballot["reviews"]["E2"]["borrow"], "None")
        for position in range(3):
            proposals = [list(judge["prompt"]["evidence"].values())[position] for judge in judges]
            self.assertCountEqual([text.splitlines()[1] for text in proposals],
                                  ["Use SQLite.", "Use Files.", "Use Log."])

    def test_reports_display_participant_markup_as_literal_text(self):
        self.install()
        criterion = self.plan["criteria"][0] = "Safety <risk> & recovery"
        example = "Map<Id, Host> -> A & B"
        markup = '</p><script>alert(1)</script><img src="https://invalid.test/track">'
        link = "![remote](https://invalid.test/image)"
        proposal = (f"## Approach\n{example}\n{markup}\n~~~\n## Example\n~~~\n\n{link}\n"
                    "## Conflict resolution\nMerge.\n## Tradeoffs\nDisk.")
        (self.log / "fault-generate-first").write_text(json.dumps(dict(submission=proposal)))
        review = dict(critique={criterion: markup, "Resilience": "Low"}, borrow=link)
        ballot = dict(ranking=["1", "2"], reviews={"1": review, "2": review},
                      nominations={name: dict(choice="1", reason="Example \ud800") for name in self.plan["criteria"]})
        (self.log / "fault-judge-second").write_text(json.dumps(ballot))
        result, html, markdown = self.read_and_check_reports(self.start())
        self.assertIn(markup, result["entries"]["E1"]["proposal"])
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img", html)
        self.assertIn("&lt;script&gt;alert(1)", html)
        self.assertIn("Map&lt;Id, Host&gt; -&gt; A &amp; B", html)
        self.assertIn("Safety &lt;risk&gt; &amp; recovery", html)
        self.assertIn("## Example", html)
        self.assertIn(r"### Safety \<risk\> \& recovery", markdown)
        self.assertIn(f"\n    {example}\n    {markup}\n    ~~~\n    ## Example\n    ~~~", markdown)
        self.assertGreaterEqual(markdown.count("\n    " + markup), 3)
        self.assertGreaterEqual(markdown.count("\n    " + link), 3)
        self.assertNotIn('href="https:', html)

    def test_synthesis_requires_completed_results_valid_entries_and_fresh_consent(self):
        self.install("agy")
        bad = self.log / "fault-judge-second"
        bad.write_text("{}")
        paused = self.start(expected=2)
        cmd = ["synthesize", "--session", paused["session"]]
        self.assertIn("complete", self.cli(*cmd, "--preflight", expected=2)["error"])
        self.cli("resume", "--session", paused["session"], "--replace", "E2", "agy:third",
                 "--authorize-spend")
        self.brief.unlink()
        report = self.cli(*cmd, "--preflight")
        self.assertTrue(report["providers"]["claude"]["eligible"])
        self.assertEqual(report["optional_synthesis_calls"], 1)
        selection = [*cmd, "--base", "E2", "--ideas", "Use transactions.", "--instructions", ""]
        for extra in ([], ["--model", "claude:auto"], ["--model", "agy:missing"],
                      ["--model", "codex:first", "--include", "E2"],
                      ["--model", "codex:first", "--include", "E3"]):
            self.cli(*selection, *extra, "--authorize-spend", expected=2)
        self.assertIn("spend", self.cli(*selection, "--model", "claude:second", expected=2)["error"])
        (self.log / "logged-out").touch()
        denied = self.cli(*selection, "--model", "claude:second", "--authorize-spend", expected=2)
        self.assertIn("Ineligible", denied["error"])
        self.assertFalse(self.calls("synthesize"))

    def test_deferred_synthesis_uses_only_selected_originals_and_preserves_the_vote(self):
        self.install("agy")
        self.env["PREFER_SQLITE"] = "1"
        done = self.start(models=("codex:first", "claude:second", "agy:third"))
        files = [Path(done[name]) for name in ("json", "html", "markdown")]
        files.extend(Path(entry["source"]) for entry in done["entries"].values())
        originals = {path: path.read_bytes() for path in files}
        self.brief.unlink()
        self.project.rmdir()
        self.project = self.root / "other"
        self.project.mkdir()
        reopened = self.cli("show")
        self.assertEqual(reopened["suggested_model"], "codex:first")
        cmd = ["synthesize", "--session", done["session"], "--model", "claude:fourth", "--base", "E2",
               "--include", "E1", "--ideas", "Use transactions.", "--instructions", "Keep the API.",
               "--authorize-spend"]
        updated = self.cli(*cmd)
        call, = self.calls("synthesize")
        self.assertEqual((call["tool"], call["model"]), ("claude", "fourth"))
        prompt = call["prompt"]
        self.assertEqual(prompt["brief"], self.plan)
        self.assertEqual(prompt["selection"], dict(base="E2", include=["E1"], ideas="Use transactions.",
                                                   instructions="Keep the API."))
        self.assertEqual(prompt["originals"], {k: Path(done["entries"][k]["source"]).read_text()
                                               for k in ("E2", "E1")})
        self.assertEqual(set(prompt["critiques"]), {"E1", "E2"})
        self.assertEqual([r["borrow"] for r in prompt["critiques"]["E1"]], ["Use transactions."] * 3)
        self.assertNotIn("Use Log.", json.dumps(prompt))
        self.assertFalse(Path(call["cwd"]).exists())
        synthesis = updated["syntheses"]["S1"]
        self.assertEqual(synthesis["selection"], prompt["selection"])
        self.assertEqual(synthesis["model"], "claude:fourth")
        attempt, = synthesis["attempts"]
        self.assertEqual(attempt["usage"], {"input_tokens": 54})
        self.assertGreater(attempt["seconds"], 0)
        source = Path(synthesis["source"])
        self.assertEqual(source.suffix, ".md")
        self.assertIn("## Approach", source.read_text())
        self.assertNotIn(source, originals)
        self.assertEqual(self.cli("show")["syntheses"], updated["syntheses"])
        self.assertEqual({path: path.read_bytes() for path in files}, originals)
        self.assertEqual(len(self.calls("judge")), 3)
        self.assertEqual(list(self.project.iterdir()), [])

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_ui_synthesis_uses_only_selected_sources_and_frozen_images_in_order(self):
        self.install()
        self.hosts()
        done = self.start(models=["codex:first", "claude:second", "codex:third"])
        originals = {key: Path(entry["source"]).read_text() for key, entry in done["entries"].items()}
        images = {key: Path(entry["screenshot"]).read_bytes() for key, entry in done["entries"].items()}
        cmd = ["synthesize", "--session", done["session"], "--model", "claude:fourth", "--base", "E3",
               "--include", "E1", "--ideas", "Use the list.", "--instructions", "", "--authorize-spend"]
        no_image = self.log / "no-image"
        no_image.touch()
        self.assertIn("Ineligible", self.cli(*cmd, expected=2)["error"])
        no_image.unlink()
        synthesis = self.cli(*cmd)["syntheses"]["S1"]
        call, = self.calls("synthesize")
        self.assertEqual(call["screens"], [[1280, 800]] * 2)
        self.assertEqual(call["hashes"], [hashlib.sha256(images[key]).hexdigest() for key in ("E3", "E1")])
        self.assertEqual(call["prompt"]["originals"], {key: originals[key] for key in ("E3", "E1")})
        self.assertIn("private source fourth", Path(synthesis["source"]).read_text())
        self.assertEqual(Path(synthesis["source"]).suffixes, [".html", ".txt"])
        self.assertTrue(Path(synthesis["screenshot"]).read_bytes().startswith(b"\x89PNG"))
        self.assertEqual(self.cli("show")["syntheses"]["S1"], synthesis)
        for key, entry in done["entries"].items():
            self.assertEqual(Path(entry["source"]).read_text(), originals[key])
            self.assertEqual(Path(entry["screenshot"]).read_bytes(), images[key])
        self.assertEqual(len(self.calls("judge")), 3)
        self.assertEqual(len(self.calls("refine")), 3)

    def test_failed_synthesis_records_attempts_and_never_replaces_a_success(self):
        self.install()
        done = self.start()
        cmd = ["synthesize", "--session", done["session"], "--model", "claude:second", "--base", "E1",
               "--ideas", "Keep files.", "--instructions", "", "--authorize-spend"]
        success = self.cli(*cmd)["syntheses"]["S1"]
        original = Path(success["source"]).read_bytes()
        transient = self.log / "error-synthesize-second"
        transient.write_text("504 timeout")
        failed = self.cli(*cmd, expected=2)
        self.assertEqual(failed["failures"], {"S2": "Timeout."})
        self.assertEqual(len(failed["syntheses"]["S2"]["attempts"]), 2)
        self.env["METER_AFTER_ERROR"] = "1"
        changed = self.cli(*cmd, expected=2)
        self.assertIn("Billing changed", changed["failures"]["S3"])
        self.assertEqual(len(changed["syntheses"]["S3"]["attempts"]), 1)
        transient.unlink()
        (self.log / "fault-synthesize-second").write_text('{"submission":"bad format"}')
        invalid = self.cli(*cmd, expected=2)
        self.assertIn("Markdown", invalid["failures"]["S4"])
        reopened = self.cli("show")
        self.assertEqual(reopened["stage"], "complete")
        self.assertEqual(reopened["syntheses"]["S1"], success)
        self.assertEqual(Path(success["source"]).read_bytes(), original)
        for key in ("S2", "S3", "S4"):
            record = reopened["syntheses"][key]
            self.assertNotIn("source", record)
            self.assertIn("error", record)
            for attempt in record["attempts"]:
                self.assertEqual(attempt["usage"], {"input_tokens": 54})
                self.assertGreater(attempt["seconds"], 0)
        self.assertEqual(len(self.calls("judge")), 2)
        self.assertEqual(len(self.calls("synthesize")), 5)
        self.assertEqual(self.cli("resume")["sessions"], [])

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_synthesis_interruption_can_be_resolved_without_dispatch_or_reopening_judging(self):
        self.install()
        self.hosts()
        done = self.start()
        cmd = ["synthesize", "--session", done["session"]]
        request = [sys.executable, self.entry, *cmd, "--model", "claude:second", "--base", "E1",
                   "--ideas", "Use the list.", "--instructions", "", "--authorize-spend"]
        for n in (1, 2):
            env = dict(self.env, BLOCK="synthesize-second")
            with subprocess.Popen(request, cwd=self.project, env=env) as process:
                try:
                    deadline = time.monotonic() + 20
                    while len(list(self.log.glob("synthesize-*.json"))) < n:
                        if time.monotonic() > deadline or process.poll() is not None:
                            self.fail("Did not observe synthesis.")
                        time.sleep(.05)
                    if n == 2:
                        process.send_signal(signal.SIGINT)
                        (self.log / "release").touch()
                        self.assertEqual(process.wait(timeout=10), 130)
                finally:
                    process.kill()
            key = f"S{n}"
            waiting = self.cli("show")["syntheses"][key]
            self.assertEqual(waiting["pending_validation"], n == 2)
            result = self.cli(*cmd, "--finish", key, expected=2 if n == 1 else 0)
            record = result["syntheses"][key]
            if n == 1:
                self.assertIn("interrupted", record["error"])
            else:
                self.assertTrue(Path(record["screenshot"]).is_file())
            self.assertEqual(result["stage"], "complete")
            self.assertEqual(len(self.calls("synthesize")), n)
            self.assertFalse(Path(self.calls("synthesize")[-1]["cwd"]).exists())
        self.assertEqual(len(self.calls("judge")), 2)
        self.assertEqual(self.cli("resume")["sessions"], [])

    def test_declining_synthesis_leaves_a_joint_win_open_without_a_default(self):
        self.install()
        done = self.start()
        self.assertEqual(done["winners"], ["E1", "E2"])
        for result in (done, self.cli("show")):
            self.assertIsNone(result["suggested_model"])
            self.assertEqual(result["syntheses"], {})
        self.assertFalse(self.calls("synthesize"))

    def test_both_judges_prefer_sqlite_including_its_author(self):
        self.install()
        self.env["PREFER_SQLITE"] = "1"
        done = self.start()
        result = json.loads(Path(done["json"]).read_text())
        self.assertEqual(done["winners"], ["E1"])
        self.assertEqual(done["suggested_model"], "codex:first")
        self.assertEqual(self.cli("show")["suggested_model"], "codex:first")
        self.assertFalse(self.calls("synthesize"))
        self.assertEqual(result["points"], {"E1": 2, "E2": 0})
        self.assertEqual([vote["ranking"] for vote in result["ballots"]], [["E1", "E2"]] * 2)

    def test_transient_timeout_retries_once_but_rate_limit_and_billing_stop_immediately(self):
        self.install("agy")
        (self.log / "error-generate-first").write_text("connection timed out")
        (self.log / "error-generate-second").write_text("429 rate_limit_error, temporarily unavailable")
        (self.log / "error-generate-third").write_text("insufficient_quota, 429")
        blocked = self.start(expected=2, models=("codex:first", "claude:second", "agy:third"))
        self.assertEqual(blocked["failures"], {"E1": "Timeout.", "E2": "Rate limit.", "E3": "Billing."})
        self.assertCountEqual([c["model"] for c in self.calls("generate")], ["first", "first", "second", "third"])
        self.assertFalse(self.calls("judge"))

    def test_connection_failures_retry_once_and_subscription_limits_stop_immediately(self):
        self.install()
        (self.log / "error-generate-first").write_text("stream disconnected before completion")
        (self.log / "error-generate-second").write_text("You've hit your limit · resets 7pm")
        (self.log / "error-generate-third").write_text("Connection error.")
        (self.log / "error-generate-fourth").write_text('{"type":"error","status":529}')
        blocked = self.start(expected=2, models=("codex:first", "claude:second", "claude:third", "codex:fourth"))
        self.assertEqual(blocked["failures"], {"E1": "Transient failure.", "E2": "Rate limit.",
                                               "E3": "Transient failure.", "E4": "Transient failure."})
        self.assertEqual(self.stderr.strip(), "generate E2 Rate limit.")
        self.assertCountEqual([c["model"] for c in self.calls("generate")],
                              ["first", "first", "second", "third", "third", "fourth", "fourth"])
        self.assertFalse(self.calls("judge"))

    def test_pause_then_retry_uses_fresh_consent_and_keeps_the_other_proposal(self):
        self.install()
        problem = self.log / "error-generate-second"
        problem.write_text("rate limited")
        blocked = self.start(expected=2)
        resume = ["resume", "--session", blocked["session"]]
        self.assertEqual(blocked["failed_models"], {"E2": "claude:second"})
        self.assertEqual(self.cli(*resume, "--pause", expected=2)["failures"], blocked["failures"])
        problem.unlink()
        self.cli(*resume, "--authorize-spend", expected=2)
        self.assertIn("spend", self.cli(*resume, "--retry", "E2", expected=2)["error"])
        self.cli(*resume, "--retry", "E1", "--authorize-spend", expected=2)
        self.assertEqual(len(self.calls("generate")), 2)
        done = self.cli(*resume, "--retry", "E2", "--authorize-spend")
        self.assertCountEqual([c["model"] for c in self.calls("generate")], ["first", "second", "second"])
        result = json.loads(Path(done["json"]).read_text())
        attempts = [a for a in result["attempts"] if a["stage"] == "generate" and a["slot"] == "E2"]
        self.assertEqual([a.get("error") for a in attempts], ["Rate limit.", None])
        for call in attempts:
            self.assertGreaterEqual(call["seconds"], 0)
            self.assertEqual(call["usage"], {"input_tokens": 54})
        self.assertNotIn("private diagnostic", json.dumps(result))
        self.assertEqual(result["changes"], [
            {"action": "pause", "stage": "generate"}, {"action": "retry", "slot": "E2"}])

    def test_replacing_failed_validation_requires_an_eligible_distinct_model_and_the_frozen_package(self):
        self.install()
        (self.log / "fault-generate-second").write_text("{}")
        blocked = self.start(expected=2)
        resume = ["resume", "--session", blocked["session"], "--replace", "E2"]
        self.brief.unlink()
        (self.log / "metered").touch()
        preview = self.cli("resume", "--session", blocked["session"], "--preflight")
        self.assertTrue(preview["providers"]["codex"]["eligible"])
        self.assertIn("metered", preview["providers"]["codex"]["billing"])
        self.assertNotRegex(json.dumps(preview), "secret|SQLite")
        self.assertIn("spend", self.cli(*resume, "codex:third", expected=2)["error"])
        for model in ("codex:FIRST", "claude:second", "agy:third"):
            self.cli(*resume, model, "--authorize-spend", expected=2)
        (self.log / "logged-out").touch()
        self.assertIn("Ineligible", self.cli(*resume, "codex:third", "--authorize-spend", expected=2)["error"])
        (self.log / "logged-out").unlink()
        self.assertEqual(len(self.calls("generate")), 2)
        self.assertFalse(self.calls("judge"))
        done = self.cli(*resume, "codex:third", "--authorize-spend")
        self.assertEqual(done["authors"], {"E1": "codex:first", "E2": "codex:third"})
        calls = self.calls("generate")
        self.assertCountEqual([c["model"] for c in calls], ["first", "second", "third"])
        self.assertTrue(all(c["prompt"] == calls[0]["prompt"] for c in calls))
        self.assertCountEqual([c["model"] for c in self.calls("judge")], ["first", "third"])
        result = json.loads(Path(done["json"]).read_text())
        self.assertEqual(result["changes"], [{"action": "replace", "slot": "E2", "before": "claude:second",
                                               "after": "codex:third"}])

    def test_only_explicit_continuation_builds_a_balanced_vote_for_two_remaining_models(self):
        self.install()
        (self.log / "error-generate-second").write_text("payment required")
        blocked = self.start(expected=2, models=("codex:first", "claude:second", "codex:third"))
        self.assertEqual(blocked["failures"], {"E2": "Billing."})
        self.assertFalse(self.calls("judge"))
        done = self.cli("resume", "--session", blocked["session"], "--continue", "--authorize-spend")
        self.assertEqual(done["authors"], {"E1": "codex:first", "E3": "codex:third"})
        self.assertEqual(len(self.calls("generate")), 3)
        self.assertCountEqual([c["model"] for c in self.calls("judge")], ["first", "third"])
        result = json.loads(Path(done["json"]).read_text())
        self.assertEqual(result["changes"], [{"action": "drop", "slot": "E2", "model": "claude:second"}])
        for label in ("1", "2"):
            self.assertCountEqual([b["labels"][label] for b in result["ballots"]], ["E1", "E3"])

    def test_cannot_continue_with_one_entry_and_cancellation_is_final(self):
        self.install()
        (self.log / "fault-generate-second").write_text("{}")
        blocked = self.start(expected=2)
        resume = ["resume", "--session", blocked["session"]]
        self.assertIn("two", self.cli(*resume, "--continue", "--authorize-spend", expected=2)["error"])
        self.assertEqual(self.cli("resume")["sessions"][0]["models"], ["codex:first", "claude:second"])
        self.assertEqual(self.cli(*resume, "--cancel")["stage"], "cancelled")
        self.assertEqual(self.cli(*resume, "--authorize-spend")["stage"], "cancelled")
        self.assertEqual(self.cli("resume")["sessions"], [])
        cancelled = self.cli("show", "--session", blocked["session"])
        self.assertEqual(cancelled["stage"], "cancelled")
        self.assertNotRegex(json.dumps(cancelled), "resume|entries|SQLite")
        self.assertEqual(len(self.calls("generate")), 2)
        self.assertFalse(self.calls("judge"))

    def test_unparseable_answer_still_counts_usage_from_the_completed_turn(self):
        self.install()
        self.env["BAD_MESSAGE"] = "generate-first"
        stopped = self.start(expected=2)
        self.assertEqual(len(self.calls("generate")), 2)
        done = self.cli("resume", "--session", stopped["session"], "--replace", "E1",
                        "codex:third", "--authorize-spend")
        result = json.loads(Path(done["json"]).read_text())
        failed, = [a for a in result["attempts"] if "error" in a]
        self.assertEqual(failed["usage"], {"input_tokens": 503})

    def test_new_metering_blocks_even_a_transient_retry_until_new_consent(self):
        self.install()
        self.env["METER_AFTER_ERROR"] = "1"
        problem = self.log / "error-generate-first"
        problem.write_text("503 temporarily unavailable")
        stopped = self.start(expected=2)
        self.assertIn("Billing", stopped["failures"]["E1"])
        self.assertEqual(len(self.calls("generate")), 2)
        problem.unlink()
        done = self.cli("resume", "--session", stopped["session"], "--retry", "E1", "--authorize-spend")
        self.assertEqual(done["stage"], "complete")
        self.assertEqual(len(self.calls("generate")), 3)

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_replacing_invalid_refinement_is_private_and_keeps_the_frozen_peer(self):
        self.install()
        self.hosts()
        (self.log / "fault-refine-first").write_text("{}")
        (self.log / "error-refine-second").write_text("connection reset")
        blocked = self.start(expected=2, models=("codex:first", "claude:second", "codex:fourth"))
        self.assertEqual(blocked["stage"], "refine")
        self.assertIn("Missing", blocked["failures"]["E1"])
        self.assertEqual(blocked["failures"]["E2"], "Transient failure.")
        self.assertFalse(self.calls("judge"))
        (self.log / "error-refine-second").unlink()
        done = self.cli("resume", "--session", blocked["session"], "--retry", "E2",
                        "--replace", "E1", "codex:third", "--authorize-spend")
        self.assertCountEqual([c["model"] for c in self.calls("generate")], ["first", "second", "third", "fourth"])
        calls = self.calls("refine")
        self.assertCountEqual([c["model"] for c in calls],
                              ["first", "second", "second", "second", "third", "fourth"])
        for call in calls:
            self.assertEqual(call["prompt"]["original"], f'<html><body>Initial {call["model"]}</body></html>')
            self.assertEqual(len(call["hashes"]), 1)
        self.assertEqual(len({c["hashes"][0] for c in calls if c["model"] == "second"}), 1)
        self.assertEqual(done["authors"], {"E1": "codex:third", "E2": "claude:second", "E3": "codex:fourth"})

    def test_invalid_proposal_prevents_judging(self):
        self.install()
        for proposal in (" ", "## Approach\nMissing sections", "## Tradeoffs\nA\n## Approach\nB",
                         "## Approach\nA\n## Conflict resolution\n \n## Tradeoffs\nB",
                         "Extra preface\n## Approach\nA\n## Conflict resolution\nB\n## Tradeoffs\nC"):
            with self.subTest(proposal=proposal):
                (self.log / "fault-generate-first").write_text(json.dumps({"submission": proposal}))
                stopped = self.start(expected=2)
                self.assertEqual(stopped["stage"], "generate")
                self.assertEqual(list(stopped["failures"]), ["E1"])
                self.assertNotIn("authors", stopped)
                self.assertEqual(self.calls("judge"), [])

    def test_empty_history_explains_how_to_start_without_creating_state(self):
        self.env["XDG_STATE_HOME"] = str(self.root / "history")
        for command in ("list", "show"):
            result = self.cli(command)
            self.assertEqual(result["sessions"], [])
            self.assertIn("/bake-off <objective>", result["message"])
        self.assertFalse((self.root / "history").exists())

    def test_browse_offers_all_projects_and_withholds_partial_votes_after_checkout_removal(self):
        self.install("agy")
        self.env["XDG_STATE_HOME"] = str(self.root / "history")
        completed = self.start()
        first = dict(session=completed["session"], project=str(self.project.resolve()),
                     objective=self.plan["objective"], stage="complete")
        self.project.rmdir()
        self.project = self.root / "other project"
        self.project.mkdir()
        (self.log / "fault-judge-second").write_text("{}")
        self.plan["objective"] = "Design a sync protocol"
        blocked = self.start(expected=2)
        second = dict(session=blocked["session"], project=str(self.project.resolve()),
                      objective=self.plan["objective"], stage="judge")
        self.project.rmdir()
        self.brief.unlink()
        self.project = self.root
        for tool in ("codex", "claude", "agy"):
            (self.root / tool).write_text('#!/bin/sh\necho called > "$HOME/probe"\n')
        for command in ("list", "show"):
            result = self.cli(command)
            self.assertCountEqual(result["sessions"], [first, second])
            self.assertIn("--session", result["message"])
        incomplete = self.cli("show", "--session", blocked["session"])
        self.assertIn("/bake-off resume", incomplete.pop("message"))
        self.assertEqual(incomplete, second)
        self.assertIn("list", self.cli("show", "--session", "0" * 32, expected=2)["error"])
        reopened = self.cli("show", "--session", completed["session"])
        for field in ("session", "json", "html", "markdown", "winners", "authors"):
            self.assertEqual(reopened[field], completed[field])
        result, _, _ = self.read_and_check_reports(reopened)
        for key, entry in result["entries"].items():
            self.assertEqual(Path(reopened["entries"][key]["source"]).read_text(),
                             (Path(completed["json"]).parent / entry["source"]).read_text())
        self.assertFalse((self.root / "probe").exists())

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_show_reopens_the_only_ui_result_without_rewriting_or_rendering_anything(self):
        self.install()
        self.hosts()
        done = self.start()
        self.brief.unlink()
        self.project.rmdir()
        self.project = self.root
        self.env["PLAYWRIGHT_BROWSERS_PATH"] = str(self.root / "no-browser")

        def files():
            return {p: p.stat().st_mtime_ns for p in self.root.rglob("*") if p.is_file()}

        before = files()
        reopened = self.cli("show")
        self.assertEqual(files(), before)
        self.assertEqual(reopened["session"], done["session"])
        result, _, _ = self.read_and_check_reports(reopened)
        self.assertEqual(result["brief"], self.plan)
        for key, entry in result["entries"].items():
            for field in ("source", "screenshot"):
                original = Path(done["json"]).parent / entry[field]
                self.assertEqual(Path(reopened["entries"][key][field]).read_bytes(), original.read_bytes())

    def test_resume_offers_only_this_projects_incomplete_sessions_without_revealing_votes(self):
        self.install()
        self.assertEqual(self.cli("resume")["sessions"], [])
        self.start()
        (self.log / "fault-judge-second").write_text("{}")
        first = self.start(expected=2)
        self.plan["objective"] = "Design a sync protocol"
        second = self.start(expected=2)
        sessions = self.cli("resume")["sessions"]
        self.assertCountEqual([s["session"] for s in sessions], [first["session"], second["session"]])
        for run in sessions:
            self.assertEqual(run["completed"], {"generate": 2, "refine": 0, "judge": 1})
            self.assertEqual(run["next"], "resolve failures")
            self.assertEqual(run["models"], ["codex:first", "claude:second"])
            self.assertNotRegex(json.dumps(run), "private vote|labels|authors|ballots|points|winners|SQLite")
        self.assertIn(self.plan["objective"], [s["objective"] for s in sessions])
        self.assertIn("session", self.cli("resume", "--authorize-spend", expected=2)["error"])
        self.project = self.root / "other"
        self.project.mkdir()
        self.assertEqual(self.cli("resume")["sessions"], [])
        self.cli("resume", "--session", first["session"], "--authorize-spend", expected=2)
        self.assertEqual(len(self.calls("judge")), 6)

    def interrupt(self, stage, *, graceful=False):
        start = [sys.executable, self.entry, "start", "--brief", self.brief, "--approve", self.preview()["digest"],
                 "--model", "codex:first", "--model", "claude:second", "--authorize-spend"]
        with subprocess.Popen(start, cwd=self.project, env=dict(self.env, BLOCK=stage + "-second")) as process:
            try:
                deadline = time.monotonic() + 45
                while process.poll() is None and time.monotonic() < deadline:
                    sessions = self.cli("resume")["sessions"]
                    if (sessions and (sessions[0]["pending_validation"] if stage == "refine"
                                      else sessions[0]["completed"][stage]) == 1
                            and len(list(self.log.glob(stage + "-*.json"))) == 2):
                        active = self.cli("resume", "--session", sessions[0]["session"],
                                          "--authorize-spend", expected=2)
                        self.assertIn("active", active["error"])
                        if graceful:
                            process.send_signal(signal.SIGINT)
                            (self.log / "release").touch()
                            self.assertEqual(process.wait(timeout=10), 130)
                        return sessions[0]
                    time.sleep(.05)
                self.fail("Did not observe the first accepted response")
            finally:
                process.kill()

    def test_resume_after_killed_generation_reuses_approved_inputs_and_accepted_entry(self):
        self.install()
        self.env["XDG_STATE_HOME"] = str(self.root / "state")
        run = self.interrupt("generate")
        self.assertEqual(run["next"], "generate")
        self.assertEqual(run["remaining"], {"generate": 1, "refine": 0, "judge": 2})
        self.brief.unlink()
        self.env.update(TMPDIR=str(self.root), CLAUDECODE="1")
        args = ["resume", "--session", run["session"]]
        self.assertIn("two", self.cli(*args, "--continue", expected=2)["error"])
        self.assertIn("spend", self.cli(*args, expected=2)["error"])
        done = self.cli(*args, "--authorize-spend")
        self.assertEqual(done["session"], run["session"])
        path = Path(done["json"])
        self.assertTrue(path.is_relative_to(self.root / "state"))
        result = json.loads(path.read_text())
        self.assertEqual(result["authors"], {"E1": "codex:first", "E2": "claude:second"})
        self.assertEqual(result["brief"], self.plan)
        self.assertIn("SQLite", (path.parent / result["entries"]["E1"]["source"]).read_text())
        calls = self.calls("generate")
        self.assertCountEqual([c["model"] for c in calls], ["first", "second", "second"])
        self.assertTrue(all(c["prompt"] == calls[0]["prompt"] for c in calls))
        self.assertEqual(len(self.calls("judge")), 2)
        self.assertEqual(len(result["attempts"]), 5)
        for report in self.read_and_check_reports(done)[1:]:
            self.assertIn("Duration unknown", report)
            self.assertIn("Usage unavailable", report)
            self.assertIn("interrupted", report)
        self.assertEqual([a["slot"] for a in result["attempts"] if a.get("error") == "interrupted"], ["E2"])
        self.assertFalse(any(Path(c["cwd"]).exists() for c in calls + self.calls("judge")))
        self.assertEqual(list(self.project.iterdir()), [])
        self.assertEqual(self.cli("resume")["sessions"], [])

    def test_interrupted_contestant_and_unavailable_author_can_be_replaced_separately(self):
        self.install("agy")
        run = self.interrupt("generate")
        (self.root / "claude").unlink()
        (self.root / "codex").rename(self.root / "offline")
        self.assertEqual(run["outstanding_contestants"], {"E2": "claude:second"})
        resume = ["resume", "--session", run["session"], "--authorize-spend"]
        paused = self.cli(*resume, "--replace", "E2", "agy:third", expected=2)
        self.assertEqual(paused["stage"], "judge")
        self.assertEqual(paused["failed_models"], {"E1": "codex:first"})
        (self.root / "offline").rename(self.root / "codex")
        done = self.cli(*resume, "--replace", "E1", "codex:fourth")
        self.assertEqual(done["authors"], {"E1": "codex:first", "E2": "agy:third"})
        self.assertCountEqual([c["model"] for c in self.calls("generate")], ["first", "second", "third"])
        self.assertCountEqual([c["model"] for c in self.calls("judge")], ["third", "fourth"])

    def test_ctrl_c_checkpoints_a_judge_that_finishes_after_the_signal(self):
        self.install()
        run = self.interrupt("judge", graceful=True)
        self.assertFalse(list(self.root.rglob("results.json")))
        done = self.cli("resume", "--session", run["session"])
        result = json.loads(Path(done["json"]).read_text())
        self.assertEqual(len(result["ballots"]), 2)
        self.assertEqual(len(self.calls("judge")), 2)
        self.assertEqual(len(result["attempts"]), 4)

    def test_killed_vote_resumes_only_the_unfinished_judge_in_the_same_order(self):
        self.install()
        run = self.interrupt("judge")
        self.assertEqual(run["next"], "judge")
        self.assertEqual(run["remaining"], {"generate": 0, "refine": 0, "judge": 1})
        self.assertNotRegex(json.dumps(run), "private vote|labels|authors|ballots|points|winners|SQLite")
        self.assertEqual(list(self.root.rglob("results.json")), [])
        (self.root / "codex").unlink()  # The accepted judge is unavailable in this harness.
        args = ["resume", "--session", run["session"], "--authorize-spend"]
        (self.log / "logged-out").touch()
        self.assertIn("claude", self.cli(*args, expected=2)["error"])
        self.assertEqual(len(self.calls("judge")), 2)
        (self.log / "logged-out").unlink()
        done = self.cli(*args)
        result = json.loads(Path(done["json"]).read_text())
        self.assertEqual(result["points"], {"E1": 1, "E2": 1})
        self.assertEqual([b["judge"] for b in result["ballots"]], ["codex:first", "claude:second"])
        self.assertEqual(len(self.calls("generate")), 2)
        self.cli(*args, expected=2)
        judges = self.calls("judge")
        self.assertCountEqual([c["model"] for c in judges], ["first", "second", "second"])
        second = [c["prompt"] for c in judges if c["model"] == "second"]
        self.assertEqual(second[0], second[1])
        self.assertEqual(list(second[0]["evidence"]), ["1", "2"])
        self.assertNotIn("private vote", json.dumps(judges))
        self.assertFalse(any(Path(c["cwd"]).exists() for c in judges))

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_interrupted_refinement_keeps_the_response_waiting_for_render_and_private_draft(self):
        self.install()
        self.hosts()
        run = self.interrupt("refine")
        self.assertEqual(run["remaining"], {"generate": 0, "refine": 1, "judge": 2})
        self.assertEqual(run["next"], "validate")
        self.brief.unlink()
        done = self.cli("resume", "--session", run["session"], "--authorize-spend")
        self.assertEqual(len(self.calls("generate")), 2)
        calls = self.calls("refine")
        self.assertCountEqual([c["model"] for c in calls], ["first", "second", "second"])
        second = [c for c in calls if c["model"] == "second"]
        self.assertEqual(second[0]["hashes"], second[1]["hashes"])
        self.assertEqual(second[0]["prompt"], second[1]["prompt"])
        path = Path(done["json"])
        result = json.loads(path.read_text())
        self.assertEqual(len(result["ballots"]), 2)
        for entry in result["entries"].values():
            self.assertTrue((path.parent / entry["screenshot"]).read_bytes().startswith(b"\x89PNG"))
            self.assertIn("private source", (path.parent / entry["source"]).read_text())
        self.assertEqual(len(list(path.parent.rglob("*.png"))), 2)
        self.assertFalse(any(Path(c["cwd"]).exists() for c in calls))

    def test_resume_rejects_a_redirected_session_before_touching_the_project(self):
        self.install()
        result = self.start()
        path = Path(result["json"]).parent
        path.rename(path.with_name("other"))
        path.symlink_to(self.project, target_is_directory=True)
        self.cli("resume", "--session", result["session"], "--authorize-spend", expected=2)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_judge_failure_retries_only_timeouts_and_transient_errors_once(self):
        self.install("agy")
        (self.log / "error-judge-first").write_text("connection timed out")
        (self.log / "error-judge-second").write_text("temporarily unavailable")
        (self.log / "error-judge-third").write_text("billing error 429")
        (self.log / "error-judge-fourth").write_text("rate limited")
        blocked = self.start(expected=2, models=("codex:first", "claude:second", "agy:third", "codex:fourth"))
        self.assertEqual(blocked["failures"], {"E1": "Timeout.", "E2": "Transient failure.",
                                               "E3": "Billing.", "E4": "Rate limit."})
        self.assertCountEqual(self.stderr.splitlines(), ["judge E3 Billing.", "judge E4 Rate limit."])
        self.assertCountEqual([c["model"] for c in self.calls("judge")],
                              ["first", "first", "second", "second", "third", "fourth"])
        self.assertNotIn("private diagnostic", json.dumps(blocked))
        self.assertFalse(list(self.root.rglob("results.json")))

    def test_judge_failure_replacement_keeps_the_slot_and_private_votes_across_restart(self):
        self.install("agy")
        (self.log / "fault-judge-second").write_text('{"ranking":["2","2"],"reviews":"rejected secret"}')
        blocked = self.start(expected=2)
        self.assertEqual(blocked["failed_models"], {"E2": "claude:second"})
        resume = ["resume", "--session", blocked["session"]]
        self.brief.unlink()
        (self.root / "codex").unlink()
        (self.root / "claude").unlink()
        done = self.cli(*resume, "--replace", "E2", "agy:third", "--authorize-spend")
        self.assertEqual(done["authors"], {"E1": "codex:first", "E2": "claude:second"})
        self.assertEqual(len(self.calls("generate")), 2)
        judges = self.calls("judge")
        self.assertCountEqual([c["model"] for c in judges], ["first", "second", "third"])
        self.assertEqual(len({c["cwd"] for c in judges}), 3)
        calls = {c["model"]: c for c in judges}
        self.assertEqual(calls["third"]["prompt"], calls["second"]["prompt"])
        self.assertEqual(calls["third"]["schema"], calls["second"]["schema"])
        self.assertNotRegex(json.dumps(calls["third"]["prompt"]),
                            "private vote|rejected secret|codex|claude|Author:")
        result = json.loads(Path(done["json"]).read_text())
        self.assertEqual(result["points"], {"E1": 1, "E2": 1})
        self.assertEqual([b["judge"] for b in result["ballots"]], ["codex:first", "agy:third"])
        self.assertIsNone(result["ballots"][1]["self_rank"])
        self.assertEqual(result["changes"], [{"action": "replace", "stage": "judge", "slot": "E2",
                                               "before": "claude:second", "after": "agy:third"}])
        self.assertNotIn("rejected secret", json.dumps(result))
        for report in self.read_and_check_reports(done)[1:]:
            self.assertIn("Judge E2 · claude:second → agy:third", report)
            self.assertIn("Judge agy:third", report)
            self.assertIn("Self rank N/A", report)
            self.assertNotIn("rejected secret", report)

    def test_interrupted_judge_can_be_replaced_when_unavailable_on_resume(self):
        self.install("agy")
        run = self.interrupt("judge")
        (self.root / "claude").unlink()
        resume = ["resume", "--session", run["session"], "--authorize-spend"]
        self.assertIn("Ineligible", self.cli(*resume, expected=2)["error"])
        self.assertEqual(self.cli("resume")["sessions"][0]["outstanding_judges"], {"E2": "claude:second"})
        done = self.cli(*resume, "--replace", "E2", "agy:third")
        result = json.loads(Path(done["json"]).read_text())
        self.assertEqual([b["judge"] for b in result["ballots"]], ["codex:first", "agy:third"])
        judges = self.calls("judge")
        self.assertCountEqual([c["model"] for c in judges], ["first", "second", "third"])
        prompts = {c["model"]: c["prompt"] for c in judges}
        self.assertEqual(prompts["second"], prompts["third"])

    def test_repeated_judge_replacements_preserve_contestants_and_exclude_prior_judges(self):
        self.install("agy")
        for model in ("second", "third", "fourth"):
            (self.log / ("fault-judge-" + model)).write_text("{}")
        blocked = self.start(expected=2)
        replace = ["resume", "--session", blocked["session"], "--authorize-spend", "--replace", "E2"]
        for choice in ("agy:third", "codex:fourth"):
            paused = self.cli(*replace, choice, expected=2)
            self.assertEqual(paused["models"], ["codex:first", "claude:second"])
            self.assertEqual(paused["failed_models"], {"E2": choice})
        for prior in ("claude:second", "codex:THIRD", "codex:fourth"):
            self.assertIn("distinct", self.cli(*replace, prior, expected=2)["error"])
        self.assertEqual(self.cli(*replace, "claude:fifth")["stage"], "complete")
        self.assertCountEqual([c["model"] for c in self.calls("judge")],
                              ["first", "second", "third", "fourth", "fifth"])

    def test_judge_failure_pauses_until_an_eligible_new_model_and_spend_are_confirmed(self):
        self.install()
        (self.log / "error-judge-second").write_text("rate limited")
        blocked = self.start(expected=2)
        resume = ["resume", "--session", blocked["session"]]
        replace = [*resume, "--replace", "E2"]
        (self.log / "logged-out").touch()
        self.assertFalse(self.cli(*resume, "--preflight")["providers"]["claude"]["eligible"])
        self.assertIn("Ineligible", self.cli(*replace, "claude:third", "--authorize-spend", expected=2)["error"])
        self.assertEqual(self.cli(*resume, "--pause", expected=2)["failures"], {"E2": "Rate limit."})
        self.assertEqual(self.cli("resume")["sessions"], [blocked])
        self.assertNotRegex(json.dumps(blocked), "private|labels|winners|SQLite|ballots|points|authors")
        (self.log / "logged-out").unlink()
        (self.log / "metered").touch()
        self.assertEqual(self.cli(*resume, "--authorize-spend", expected=2), blocked)
        self.assertIn("spend", self.cli(*replace, "claude:third", expected=2)["error"])
        for option in (["--retry", "E2"], ["--continue"], ["--replace", "E1", "claude:third"],
                       ["--replace", "E2", "codex:first"], ["--replace", "E2", "codex:SECOND"]):
            self.assertIn("error", self.cli(*resume, *option, "--authorize-spend", expected=2))
        self.assertEqual(len(self.calls("judge")), 2)
        self.assertFalse(list(self.root.rglob("results.json")))
        done = self.cli(*replace, "claude:third", "--authorize-spend")
        result = json.loads(Path(done["json"]).read_text())
        self.assertEqual(result["changes"][0], {"action": "pause", "stage": "judge"})
        self.assertEqual(result["points"], {"E1": 1, "E2": 1})
        self.assertCountEqual([c["model"] for c in self.calls("judge")], ["first", "second", "third"])

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_judge_failure_requires_image_support_and_reuses_ordered_screenshots(self):
        self.install("agy")
        self.hosts()
        (self.log / "fault-judge-second").write_text("{}")
        blocked = self.start(expected=2)
        replace = ["resume", "--session", blocked["session"], "--authorize-spend", "--replace", "E2"]
        self.assertIn("Ineligible", self.cli(*replace, "agy:third", expected=2)["error"])
        (self.root / "models_cache.json").write_text(json.dumps(
            {"models": [{"slug": "third", "visibility": "hide", "input_modalities": ["text"]}]}))
        self.assertIn("Ineligible", self.cli(*replace, "codex:third", expected=2)["error"])
        done = self.cli(*replace, "codex:fourth")
        self.assertEqual(done["stage"], "complete")
        self.assertEqual(len(self.calls("generate")), 2)
        self.assertEqual(len(self.calls("refine")), 2)
        judges = self.calls("judge")
        self.assertCountEqual([c["model"] for c in judges], ["first", "second", "fourth"])
        calls = {c["model"]: c for c in judges}
        self.assertEqual(calls["fourth"]["prompt"], calls["second"]["prompt"])
        self.assertEqual(calls["fourth"]["hashes"], calls["second"]["hashes"])
        self.assertEqual(len(set(calls["fourth"]["hashes"])), 2)
        self.assertNotRegex(json.dumps(calls["fourth"]), "private source|<html>|private vote")

    def test_incomplete_ballot_withholds_all_results(self):
        self.install()
        (self.log / "fault-judge-second").write_text(json.dumps(
            {"ranking": ["1", "1"], "reviews": {"1": "fine", "2": "fine"}}))
        stopped = self.start(expected=2)
        self.assertEqual(stopped["stage"], "judge")
        self.assertEqual(list(stopped["failures"]), ["E2"])
        self.assertEqual(len(self.calls("judge")), 2)
        for field in ("authors", "points", "winners", "ballots", "json", "html", "markdown", "entries"):
            self.assertNotIn(field, stopped)
        self.assertNotIn("private vote", json.dumps(stopped))
        for name in ("results.json", "report.html", "report.md"):
            self.assertEqual(list(self.root.rglob(name)), [])

    def test_duplicate_json_nominations_withhold_all_results(self):
        self.install()
        self.env["DUPLICATE_NOMINATION"] = "1"
        stopped = self.start(expected=2)
        self.assertEqual(stopped["stage"], "judge")
        self.assertCountEqual(stopped["failures"], ["E1", "E2"])
        self.assertNotIn("private vote", json.dumps(stopped))
        self.assertEqual(list(self.root.rglob("results.json")), [])

    def test_even_redirected_storage_cannot_put_sessions_inside_the_project(self):
        self.install()
        state = self.root / "state"
        state.mkdir()
        self.env["XDG_STATE_HOME"] = str(state)
        for name in ("bake-off", "bake-off-work"):
            redirect = state / name
            redirect.symlink_to(self.project, target_is_directory=True)
            self.assertIn("outside", self.start(expected=2)["error"])
            redirect.unlink()
            self.assertEqual(self.cli("resume")["sessions"], [])
        self.assertFalse((self.log / "called").exists())
        self.assertEqual(list(self.project.iterdir()), [])

    def test_anonymous_copy_removes_metadata_without_erasing_argument(self):
        self.install()
        argument = ("By default use SQLite.\n**Provider:** S3\nModel: append-only event log\n"
                    "Generated by a background job.\nCreated by a trigger.\nResolve conflicts\nby comparing vector clocks.")
        source = ("---\nauthor: private\n---\n## Approach\n" + argument + "\n"
                  "## Conflict resolution\nMerge.\n    Author: Claude\n- Author: first\n1. Generated by Codex\n"
                  "## Tradeoffs\nProvider: S3\nModel: first\nProvider: OpenAI\n"
                  "- Summary\n    - Written by Claude\n\n\t- Written by Sonnet\n"
                  "<!--\n    private\n-->\n**Written by private**\nGenerated by private\n"
                  "Submitted by private\n**Author**: private")
        (self.log / "fault-generate-first").write_text(json.dumps(dict(submission=source)))
        self.start()
        for judge in self.calls("judge"):
            proposals = "".join(judge["prompt"]["evidence"].values())
            for identity in ("private", "Codex", "first", "OpenAI", "Claude", "Sonnet"):
                self.assertNotIn(identity, proposals)
            self.assertIn(argument, proposals)
            self.assertIn("## Tradeoffs\nProvider: S3", proposals)

    def test_judges_see_architecture_lists_without_model_bylines(self):
        self.install()
        argument = ("## Approach\n- Author: ID of the user who created the note\n"
                    "## Conflict resolution\n1. Written by the client to a local log, then uploaded\n"
                    "## Tradeoffs\n+ Prepared by a background job.")
        source = (argument + "\nModel: Opus 5.6\nGenerated by Opus 5.6\n**Generated by:** Claude Code"
                  "\n- Author: Sonnet\n1. Written by Claude")
        (self.log / "fault-generate-claude-opus-5-6").write_text(json.dumps(dict(submission=source)))
        self.start(models=("codex:first", "claude:claude-opus-5-6"))
        for judge in self.calls("judge"):
            self.assertIn(argument, judge["prompt"]["evidence"].values())

    def test_fenced_examples_do_not_change_the_approved_headings(self):
        self.install()
        source = ("## Approach\n```yaml\n# install\n## schema\n  author: string\n<!-- example -->\n```\n"
                  "\n    author: string\n    <!-- example -->\n"
                  "## Conflict resolution\n~~~~\n### merge\n~~~\n# comment\n~~~~\n"
                  "## Tradeoffs\nGenerated by a background job.")
        (self.log / "fault-generate-first").write_text(json.dumps(dict(submission=source)))
        self.start()
        for judge in self.calls("judge"):
            self.assertIn(source, judge["prompt"]["evidence"].values())

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_visible_provider_and_model_credits_block_the_vote(self):
        self.install()
        self.hosts()
        for model, footer in [("first", "Made by first"), ("second", "Hosts · Model: resolved-second"),
                              ("third", "Hosts · Designed by Claude")]:
            source = f"<html>Hosts<footer>{footer}</footer></html>"
            for stage in ("generate", "refine"):
                (self.log / f"fault-{stage}-{model}").write_text(json.dumps(dict(submission=source)))
        stopped = self.start(expected=2, models=("codex:first", "claude:second", "codex:third"))
        self.assertEqual(stopped["failures"], dict.fromkeys(("E1", "E2", "E3"), "Remove visible author attribution."))
        self.assertFalse(self.calls("judge"))

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_unrenderable_or_visually_blank_hosts_cannot_enter_the_vote(self):
        self.install()
        self.hosts()
        for name, source in [
            ("first", '<html><body><div style="opacity:0">Invisible</div></body></html>'),
            ("second", '<html><img src="data:image/png;base64,broken"></html>'),
            ("third", 'Here is the design'),
        ]:
            for stage in ("generate", "refine"):
                (self.log / f"fault-{stage}-{name}").write_text(json.dumps(dict(submission=source)))
        stopped = self.start(expected=2, models=("codex:first", "claude:second", "codex:third"))
        self.assertEqual(stopped["stage"], "refine")
        self.assertEqual(len(self.calls("refine")), 3)
        self.assertCountEqual(stopped["failures"], ["E1", "E2", "E3"])
        self.assertIn("Empty", stopped["failures"]["E1"])
        self.assertIn("Missing", stopped["failures"]["E2"])
        self.assertIn("HTML", stopped["failures"]["E3"])
        self.assertFalse(self.calls("judge"))

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_ui_refinement_can_fix_missing_empty_and_renderable_defective_drafts(self):
        self.install()
        self.hosts()
        broken = ('<html><meta name="author" content="first"><body>Oak<script></script>'
                  '<img src="https://example.invalid/icon.png"></body></html>')
        (self.log / "fault-generate-first").write_text(json.dumps(dict(submission=broken)))
        (self.log / "fault-generate-second").write_text("{}")
        (self.log / "fault-generate-third").write_text(json.dumps(dict(submission=" ")))
        done = self.start(models=("codex:first", "claude:second", "codex:third"))
        self.assertEqual(done["stage"], "complete")
        calls = {call["model"]: call for call in self.calls("refine")}
        first = calls["first"]
        self.assertEqual(first["screens"], [[1280, 800]])
        self.assertEqual(first["prompt"]["original"], broken)
        errors = " ".join(first["prompt"]["feedback"]["errors"]).lower()
        for expected in ("script", "external", "missing", "metadata"):
            self.assertIn(expected, errors)
        for model in ("second", "third"):
            self.assertEqual(calls[model]["screens"], [])
            self.assertFalse(calls[model]["prompt"]["original"].strip())
            self.assertIn("submission", " ".join(calls[model]["prompt"]["feedback"]["errors"]).lower())
        result = json.loads(Path(done["json"]).read_text())
        for entry in result["entries"].values():
            self.assertEqual(entry["feedback"]["errors"], [])

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
    def test_possible_horizontal_overflow_warns_without_blocking_judgment(self):
        self.install()
        self.hosts()
        wide = '<html><body style="width:1400px">Oak</body></html>'
        for stage in ("generate", "refine"):
            (self.log / f"fault-{stage}-first").write_text(json.dumps(dict(submission=wide)))
        done = self.start()
        self.assertEqual(done["stage"], "complete")
        warning = {"errors": [], "warnings": ["Possible horizontal overflow."]}
        first = next(call for call in self.calls("refine") if call["model"] == "first")
        self.assertEqual(first["prompt"]["feedback"], warning)
        path = Path(done["json"])
        result = json.loads(path.read_text())
        entry = result["entries"]["E1"]
        self.assertEqual(entry["feedback"], warning)
        # An unchanged draft should render identically in both phases for this contestant.
        final = (path.parent / entry["screenshot"]).read_bytes()
        self.assertEqual(first["hashes"], [hashlib.sha256(final).hexdigest()])
        self.assertEqual(len(result["ballots"]), 2)

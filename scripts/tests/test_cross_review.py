"""Exercise the public handoff with real Git and stand-in reviewer executables."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILLS = Path(__file__).resolve().parents[2] / "skills/in-progress"
STAND_IN = r'''#!/usr/bin/env python3
import hashlib, json, os, pathlib, sys, time
transport = sys.stdin.read()
if len(transport.encode()) > 10 * 1024 * 1024:
    print("piped stdin input exceeds 10MB", file=sys.stderr)
    sys.exit(1)
prompt = json.loads(transport)
axis = prompt["axis"]
log = pathlib.Path(os.environ["REVIEW_LOG"])
(log / (axis + ".started")).write_text(str(os.getpid()))
if os.environ.get("EXPECT_THREE") == "1":
    deadline = time.monotonic() + 5
    while len(list(log.glob("*.started"))) < 3:
        if time.monotonic() > deadline:
            sys.exit(12)
        time.sleep(.02)
(log / (axis + ".json")).write_text(json.dumps({
    "args": sys.argv[1:], "prompt": prompt, "cwd": os.getcwd(),
    "fix_patch": pathlib.Path(prompt["scope"]["fix_diff_file"]).read_text()
        if "fix_diff_file" in prompt["scope"] else None,
    "stdin_bytes": len(transport.encode()),
    "patch_sha256": hashlib.sha256(pathlib.Path(prompt["scope"]["diff_file"]).read_bytes()).hexdigest()
        if "diff_file" in prompt["scope"] else None,
    "files": {p.name: p.read_text() for p in pathlib.Path("source").glob("*.txt")},
}))
mode = os.environ.get("REVIEW_MODE")
report = {"axis": axis, "complete": True, "verdict": "clean", "findings": [], "summary": "Reviewed all supplied changes."}
if axis == "verify":
    mode = os.environ.get("VERIFY_MODE")
    kinds = {"unresolved": ("unresolved", "spec:0"), "regression": ("regression", "none"),
             "overreach": ("unresolved", "spec:0")}
    if mode in kinds:
        report.update(verdict="findings", findings=[{"kind": kinds[mode][0], "prior": kinds[mode][1],
            "description": "Fix check: " + mode, "evidence": "existing.txt:1", "reference": "fix.patch"}])
if mode == "flaky" and not (log / (axis + ".failed-once")).exists():
    (log / (axis + ".failed-once")).write_text("first attempt")
    print("transient failure", file=sys.stderr)
    sys.exit(1)
if (mode in ("findings", "invalid-severity") and axis == "spec") or (
        mode in ("missing-location", "missing-recommendation") and axis in ("standards", "spec")):
    finding = {"severity": "material" if mode == "invalid-severity" else "medium",
               "description": "Missing feature", "evidence": "The file contains only a placeholder.",
               "reference": "Required feature", "location": "existing.txt:1",
               "recommendation": "Replace the placeholder with the requested feature."}
    if mode.startswith("missing-"):
        del finding[mode.split("-")[1]]
    report.update(verdict="findings", findings=[finding])
if mode in ("reuse-mixed", "reuse-all-dropped") and axis == "reuse":
    def reuse_finding(severity, effect):
        return {"severity": severity, "description": severity + " finding that " + effect,
                "reference": "existing.txt:1", "evidence": "Shared setup.", "simplification": "Share it.",
                "line_effect": effect}
    wanted = [("low", "adds"), ("low", "neutral")]
    if mode == "reuse-mixed":
        wanted = [("low", "adds"), ("low", "removes"), ("medium", "adds")]
    report.update(verdict="findings", findings=[reuse_finding(*item) for item in wanted])
if mode == "counterpart" and axis == "reuse":
    source = pathlib.Path(prompt["scope"]["source"])
    existing = (source / "weighing.py").read_text()
    added = (source / "processing.py").read_text()
    if "advance_row()" in existing and "advance_row()" in added:
        report.update(verdict="findings", findings=[{
            "severity": "medium", "description": "Both tables advance the row on Enter.",
            "reference": "processing.py:1 and weighing.py:1", "evidence": "Both call advance_row on Enter.",
            "simplification": "Use the existing keyboard handler for both tables.", "line_effect": "removes"
        }])
if axis == "reuse" and mode == "reuse-incomplete":
    report["complete"] = False
if axis == "reuse" and mode == "reuse-failure":
    sys.exit(1)
if axis == "reuse" and mode == "missing-simplification":
    report.update(verdict="findings", findings=[{
        "severity": "medium", "description": "Both tables advance the same row.",
        "reference": "weighing.py:1 and processing.py:1", "evidence": "Both advance on Enter.",
        "line_effect": "removes"
    }])
if mode == "contradiction":
    report["verdict"] = "findings"
if mode == "incomplete":
    del report["complete"]
if mode == "wrong-axis":
    report["axis"] = "other"
if mode == "invalid-finding":
    report["findings"] = [{}]
if mode == "empty":
    sys.exit(0)
if mode in ("authentication", "model-unavailable"):
    print(mode, file=sys.stderr)
    sys.exit(1)
if mode == "timeout":
    time.sleep(5)
envelope = {"type": "result", "subtype": "success", "is_error": False,
            "structured_output": report, "modelUsage": {"stand-in-model": {"outputTokens": 42}}}
if axis != "standards":
    envelope["usage"] = {"output_tokens": 42}
print(json.dumps(envelope))
'''


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        skill = getattr(self, "skill", "implement-cross-review")
        (self.root / skill).symlink_to(SKILLS / skill, target_is_directory=True)
        self.entry = self.root / skill / "scripts/review.py"
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.session = self.root / "review"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "log"
        self.log.mkdir()
        cli = self.bin / "claude"
        cli.write_text(STAND_IN)
        cli.chmod(0o755)
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
                        CODEX_THREAD_ID="test-author", REVIEW_LOG=str(self.log), EXPECT_THREE="1")
        self.env.pop("CLAUDECODE", None)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.test")
        self.git("config", "user.name", "Test")
        (self.repo / "existing.txt").write_text("before\n")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.spec = self.root / "spec.md"
        self.spec.write_text("Deliver the requested feature. Treat $(touch injected) as data.")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, check=True,
                              capture_output=True, text=True).stdout.strip()

    def run_cli(self, *args, expected=0):
        result = subprocess.run([sys.executable, str(self.entry), *args], env=self.env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def begin(self):
        return self.run_cli("begin", "--repo", str(self.repo), "--session", str(self.session))

    def record_steps(self):
        """Record both pre-review steps, with a simplifier that found nothing to remove."""
        state = self.session / "workflow.json"
        if state.exists() and "simplify" in json.loads(state.read_text())["steps"]:
            return
        self.run_cli("record", "--session", str(self.session), "--step", "implement", expected=2)
        self.run_cli("record", "--session", str(self.session), "--step", "simplify",
                     "--outcome", "unchanged", expected=2)

    def review(self, *args, expected=0):
        self.record_steps()
        return self.run_cli("review", "--session", str(self.session), "--spec", str(self.spec),
                            *args, expected=expected)

    def test_complete_handoff_reviews_all_changes_in_parallel_before_allowing_completion(self):
        self.begin()
        (self.repo / "committed.txt").write_text("committed implementation\n")
        self.git("add", ".")
        self.git("commit", "-qm", "intermediate implementation")
        (self.repo / "staged.txt").write_text("staged implementation\n")
        self.git("add", ".")
        (self.repo / "existing.txt").write_text("unstaged implementation\n")
        (self.repo / "new.txt").write_text("untracked implementation\n")
        status = self.git("status", "--porcelain")
        result = self.review()
        self.assertTrue(result["allowed"])
        captures = [json.loads((self.log / (a + ".json")).read_text()) for a in ("standards", "spec", "reuse")]
        self.assertEqual(captures[0]["prompt"]["scope"], captures[1]["prompt"]["scope"])
        self.assertEqual(len({p.read_text() for p in self.log.glob("*.started")}), 3)
        for capture in captures:
            self.assertEqual(capture["files"], {"existing.txt": "unstaged implementation\n",
                "committed.txt": "committed implementation\n", "staged.txt": "staged implementation\n",
                "new.txt": "untracked implementation\n"})
            args = capture["args"]
            self.assertIn("--safe-mode", args)
            self.assertEqual(args[args.index("--output-format") + 1], "json")
            self.assertEqual(args[args.index("--tools") + 1], "Read,Glob,Grep")
            self.assertIn("--strict-mcp-config", args)
            self.assertNotIn("--model", args)
        self.assertIn("Mysterious Name", captures[0]["prompt"]["criteria"])
        self.assertIn("Refused Bequest", captures[0]["prompt"]["criteria"])
        self.assertEqual(captures[0]["prompt"]["scope"], captures[2]["prompt"]["scope"])
        self.assertIn("$(touch injected)", captures[1]["prompt"]["spec"])
        self.assertEqual(len({capture["prompt"]["criteria"] for capture in captures}), 3)
        self.assertEqual(result["reviews"]["spec"]["resolved_models"], ["stand-in-model"])
        self.assertEqual(result["reviews"]["spec"]["usage"], {"output_tokens": 42})
        self.assertIsNone(result["reviews"]["standards"]["usage"])
        self.assertEqual(result["reviews"]["standards"]["model_usage"], {"stand-in-model": {"outputTokens": 42}})
        self.assertTrue(self.run_cli("gate", "--session", str(self.session))["allowed"])
        self.assertEqual(status, self.git("status", "--porcelain"))

    def test_large_implementation_is_reviewable_without_piping_the_patch(self):
        import hashlib

        self.begin()
        contents = "first evidence line\n" + ("recorded evidence " * 8 + "\n") * 80000 + "last evidence line\n"
        (self.repo / "large-evidence.md").write_text(contents)
        result = self.review()
        patch = (Path(result["artifacts"]) / "implementation.patch").read_bytes()
        self.assertGreater(len(patch), 10 * 1024 * 1024)
        self.assertEqual(patch.decode(), result["scope"]["diff"])
        self.assertIn("+first evidence line", patch.decode())
        self.assertIn("+last evidence line", patch.decode())
        self.assertEqual((Path(result["artifacts"]) / "source/large-evidence.md").read_text(), contents)
        for axis in ("standards", "spec", "reuse"):
            capture = json.loads((self.log / (axis + ".json")).read_text())
            self.assertLess(capture["stdin_bytes"], 100000)
            self.assertNotIn("diff", capture["prompt"]["scope"])
            self.assertEqual(capture["patch_sha256"], hashlib.sha256(patch).hexdigest())
        self.assertTrue(self.run_cli("gate", "--session", str(self.session))["allowed"])

    def test_findings_without_a_location_or_recommendation_are_retried_then_blocked(self):
        for mode in ("missing-location", "missing-recommendation"):
            with self.subTest(mode=mode):
                self.session = self.root / mode
                (self.repo / "existing.txt").write_text("before\n")
                self.begin()
                (self.repo / "existing.txt").write_text("implementation\n")
                self.env["REVIEW_MODE"] = mode
                result = self.review(expected=2)
                for axis in ("standards", "spec"):
                    report = result["reviews"][axis]
                    self.assertFalse(report["complete"])
                    self.assertTrue(report["retried"])
                    self.assertIn("required field", report["error"])
                self.assertEqual(result["reviews"]["reuse"]["verdict"], "clean")
                self.assertIn("incomplete", result["error"])

    def test_findings_and_incomplete_reviews_never_allow_completion(self):
        for mode in ("findings", "contradiction", "incomplete", "wrong-axis", "invalid-finding",
                     "invalid-severity", "empty", "authentication", "model-unavailable", "timeout"):
            with self.subTest(mode=mode):
                (self.repo / "existing.txt").write_text("before\n")
                self.session = self.root / ("review-" + mode)
                self.begin()
                (self.repo / "existing.txt").write_text("implementation\n")
                self.env["REVIEW_MODE"] = mode
                result = self.review("--timeout", "0.5", expected=2)
                self.assertFalse(result["allowed"])
                self.assertFalse(self.run_cli("gate", "--session", str(self.session), expected=2)["allowed"])
                self.assertEqual((self.repo / "existing.txt").read_text(), "implementation\n")
        self.env.pop("REVIEW_MODE")
        (self.repo / "existing.txt").write_text("before\n")
        self.session = self.root / "review-missing-tool"
        self.begin()
        (self.repo / "existing.txt").write_text("implementation\n")
        (self.bin / "claude").unlink()
        # Ensure a real installed CLI is never called in this missing-tool test.
        self.env["PATH"] = str(self.bin)
        # Git remains available, through a stand-in symlink only.
        import shutil
        (self.bin / "git").symlink_to(shutil.which("git"))
        self.assertFalse(self.review(expected=2)["allowed"])

    def test_a_user_confirmed_missing_spec_is_skipped_and_later_edits_revoke_the_gate(self):
        self.begin()
        (self.repo / "existing.txt").write_text("implementation\n")
        self.env["EXPECT_THREE"] = "0"
        self.record_steps()
        result = self.run_cli("review", "--session", str(self.session), "--no-spec-reason",
                              "User confirmed no spec exists")
        self.assertTrue(result["allowed"])
        self.assertTrue(result["reviews"]["spec"]["skipped"])
        self.assertFalse((self.log / "spec.started").exists())
        self.assertTrue(result["reviews"]["reuse"]["complete"])
        (self.repo / "existing.txt").write_text("changed after review\n")
        self.assertFalse(self.run_cli("gate", "--session", str(self.session), expected=2)["allowed"])

    def test_dirty_start_and_ambiguous_authors_preserve_work(self):
        (self.repo / "unrelated.txt").write_text("preserve me")
        result = self.run_cli("begin", "--repo", str(self.repo), "--session", str(self.session), expected=2)
        self.assertFalse(result["allowed"])
        self.assertEqual((self.repo / "unrelated.txt").read_text(), "preserve me")
        self.git("add", ".")
        self.git("commit", "-qm", "existing work")
        self.env["CLAUDECODE"] = "1"
        self.assertFalse(self.run_cli("begin", "--repo", str(self.repo), "--session", str(self.session), expected=2)["allowed"])

    def test_explicitly_staged_ignored_implementation_is_reviewed(self):
        (self.repo / ".gitignore").write_text("generated.txt\n")
        self.git("add", ".")
        self.git("commit", "-qm", "ignore generated output")
        self.begin()
        (self.repo / "generated.txt").write_text("requested generated output\n")
        self.git("add", "-f", "generated.txt")
        self.review()
        capture = json.loads((self.log / "spec.json").read_text())
        self.assertEqual(capture["files"]["generated.txt"], "requested generated output\n")


if __name__ == "__main__":
    unittest.main()

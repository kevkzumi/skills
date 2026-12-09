"""Full-spec handoff through the beta entrypoint, with real Git and stand-in CLIs."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import test_cross_review as fixture
import test_providers as providers


ENTRY = Path(__file__).resolve().parents[2] / 'skills/in-progress/implement-spec-cross-review/scripts/review.py'


class SpecHandoffTests(unittest.TestCase):
    setUp = fixture.HandoffTests.setUp
    git = fixture.HandoffTests.git
    begin = fixture.HandoffTests.begin
    review = fixture.HandoffTests.review
    record_steps = fixture.HandoffTests.record_steps
    use_claude_author = providers.ProviderHandoffTests.use_claude_author

    def run_cli(self, *args, expected=0):
        result = subprocess.run([sys.executable, str(ENTRY), *args], env=self.env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_full_spec_cannot_complete_with_a_missing_parent_spec(self):
        self.begin()
        (self.repo / 'existing.txt').write_text('implementation\n')
        self.env['EXPECT_THREE'] = '0'
        result = self.run_cli('review', '--session', str(self.session), '--no-spec-reason',
                              'No parent spec was found', expected=2)
        self.assertIn('parent spec', result['error'])
        self.assertFalse(self.run_cli('gate', '--session', str(self.session), expected=2)['allowed'])
        self.assertFalse(list(self.log.glob('*.started')))

    def start_issue(self, name):
        worktree = self.root / ('implement-' + name)
        self.git('worktree', 'add', '-b', 'issue-' + name, str(worktree), 'HEAD')
        return worktree

    def prepare_review(self, name, worktree, value, requirement):
        self.candidate = worktree
        self.session = self.root / ('review-' + name)
        self.spec = self.root / ('requirements-' + name + '.md')
        self.spec.write_text(f'Issue {name}: {requirement}\nParent #1: combine A and B to produce 5.\n')
        filename = 'issue-' + name + '.txt'
        (worktree / filename).write_text(value + '\n')
        self.git('-C', str(worktree), 'add', filename)
        self.git('-C', str(worktree), 'commit', '-qm', 'Implement issue ' + name)
        self.baseline = self.git('rev-parse', 'HEAD')
        self.git('-C', str(worktree), 'merge', '--no-edit', self.baseline)
        self.run_cli('begin', '--repo', str(worktree), '--session', str(self.session),
                     '--baseline', self.baseline)

    def land_reviewed_commit(self):
        self.assertEqual(self.git('-C', str(self.candidate), 'status', '--porcelain'), '')
        gate = self.run_cli('gate', '--session', str(self.session))
        self.assertTrue(gate['allowed'])
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.baseline)
        self.git('merge', '--ff-only', gate['scope']['head'])

    def prepare_one_issue(self):
        self.prepare_review('c', self.start_issue('c'), '4', 'Publish the sum.')

    def assess(self, resolution='fixed', axis='spec', expected=2):
        path = self.root / 'assessments.json'
        path.write_text(json.dumps([{'axis': axis, 'index': 0, 'resolution': resolution,
                                    'explanation': 'Author checked the issue requirement and validation.'}]))
        return self.run_cli('assess', '--session', str(self.session), '--assessments', str(path), expected=expected)

    def test_parallel_issues_land_after_individual_reviews_then_dependent_issue_gets_its_own_review_round(self):
        (self.repo / 'user-notes.txt').write_text('unrelated unfinished work\n')
        ready = [(name, self.start_issue(name)) for name in ('a', 'b')]
        sessions = []
        for (name, worktree), value in zip(ready, ('2', '3')):
            self.prepare_review(name, worktree, value, 'Supply value ' + value)
            result = self.review()
            for axis in ('standards', 'spec', 'reuse'):
                self.assertEqual(result['reviews'][axis]['verdict'], 'clean')
            self.assertEqual(result['scope']['paths'], ['issue-' + name + '.txt'])
            self.assertEqual(result['scope']['baseline'], self.baseline)
            self.assertEqual(result['launches_started'], 1)
            self.land_reviewed_commit()
            sessions.append(self.session)

        self.prepare_one_issue()
        cli = self.bin / 'claude'
        cli.write_text(fixture.STAND_IN.replace('mode = os.environ.get("REVIEW_MODE")',
            'mode = "findings" if pathlib.Path("source/issue-c.txt").read_text() != "5\\n" else None'))
        first = self.review(expected=2)
        self.assertEqual(first['scope']['baseline'], self.baseline)
        self.assertEqual(set(first['scope']['paths']), {'issue-c.txt'})
        captures = [json.loads((self.log / (axis + '.json')).read_text()) for axis in ('standards', 'spec', 'reuse')]
        self.assertEqual(captures[0]['prompt']['scope'], captures[1]['prompt']['scope'])
        self.assertEqual(captures[1]['prompt']['spec'], self.spec.read_text())
        self.assertNotIn('user-notes.txt', captures[1]['files'])
        self.assertEqual(captures[1]['files']['issue-a.txt'], '2\n')
        self.assertEqual(captures[1]['files']['issue-b.txt'], '3\n')
        self.assertEqual(first['launches_started'], 1)
        self.run_cli('gate', '--session', str(self.session), expected=2)
        (self.candidate / 'issue-c.txt').write_text('5\n')
        (self.candidate / 'regression.txt').write_text('2 + 3 = 5\n')
        self.git('-C', str(self.candidate), 'add', 'issue-c.txt', 'regression.txt')
        self.git('-C', str(self.candidate), 'commit', '-qm', 'Fix sum')
        self.assess()
        reviewers = (self.log / 'spec.started').read_text()
        second = self.run_cli('verify', '--session', str(self.session))
        self.assertEqual((self.log / 'spec.started').read_text(), reviewers)
        self.assertEqual(set(second['scope']['paths']),
                         {'issue-c.txt', 'regression.txt'})
        capture = json.loads((self.log / 'verify.json').read_text())
        self.assertEqual(capture['files']['issue-c.txt'], '5\n')
        self.assertEqual(capture['files']['regression.txt'], '2 + 3 = 5\n')
        self.assertEqual(capture['prompt']['findings'][0]['assessment']['resolution'], 'fixed')
        self.assertIn('+2 + 3 = 5', capture['fix_patch'])
        self.assertEqual(second['measurements']['fix']['step']['added'], 2)
        self.land_reviewed_commit()
        sessions.append(self.session)
        for session in sessions:
            self.assertTrue(self.run_cli('gate', '--session', str(session))['allowed'])
        self.assertEqual((self.repo / 'issue-c.txt').read_text(), '5\n')
        self.assertEqual((self.repo / 'user-notes.txt').read_text(), 'unrelated unfinished work\n')

    def test_new_issue_commit_after_the_workflow_completes_cannot_land(self):
        self.prepare_one_issue()
        self.review()
        self.git('-C', str(self.candidate), 'commit', '--allow-empty', '-qm', 'Change candidate revision')
        gate = self.run_cli('gate', '--session', str(self.session), expected=2)
        self.assertIn('Report the change to the user', gate['error'])
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.baseline)
        self.assertEqual(self.review(expected=2)['launches_started'], 1)
        self.run_cli('gate', '--session', str(self.session), expected=2)

    def test_final_spec_checks_the_full_range_and_verifies_a_fix_made_on_the_integration_branch(self):
        start = self.git('rev-parse', 'HEAD')
        for name, value in [('a', '2'), ('b', '3')]:
            self.prepare_review(name, self.start_issue(name), value, 'Supply value ' + value)
            self.review()
            self.land_reviewed_commit()

        self.session = self.root / 'final-review'
        self.spec = self.root / 'parent-spec.md'
        self.spec.write_text('Publish the sum of values A and B.')
        final_log = self.root / 'final-log'
        final_log.mkdir()
        self.env.update(REVIEW_LOG=str(final_log), REVIEW_MODE='findings')
        self.run_cli('begin', '--final-spec', '--baseline', start, '--repo', str(self.repo),
                     '--session', str(self.session))
        self.run_cli('review', '--session', str(self.session), '--no-spec-reason', 'No parent', expected=2)
        standards = self.root / 'standards.md'
        standards.write_text('Reuse established workflow helpers.')
        first = self.review('--standards', str(standards), expected=2)
        self.assertEqual(set(first['reviews']), {'standards', 'spec', 'reuse'})
        self.assertEqual(first['scope']['paths'], ['issue-a.txt', 'issue-b.txt'])
        self.assertEqual(first['scope']['baseline'], start)
        prompt = json.loads((final_log / 'spec.json').read_text())['prompt']
        self.assertEqual(prompt['spec'], self.spec.read_text())
        self.assertEqual(prompt['review_scope'], 'integrated feature')
        self.assertIn('across issue boundaries', prompt['criteria'])
        reuse = json.loads((final_log / 'reuse.json').read_text())['prompt']
        self.assertEqual(reuse['standards'][0]['contents'], standards.read_text())
        history = (Path(first['artifacts']) / reuse['scope']['history_file']).read_text()
        for name in ('a', 'b'):
            self.assertIn('Implement issue ' + name, history)
            self.assertIn('issue-' + name + '.txt', history)
        self.run_cli('gate', '--session', str(self.session), expected=2)

        self.env.pop('REVIEW_MODE')
        (self.repo / 'issue-sum.txt').write_text('5\n')
        self.git('add', 'issue-sum.txt')
        self.git('commit', '-qm', 'Publish the combined result')
        self.assess()
        reviewers = (final_log / 'reuse.started').read_text()
        second = self.run_cli('verify', '--session', str(self.session))
        self.assertTrue(second['allowed'])
        self.assertEqual((final_log / 'reuse.started').read_text(), reviewers)
        verifier = json.loads((final_log / 'verify.json').read_text())['prompt']
        self.assertEqual(verifier['review_scope'], 'integrated feature')
        self.assertEqual(verifier['spec'], self.spec.read_text())
        self.assertEqual(second['scope']['paths'], ['issue-a.txt', 'issue-b.txt', 'issue-sum.txt'])
        self.assertEqual(self.run_cli('gate', '--session', str(self.session))['scope']['head'],
                         self.git('rev-parse', 'HEAD'))
        self.git('commit', '--allow-empty', '-qm', 'Different integration tip')
        self.run_cli('gate', '--session', str(self.session), expected=2)

    def test_final_spec_reviews_the_result_even_when_integrated_changes_cancel_out(self):
        self.use_claude_author()
        self.env['EXPECT_THREE'] = '0'
        start = self.git('rev-parse', 'HEAD')
        (self.repo / 'existing.txt').write_text('new behavior\n')
        self.git('commit', '-qam', 'Implement behavior')
        self.git('revert', '--no-edit', 'HEAD')
        self.run_cli('begin', '--final-spec', '--baseline', start, '--repo', str(self.repo),
                     '--session', str(self.session))
        result = self.review()
        self.assertEqual(result['scope']['diff'], '')
        self.assertEqual(result['reviews']['spec']['tool'], 'codex')
        self.assertEqual(result['reviews']['reuse']['tool'], 'codex')
        capture = json.loads((self.log / 'spec.json').read_text())
        self.assertEqual(capture['files']['existing.txt'], 'before\n')

    def test_failed_issue_review_preserves_commits_and_unfinished_work(self):
        self.prepare_one_issue()
        head = self.git('rev-parse', 'HEAD')
        (self.candidate / 'unfinished.txt').write_text('recoverable author work\n')
        self.env['REVIEW_MODE'] = 'authentication'
        first = self.review(expected=2)
        self.assertEqual(first['launches_started'], 1)
        self.assertIn('ask the user', first['error'])
        self.run_cli('gate', '--session', str(self.session), expected=2)
        self.env.pop('REVIEW_MODE')
        self.assertEqual(self.review(expected=2)['launches_started'], 1)
        self.assertEqual(self.git('rev-parse', 'HEAD'), head)
        self.assertEqual((self.candidate / 'unfinished.txt').read_text(), 'recoverable author work\n')
        self.assertFalse((self.repo / 'issue-c.txt').exists())

    def test_issue_disagreement_is_recorded_and_the_issue_can_land(self):
        self.prepare_one_issue()
        self.env['REVIEW_MODE'] = 'findings'
        self.review(expected=2)
        path = self.root / 'assessments.json'
        path.write_text(json.dumps([{'axis': 'spec', 'index': 0, 'resolution': 'disagree',
                                    'explanation': 'The parent spec assigns this behavior to a sibling issue.'}]))
        result = self.run_cli('assess', '--session', str(self.session), '--assessments', str(path))
        self.assertEqual(len(result['disagreements']), 1)
        self.assertFalse((self.log / 'verify.started').exists())
        self.land_reviewed_commit()

    def test_issue_is_reviewed_once_and_lands_after_its_final_pass(self):
        self.prepare_one_issue()
        self.env.update(REVIEW_MODE='findings', VERIFY_MODE='unresolved')
        self.review(expected=2)
        reviewers = (self.log / 'spec.started').read_text()
        for number, step in enumerate(('verify', 'gate'), 1):
            (self.candidate / 'issue-c.txt').write_text('author revision {}\n'.format(number))
            self.git('-C', str(self.candidate), 'commit', '-qam', 'Revise issue c')
            self.assess('fixed', 'spec' if step == 'verify' else 'verify', expected=2 if step == 'verify' else 0)
            result = self.run_cli(step, '--session', str(self.session), expected=2 if step == 'verify' else 0)
            self.assertEqual(result['scope']['baseline'], self.baseline)
        self.assertEqual((self.log / 'spec.started').read_text(), reviewers)
        self.assertEqual(result['launches_started'], 2)
        self.land_reviewed_commit()
        self.assertEqual((self.repo / 'issue-c.txt').read_text(), 'author revision 2\n')

    def test_issue_change_during_review_invalidates_all_frozen_reports(self):
        self.prepare_one_issue()
        cli = self.bin / 'claude'
        cli.write_text(fixture.STAND_IN.replace('mode = os.environ.get("REVIEW_MODE")',
            'if axis == "standards":\n    pathlib.Path(os.environ["LIVE_FILE"]).write_text("concurrent fix\\n")\n'
            'mode = os.environ.get("REVIEW_MODE")'))
        self.env['LIVE_FILE'] = str(self.candidate / 'issue-c.txt')
        first = self.review(expected=2)
        self.assertIn('stale', first['error'])
        for axis in ('standards', 'spec', 'reuse'):
            capture = json.loads((self.log / (axis + '.json')).read_text())
            self.assertEqual(capture['files']['issue-c.txt'], '4\n')
            self.assertEqual(capture['prompt']['scope']['baseline'], self.baseline)
        self.run_cli('gate', '--session', str(self.session), expected=2)
        cli.write_text(fixture.STAND_IN)
        second = self.review()
        self.assertEqual(second['launches_started'], 2)
        self.assertIn('concurrent fix', second['scope']['diff'])
        self.run_cli('gate', '--session', str(self.session))

    def test_claude_coordinator_reviews_the_issue_scope_through_codex(self):
        self.use_claude_author()
        self.prepare_one_issue()
        result = self.review()
        for axis in ('standards', 'spec', 'reuse'):
            self.assertEqual(result['reviews'][axis]['tool'], 'codex')
            capture = json.loads((self.log / (axis + '.json')).read_text())
            self.assertEqual(set(capture['prompt']['scope']['paths']),
                             {'issue-c.txt'})
        self.assertEqual(result['scope']['baseline'], self.baseline)
        self.run_cli('gate', '--session', str(self.session))

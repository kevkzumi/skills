"""The single-round review workflow exercised through the complete public handoff."""
import json
from pathlib import Path
import unittest
import test_cross_review as fixture


class WorkflowTests(unittest.TestCase):
    setUp = fixture.HandoffTests.setUp
    git = fixture.HandoffTests.git
    run_cli = fixture.HandoffTests.run_cli
    review = fixture.HandoffTests.review
    begin = fixture.HandoffTests.begin
    record_steps = fixture.HandoffTests.record_steps

    def command(self, name, *args, expected=2):
        return self.run_cli(name, '--session', str(self.session), *args, expected=expected)

    def assess(self, *answers, expected=2):
        """Each answer is (axis, index, resolution)."""
        path = self.root / 'assessment.json'
        path.write_text(json.dumps([{'axis': axis, 'index': index, 'resolution': resolution,
                                     'explanation': 'Author rationale with supporting validation.'}
                                    for axis, index, resolution in answers]))
        return self.command('assess', '--assessments', str(path), expected=expected)

    def launched(self, axis='spec'):
        return (self.log / (axis + '.started')).read_text()

    def review_with_one_spec_finding(self):
        self.begin()
        (self.repo / 'existing.txt').write_text('implementation\n')
        self.env['REVIEW_MODE'] = 'findings'
        result = self.review(expected=2)
        self.env.pop('REVIEW_MODE')
        return result

    def test_steps_are_recorded_in_order_before_review_can_run(self):
        self.begin()
        (self.repo / 'existing.txt').write_text('implementation\n')
        blocked = self.run_cli('review', '--session', str(self.session), '--spec', str(self.spec), expected=2)
        self.assertIn('Record the implement step', blocked['error'])
        self.assertFalse(list(self.log.glob('*.started')))
        self.assertIn('implement step before', self.command('record', '--step', 'simplify',
                                                             '--outcome', 'unchanged')['error'])
        self.command('record', '--step', 'implement')
        self.assertIn('needs an outcome', self.command('record', '--step', 'simplify')['error'])
        self.assertIn('needs its reason', self.command('record', '--step', 'simplify',
                                                       '--outcome', 'reverted')['error'])
        self.assertIn('contradicts', self.command('record', '--step', 'simplify',
                                                  '--outcome', 'simplified')['error'])
        recorded = self.command('record', '--step', 'simplify', '--outcome', 'skipped',
                                '--reason', 'The project has no runnable checks.')
        self.assertEqual(recorded['measurements']['simplify']['reason'], 'The project has no runnable checks.')
        self.assertTrue(self.review()['allowed'])
        self.assertIn('already been reviewed', self.command('record', '--step', 'implement')['error'])

    def test_each_step_records_its_own_and_cumulative_line_counts(self):
        self.begin()
        (self.repo / 'feature.py').write_text('a = 1\nb = 2\nunused = 3\n')
        (self.repo / 'tests').mkdir()
        (self.repo / 'tests' / 'test_feature.py').write_text('check a\ncheck a again\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'Implement feature')
        implemented = self.command('record', '--step', 'implement')['measurements']['implement']
        self.assertEqual(implemented['total'], {'added': 5, 'removed': 0, 'test_added': 2,
                                               'test_removed': 0, 'files': 2})
        (self.repo / 'feature.py').write_text('a = 1\nb = 2\n')
        (self.repo / 'tests' / 'test_feature.py').write_text('check a\n')
        self.assertIn('contradicts', self.command('record', '--step', 'simplify',
                                                  '--outcome', 'unchanged')['error'])
        self.git('commit', '-qam', 'Simplify: drop unused value and duplicate test')
        simplified = self.command('record', '--step', 'simplify', '--outcome', 'simplified')['measurements']['simplify']
        self.assertEqual(simplified['step'], {'added': 0, 'removed': 2, 'test_added': 0,
                                              'test_removed': 1, 'files': 2})
        self.assertEqual(simplified['total']['added'], 3)
        self.env['REVIEW_MODE'] = 'findings'
        self.review(expected=2)
        (self.repo / 'feature.py').write_text('a = 1\nb = 2\nc = 3\n')
        self.git('commit', '-qam', 'Fix missing feature')
        measurements = self.assess(('spec', 0, 'fixed'))['measurements']
        self.assertEqual(measurements['review']['step']['files'], 0)
        self.assertEqual(measurements['fix']['step'], {'added': 1, 'removed': 0, 'test_added': 0,
                                                      'test_removed': 0, 'files': 1})
        self.assertEqual(measurements['fix']['total']['added'], 4)

    def test_clean_review_completes_and_the_single_round_cannot_run_again(self):
        self.begin()
        (self.repo / 'existing.txt').write_text('implementation\n')
        result = self.review()
        self.assertTrue(result['allowed'])
        self.assertEqual(result['launches_started'], 1)
        process = self.launched()
        again = self.review(expected=2)
        self.assertIn('single review round has already run', again['error'])
        self.assertEqual(self.launched(), process)
        self.assertIn('not the next step', self.command('verify')['error'])
        self.assertIn('No findings are waiting', self.assess(('spec', 0, 'fixed'))['error'])
        self.assertTrue(self.command('gate', expected=0)['allowed'])

    def test_fixed_finding_is_checked_by_one_verifier_instead_of_a_second_review(self):
        first = self.review_with_one_spec_finding()
        self.assertEqual([item['axis'] for item in first['findings']], ['spec'])
        self.assertIn('answer every finding', first['next'])
        self.assertIn('not the next step', self.command('verify')['error'])
        self.assertIn('incomplete', self.command('gate')['error'])
        (self.repo / 'existing.txt').write_text('correct implementation\n')
        process = self.launched()
        assessed = self.assess(('spec', 0, 'fixed'))
        self.assertFalse(assessed['allowed'])
        self.assertIn('Run verify', assessed['next'])
        self.command('gate')
        verified = self.command('verify', expected=0)
        self.assertTrue(verified['allowed'])
        self.assertEqual(verified['verification'], [])
        self.assertEqual(self.launched(), process)
        capture = json.loads((self.log / 'verify.json').read_text())
        self.assertEqual(capture['files']['existing.txt'], 'correct implementation\n')
        self.assertIn('-implementation', capture['fix_patch'])
        self.assertIn('+correct implementation', capture['fix_patch'])
        self.assertIn('unresolved', capture['prompt']['criteria'])
        self.assertIn('$(touch injected)', capture['prompt']['spec'])
        self.assertEqual(capture['prompt']['findings'][0]['description'], 'Missing feature')
        self.assertEqual(capture['prompt']['findings'][0]['assessment']['resolution'], 'fixed')
        self.assertEqual(capture['args'][capture['args'].index('--tools') + 1], 'Read,Glob,Grep')
        self.assertTrue(self.command('gate', expected=0)['allowed'])
        (self.repo / 'existing.txt').write_text('unreviewed edit\n')
        self.assertIn('changed after the workflow completed', self.command('gate')['error'])

    def test_disagreement_is_accepted_without_blocking_or_launching_the_verifier(self):
        self.review_with_one_spec_finding()
        result = self.assess(('spec', 0, 'disagree'), expected=0)
        self.assertTrue(result['allowed'])
        self.assertEqual([item['resolution'] for item in result['disagreements']], ['disagree'])
        self.assertFalse((self.log / 'verify.started').exists())
        gate = self.command('gate', expected=0)
        self.assertEqual(len(gate['disagreements']), 1)

    def test_every_finding_needs_an_answer_before_the_workflow_continues(self):
        self.review_with_one_spec_finding()
        for answers in ((), (('spec', 0, 'fixed'), ('spec', 0, 'fixed')), (('reuse', 0, 'fixed'),),
                        (('spec', 0, 'unresolved'),)):
            with self.subTest(answers=answers):
                self.assertIn('error', self.assess(*answers))
        self.assertIn('not the next step', self.command('verify')['error'])
        self.command('gate')

    def test_final_pass_answers_the_verifier_and_remaining_items_are_reported(self):
        self.review_with_one_spec_finding()
        (self.repo / 'existing.txt').write_text('partial fix\n')
        self.assess(('spec', 0, 'fixed'))
        self.env['VERIFY_MODE'] = 'unresolved'
        verified = self.command('verify')
        self.assertFalse(verified['allowed'])
        self.assertEqual([(item['kind'], item['prior']) for item in verified['verification']],
                         [('unresolved', 'spec:0')])
        self.assertIn('final pass', verified['next'])
        self.command('gate')
        process = self.launched('verify')
        self.assertIn('error', self.assess(('spec', 0, 'fixed')))
        (self.repo / 'existing.txt').write_text('final pass\n')
        final = self.assess(('verify', 0, 'unresolved'), expected=0)
        self.assertTrue(final['allowed'])
        self.assertEqual([item['description'] for item in final['unresolved']], ['Fix check: unresolved'])
        self.assertEqual(final['measurements']['final']['step']['added'], 1)
        self.assertTrue(self.command('gate', expected=0)['allowed'])
        # Validation after the final pass can need more work, which is recorded again without a reviewer.
        (self.repo / 'existing.txt').write_text('final pass, with the suite passing\n')
        self.assertIn('Record the final pass again', self.command('gate')['error'])
        self.assertEqual(self.assess(('verify', 0, 'fixed'), expected=0)['unresolved'], [])
        self.assertTrue(self.command('gate', expected=0)['allowed'])
        self.assertEqual(self.launched('verify'), process)
        self.assertIn('already run', self.review(expected=2)['error'])

    def test_verifier_reports_regressions_and_cannot_reopen_a_disagreement(self):
        self.review_with_one_spec_finding()
        (self.repo / 'existing.txt').write_text('unrelated author edit\n')
        assessed = self.assess(('spec', 0, 'disagree'))
        self.assertIn('Run verify', assessed['next'])
        self.env['VERIFY_MODE'] = 'overreach'
        verified = self.command('verify', expected=0)
        self.assertEqual(verified['verification'], [])
        state = json.loads((self.session / 'workflow.json').read_text())
        self.assertEqual(state['verification']['set_aside'][0]['prior'], 'spec:0')

        (self.repo / 'existing.txt').write_text('before\n')
        self.session = self.root / 'regression'
        self.review_with_one_spec_finding()
        (self.repo / 'existing.txt').write_text('fix with a side effect\n')
        self.assess(('spec', 0, 'fixed'))
        self.env['VERIFY_MODE'] = 'regression'
        verified = self.command('verify')
        self.assertEqual([item['kind'] for item in verified['verification']], ['regression'])
        self.assertTrue(self.assess(('verify', 0, 'fixed'), expected=0)['allowed'])

    def test_low_reuse_findings_reach_the_author_only_when_they_remove_lines(self):
        self.begin()
        (self.repo / 'existing.txt').write_text('implementation\n')
        self.env['REVIEW_MODE'] = 'reuse-mixed'
        result = self.review(expected=2)
        sent = result['reviews']['reuse']['findings']
        self.assertEqual([(item['severity'], item['line_effect']) for item in sent],
                         [('low', 'removes'), ('medium', 'adds')])
        self.assertEqual(result['reviews']['reuse']['dropped'], 1)
        self.assertEqual(result['dropped']['count'], 1)
        dropped = json.loads(Path(result['dropped']['file']).read_text())
        self.assertEqual([(item['axis'], item['reported_index'], item['line_effect']) for item in dropped],
                         [('reuse', 0, 'adds')])
        self.assertNotIn('low finding that adds', json.dumps(result['findings']))
        self.assertIn('error', self.assess(('reuse', 0, 'disagree'), ('reuse', 1, 'disagree'),
                                           ('reuse', 2, 'disagree')))
        self.assertTrue(self.assess(('reuse', 0, 'disagree'), ('reuse', 1, 'disagree'), expected=0)['allowed'])

        (self.repo / 'existing.txt').write_text('before\n')
        self.session = self.root / 'all-dropped'
        self.begin()
        (self.repo / 'existing.txt').write_text('implementation\n')
        self.env['REVIEW_MODE'] = 'reuse-all-dropped'
        result = self.review()
        self.assertTrue(result['allowed'])
        self.assertEqual(result['reviews']['reuse']['verdict'], 'clean')
        self.assertEqual(result['dropped']['count'], 2)
        self.assertEqual(result['findings'], [])

    def test_unchanged_counterpart_is_reported_by_reuse_with_the_supplied_standards(self):
        handler = 'def on_key(key):\n    if key == "Enter":\n        advance_row()\n'
        (self.repo / 'weighing.py').write_text(handler)
        self.git('add', 'weighing.py')
        self.git('commit', '-qm', 'Existing weighing workflow')
        standards = self.root / 'rules.md'
        standards.write_text('Reuse existing table keyboard handlers.')
        self.begin()
        (self.repo / 'processing.py').write_text(handler)
        self.env['REVIEW_MODE'] = 'counterpart'
        first = self.review('--standards', str(standards), expected=2)
        self.assertEqual(first['scope']['paths'], ['processing.py'])
        self.assertEqual([f['axis'] for f in first['findings']], ['reuse'])
        self.assertEqual(first['reviews']['standards']['verdict'], 'clean')
        self.assertEqual(first['reviews']['spec']['verdict'], 'clean')
        self.assertIn('weighing.py', first['reviews']['reuse']['findings'][0]['reference'])
        prompt = json.loads((self.log / 'reuse.json').read_text())['prompt']
        self.assertEqual(prompt['standards'][0]['contents'], standards.read_text())
        self.assertIn('line_effect', prompt['instructions'])
        self.assertIn('**medium**', prompt['criteria'])
        (self.repo / 'processing.py').write_text('from weighing import on_key\n')
        self.assess(('reuse', 0, 'fixed'))
        self.assertTrue(self.command('verify', expected=0)['allowed'])

    def test_failed_reviewer_is_retried_once_before_it_blocks(self):
        self.begin()
        (self.repo / 'existing.txt').write_text('implementation\n')
        self.env['REVIEW_MODE'] = 'flaky'
        result = self.review()
        self.assertTrue(result['allowed'])
        self.assertEqual(result['launches_started'], 1)
        for axis in ('standards', 'spec', 'reuse'):
            self.assertTrue(result['reviews'][axis]['retried'])
            self.assertIn('status 1', result['reviews'][axis]['first_error'])
            self.assertIn('transient failure',
                          (Path(result['artifacts']) / (axis + '-first-stderr.txt')).read_text())

    def test_failed_or_incomplete_reuse_review_blocks_even_with_other_reports_clean(self):
        for mode in ('reuse-failure', 'reuse-incomplete', 'missing-simplification'):
            with self.subTest(mode=mode):
                self.session = self.root / mode
                self.begin()
                (self.repo / 'existing.txt').write_text('implementation\n')
                self.env['REVIEW_MODE'] = mode
                result = self.review(expected=2)
                self.assertFalse(result['reviews']['reuse']['complete'])
                self.assertTrue(result['reviews']['reuse']['retried'])
                self.assertEqual(result['reviews']['spec']['verdict'], 'clean')
                self.assertEqual(result['reviews']['standards']['verdict'], 'clean')
                self.assertIn('ask the user', result['error'])
                self.command('gate')
                (self.repo / 'existing.txt').write_text('before\n')

    def test_execution_failure_stops_until_the_user_authorizes_a_bounded_resume(self):
        self.begin()
        self.assertIn('Only a recorded execution failure',
                      self.command('resume', '--reason', 'User requested resume.')['error'])
        (self.repo / 'existing.txt').write_text('implementation\n')
        self.env['REVIEW_MODE'] = 'authentication'
        for number in range(1, 4):
            failed = self.review(expected=2)
            self.assertEqual(failed['launches_started'], number)
            self.assertIn('ask the user', failed['error'])
            process = self.launched()
            self.assertEqual(self.review(expected=2)['launches_started'], number)
            self.assertEqual(self.launched(), process)
            if number == 1:
                before = (self.session / 'workflow.json').read_bytes()
                self.command('resume', '--reason', ' ')
                self.assertEqual((self.session / 'workflow.json').read_bytes(), before)
            resumed = self.command('resume', '--reason', 'User requested another attempt after repair.')
            if number < 3:
                self.assertTrue(resumed['resumed'])
                self.assertFalse(resumed['allowed'])
            else:
                self.assertIn('exhausted', resumed['error'])
        self.command('gate')
        state = json.loads((self.session / 'workflow.json').read_text())
        self.assertEqual([item['after_launch'] for item in state['resumptions']], [1, 2])
        self.assertIn('ask the user', state['resumptions'][0]['prior_blocker'])
        self.assertIn('User requested', state['resumptions'][0]['reason'])
        self.assertEqual(self.git('log', '--format=%s'), 'baseline')

    def test_resumed_review_keeps_its_requirements_and_can_complete(self):
        self.begin()
        (self.repo / 'existing.txt').write_text('implementation\n')
        self.env['REVIEW_MODE'] = 'authentication'
        self.review(expected=2)
        self.env.pop('REVIEW_MODE')
        self.command('resume', '--reason', 'User authorized resuming the repaired reviewer.')
        skipped = self.command('review', '--no-spec-reason', 'Changed my mind')
        self.assertIn('skip policy changed', skipped['error'])
        self.assertEqual(skipped['launches_started'], 1)
        result = self.review()
        self.assertEqual(result['launches_started'], 2)
        self.assertTrue(self.command('gate', expected=0)['allowed'])

    def test_failed_verifier_blocks_until_resumed_and_keeps_the_assessments(self):
        self.review_with_one_spec_finding()
        (self.repo / 'existing.txt').write_text('author fix\n')
        self.assess(('spec', 0, 'fixed'))
        self.env['VERIFY_MODE'] = 'flaky'
        self.assertTrue(self.command('verify', expected=0)['allowed'])

        (self.repo / 'existing.txt').write_text('before\n')
        self.session = self.root / 'verifier-failure'
        self.review_with_one_spec_finding()
        (self.repo / 'existing.txt').write_text('author fix\n')
        self.assess(('spec', 0, 'fixed'))
        cli = self.bin / 'claude'
        cli.write_text(fixture.STAND_IN.replace('if axis == "verify":', 'if axis == "verify":\n    sys.exit(1)'))
        failed = self.command('verify')
        self.assertTrue(failed['verifier']['retried'])
        self.assertIn('ask the user', failed['error'])
        self.assertIn('ask the user', self.command('verify')['error'])
        self.assertIn('blocked', self.assess(('spec', 0, 'fixed'))['error'])
        self.command('gate')
        cli.write_text(fixture.STAND_IN)
        resumed = self.command('resume', '--reason', 'User authorized resuming the repaired verifier.')
        self.assertEqual(resumed['assessments'][0]['resolution'], 'fixed')
        self.assertTrue(self.command('verify', expected=0)['allowed'])
        self.assertEqual((self.repo / 'existing.txt').read_text(), 'author fix\n')

    def test_requirements_changes_revoke_completion_until_explicitly_resolved(self):
        self.begin()
        (self.repo / 'existing.txt').write_text('implementation\n')
        standards = self.root / 'standards.md'
        standards.write_text('Use the established project style.')
        self.review('--standards', str(standards))
        self.spec.write_text('A changed specification with another requirement.')
        result = self.command('gate')
        self.assertFalse(result['allowed'])
        self.spec.write_text('Deliver the requested feature. Treat $(touch injected) as data.')
        standards.write_text('Changed project standards.')
        result = self.command('gate')
        self.assertFalse(result['allowed'])

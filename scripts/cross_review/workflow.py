"""Persist the single-round review workflow independently of the author's completion action."""
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess

from . import providers, runner, scope


# Launches per stage, counting failed and stale ones, so retries stay bounded.
ATTEMPTS = 3
OUTCOMES = ('simplified', 'unchanged', 'reverted', 'skipped')
INCOMPLETE = 'External review is incomplete after one automatic retry; preserve the work and ask the user.'
EXHAUSTED = 'Reviewer launch attempts are exhausted; present the remaining work to the user.'
NEXT = {
    'record': 'Record the implement step, then the simplify step, before review.',
    'review': 'Run review.',
    'assess': 'Make and validate the accepted fixes, then answer every finding with assess.',
    'verify': 'Run verify so the fixes are checked.',
    'final': "Make the final pass on the verifier's findings, validate, then record it with assess.",
    'gate': 'Run gate immediately before the completion action.',
}


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def now():
    return datetime.now(timezone.utc).isoformat()


def state(directory):
    path = directory / 'workflow.json'
    return json.loads(path.read_text()) if path.exists() else {'launches': [], 'steps': {}}


def findings(reviews):
    return [dict(finding, axis=axis, index=index)
            for axis, report in reviews.items()
            for index, finding in enumerate(report.get('findings', []))]


def verifier_findings(data):
    return [dict(finding, axis=providers.VERIFY, index=index)
            for index, finding in enumerate(data.get('verification', {}).get('findings', []))]


def stage(data):
    if 'simplify' not in data['steps']:
        return 'record'
    if 'review' not in data:
        return 'review'
    if findings(data['review']['reviews']) and 'assessments' not in data:
        return 'assess'
    if data.get('verify_required') and 'verification' not in data:
        return 'verify'
    if verifier_findings(data) and 'final_assessments' not in data:
        return 'final'
    return 'gate'


def outcome(data, directory, result=None):
    reviews = data.get('review', {}).get('reviews', {})
    answers = {item['index']: item for item in data.get('final_assessments', [])}
    report = {
        'allowed': bool(data.get('completed')) and not data.get('terminal'),
        'next': NEXT[stage(data)],
        'launches_started': len(data['launches']),
        'reviews': reviews,
        'findings': findings(reviews),
        'dropped': {'count': len(data.get('dropped', [])), 'file': str(directory / 'dropped-findings.json')},
        'assessments': data.get('assessments', []),
        'disagreements': [item for item in data.get('assessments', []) if item['resolution'] == 'disagree'],
        'verification': verifier_findings(data),
        'unresolved': [dict(finding, resolution=answers[finding['index']]['resolution'],
                            explanation=answers[finding['index']]['explanation'])
                       for finding in verifier_findings(data)
                       if finding['index'] in answers and answers[finding['index']]['resolution'] != 'fixed'],
        'measurements': data['steps'],
    }
    if data.get('terminal'):
        report['error'] = data['terminal']
    report.update(result or {})
    if 'error' in report:
        report['allowed'] = False
    return report


def save(data, directory, result=None, artifacts=None):
    report = outcome(data, directory, result)
    if artifacts:
        write(artifacts / 'result.json', report)
    write(directory / 'workflow.json', data)
    write(directory / 'result.json', report)
    return report


def launch(data, directory, kind):
    count = sum(item['stage'] == kind for item in data['launches'])
    if count >= ATTEMPTS:
        return None
    artifacts = directory / '{}-{}'.format(kind, count + 1)
    artifacts.mkdir()
    data['launches'].append({'stage': kind, 'artifacts': str(artifacts), 'completed': False})
    write(directory / 'workflow.json', data)
    return artifacts


def reviews_complete(reports, policy):
    for axis in providers.AXES:
        report = reports.get(axis, {})
        if axis == 'spec' and policy.get('skip_reason'):
            if (not isinstance(report, dict) or report.get('axis') != axis
                    or report.get('skipped') is not True or report.get('reason') != policy['skip_reason']):
                return False
            continue
        try:
            providers.validate_report(report, axis)
        except ValueError:
            return False
    return True


def requirements_unchanged(policy):
    sources = list(policy['standards'])
    if policy.get('spec_source'):
        sources.append({'source': policy['spec_source'], 'contents': policy['spec']})
    try:
        return all(Path(source['source']).read_text() == source['contents'] for source in sources)
    except OSError:
        return False


def record(session, directory, step, result=None, reason=None):
    data = state(directory)
    reason = (reason or '').strip()
    if 'review' in data:
        raise ValueError('Steps are recorded before review; this session has already been reviewed.')
    if step == 'implement':
        if result or reason:
            raise ValueError('Only the simplify step takes an outcome and reason.')
        data['steps'] = {'implement': dict(scope.measure(session), at=now())}
    else:
        if 'implement' not in data['steps']:
            raise ValueError('Record the implement step before the simplify step.')
        if result not in OUTCOMES:
            raise ValueError('The simplify step needs an outcome: ' + ', '.join(OUTCOMES) + '.')
        if result in ('reverted', 'skipped') and not reason:
            raise ValueError('A reverted or skipped simplification needs its reason.')
        entry = scope.measure(session, data['steps']['implement']['tree'])
        if (result == 'simplified') == (entry['tree'] == data['steps']['implement']['tree']):
            raise ValueError('The recorded outcome contradicts the working state: only a simplified outcome '
                             'changes the implementation.')
        data['steps']['simplify'] = dict(entry, at=now(), outcome=result, reason=reason)
    return save(data, directory)


def review(session, directory, spec, standards, timeout, skip_reason, spec_source=None):
    data = state(directory)
    current = stage(data)
    # Fix the requirements and skip policy for this workflow, so a failed axis cannot be bypassed.
    policy = {'spec': spec, 'standards': standards, 'skip_reason': skip_reason, 'spec_source': spec_source}
    blocker = data.get('terminal')
    if not blocker and current != 'review':
        blocker = NEXT[current] if current == 'record' else 'The single review round has already run. ' + NEXT[current]
    if not blocker and data.get('policy', policy) != policy:
        blocker = 'Review requirements or Spec skip policy changed during this workflow.'
    if blocker:
        return save(data, directory, {'error': blocker})
    data['policy'] = policy
    artifacts = launch(data, directory, 'review')
    if artifacts is None:
        return save(data, directory, {'error': EXHAUSTED})
    result = {'artifacts': str(artifacts)}
    try:
        reviewed = scope.snapshot(session, artifacts)
        reports = runner.run(session, reviewed, artifacts, spec, standards, timeout, skip_reason)
        result.update(scope=reviewed)
        if not reviews_complete(reports, policy):
            data['terminal'] = INCOMPLETE
            result.update(reviews=reports)
        elif not requirements_unchanged(policy):
            result.update(reviews=reports,
                          error='Review requirements changed during review; results are stale. Run review again.')
        elif not scope.unchanged(session, reviewed):
            result.update(reviews=reports,
                          error='Implementation changed during review; results are stale. Run review again.')
        else:
            sent, dropped = {}, []
            for axis, report in reports.items():
                kept = []
                for index, finding in enumerate(report.get('findings', [])):
                    if providers.dropped(axis, finding):
                        dropped.append(dict(finding, axis=axis, reported_index=index))
                    else:
                        kept.append(finding)
                sent[axis] = report if report.get('skipped') else dict(
                    report, findings=kept, verdict='findings' if kept else 'clean',
                    dropped=len(report['findings']) - len(kept))
            data['launches'][-1]['completed'] = True
            data['review'] = {'reviews': sent, 'head': reviewed['head'], 'tree': reviewed['tree'],
                              'artifacts': str(artifacts)}
            data['dropped'] = dropped
            write(directory / 'dropped-findings.json', dropped)
            data['steps']['review'] = dict(scope.measure(session, data['steps']['simplify']['tree'], reviewed), at=now())
            if not findings(sent):
                data['completed'] = {'stage': 'review', 'head': reviewed['head'], 'tree': reviewed['tree']}
    except Exception as error:
        data['terminal'] = 'Review could not complete: {}'.format(error)
    return save(data, directory, result, artifacts)


def assess(session, directory, assessments):
    data = state(directory)
    current = stage(data)
    if data.get('terminal'):
        raise ValueError('The workflow is blocked: ' + data['terminal'])
    # The final pass can be recorded again, because validation may require more work after it.
    final = current == 'final' or data.get('completed', {}).get('stage') == 'final'
    if final:
        expected, resolutions = verifier_findings(data), ('fixed', 'disagree', 'unresolved')
    elif current in ('assess', 'verify'):
        expected, resolutions = findings(data['review']['reviews']), ('fixed', 'disagree')
    else:
        raise ValueError("No findings are waiting for the author's assessment. " + NEXT[current])
    if not isinstance(assessments, list):
        raise ValueError('Assessments must be a list of axis, index, resolution, and explanation objects.')
    actual = []
    for item in assessments:
        if (not isinstance(item, dict) or not isinstance(item.get('axis'), str)
                or type(item.get('index')) is not int or item.get('resolution') not in resolutions
                or not isinstance(item.get('explanation'), str) or not item['explanation'].strip()):
            raise ValueError('Each finding needs an assessment of {} with an explanation.'.format(' or '.join(resolutions)))
        actual.append((item['axis'], item['index']))
    if len(actual) != len(expected) or set(actual) != {(item['axis'], item['index']) for item in expected}:
        raise ValueError('Assess every current finding exactly once; none may be silently dismissed.')
    current_state = scope.scoped_state(session)
    position = {'head': current_state['head'], 'tree': current_state['tree']}
    if final:
        data['final_assessments'] = assessments
        data['steps']['final'] = dict(scope.measure(session, data['verification']['tree'], current_state), at=now())
        data['completed'] = dict(position, stage='final')
    else:
        data['assessments'] = assessments
        data['steps']['fix'] = dict(scope.measure(session, data['review']['tree'], current_state), at=now())
        data['verify_required'] = (current_state['tree'] != data['review']['tree']
                                   or any(item['resolution'] == 'fixed' for item in assessments))
        data.pop('completed', None)
        if not data['verify_required']:
            data['completed'] = dict(position, stage='assess')
    return save(data, directory)


def verify(session, directory, timeout):
    data = state(directory)
    current = stage(data)
    blocker = data.get('terminal')
    if not blocker and current != 'verify':
        blocker = 'Verification is not the next step. ' + NEXT[current]
    if not blocker and not requirements_unchanged(data['policy']):
        blocker = 'Review requirements changed during this workflow.'
    if blocker:
        return save(data, directory, {'error': blocker})
    artifacts = launch(data, directory, 'verify')
    if artifacts is None:
        return save(data, directory, {'error': EXHAUSTED})
    result = {'artifacts': str(artifacts)}
    try:
        verified = scope.snapshot(session, artifacts)
        (artifacts / 'fix.patch').write_text(scope.patch(session, data['review']['tree'], verified['tree']))
        answers = {(item['axis'], item['index']): item for item in data['assessments']}
        answered = [dict(finding, assessment=answers[(finding['axis'], finding['index'])])
                    for finding in findings(data['review']['reviews'])]
        policy = data['policy']
        report = runner.verify(session, verified, artifacts, policy['spec'], policy['standards'], answered, timeout)
        result.update(scope=verified)
        if not report.get('complete'):
            data['terminal'] = INCOMPLETE
            result.update(verifier=report)
        elif not scope.unchanged(session, verified):
            result.update(error='Implementation changed during verification; results are stale. Run verify again.')
        else:
            # A disagreement is accepted, so only fixed findings can be reported as unresolved.
            fixed = {'{}:{}'.format(*key) for key, item in answers.items() if item['resolution'] == 'fixed'}
            kept = [finding for finding in report['findings']
                    if finding['kind'] == 'regression' or finding['prior'] in fixed]
            data['launches'][-1]['completed'] = True
            data['verification'] = {
                'findings': kept, 'set_aside': [finding for finding in report['findings'] if finding not in kept],
                'summary': report['summary'], 'tool': report['tool'], 'resolved_models': report['resolved_models'],
                'head': verified['head'], 'tree': verified['tree'], 'artifacts': str(artifacts)}
            data['steps']['fix'] = dict(scope.measure(session, data['review']['tree'], verified), at=now())
            if not kept:
                data['completed'] = {'stage': 'verify', 'head': verified['head'], 'tree': verified['tree']}
    except Exception as error:
        data['terminal'] = 'Verification could not complete: {}'.format(error)
    return save(data, directory, result, artifacts)


def resume(directory, reason):
    data = state(directory)
    blocker = data.get('terminal', '')
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError('Explicit user authorization and the repaired blocker must be recorded.')
    if not (blocker == INCOMPLETE or blocker.startswith(('Review could not complete: ',
                                                         'Verification could not complete: '))):
        raise ValueError('Only a recorded execution failure can be resumed.')
    pending = 'verify' if 'review' in data else 'review'
    if sum(item['stage'] == pending for item in data['launches']) >= ATTEMPTS:
        raise ValueError(EXHAUSTED)
    data.setdefault('resumptions', []).append({
        'authorized_at': now(), 'reason': reason.strip(),
        'after_launch': len(data['launches']), 'prior_blocker': blocker})
    del data['terminal']
    return dict(save(data, directory), resumed=True)


def gate(session, directory):
    data = state(directory)
    completed = data.get('completed')
    result = {}
    if data.get('terminal'):
        pass
    elif not completed:
        result['error'] = 'The workflow is incomplete. ' + NEXT[stage(data)]
    elif not requirements_unchanged(data['policy']):
        result['error'] = 'Review requirements changed after review; completion is blocked.'
    else:
        try:
            current = scope.scoped_state(session)
        except (ValueError, subprocess.CalledProcessError) as error:
            current = None
            result['error'] = 'Scope could not be confirmed: {}'.format(error)
        if current and (current['head'], current['tree']) != (completed['head'], completed['tree']):
            result['error'] = 'Implementation changed after the workflow completed. ' + (
                'Record the final pass again with assess.' if completed['stage'] == 'final'
                else 'Report the change to the user.')
        elif current:
            result['scope'] = dict(current, baseline=session['baseline'])
    return outcome(data, directory, result)

"""Persist the bounded review outcome independently of the author's completion action."""
import json
from datetime import datetime, timezone
from pathlib import Path

from . import providers, runner, scope


LIMIT = 3
INCOMPLETE = 'External review is incomplete; preserve the work and report the blocker.'
DISAGREEMENT = 'Unresolved author-reviewer disagreement; present it to the user.'


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def state(directory):
    path = directory / 'rounds.json'
    return json.loads(path.read_text()) if path.exists() else {'history': [], 'resolved_findings': []}


def findings(reviews):
    return [dict(finding, axis=axis, index=index)
            for axis, report in reviews.items()
            for index, finding in enumerate(report.get('findings', []))]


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


def retained_reviews(data, result):
    reviews = dict(result.get('reviews', {}))
    for entry in reversed(data['history']):
        for axis, report in entry.get('reviews', {}).items():
            current = reviews.get(axis, {})
            if (not (current.get('complete') or current.get('skipped'))
                    and (report.get('complete') or report.get('skipped'))):
                reviews[axis] = report
    return reviews


def outcome(data, result):
    return dict(result, rounds_started=len(data['history']),
                rounds_completed=sum(item.get('completed', False) for item in data['history']),
                resolved_findings=data['resolved_findings'],
                remaining_findings=data.get('remaining_findings', findings(result.get('reviews', {}))),
                disagreements=[item for item in data.get('assessments', [])
                               if item['resolution'] == 'disagree'])


def resume(directory, reason, reconsider_disagreements=False):
    data = state(directory)
    blocker = data.get('terminal', '')
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError('Explicit user authorization and the repaired blocker must be recorded.')
    if len(data['history']) >= LIMIT:
        raise ValueError('Three review rounds exhausted; resumption cannot reset the limit.')
    if reconsider_disagreements:
        if (blocker != DISAGREEMENT or not data['history']
                or not any(item['resolution'] == 'disagree' for item in data.get('assessments', []))):
            raise ValueError('Reconsideration requires recorded disagreements and explicit user authorization.')
    elif (not data['history'] or data['history'][-1].get('completed')
          or not (blocker == INCOMPLETE or blocker.startswith('Review could not complete: '))):
        raise ValueError('Only a recorded execution failure can be resumed; disagreements remain blocked.')
    data.setdefault('resumptions', []).append({
        'authorized_at': datetime.now(timezone.utc).isoformat(),
        'reason': reason.strip(), 'after_round': len(data['history']), 'prior_blocker': blocker,
        'reconsider_disagreements': reconsider_disagreements,
        'assessments': data.get('assessments', []),
    })
    del data['terminal']
    result = json.loads((directory / 'result.json').read_text())
    result.update(allowed=False, error='User authorized resumption; fresh external review is required.')
    result = outcome(data, result)
    write(directory / 'rounds.json', data)
    write(directory / 'result.json', result)
    return dict(result, resumed=True)


def assess(directory, assessments):
    data = state(directory)
    result = json.loads((directory / 'result.json').read_text())
    current = findings(retained_reviews(data, result))
    if not current or data.get('terminal'):
        raise ValueError('No findings are available for author assessment, or the workflow is blocked.')
    if not isinstance(assessments, list):
        raise ValueError('Assessments must be a list of axis, index, resolution, and explanation objects.')
    expected = {(item['axis'], item['index']) for item in current}
    actual = []
    for item in assessments:
        if (not isinstance(item, dict) or item.get('axis') not in providers.AXES
                or type(item.get('index')) is not int or item.get('resolution') not in ('fixed', 'disagree')
                or not isinstance(item.get('explanation'), str) or not item['explanation'].strip()):
            raise ValueError('Each finding needs a fixed/disagree assessment with an explanation.')
        actual.append((item['axis'], item['index']))
    if len(actual) != len(expected) or set(actual) != expected:
        raise ValueError('Assess every current finding exactly once; none may be silently dismissed.')
    data['assessments'] = assessments
    if any(item['resolution'] == 'disagree' for item in assessments):
        data['terminal'] = DISAGREEMENT
    result.update(allowed=False, error=data.get('terminal', 'Author fixes need fresh external review.'))
    result = outcome(data, result)
    write(directory / 'rounds.json', data)
    write(directory / 'result.json', result)
    return result


def requirements_unchanged(policy):
    sources = list(policy['standards'])
    if policy.get('spec_source'):
        sources.append({'source': policy['spec_source'], 'contents': policy['spec']})
    try:
        return all(Path(source['source']).read_text() == source['contents'] for source in sources)
    except OSError:
        return False


def review(session, directory, spec, standards, timeout, skip_reason, spec_source=None):
    data = state(directory)
    previous_result = json.loads((directory / 'result.json').read_text()) if (directory / 'result.json').exists() else {}
    previous_reviews = retained_reviews(data, previous_result)
    blocker = data.get('terminal')
    if len(data['history']) >= LIMIT:
        blocker = blocker or 'Three review rounds exhausted; present remaining work to the user.'
    if findings(previous_reviews) and not data.get('assessments'):
        blocker = blocker or 'Assess every finding and fix accepted issues before requesting another review.'
    if blocker:
        result = outcome(data, dict(previous_result, allowed=False, error=blocker))
        write(directory / 'result.json', result)
        return result
    # Fix the requirements and skip policy for this workflow, so a failed axis cannot be bypassed.
    policy = {'spec': spec, 'standards': standards, 'skip_reason': skip_reason, 'spec_source': spec_source}
    if data.get('policy', policy) != policy:
        result = outcome(data, dict(previous_result, allowed=False,
                                   error='Review requirements or Spec skip policy changed during this workflow.'))
        write(directory / 'result.json', result)
        return result
    data['policy'] = policy
    round_dir = directory / ('round-{}'.format(len(data['history']) + 1))
    round_dir.mkdir()
    data['history'].append({'artifacts': str(round_dir), 'completed': False})
    write(directory / 'rounds.json', data)
    write(directory / 'result.json', outcome(data, {'allowed': False, 'error': 'Review is incomplete.'}))
    previous = {}
    for axis, report in previous_reviews.items():
        previous[axis] = dict(report, author_assessments=[item for item in data.get('assessments', [])
                                                       if item['axis'] == axis])
    try:
        reviewed_scope = scope.snapshot(session, round_dir)
        reports = runner.run(session, reviewed_scope, round_dir, spec, standards, timeout,
                             skip_reason, previous=previous or None)
        completed = reviews_complete(reports, policy)
        data['history'][-1].update(completed=completed, reviews=reports)
        # A failed axis cannot establish that its previous findings were resolved.
        outstanding = dict(previous_reviews)
        outstanding.update({axis: report for axis, report in reports.items()
                            if report.get('complete') or report.get('skipped')})
        data['remaining_findings'] = findings(outstanding)
        allowed = completed and not findings(reports)
        result = {'allowed': bool(allowed), 'scope': reviewed_scope, 'reviews': reports,
                  'artifacts': str(round_dir)}
        if not completed:
            data['terminal'] = INCOMPLETE
            result['error'] = data['terminal']
        elif not requirements_unchanged(policy):
            result.update(allowed=False, error='Review requirements changed during review; results are stale.')
        elif not scope.unchanged(session, reviewed_scope):
            result.update(allowed=False, error='Implementation changed during review; results are stale and fresh review is required.')
        else:
            for axis, previous_report in previous_reviews.items():
                for index, finding in enumerate(previous_report.get('findings', [])):
                    if finding not in reports.get(axis, {}).get('findings', []):
                        data['resolved_findings'].append(dict(finding, axis=axis, index=index))
        if findings(reports):
            result['error'] = ('Three review rounds exhausted; remaining findings block completion.'
                               if len(data['history']) == LIMIT else 'Author fixes and fresh review are required.')
        data.pop('assessments', None)
    except Exception as error:
        data['terminal'] = 'Review could not complete: {}'.format(error)
        result = dict(previous_result, allowed=False, error=data['terminal'], artifacts=str(round_dir))
    result = outcome(data, result)
    write(round_dir / 'result.json', result)
    write(directory / 'rounds.json', data)
    write(directory / 'result.json', result)
    return result


def gate(session, directory):
    data = state(directory)
    result = json.loads((directory / 'result.json').read_text())
    if data.get('terminal'):
        result.update(allowed=False, error=data['terminal'])
    elif result.get('allowed') and not reviews_complete(result.get('reviews', {}), data['policy']):
        result.update(allowed=False, error='Completion requires Standards, Spec and Reuse & Simplification reports. '
                                          'Historical reports remain available. Run fresh review.')
    elif result.get('allowed') and findings(result['reviews']):
        result.update(allowed=False, error='Unresolved findings block completion.')
    elif result.get('allowed') and not requirements_unchanged(data['policy']):
        result.update(allowed=False, error='Review requirements changed after review; completion is blocked.')
    elif result.get('allowed') and not scope.unchanged(session, result['scope']):
        result.update(allowed=False, error='Implementation changed after review; fresh review required.')
    return outcome(data, result)

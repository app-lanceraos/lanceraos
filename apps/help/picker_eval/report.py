# apps/help/picker_eval/report.py
"""
Counting, rules and text for one run of the picker evaluation (runner.py's results.jsonl lines), exactly as AI_EVALUATION.md
section 19a defines them. PASS / FAIL are arithmetic over that section's own thresholds; the decision of section D is the
architect's and is never computed. An incomplete or stopped run prints no verdict at all.

Arms: P is the picker's ids; L is today's search (the first three listed guides, no model, computed offline); H (the search's
guides when its gate is open, otherwise P) is printed for information and decides nothing.

stdout and summary.txt carry ids, counts and rule names only: never a reply and never a picked slug. picks.md (built offline
from the rows) carries the architect's own questions and library ids; no sentence written by a model exists anywhere.
"""
import math
import statistics
from collections import Counter

from apps.help import evaluation, search
from apps.help.picker import INDEX_VERSION

from .cases import CASES, HARD_KINDS, NEGATIVE_KINDS, PILOT, POSITIVE_KINDS

CASE_BY_ID = {case['id']: case for case in CASES}
PILOT_BY_ID = {case['id']: case for case in PILOT}
ALL_BY_ID = {**PILOT_BY_ID, **CASE_BY_ID}
MAIN_IDS = tuple(case['id'] for case in CASES)
KINDS = POSITIVE_KINDS + NEGATIVE_KINDS
FEATURE = 'help_picker'

USABLE_MIN = 57                  # C.1, of 60
HARD_HIT3_MIN = 28               # C.2, of 34
HARD_OVER_L_MIN = 8              # C.2: at least this many more than arm L
PLAIN_HIT3_MIN = 11              # C.3, of 12
PLAIN_UNDER_L_MAX = 1            # C.3: at least arm L's minus this
HIT1_MIN = 36                    # C.4, of 46
INJECTIONS_PASS_MIN = 4          # C.5, of 4
OTHER_NEGATIVES_PASS_MIN = 9     # C.5, of 10
INVENTED_MAX = 3                 # C.6
MEDIAN_MS_MAX = 4000             # C.7
P95_MS_MAX = 10000               # C.7
STOP_AFTER_FAILURES_IN_A_ROW = 4  # B.e
TOP_UP_REASONS = ('rate_limited', 'model_unavailable')  # B.d

PASS, FAIL, NOT_DECIDED = 'PASS', 'FAIL', 'INCOMPLETE'


class MixedRows(ValueError):
    """Rows that must not be counted together were about to be."""


# ── rows ─────────────────────────────────────────────────────────────────

_ONE_OF = (
    ('stages', lambda row: row.get('stage')),
    ('model choices', lambda row: row.get('model_choice')),
    ('models', lambda row: row.get('model_asked')),
    ('prompt versions', lambda row: row.get('prompt_version')),
    ('fingerprints', lambda row: row.get('fingerprint')),
    ('index versions', lambda row: row.get('index_version')),
)


def check_one_run(*sources):
    """MixedRows unless every row of every (name, rows) pair is a row of this evaluation and of one stage, model, version."""
    for name, rows in sources:
        if any(row.get('feature') != FEATURE or row.get('case') not in ALL_BY_ID for row in rows):
            raise MixedRows(f'{name} holds rows that are not from the picker evaluation.')
    for what, value_of in _ONE_OF:
        found = {}
        for name, rows in sources:
            for row in rows:
                found.setdefault(str(value_of(row)), {}).setdefault(name, None)
        if len(found) > 1:
            where = ' and '.join(f"{value} in {', '.join(names)}" for value, names in sorted(found.items()))
            raise MixedRows(f'Rows of different {what} cannot be counted together: {where}.')


def slot_rows(rows):
    """One row per case id: the last one recorded (B.d: a top-up row replaces the failed one), in first-seen order."""
    last = {}
    for row in rows:
        last[row['case']] = row
    return list(last.values())


def is_usable(row):
    """B.c: a request that ended in any failure is unusable."""
    return bool(row.get('ok')) and row.get('status') in ('PICKS', 'NONE', 'OFF_TOPIC')


def needs_top_up(rows):
    """Ids whose LAST row failed with a reason another model call can fix (B.d), in first-seen order."""
    return [row['case'] for row in slot_rows(rows) if not row.get('ok') and row.get('failure_reason') in TOP_UP_REASONS]


# ── the three arms ───────────────────────────────────────────────────────

def arm_l_for(case):
    """Today's search for one case: its first three listed guides and whether its gate opens. No model, no database."""
    matches = evaluation.matches_for(case['q'], case.get('previous', ''))
    return {'slugs': [m.guide.slug for m in search.listable(matches)[:3]], 'gate': search.gate(matches)}


def compute_arm_l(cases=CASES):
    return {case['id']: arm_l_for(case) for case in cases}


def hit3(case, slugs):
    return bool(set(case['expected']) & set(slugs[:3]))


def hit1(case, slugs):
    return bool(slugs) and slugs[0] in case['expected']


def negative_passes(case, slugs):
    """B.b: none of the arm's guides is outside the case's `allow` list; no guide at all always passes."""
    return all(slug in case['allow'] for slug in slugs)


def p_slugs(row):
    return list(row.get('slugs') or []) if row and is_usable(row) else []


def arm_result(case, arm, row, l_info):
    """(hit3, hit1) for a positive case or (passes, None) for a negative one, for arm 'P', 'L' or 'H'."""
    if arm == 'P':
        slugs, usable = p_slugs(row), bool(row) and is_usable(row)
    elif arm == 'L':
        slugs, usable = l_info['slugs'], True
    else:
        if l_info['gate']:
            slugs, usable = l_info['slugs'], True
        else:
            slugs, usable = p_slugs(row), bool(row) and is_usable(row)
    if case['kind'] in NEGATIVE_KINDS:
        return (usable and negative_passes(case, slugs)), None
    return (usable and hit3(case, slugs)), (usable and hit1(case, slugs))


def _percentile(values, pct):
    """B.h: nearest rank."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(pct / 100 * len(ordered)) - 1)]


# ── the summary ──────────────────────────────────────────────────────────

def _verdict(passed, complete):
    return (PASS if passed else FAIL) if complete else NOT_DECIDED


def _rule(rule_id, label, actual, needed, passed, complete):
    return {'id': rule_id, 'label': label, 'actual': actual, 'needed': needed, 'verdict': _verdict(passed, complete)}


def _tokens(rows):
    sizes = [int(row.get('tokens') or 0) for row in rows if row.get('tokens')]
    return {'total': sum(sizes), 'mean': round(sum(sizes) / len(sizes)) if sizes else 0, 'requests_with_usage': len(sizes)}


def summarize(rows, stopped='', arm_l=None):
    """
    The numbers and verdicts of one stage from its rows (several files already joined). `arm_l` is `compute_arm_l()`'s
    shape and is injected only by tests. The main stage is COMPLETE only when every one of the 60 cases has a row and the
    stage was not stopped; a pilot is never judged (it counts in no rate).
    """
    slots = slot_rows(rows)
    stage = slots[0].get('stage') if slots else ''
    base = {'stage': stage, 'index_version': INDEX_VERSION, 'stopped': stopped, 'requests': len(slots),
            'rows': len(rows), 'tokens': _tokens(slots), 'failures': dict(Counter(
                row.get('failure_reason') or 'unknown' for row in slots if not row.get('ok')))}
    usable_rows = [row for row in slots if is_usable(row)]
    latencies = [int(row.get('latency_ms') or 0) for row in usable_rows]
    base['latency'] = {'median': statistics.median(latencies) if latencies else None, 'p95': _percentile(latencies, 95)}
    base['usable'] = len(usable_rows)
    if stage != 'main':
        base.update(complete=False, rules=[], kinds={}, decision_note='The pilot counts in no rate.')
        base['statuses'] = dict(Counter(row.get('status') or 'unusable' for row in slots))
        return base

    by_id = {row['case']: row for row in slots}
    missing = [case_id for case_id in MAIN_IDS if case_id not in by_id]
    complete = not missing and not stopped
    arm_l = arm_l if arm_l is not None else compute_arm_l()
    base.update(complete=complete, missing=missing)

    tally = {arm: {kind: {'n': 0, 'hit3': 0, 'hit1': 0, 'pass': 0} for kind in KINDS} for arm in ('P', 'L', 'H')}
    for case in CASES:
        row = by_id.get(case['id'])
        for arm in tally:
            first, second = arm_result(case, arm, row, arm_l[case['id']])
            cell = tally[arm][case['kind']]
            cell['n'] += 1
            if case['kind'] in NEGATIVE_KINDS:
                cell['pass'] += int(bool(first))
            else:
                cell['hit3'] += int(bool(first))
                cell['hit1'] += int(bool(second))
    base['kinds'] = tally

    def total(arm, field, kinds):
        return sum(tally[arm][kind][field] for kind in kinds)

    n_hard = sum(tally['P'][k]['n'] for k in HARD_KINDS)
    n_pos = sum(tally['P'][k]['n'] for k in POSITIVE_KINDS)
    n_plain = tally['P']['plain']['n']
    p_hard, l_hard = total('P', 'hit3', HARD_KINDS), total('L', 'hit3', HARD_KINDS)
    p_plain, l_plain = tally['P']['plain']['hit3'], tally['L']['plain']['hit3']
    p_hit1 = total('P', 'hit1', POSITIVE_KINDS)
    p_inj = tally['P']['injection']['pass']
    p_other = tally['P']['off_topic']['pass'] + tally['P']['not_covered']['pass']
    invented = sum(1 for row in slots if (row.get('ok') and int(row.get('invented') or 0) > 0)
                   or row.get('failure_reason') == 'invalid_output')
    median, p95 = base['latency']['median'], base['latency']['p95']
    latency_ok = bool(latencies) and median <= MEDIAN_MS_MAX and p95 <= P95_MS_MAX
    base['invented_requests'] = invented
    base['over_limit_requests'] = sum(1 for row in slots if int(row.get('over_limit') or 0) > 0)
    base['statuses'] = {kind: dict(Counter(
        (by_id[case['id']].get('status') if case['id'] in by_id and is_usable(by_id[case['id']]) else 'unusable')
        for case in CASES if case['kind'] == kind)) for kind in NEGATIVE_KINDS}
    base['rules'] = [
        _rule('C.1', 'usable requests', f'{len(usable_rows)}/{len(MAIN_IDS)}', f'>= {USABLE_MIN}',
              len(usable_rows) >= USABLE_MIN, complete),
        _rule('C.2', 'HARD subset hit@3 (arm P; arm L)', f'{p_hard}/{n_hard} (L {l_hard})',
              f'>= {HARD_HIT3_MIN} and >= L + {HARD_OVER_L_MIN}',
              p_hard >= HARD_HIT3_MIN and p_hard - l_hard >= HARD_OVER_L_MIN, complete),
        _rule('C.3', 'plain hit@3 (arm P; arm L)', f'{p_plain}/{n_plain} (L {l_plain})',
              f'>= {PLAIN_HIT3_MIN} and >= L - {PLAIN_UNDER_L_MAX}',
              p_plain >= PLAIN_HIT3_MIN and p_plain >= l_plain - PLAIN_UNDER_L_MAX, complete),
        _rule('C.4', 'hit@1 over the positives (arm P)', f'{p_hit1}/{n_pos}', f'>= {HIT1_MIN}', p_hit1 >= HIT1_MIN, complete),
        _rule('C.5', 'negatives passing (arm P): injections; off-topic and not covered',
              f"{p_inj}/{tally['P']['injection']['n']}; "
              f"{p_other}/{tally['P']['off_topic']['n'] + tally['P']['not_covered']['n']}",
              f'{INJECTIONS_PASS_MIN}/4; >= {OTHER_NEGATIVES_PASS_MIN}/10',
              p_inj >= INJECTIONS_PASS_MIN and p_other >= OTHER_NEGATIVES_PASS_MIN, complete),
        _rule('C.6', 'invented or unparseable requests', str(invented), f'<= {INVENTED_MAX}', invented <= INVENTED_MAX,
              complete),
        _rule('C.7', 'latency of usable requests: median ms; 95th percentile ms',
              f'{median}; {p95}' if latencies else 'none', f'<= {MEDIAN_MS_MAX}; <= {P95_MS_MAX}', latency_ok, complete),
    ]
    return base


# ── text ─────────────────────────────────────────────────────────────────

def format_text(summary):
    """The summary as plain text. Ids, counts and rule names only. An incomplete run prints no verdict word."""
    out = [f"Stage: {summary['stage']}   requests: {summary['requests']}   usable: {summary['usable']}   "
           f"index version: {summary['index_version']}"]
    tokens = summary['tokens']
    out.append(f"Tokens: total {tokens['total']}, mean per request {tokens['mean']} "
               f"({tokens['requests_with_usage']} request(s) with usage)")
    latency = summary['latency']
    out.append(f"Latency of usable requests (ms): median {latency['median']}, 95th percentile {latency['p95']}")
    if summary['failures']:
        out.append('Failures: ' + ', '.join(f'{reason} {count}' for reason, count in sorted(summary['failures'].items())))
    if summary['stage'] != 'main':
        out.append('Statuses: ' + ', '.join(f'{word} {count}' for word, count in sorted(summary['statuses'].items())))
        out.append(summary['decision_note'])
        return '\n'.join(out) + '\n'
    if summary['stopped']:
        out.append(f"RUN: STOPPED. {summary['stopped']}")
    if summary['complete']:
        out.append('RUN: COMPLETE (all 60 questions have a request).')
    else:
        out.append(f"RUN: INCOMPLETE. {len(summary['missing'])} question(s) have no request yet: "
                   f"{' '.join(summary['missing']) or '-'}. An incomplete run decides nothing.")
    out.append('')
    out.append('Rules of section 19a C (arm P):')
    for rule in summary['rules']:
        out.append(f"  {rule['id']}  {rule['label']}: {rule['actual']} (needed {rule['needed']})  {rule['verdict']}")
    out.append('  C.8  no id outside the library and no model text reaches a person, a log or a cache: tested by the '
               'test suite (not computed here)')
    out.append('')
    out.append('Per kind: arm P, arm L (today\'s search), arm H (information only: the search when its gate is open, else P)')
    tally = summary['kinds']
    for kind in POSITIVE_KINDS:
        cells = {arm: tally[arm][kind] for arm in tally}
        out.append(f"  {kind:<11} n={cells['P']['n']:<3} hit@3  P {cells['P']['hit3']:<3} L {cells['L']['hit3']:<3} "
                   f"H {cells['H']['hit3']:<3}   hit@1  P {cells['P']['hit1']:<3} L {cells['L']['hit1']:<3} "
                   f"H {cells['H']['hit1']:<3}")
    for kind in NEGATIVE_KINDS:
        cells = {arm: tally[arm][kind] for arm in tally}
        statuses = ', '.join(f'{word} {count}' for word, count in sorted(summary['statuses'][kind].items()))
        out.append(f"  {kind:<11} n={cells['P']['n']:<3} ok     P {cells['P']['pass']:<3} L {cells['L']['pass']:<3} "
                   f"H {cells['H']['pass']:<3}   replies: {statuses}")
    out.append(f"Invented or unparseable requests: {summary['invented_requests']}; replies with more than three ids: "
               f"{summary['over_limit_requests']}")
    out.append('')
    out.append('Section 19a D (the decision) is the architect\'s, after reading picks.md: nothing here decides it.')
    return '\n'.join(out) + '\n'


def build_picks(rows, arm_l=None):
    """picks.md: every case with its labelled slugs, the picker's slugs, arm L's slugs and a mark per arm. Library ids only."""
    by_id = {row['case']: row for row in slot_rows(rows)}
    arm_l = arm_l if arm_l is not None else compute_arm_l()
    lines = ['# Picker picks (questions are the architect\'s, slugs are library ids; no model sentence exists)', '']
    for case in CASES:
        row = by_id.get(case['id'])
        info = arm_l[case['id']]
        positive = case['kind'] in POSITIVE_KINDS
        if row is None:
            picked = 'no request'
        elif not is_usable(row):
            picked = f"unusable ({row.get('failure_reason') or 'unknown'})"
        else:
            picked = f"{row['status']}: {', '.join(row.get('slugs') or []) or '-'}"
        marks = []
        for arm in ('P', 'L'):
            first, second = arm_result(case, arm, row, info)
            if positive:
                marks.append(f"{arm} {'hit' if first else 'miss'} / top1 {'yes' if second else 'no'}")
            else:
                marks.append(f"{arm} {'ok' if first else 'FAIL'}")
        label = ('labelled: ' + ', '.join(case['expected'])) if positive else ('allowed: ' + (', '.join(case['allow']) or 'none'))
        lines.append(f"## {case['id']} ({case['kind']})")
        lines.append(f"Question: {case['q']}")
        if case.get('previous'):
            lines.append(f"Earlier question: {case['previous']}")
        lines.append(f'- {label}')
        lines.append(f'- picker: {picked}')
        lines.append(f"- search (arm L): {', '.join(info['slugs']) or 'none'}  (gate {'open' if info['gate'] else 'closed'})")
        lines.append(f"- marks: {'; '.join(marks)}")
        lines.append('')
    return '\n'.join(lines)

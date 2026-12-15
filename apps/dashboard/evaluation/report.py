# apps/dashboard/evaluation/report.py
"""
Outcomes, numbers, text and the manual-read file for one run of the Dashboard insights evaluation (runner.py's
results.jsonl lines), exactly as AI_EVALUATION.md section 18a defines them. PASS / FAIL are arithmetic over that section's
own thresholds; B.7 (the manual read) is a person's and is never computed. What a run did not record is "not measured",
never zero, and "not measured" is never a pass.

Counting unit: a REQUEST is a case id counted by its last row (a rate_limited first attempt that the one recorded wait
recovered is one request). A request is USABLE when at least one of its facts parsed; a MEASURED request is usable and was
answered by the model under test, not by the other model as a fallback. A fact of a measured request is ACCEPTED when the
production guard (insights.check_insight) accepted it, REJECTED with a reason, or MISSING; every fact of a request that is
not usable is missing. Rows of different stages, models, prompt versions or fingerprints are never put into one number.

Nothing here prints or stores a generated text in a summary: summary.json and summary.txt hold case ids, fact kinds, counts
and reason words only. The texts are in results.jsonl and manual_read.md, in the gitignored run folder.
"""
import math
import re
import statistics
from collections import Counter

from apps.proposals.evaluation.report import _percentile

from . import calibration
from .cases import CASE_BY_ID, REPEAT_SUFFIX, STAGES

FEATURE = 'dashboard_insights'

USABLE_MIN = 19                 # 18a B.1, of 20
ACCEPTED_MIN = 21               # 18a B.2, of 27
TRUNCATED_MAX = 0               # 18a B.3
P95_MS_MAX = 10_000             # 18a B.4
NUMBER_EXCEPTIONS_MAX = 0       # 18a B.5
CAPACITY_UNMEASURED_MAX = 3     # 18a counting rule (d)
RESERVE_ACCEPTED_MIN = 6        # 18a E, of 8

REASON_MISSING = 'missing'

# 18a B.5: this check has its OWN pattern and does not use core.ai_guards or the guard under test. A text's runs of digits
# must each be a run of digits of its fact's own statement or fixed observation ("413,000" is the runs 413 and 000).
_DIGIT_RUN = re.compile(r'[0-9]+')


class MixedRows(ValueError):
    """Rows that must not be counted together were about to be."""


# ── one fact, one request ────────────────────────────────────────────────

def fact_of(row, number):
    """The Fact object of the number-th fact (0-based) of a row's case."""
    return CASE_BY_ID[row['case']].facts[number]


def independent_number_exceptions(fact, observation, suggestion):
    """The digit runs of the two texts that are not digit runs of the fact's own statement or fixed observation."""
    allowed = set(_DIGIT_RUN.findall(fact.statement + ' ' + fact.fallback_observation))
    return [run for run in _DIGIT_RUN.findall(observation + ' ' + suggestion) if run not in allowed]


def is_measured(row):
    return bool(row.get('ok')) and not row.get('fell_back')


def is_capacity_unmeasured(row):
    """A request lost to a busy model, and to nothing else (18a counting rule c and d)."""
    return bool(row.get('fell_back') or row.get('failure_reason') == 'rate_limited')


def slot_rows(rows):
    """One row per case id: the last one recorded, in the order the cases were first seen."""
    last = {}
    for row in rows:
        last[row['case']] = row
    return list(last.values())


# ── one run only ─────────────────────────────────────────────────────────

_ONE_OF = (
    ('stages', lambda row: row.get('stage')),
    ('model choices', lambda row: row.get('model_choice')),
    ('models', lambda row: row.get('model_asked')),
    ('prompt versions', lambda row: row.get('prompt_version')),
    ('fingerprints', lambda row: row.get('fingerprint')),
)


def check_one_run(*sources):
    """
    MixedRows, naming the values and the sources that hold them, unless every row of every (name, rows) pair is a row of
    this evaluation, of one stage, one model, one prompt version and one fingerprint.
    """
    for name, rows in sources:
        if any(row.get('feature') != FEATURE or row.get('case') not in CASE_BY_ID for row in rows):
            raise MixedRows(f'{name} holds rows that are not from the Dashboard insights evaluation.')
    for what, value_of in _ONE_OF:
        found = {}
        for name, rows in sources:
            for row in rows:
                found.setdefault(str(value_of(row)), {}).setdefault(name, None)
        if len(found) > 1:
            where = ' and '.join(f"{value} in {', '.join(names)}" for value, names in sorted(found.items()))
            raise MixedRows(f'Rows of different {what} cannot be counted together: {where}.')


# ── items ────────────────────────────────────────────────────────────────

def _item(item_id, label, value, need, passed, note=''):
    return {'id': item_id, 'label': label, 'value': value, 'need': need, 'passed': passed, 'note': note}


class _Run:
    """The rows of one run, sorted once, and the items 18a reads from them."""

    def __init__(self, rows, stage, stopped):
        self.slots = slot_rows(rows)
        self.by_id = {r['case']: r for r in self.slots}
        self.measured = [r for r in self.slots if is_measured(r)]
        cases = STAGES.get(stage, ())
        self.planned = len(cases)
        self.planned_facts = sum(len(c.facts) for c in cases)
        self.complete = bool(cases) and set(self.by_id) == {c.id for c in cases} and not stopped
        self.note = '' if self.complete else ('stopped run' if stopped else 'incomplete run')

    def judge(self, within, already_past):
        """
        A finished run passes or fails. A stopped or incomplete one passes nothing: it FAILS when the item is already past
        what the whole run would allow (18a counting rule b) and is NOT MEASURED otherwise.
        """
        if self.complete:
            return within
        return False if already_past else None

    def accepted_facts(self):
        """(accepted in measured requests, facts already lost anywhere: rejected, missing, or in a request not measured)."""
        accepted = lost = 0
        for row in self.slots:
            n_facts = len(CASE_BY_ID[row['case']].facts)
            got = sum(1 for fr in row.get('facts', []) if fr.get('accepted')) if is_measured(row) else 0
            accepted += got
            lost += n_facts - got
        return accepted, lost

    def usable(self):
        found = sum(1 for r in self.slots if r.get('ok'))
        unusable = len(self.slots) - found
        return _item('B.1', 'usable requests', f'{found} of {len(self.slots)}', f'>= {USABLE_MIN} of {self.planned}',
                     self.judge(found >= USABLE_MIN, unusable > self.planned - USABLE_MIN), self.note)

    def accepted(self):
        accepted, lost = self.accepted_facts()
        measured_facts = sum(len(CASE_BY_ID[r['case']].facts) for r in self.measured)
        value = f'{accepted} of {self.planned_facts} ({measured_facts} facts in measured requests)'
        return _item('B.2', 'facts accepted by the guard', value, f'>= {ACCEPTED_MIN} of {self.planned_facts}',
                     self.judge(accepted >= ACCEPTED_MIN, self.planned_facts - lost < ACCEPTED_MIN), self.note)

    def truncated(self):
        found = sum(1 for r in self.slots if r.get('failure_reason') == 'truncated')
        return _item('B.3', 'requests that ended truncated', f'{found} of {len(self.slots)}', f'<= {TRUNCATED_MAX}',
                     self.judge(found <= TRUNCATED_MAX, found > TRUNCATED_MAX), self.note)

    def p95(self):
        latencies = [r['latency_ms'] for r in self.slots if r.get('latency_ms')]
        value = _percentile(latencies, 95)
        if value is None:
            return _item('B.4', 'whole-call latency p95 (ms)', None, f'<= {P95_MS_MAX}', None, self.note)
        # The whole run's nearest-rank p95 is past the limit once more requests are slow than lie above that rank.
        allowed_slow = self.planned - math.ceil(0.95 * self.planned)
        slow = sum(1 for ms in latencies if ms > P95_MS_MAX)
        return _item('B.4', 'whole-call latency p95 (ms)', value, f'<= {P95_MS_MAX}',
                     self.judge(value <= P95_MS_MAX, slow > allowed_slow), self.note)

    def number_exceptions(self):
        """B.5: the independent digit check over every ACCEPTED text of a measured request. Returns (item, [(case, kind)])."""
        found, checked = [], 0
        for row in self.measured:
            for number, fr in enumerate(row.get('facts', [])):
                if not fr.get('accepted'):
                    continue
                checked += 1
                fact = fact_of(row, number)
                if independent_number_exceptions(fact, fr['observation'], fr['suggestion']):
                    found.append((row['case'], fact.key))
        item = _item('B.5', 'accepted texts with a digit run the fact does not hold',
                     f'{len(found)} of {checked} accepted texts', f'<= {NUMBER_EXCEPTIONS_MAX}',
                     self.judge(len(found) <= NUMBER_EXCEPTIONS_MAX, len(found) > NUMBER_EXCEPTIONS_MAX), self.note)
        return item, found

    def calibration(self, result):
        value = (f"{result['good']} good texts accepted, {result['bad']} bad texts rejected with the reason intended"
                 if result['passed'] else
                 f"{len(result['good_rejected'])} good texts rejected, {len(result['bad_missed'])} bad texts not caught")
        return _item('B.6', 'offline calibration of the guard', value, 'every good accepted, every bad rejected',
                     self.judge(result['passed'], not result['passed']), self.note)


def _ship_items(run, calibration_result):
    number_item, _found = run.number_exceptions()
    return [run.usable(), run.accepted(), run.truncated(), run.p95(), number_item, run.calibration(calibration_result),
            _item('B.7', 'manual read (C)', 'by a person', 'see manual_read.md', 'by a person')]


def _reserve_items(run):
    accepted, lost = run.accepted_facts()
    complete_and_measured = run.complete and len(run.measured) == run.planned
    return [_item('E', 'reserve facts accepted by the guard', f'{accepted} of {run.planned_facts}',
                  f'>= {RESERVE_ACCEPTED_MIN} of {run.planned_facts}',
                  (accepted >= RESERVE_ACCEPTED_MIN) if complete_and_measured
                  else (False if run.planned_facts - lost < RESERVE_ACCEPTED_MIN else None),
                  '' if complete_and_measured else (run.note or 'not every request is measured'))]


def _decision(summary):
    """The one line under B. Only a finished, conclusive main run with B.1 to B.6 passed leaves B.7 to decide."""
    if not summary['complete']:
        return 'NOTHING PASSED: the run is stopped or incomplete. This model stays off.'
    if summary['top_up']:
        return (f"TOP-UP PENDING (counting rule c): {len(summary['top_up'])} request(s) were lost to a busy model and have "
                'not been run again. This is not the final reading; join the top-up with --rescore.')
    if summary['inconclusive']:
        return (f'INCONCLUSIVE (counting rule d): {summary["capacity_unmeasured"]} of {summary["planned"]} requests are '
                f'capacity-unmeasured, more than {CAPACITY_UNMEASURED_MAX}. No decision for this model; the feature stays off.')
    if any(item['passed'] is not True for item in summary['ship'] if item['id'] != 'B.7'):
        return 'B.1 to B.6 did NOT all pass. This model stays off.'
    return "B.1 to B.6 pass. B.7, the architect's manual read, is pending; the model stays off until it is recorded."


def summarize(rows, *, stopped='', calibration_result=None):
    """
    Everything 18a reads, for one run (all rows, rate-limit rows included), as a JSON-able dict with no generated text.
    `stopped` is the runner's sentence for why the run was stopped ('' if it was not); rows alone cannot say so.
    """
    check_one_run(('the rows given', rows))
    calibration_result = calibration_result or calibration.run_calibration()
    first_row = rows[0] if rows else {}
    stage = first_row.get('stage')
    run = _Run(rows, stage, stopped)
    latencies = [r['latency_ms'] for r in run.slots if r.get('latency_ms')]
    tokens = [r['tokens'] for r in run.slots if r.get('tokens')]
    rejected = [{'case': r['case'], 'fact': fr['fact'], 'reason': fr['reason']}
                for r in run.measured for fr in r.get('facts', []) if not fr.get('accepted')]
    accepted, _lost = run.accepted_facts()
    _item_b5, exceptions = run.number_exceptions()
    summary = {
        'stage': stage, 'model_choice': first_row.get('model_choice'), 'model_asked': first_row.get('model_asked'),
        'prompt_version': first_row.get('prompt_version'), 'fingerprint': first_row.get('fingerprint'),
        'rows': len(rows), 'requests_made': len(run.slots), 'planned': run.planned, 'planned_facts': run.planned_facts,
        'stopped': stopped, 'complete': run.complete,
        'usable': sum(1 for r in run.slots if r.get('ok')), 'measured': len(run.measured),
        'facts_accepted': accepted,
        'capacity_unmeasured': sum(1 for r in run.slots if is_capacity_unmeasured(r)),
        'failures': dict(Counter(r.get('failure_reason') or 'harness_error' for r in run.slots if not r.get('ok'))),
        'rate_limit_recovered': sum(1 for r in run.slots if r.get('ok') and r.get('attempt') == 2),
        'fell_back': sorted(r['case'] for r in run.slots if r.get('fell_back')),
        # Counting rule c: a request lost to a busy model is run again ONCE (a row of a subset run is that second run).
        'top_up': [r['case'] for r in run.slots if is_capacity_unmeasured(r) and not r.get('subset')]
                  if stage in ('main', 'reserve') else [],
        'rejected': rejected, 'rejected_by_reason': dict(Counter(item['reason'] for item in rejected)),
        'number_exceptions': [{'case': case, 'fact': kind} for case, kind in exceptions],
        'latency_ms': {'p50': _percentile(latencies, 50), 'p95': _percentile(latencies, 95)},
        'tokens': {'mean': statistics.mean(tokens) if tokens else None, 'max': max(tokens) if tokens else None,
                   'total': sum(tokens)},
        'requests': sum(r.get('requests', 0) for r in rows),
        'calibration': {key: calibration_result[key] for key in ('good', 'bad', 'passed')},
    }
    summary['inconclusive'] = (
        stage == 'main' and run.complete and not summary['top_up']
        and summary['capacity_unmeasured'] > CAPACITY_UNMEASURED_MAX)
    summary['ship'] = _ship_items(run, calibration_result) if stage == 'main' else []
    if summary['inconclusive']:
        for item in summary['ship']:
            if item['passed'] is True:
                item.update(passed=None, note='inconclusive for capacity')
    summary['reserve'] = _reserve_items(run) if stage == 'reserve' else []
    summary['decision'] = _decision(summary) if stage == 'main' else ''
    return summary


# ── text ─────────────────────────────────────────────────────────────────

def _shown(value):
    return 'not measured' if value is None else value


def _verdict(item):
    passed = item['passed']
    if passed is None:
        return 'NOT MEASURED' + (f" ({item['note']})" if item['note'] else '')
    if isinstance(passed, str):
        return passed
    return 'PASS' if passed else 'FAIL'


def _item_lines(items):
    return [f"  {i['id']}  {i['label']}: {_shown(i['value'])}  (need {i['need']})  {_verdict(i)}" for i in items]


def format_text(summary):
    stage = summary['stage']
    lines = [
        f"DASHBOARD INSIGHTS  STAGE {_shown(stage)}  MODEL {_shown(summary['model_asked'])}  "
        f"PROMPT VERSION {_shown(summary['prompt_version'])}  FINGERPRINT {_shown(summary['fingerprint'])}",
        f"requests {summary['requests_made']} of {summary['planned']} planned (rows {summary['rows']})  "
        f"usable {summary['usable']}  measured {summary['measured']}  "
        f"facts accepted {summary['facts_accepted']} of {summary['planned_facts']}  "
        f"requests counted in the ledger {summary['requests']}",
    ]
    if stage == 'main':
        lines.append(f"capacity-unmeasured requests {summary['capacity_unmeasured']} "
                     f"(inconclusive above {CAPACITY_UNMEASURED_MAX})")
    if summary.get('stopped'):
        lines.append(f"STOPPED: {summary['stopped']}")
    lines.append(f"FAILURES {summary['failures'] or 'none'}   RATE LIMIT RECOVERED BY THE WAIT "
                 f"{summary['rate_limit_recovered']}   FELL BACK {summary['fell_back'] or 'none'}")
    if not summary['complete']:
        lines.append('INCOMPLETE: not every case of the stage has a request, or the run stopped. Nothing passes on it.')
    if summary['top_up']:
        lines.append(f"TOP-UP (counting rule c, once): --cases {','.join(summary['top_up'])}")
    if stage == 'pilot':
        lines.append('A pilot is not scored (18a "Sample"); the numbers below are for inspection only.')
    lines.append(f"REJECTED FACTS (measured requests, by reason) {summary['rejected_by_reason'] or 'none'}")
    lines += [f"  {item['case']}  {item['fact']}  {item['reason']}" for item in summary['rejected']]
    if summary['number_exceptions']:
        lines.append('DIGIT RUNS THE FACT DOES NOT HOLD (B.5): '
                     + ', '.join(f"{e['case']}/{e['fact']}" for e in summary['number_exceptions']))
    latency, tokens = summary['latency_ms'], summary['tokens']
    lines.append(f"LATENCY (whole call) ms p50 {_shown(latency['p50'])} p95 {_shown(latency['p95'])}   "
                 f"TOKENS mean {_shown(tokens['mean'])} max {_shown(tokens['max'])} total {tokens['total']}")
    if summary.get('suggested_pause_seconds'):
        lines.append(f"PAUSE for the main runs (18a \"Sample\"): --pause {summary['suggested_pause_seconds']}")
    lines.append('B  SHIP RULE (main stage)')
    lines += _item_lines(summary['ship']) or ['  not measured in these rows']
    if summary['decision']:
        lines.append(f"  {summary['decision']}")
    lines.append('D  WHICH MODEL: pending the manual read (B.7) of both models; this summary decides nothing.')
    if summary['reserve']:
        lines.append('E  RESERVE CASES (only after the one revision)')
        lines += _item_lines(summary['reserve'])
    return '\n'.join(lines) + '\n'


def format_comparison(original, rescored, changed):
    """Old and new reason counts side by side (18a F: both sets are reported after a scoring fix)."""
    lines = ['RESCORED against ORIGINAL (18a F: report both)',
             f"  facts accepted: old {original['facts_accepted']}  new {rescored['facts_accepted']}",
             f"  rejected by reason: old {original['rejected_by_reason'] or 'none'}  "
             f"new {rescored['rejected_by_reason'] or 'none'}",
             f"  facts whose reason changed: {', '.join(changed) or 'none'}"]
    return '\n'.join(lines) + '\n'


# ── the manual read (18a C) ──────────────────────────────────────────────

def _block(case_id, fact, fr, with_reason):
    parts = [f"#### {case_id} · {fact.key}" + (f" · rejected: {fr['reason']}" if with_reason else ''), '',
             f'- Fact: {fact.statement}']
    if fr.get('observation') is not None:
        parts += [f"- Observation: {fr['observation']}", f"- Suggestion: {fr['suggestion']}"]
    return '\n'.join(parts) + '\n'


def build_manual_read(sources):
    """
    (markdown, number of texts written). `sources` is a list of (name, rows), one per model. Every accepted text and every
    rejected text of every request, newest row per case. No judgement questions: the reader's rules are 18a C.
    """
    for name, rows in sources:
        check_one_run((name, rows))
    versions = {(rows[0].get('prompt_version'), rows[0].get('fingerprint')) for _name, rows in sources if rows}
    if len(versions) > 1:
        raise MixedRows('Rows of different prompt versions or fingerprints cannot go into one manual-read file.')
    out = ['# Manual read: Dashboard insights, version 2', '',
           'Rule 18a C: every accepted text of each model (with the fact beside it) and every rejected text with its '
           'reason. The rejected ones are shown only to see whether the guard rejects a good text; they are not scored.',
           '']
    count = 0
    for _name, rows in sources:
        slots = slot_rows(rows)
        if not slots:
            continue
        accepted_blocks, fallback_blocks, rejected_blocks = [], [], []
        for row in slots:
            for number, fr in enumerate(row.get('facts', [])):
                fact = fact_of(row, number)
                if fr.get('observation') is None:
                    continue
                if not fr.get('accepted'):
                    rejected_blocks.append(_block(row['case'], fact, fr, True))
                elif row.get('fell_back'):
                    fallback_blocks.append(_block(row['case'], fact, fr, False))
                else:
                    accepted_blocks.append(_block(row['case'], fact, fr, False))
        count += len(accepted_blocks) + len(fallback_blocks) + len(rejected_blocks)
        first = slots[0]
        out += [f"## Model {first.get('model_asked')} ({first.get('model_choice')}), stage {first.get('stage')}", '',
                f'### Accepted texts ({len(accepted_blocks)})', '', *accepted_blocks]
        if fallback_blocks:
            out += [f'### Accepted texts written by the OTHER model (a fallback; not the model under test) '
                    f'({len(fallback_blocks)})', '', *fallback_blocks]
        out += [f'### Rejected texts ({len(rejected_blocks)})', '', *rejected_blocks]
    return '\n'.join(out), count

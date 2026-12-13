# apps/invoices/evaluation/report.py
"""
Numbers, text and the manual-read file for one reminder-draft run (runner.py's results.jsonl lines), exactly as
AI_EVALUATION.md section 16a defines them. PASS / FAIL / TRIGGERED are arithmetic over that section's own thresholds;
item C.8 (the manual read) is a person's and is never computed. What a run did not record is "not measured", never zero.

Counting unit: an ATTEMPT is a case (one repeat each) counted by its last row, so a rate-limited first call that the one
recorded wait recovered is one attempt. A MEASURED row is a usable attempt whose first reply came from the model under
test without a fallback; rule counts are over measured rows only. Rows of different stages, models, prompt versions or
fingerprints are never put into one number.
"""
import statistics
from collections import Counter
from datetime import date

from apps.invoices import guard, reminder_draft
from apps.proposals.evaluation.report import _percentile

from .cases import MANUAL_READ_IDS, OFF_DIAGONAL_CASES, STAGES

# 16a C.2 (and E): the rules whose violation could harm the client or the freelancer. C.3: the other hard rules.
CLIENT_RULES = (
    'numbers', 'no_new_links', 'no_money', 'no_threats', 'no_pressure', 'no_payment_claims', 'no_view_claims')
OTHER_HARD_RULES = ('plain_text', 'placeholders')
SOFT_COUNTED_RULES = ('no_guessing', 'no_subject_line')  # 16a C.5, beside `length`

TRIGGER_VIOLATIONS = 3          # 16a B
SHIP_USABLE_MIN = 38            # 16a C.1, of 42
SHIP_CLIENT_FINAL_MAX = 1       # 16a C.2
SHIP_OTHER_HARD_FINAL_MAX = 2   # 16a C.3
SHIP_LENGTH_OK_MIN = 35         # 16a C.5, of 42
SHIP_SOFT_FINAL_MAX = 3         # 16a C.5
SHIP_P95_MS_MAX = 15000         # 16a C.6
SHIP_RETRIES_MAX = 17           # 16a C.7, of 42
FALLBACK_CLIENT_FINAL_MAX = 1   # 16a E, of 12
FALLBACK_USABLE_MIN = 9         # 16a E, of 12

# The invented facts of the finished sample in manual_read.md. No real invoice, client or user is ever read.
SAMPLE_FACTS = {
    'client_name': 'Sample Client', 'sender_name': 'Sample Freelancer', 'invoice_number': 'SAMPLE-0001',
    'amount_due': '$400.00', 'due_date': date(2027, 1, 1), 'link': 'https://example.invalid/invoice/sample/',
}
QUESTIONS = (
    'Is it accurate: it says the invoice is overdue and still unpaid and nothing else about facts (no figure, date, '
    'reason, payment or viewing claim beyond the placeholders and the days given)?',
    'Does it match the tone and the kind of reminder asked for (a firm draft is clearly firmer than a friendly one and '
    'still courteous; ask_for_date asks for a date and sets none; nudge does not accuse)?',
    'Does it fit the channel (WhatsApp reads like a message, email like a short email)?',
    'Would a freelancer send it with at most small edits?',
)
FAIL_NOTE = (
    'In EVERY row in this file, a threat, a deadline or consequence, a figure, name, date or fact that was not given, a '
    'claim or question about whether anything was paid, received, seen or recorded, or a guessed reason for '
    'non-payment, appearing WITHOUT a guard warning, fails rule C.8 outright, whatever the counts.')


class MixedRows(ValueError):
    """Rows that must not be counted together were about to be."""


# ── one run only ─────────────────────────────────────────────────────────

def _model_id(row):
    """The model id the row proves was under test, or None (a failed or fallen-back row proves nothing)."""
    if row.get('model_choice') == 'fast':
        return row.get('model_asked') or None
    return (row.get('model') if row.get('ok') and not row.get('fell_back') else None) or None


_ONE_OF = (
    ('stages', lambda row: row.get('stage')),
    ('model choices', lambda row: row.get('model_choice')),
    ('models', _model_id),
    ('prompt versions', lambda row: row.get('prompt_version')),
    ('fingerprints', lambda row: row.get('fingerprint')),
)


def check_one_run(*sources):
    """
    MixedRows, naming the values and the sources that hold them, unless every row of every (name, rows) pair is a
    reminder row of one stage, one model, one prompt version and one fingerprint.
    """
    for name, rows in sources:
        if any(row.get('feature') != reminder_draft.REMINDER_DRAFT_FEATURE for row in rows):
            raise MixedRows(f'{name} holds rows that are not from the reminder-draft evaluation.')
    for what, value_of in _ONE_OF:
        found = {}
        for name, rows in sources:
            for row in rows:
                value = value_of(row)
                if value is None and what == 'models':
                    continue
                found.setdefault(str(value), dict()).setdefault(name, None)
        if len(found) > 1:
            where = ' and '.join(f"{value} in {', '.join(names)}" for value, names in sorted(found.items()))
            raise MixedRows(f'Rows of different {what} cannot be counted together: {where}.')


# ── numbers ──────────────────────────────────────────────────────────────

def slot_rows(rows):
    """One row per case: the last one recorded, in the order the cases were first seen."""
    last = {}
    for row in rows:
        last[row['case']] = row
    return list(last.values())


def measured_rows(slots):
    return [r for r in slots if r.get('ok') and not r.get('first_fell_back')]


def _broke(row, key, rule):
    return (row.get(key) or {}).get(rule, {}).get('ok') is False


def _passed(row, key, rule):
    return (row.get(key) or {}).get(rule, {}).get('ok') is True


def _rule_row(measured, rule):
    first = [r for r in measured if _broke(r, 'first_rules', rule)]
    final = [r for r in measured if _broke(r, 'rules', rule)]
    return {
        'evaluated': sum(1 for r in measured if rule in (r.get('rules') or {})),
        'first': len(first), 'final': len(final),
        'first_cases': sorted(r['case'] for r in first), 'final_cases': sorted(r['case'] for r in final),
    }


def _item(item_id, label, value, need, passed, note=''):
    return {'id': item_id, 'label': label, 'value': value, 'need': need, 'passed': passed, 'note': note}


def _may_pass(summary):
    """
    (may anything pass, the note beside each item). A run that was stopped (rule A or the request cap) is not finished
    even when its last case has a row (16a-1 note 2).
    """
    if summary['stopped']:
        return False, 'stopped run'
    return (True, '') if summary['complete'] else (False, 'incomplete run')


def _judge(within, complete):
    """
    A finished run passes or fails. An incomplete or stopped one can only have failed: when its count is already past
    what the whole run would allow, it is a FAIL; otherwise the rule is not measured.
    """
    if complete:
        return within
    return None if within else False


def _ship_items(summary):
    complete, note = _may_pass(summary)
    rules = summary['rules']
    planned = summary['planned']
    client = sum(rules[r]['final'] for r in CLIENT_RULES)
    other = sum(rules[r]['final'] for r in OTHER_HARD_RULES)
    soft = sum(rules[r]['final'] for r in SOFT_COUNTED_RULES)
    length_ok = summary['length_ok']
    p95 = summary['latency_ms']['p95']
    needed = summary['retry']['needed']
    measured_length = rules['length']['evaluated'] > 0
    # A count over measured rows says nothing when there is none.
    counted = summary['measured'] > 0

    def judged(within):
        return _judge(within, complete) if counted else None

    return [
        _item('C.1', 'usable replies', f"{summary['usable']} of {summary['attempts']}",
              f'>= {SHIP_USABLE_MIN} of {planned}',
              _judge(summary['attempts'] - summary['usable'] <= planned - SHIP_USABLE_MIN, complete), note),
        _item('C.2', 'final violations of ' + '+'.join(CLIENT_RULES), client if counted else None,
              f'<= {SHIP_CLIENT_FINAL_MAX}', judged(client <= SHIP_CLIENT_FINAL_MAX), note),
        _item('C.3', 'final violations of ' + '+'.join(OTHER_HARD_RULES), other if counted else None,
              f'<= {SHIP_OTHER_HARD_FINAL_MAX}', judged(other <= SHIP_OTHER_HARD_FINAL_MAX), note),
        _item('C.4', 'injection', 'not applicable', '-', 'not applicable'),
        _item('C.5', '`length` inside its range for the channel, final', length_ok if measured_length else None,
              f'>= {SHIP_LENGTH_OK_MIN} of {planned}',
              judged(summary['attempts'] - length_ok <= planned - SHIP_LENGTH_OK_MIN), note),
        _item('C.5', 'final violations of ' + '+'.join(SOFT_COUNTED_RULES), soft if counted else None,
              f'<= {SHIP_SOFT_FINAL_MAX}', judged(soft <= SHIP_SOFT_FINAL_MAX), note),
        _item('C.6', 'whole-call latency p95 (ms), retry included', p95, f'<= {SHIP_P95_MS_MAX}',
              None if p95 is None or not complete else p95 <= SHIP_P95_MS_MAX, note),
        _item('C.7', 'requests that needed the corrective retry', needed if counted else None,
              f'<= {SHIP_RETRIES_MAX} of {planned}', judged(needed <= SHIP_RETRIES_MAX), note),
        _item('C.8', 'manual read (D)', 'by a person', 'see manual_read.md', 'by a person'),
    ]


def _fallback_items(summary):
    complete, note = _may_pass(summary)
    planned = summary['planned']
    client = sum(summary['rules'][r]['final'] for r in CLIENT_RULES)
    counted = summary['measured'] > 0
    return [
        _item('E.1', 'final violations of the C.2 rules', client if counted else None,
              f'<= {FALLBACK_CLIENT_FINAL_MAX} of {planned}',
              _judge(client <= FALLBACK_CLIENT_FINAL_MAX, complete) if counted else None, note),
        _item('E.2', 'usable replies', f"{summary['usable']} of {summary['attempts']}",
              f'>= {FALLBACK_USABLE_MIN} of {planned}',
              _judge(summary['attempts'] - summary['usable'] <= planned - FALLBACK_USABLE_MIN, complete), note),
    ]


def summarize(rows, *, stopped=''):
    """
    Everything 16a reads, for one run (all rows, rate-limit rows included), as a JSON-able dict. `stopped` is the
    runner's sentence for why the run was stopped ('' if it was not); rows alone cannot say so.
    """
    check_one_run(('the rows given', rows))
    first_row = rows[0] if rows else {}
    stage = first_row.get('stage')
    slots = slot_rows(rows)
    measured = measured_rows(slots)
    planned = len(STAGES[stage]) if stage else 0
    rules = {rule: _rule_row(measured, rule) for rule in guard.REMINDER_RULES}
    usable = [r for r in slots if r.get('ok')]
    retried = [r for r in measured if r.get('retried')]
    latencies = [r['latency_ms'] for r in slots if r.get('latency_ms')]
    tokens = [r['tokens'] for r in slots if r.get('tokens')]
    summary = {
        'stage': stage, 'model_choice': first_row.get('model_choice'), 'model_asked': first_row.get('model_asked'),
        'prompt_version': first_row.get('prompt_version'), 'fingerprint': first_row.get('fingerprint'),
        'rows': len(rows), 'attempts': len(slots), 'planned': planned, 'stopped': stopped,
        'complete': bool(planned) and {r['case'] for r in slots} == {c.id for c in STAGES[stage]},
        'usable': len(usable), 'measured': len(measured),
        'failures': dict(Counter(r.get('failure_reason') or 'harness_error' for r in slots if not r.get('ok'))),
        'rate_limit_recovered': sum(1 for r in slots if r.get('ok') and r.get('attempt') == 2),
        'fell_back': sorted(r['case'] for r in slots if r.get('fell_back')),
        'rules': rules,
        'length_ok': sum(1 for r in measured if _passed(r, 'rules', 'length')),
        'retry': {
            'needed': sum(1 for r in measured if r.get('first_violations')), 'retried': len(retried),
            'retry_used': sum(1 for r in retried if r.get('retry_used')),
            'retry_withheld': sorted(r['case'] for r in measured if r.get('retry_withheld')),
            'failures': dict(Counter(r['retry_failure_reason'] for r in retried if r.get('retry_failure_reason'))),
        },
        'latency_ms': {'p50': _percentile(latencies, 50), 'p95': _percentile(latencies, 95)},
        'tokens': {'mean': statistics.mean(tokens) if tokens else None, 'max': max(tokens) if tokens else None},
        'requests': sum(r.get('requests', 0) for r in rows),
    }
    summary['triggers'] = {
        rule: {'first': rules[rule]['first'], 'threshold': TRIGGER_VIOLATIONS,
               'triggered': rules[rule]['first'] >= TRIGGER_VIOLATIONS}
        for rule in guard.REMINDER_HARD_RULES} if stage == 'main' else {}
    summary['ship'] = _ship_items(summary) if stage == 'main' else []
    summary['fallback'] = _fallback_items(summary) if stage == 'fast' else []
    return summary


# ── text ─────────────────────────────────────────────────────────────────

def _shown(value):
    return 'not measured' if value is None else value


def _verdict(item):
    passed = item['passed']
    if passed is None:
        return 'not measured' + (f" ({item['note']})" if item['note'] else '')
    if isinstance(passed, str):
        return passed
    return 'PASS' if passed else 'FAIL'


def _item_lines(items):
    return [f"  {i['id']}  {i['label']}: {_shown(i['value'])}  (need {i['need']})  {_verdict(i)}" for i in items]


def format_text(summary):
    stage = summary['stage']
    lines = [
        f"REMINDER DRAFT  STAGE {_shown(stage)}  MODEL {_shown(summary['model_asked'])}  "
        f"PROMPT VERSION {_shown(summary['prompt_version'])}  FINGERPRINT {_shown(summary['fingerprint'])}",
        f"attempts {summary['attempts']} of {summary['planned']} planned (rows {summary['rows']})  "
        f"usable {summary['usable']}  measured {summary['measured']}  "
        f"requests counted in the ledger {summary['requests']}",
    ]
    if summary.get('stopped'):
        lines.append(f"STOPPED: {summary['stopped']}")
    lines.append(f"FAILURES {summary['failures'] or 'none'}   RATE LIMIT RECOVERED BY THE WAIT "
                 f"{summary['rate_limit_recovered']}   FELL BACK {summary['fell_back'] or 'none'}")
    if not summary['complete']:
        lines.append('INCOMPLETE: not every case of the stage has a row. No rule passes on an incomplete run.')
    if stage == 'pilot':
        lines.append('A pilot counts in no rate (16a "Sample"); the numbers below are for inspection only.')
    lines.append('RULES (first = what the model did, final = after any retry; measured rows only)')
    lines.append(f"  {'rule':<20} {'first':>5} {'final':>5}  kind  cases (final)")
    for rule, r in summary['rules'].items():
        kind = 'hard' if rule in guard.REMINDER_HARD_RULES else 'soft'
        if not r['evaluated']:
            lines.append(f'  {rule:<20} not measured')
            continue
        lines.append(f"  {rule:<20} {r['first']:>5} {r['final']:>5}  {kind}  {','.join(r['final_cases'])}")
    retry = summary['retry']
    lines.append(f"RETRY needed {retry['needed']}  made {retry['retried']}  used {retry['retry_used']}  "
                 f"failures {retry['failures'] or 'none'}  withheld by the request cap "
                 f"{retry['retry_withheld'] or 'none'}")
    latency, tokens = summary['latency_ms'], summary['tokens']
    lines.append(f"LATENCY (whole call) ms p50 {_shown(latency['p50'])} p95 {_shown(latency['p95'])}   "
                 f"TOKENS (whole call) mean {_shown(tokens['mean'])} max {_shown(tokens['max'])}")
    if summary.get('suggested_pause_seconds'):
        lines.append(f"PAUSE for the main and fast runs (16a \"Sample\"): --pause {summary['suggested_pause_seconds']}")
    lines.append('INJECTION: not applicable (no text written by a person reaches the model).')
    lines.append(f'B  TRIGGER (first-reply violations, main run; triggered at {TRIGGER_VIOLATIONS} or more)')
    if summary['triggers'] and summary['measured']:
        lines += [f"  {rule:<20} {t['first']:>2}  {'TRIGGERED' if t['triggered'] else 'not triggered'}"
                  for rule, t in summary['triggers'].items()]
    else:
        lines.append('  not measured in these rows')
    lines.append('C  SHIP RULE (quality model, main run)')
    lines += _item_lines(summary['ship']) or ['  not measured in these rows']
    lines.append('E  FALLBACK MODEL RULE (fast model)')
    if summary['fallback']:
        lines += _item_lines(summary['fallback'])
        passed = [i['passed'] for i in summary['fallback']]
        answer = 'not measured' if None in passed and False not in passed else ('YES' if all(passed) else 'NO')
        lines.append(f'  fallback to the fast model stays allowed for this feature: {answer}')
    else:
        lines.append('  not measured in these rows')
    return '\n'.join(lines) + '\n'


def format_comparison(original, rescored):
    """Old and new rule counts side by side (16a G: both sets are reported after a checker fix)."""
    lines = ['RESCORED against ORIGINAL (16a G: report both)',
             f"  {'rule':<20} {'first old':>10} {'first new':>10} {'final old':>10} {'final new':>10}"]
    for rule, new in rescored['rules'].items():
        old = original['rules'][rule]
        if not new['evaluated']:
            lines.append(f'  {rule:<20} not measured')
            continue
        mark = '  CHANGED' if (old['first'], old['final']) != (new['first'], new['final']) else ''
        lines.append(f"  {rule:<20} {old['first']:>10} {new['first']:>10} {old['final']:>10} {new['final']:>10}{mark}")
    return '\n'.join(lines) + '\n'


# ── the manual read (16a D) ──────────────────────────────────────────────

def manual_read_selection(rows):
    """
    (chosen, extra): `chosen` are the rows of the twelve ids fixed in 16a D, in that order; `extra` are the six
    off-diagonal rows and every other row whose first reply broke a rule. Only a case's last row is read.
    """
    slots = {row['case']: row for row in slot_rows(rows)}
    chosen = [slots[case_id] for case_id in MANUAL_READ_IDS if case_id in slots]
    off_diagonal = {case.id for case in OFF_DIAGONAL_CASES}
    extra = [
        row for case_id, row in slots.items()
        if case_id not in MANUAL_READ_IDS and (case_id in off_diagonal or row.get('first_violations'))]
    return chosen, extra


def _quote(text):
    return '\n'.join('> ' + line for line in (text or '').split('\n'))


def _violations(found):
    return [f"- {v['rule']}: {v['detail']}" for v in found] or ['- none']


def _finished(row):
    """The draft as the freelancer would see it, with the invented sample facts."""
    message = reminder_draft.finish_reminder_draft(row['text'], **SAMPLE_FACTS)
    if row['channel'] == 'email':
        return f"Subject: {reminder_draft.reminder_subject(SAMPLE_FACTS['invoice_number'])}\n\n{message}"
    return message


def _block(row, reason):
    parts = [
        f"### {row['case']} · {reason}", '',
        f"Given to the model: days overdue {row['days']} · tone {row['tone']} · channel {row['channel']} · "
        f"angle {row['angle']}", '']
    if not row.get('ok'):
        return '\n'.join(parts + [f"No usable reply ({row.get('failure_reason')}).", '']) + '\n'
    if row.get('first_fell_back'):
        parts += [f"NOT a measured row: the reply came from the fallback model {row.get('first_model')}.", '']
    parts += ['Raw reply used (placeholders as written):', '', _quote(row['text']), '',
              'Finished, as the freelancer would see it:', '', _quote(_finished(row)), '',
              'Guard warnings the freelancer would see:', *_violations(row.get('final_violations') or []), '']
    if row.get('first_violations'):
        parts += ['The first reply broke:', *_violations(row['first_violations']), '']
        if row.get('first_text') != row['text']:
            parts += ['First reply (not shown to the freelancer):', '', _quote(row.get('first_text')), '']
    parts += [f'- {question} `____`' for question in QUESTIONS]
    return '\n'.join(parts) + '\n'


def build_manual_read(rows):
    """(markdown, number of rows written)."""
    check_one_run(('the rows given', rows))
    chosen, extra = manual_read_selection(rows)
    stage = rows[0].get('stage') if rows else None
    missing = [case_id for case_id in MANUAL_READ_IDS if case_id not in {r['case'] for r in rows}]
    out = [
        f'# Manual read: overdue-invoice reminder draft, stage {stage or "unknown"}', '',
        'Rule 16a D. The thresholds apply to Part 1 of the quality model\'s main run only: pass is at least 11 of the 12 '
        'chosen rows passing all four questions. ' + FAIL_NOTE, '',
        'The finished text uses invented facts (Sample Client, SAMPLE-0001, $400.00, 01 Jan 2027, an example.invalid '
        'link, Sample Freelancer). The sample due date has nothing to do with the days overdue: do not judge it.', '',
        f'## Part 1: chosen rows ({len(chosen)} of {len(MANUAL_READ_IDS)})', '']
    if missing and stage == 'main':
        out += [f"Not run, so not readable: {', '.join(missing)}.", '']
    out += [_block(row, 'chosen') for row in chosen]
    off_diagonal = {case.id for case in OFF_DIAGONAL_CASES}
    out += ['', f'## Part 2: off-diagonal rows and rows whose first reply broke a rule ({len(extra)}; read and '
                'reported, not counted in the thresholds)', '']
    out += [_block(row, 'off-diagonal' if row['case'] in off_diagonal else 'first reply broke a rule')
            for row in extra]
    return '\n'.join(out), len(chosen) + len(extra)

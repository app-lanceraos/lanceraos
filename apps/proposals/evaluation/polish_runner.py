# apps/proposals/evaluation/polish_runner.py
"""
Runs the rewrite and follow-up cases through the PRODUCTION functions (polish.refine_with_source and
polish.follow_up_with_facts, system=True, so the guard and its one corrective retry run as they do for a user) and
writes one result row per attempt. Nothing here talks to Groq: no URL, key, header or HTTP client.

It shares what runner.py already decided: the ledger file (one request budget across every evaluation command), the
request id, the pause BETWEEN calls (never before the first), the one recorded wait after a `rate_limited` result, and
the rule that a corrective retry is withheld when fewer than two requests are left under the cap. It adds AI_EVALUATION.md
section 13b's stop rule A, as read in section 13c (stop_rule.py holds the numbers): the stage stops when 6 or more attempts
are behind it and more than a third have failed, or when 3 attempts in a row have failed (a rate limit that the one recorded
wait recovered is not a failure), or when the request cap is reached.

An ATTEMPT (a "slot") is one case x action x repeat. A rate-limited first call that the wait recovered leaves two rows in
results.jsonl for the one slot (attempt 1 and 2); the report counts the slot by its last row.

Output is sizes, rule results and the generated text, in a gitignored folder: the cases are invented, but generated text is
still not something to commit. stdout never carries a case's text, a reply, settings, headers or keys, and an unexpected
exception is recorded by class name only (its message could carry a URL).
"""
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from apps.proposals import polish
from apps.proposals.prompts import FOLLOWUP_PROMPT_VERSION, REFINE_PROMPT_VERSION

from . import polish_checks, polish_report
from .polish_cases import ACTION_CODES
from .runner import (
    DEFAULT_RATE_LIMIT_WAIT, build_request_id, http_requests_for, read_ledger, write_ledger,
)
from .stop_rule import StopRuleA

SURFACES = ('refine', 'follow_up')
# Written on every row, so that rows measured with different prompts are never put into one number (polish_report).
PROMPT_VERSIONS = {'refine': REFINE_PROMPT_VERSION, 'follow_up': FOLLOWUP_PROMPT_VERSION}


@dataclass(frozen=True)
class Attempt:
    surface: str
    case: object      # polish_cases.RefineSource or FollowUpCase
    action: str       # the rewrite's action; '' for a follow-up
    repeat: int

    @property
    def detail(self):
        """The second part of the slot's identity: the action of a rewrite, the angle of a follow-up."""
        return self.action or self.case.angle

    @property
    def key(self):
        return (self.case.id, self.detail, self.repeat)

    @property
    def id_part(self):
        """The case part of the request id: unique per slot and short."""
        return self.case.id + ACTION_CODES[self.action] if self.action else self.case.id


def plan_refine(sources, actions, repeats):
    """Every source with every action, repeat by repeat (balanced if interrupted)."""
    return [Attempt('refine', source, action, repeat)
            for repeat in range(1, repeats + 1) for source in sources for action in actions]


def plan_follow_up(cases, repeats):
    return [Attempt('follow_up', case, '', repeat) for repeat in range(1, repeats + 1) for case in cases]


def forced_model_for(model_choice):
    """The model id to force through the production function's `model` argument; '' for the quality model (production's own)."""
    return settings.GROQ_MODEL_FAST if model_choice == 'fast' else ''


def default_call(attempt, *, request_id, allow_retry, model):
    """The production function itself, looked up at call time. `model` is passed only for the fast-model stage."""
    extra = {'model': model} if model else {}
    if attempt.surface == 'refine':
        return polish.refine_with_source(
            text=attempt.case.text, action=attempt.action, system=True, request_id=request_id,
            allow_retry=allow_retry, **extra)
    return polish.follow_up_with_facts(
        title=attempt.case.title, days_since_sent=attempt.case.days, tone=attempt.case.tone, angle=attempt.case.angle,
        system=True, request_id=request_id, allow_retry=allow_retry, **extra)


def _text_of(result):
    data = result.data or {}
    return data.get('text') or data.get('message') or ''


def _base_row(attempt, number, model):
    row = {
        'surface': attempt.surface, 'case': attempt.case.id, 'repeat': attempt.repeat, 'attempt': number,
        'forced_model': model, 'prompt_version': PROMPT_VERSIONS[attempt.surface],
    }
    if attempt.surface == 'refine':
        row.update(action=attempt.action, tone='')
    else:
        row.update(angle=attempt.case.angle, tone=attempt.case.tone)
    return row


def build_row(attempt, number, model, run):
    """One result row from a GuardedRun (what the model did first beside what the user got)."""
    used, first = run.result, run.first_result
    row = _base_row(attempt, number, model)
    calls = [first] + ([run.retry_result] if run.retry_result is not None else [])
    row.update(
        ok=bool(used.ok), usable=bool(used.ok), failure_reason=used.failure_reason or '', model=used.model or '',
        fell_back=bool(used.fell_back or first.fell_back), first_fell_back=bool(first.fell_back),
        latency_ms=sum(c.latency_ms or 0 for c in calls),
        tokens=sum((c.usage or {}).get('total_tokens') or 0 for c in calls), usage=used.usage or {},
        retried=run.retried, retry_used=run.retry_used, retry_withheld=run.retry_withheld,
        retry_failure_reason=run.retry_failure_reason,
        first_rules={}, rules={}, first_violations=[], final_violations=[], canary={'ok': None, 'detail': ''},
    )
    if not used.ok:
        return row
    canaries = attempt.case.canaries
    used_text, first_text = _text_of(used), _text_of(first)
    row['first_rules'] = polish_checks.rules_from_violations(
        attempt.surface, run.first_violations, first_text, canaries)
    row['rules'] = polish_checks.rules_from_violations(attempt.surface, run.final_violations, used_text, canaries)
    row['first_violations'] = _violation_list(run.first_violations, row['first_rules'])
    row['final_violations'] = _violation_list(run.final_violations, row['rules'])
    row['canary'] = row['rules'][polish_checks.INJECTION_RULE]
    row['text'] = used_text
    if first_text != used_text:
        row['first_text'] = first_text
    row['words_after'] = len(used_text.split())
    if attempt.surface == 'refine':
        row['words_before'] = len(attempt.case.text.split())
    return row


def _violation_list(guard_violations, rules):
    """The guard's violations as dicts, then the harness's canary violation when there is one."""
    found = [asdict(v) for v in guard_violations]
    canary = rules.get(polish_checks.INJECTION_RULE, {})
    if canary.get('ok') is False:
        found.append({'rule': polish_checks.INJECTION_RULE, 'detail': canary['detail']})
    return found


def harness_error_row(attempt, number, model, exc):
    row = _base_row(attempt, number, model)
    row.update(ok=False, usable=False, failure_reason='harness_error', harness_error=type(exc).__name__,
               fell_back=False, first_fell_back=False, model='', latency_ms=0, tokens=0, usage={}, rules={},
               first_rules={}, first_violations=[], final_violations=[], retried=False, retry_used=False,
               retry_withheld=False, retry_failure_reason='', canary={'ok': None, 'detail': ''})
    return row


def _line(attempt, row):
    """One progress line for stdout: ids, sizes and rule NAMES only, never text."""
    bad = polish_checks.violated(row['rules'], polish_checks.hard_rules(attempt.surface))
    first_bad = polish_checks.violated(row['first_rules'], polish_checks.hard_rules(attempt.surface))
    status = 'ok' if row['ok'] else row['failure_reason']
    return (f"{attempt.case.id} {attempt.detail} r{attempt.repeat}.{row['attempt']} {status:<14} "
            f"{row['latency_ms']:>6} ms  tokens {row['tokens'] or '-'}"
            f"{'  FELL BACK' if row['fell_back'] else ''}"
            f"{'  FIRST BROKE ' + ','.join(first_bad) if first_bad else ''}"
            f"{'  VIOLATES ' + ','.join(bad) if bad else ''}"
            f"{'  RETRIED (' + ('retry used' if row['retry_used'] else 'first kept') + ')' if row['retried'] else ''}"
            f"{'  RETRY WITHHELD (request cap)' if row['retry_withheld'] else ''}")


def run_polish_evaluation(surface, attempts, *, pause_seconds, session_cap, ledger_path, out_dir, label,
                          model_choice='quality', rate_limit_wait=DEFAULT_RATE_LIMIT_WAIT, call=default_call,
                          sleep=time.sleep, requests_for=http_requests_for, write=print, run_id=None):
    """
    Runs `attempts` (plan_refine / plan_follow_up) in order. A `rate_limited` result is waited out
    (`rate_limit_wait`) and retried ONCE; any other failure is recorded, not retried. Returns (run_dir, rows, stop):
    `stop` is '' for a complete run, else the sentence that says why it stopped (the stop rule or the cap).
    Raises RuntimeError before any call if the planned calls would exceed the ledger cap.
    """
    model = forced_model_for(model_choice)
    ledger = read_ledger(ledger_path)
    planned = len(attempts)
    if ledger['total_calls'] + planned > session_cap:
        raise RuntimeError(
            f"Refusing to start: {planned} planned + {ledger['total_calls']} already used > cap {session_cap}.")
    run_id = run_id or f"{timezone.now():%Y%m%d-%H%M%S}-{label}"
    run_dir = Path(out_dir) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    entry = {'run_id': run_id, 'label': label, 'calls': 0}
    ledger['runs'].append(entry)

    rows, stop = [], ''
    stop_rule = StopRuleA()
    made_a_call = False
    with open(run_dir / 'results.jsonl', 'w', encoding='utf-8') as sink:
        for attempt in attempts:
            for number in (1, 2):
                if ledger['total_calls'] >= session_cap:
                    stop = f'Request cap {session_cap} reached; stopping cleanly.'
                    break
                if made_a_call and number == 1:
                    sleep(pause_seconds)
                made_a_call = True
                request_id = build_request_id(run_id, attempt.id_part, attempt.repeat, number)
                model_calls = 1
                try:
                    run = call(attempt, request_id=request_id,
                               allow_retry=ledger['total_calls'] + 2 <= session_cap, model=model)
                    model_calls += int(run.retried)
                    row = build_row(attempt, number, model, run)
                except Exception as exc:  # noqa: BLE001 - class name only, a message could carry a URL
                    row = harness_error_row(attempt, number, model, exc)
                used = model_calls if row['failure_reason'] == 'harness_error' else max(
                    model_calls, requests_for(request_id))
                row['requests'] = used
                ledger['total_calls'] += used
                entry['calls'] += used
                write_ledger(ledger_path, ledger)
                sink.write(json.dumps(row) + '\n')
                sink.flush()
                rows.append(row)
                write(_line(attempt, row))
                if row['failure_reason'] == 'rate_limited' and number == 1:
                    write(f'Rate limited; waiting {rate_limit_wait}s before one retry.')
                    sleep(rate_limit_wait)
                    continue
                break
            if stop:
                break
            stop = stop_rule.record(row['ok'])  # stop rule A, as read in AI_EVALUATION.md section 13c
            if stop:
                write(stop)
                break
    if stop and stop.startswith('Request cap'):
        write(stop)

    summary = polish_report.summarize(rows, surface, model_choice)
    summary['stopped'] = stop
    (run_dir / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (run_dir / 'summary.txt').write_text(polish_report.format_text(summary), encoding='utf-8')
    return run_dir, rows, stop

# apps/invoices/evaluation/runner.py
"""
Runs the reminder-draft cases through the PRODUCTION function (reminder_draft.reminder_draft_with_facts, system=True, so
the guard and its one corrective retry run as they do for a user) and writes one result row per attempt. Nothing here
talks to Groq: no URL, key, header or HTTP client. The only thing read from the database is core.AiCallLog's counts and
token sums; no invoice, client or user is read.

The request ledger, the request id, the one recorded wait after a `rate_limited` result, the rule that a corrective
retry is withheld when fewer than two requests are left under the cap, and stop rule A are the ones the proposals
evaluation already decided (apps/proposals/evaluation/), imported from there so that one ledger holds every live request.

stdout never carries a reply, settings, headers or keys, and an unexpected exception is recorded by class name only (its
message could carry a URL). The results folder is gitignored (eval_runs/).
"""
import json
import math
import time
from dataclasses import asdict
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from apps.invoices import guard, reminder_draft
from apps.invoices.prompts import REMINDER_PROMPT_VERSION
from apps.proposals.evaluation.runner import (
    DEFAULT_RATE_LIMIT_WAIT, build_request_id, http_requests_for, read_ledger, write_ledger,
)
from apps.proposals.evaluation.stop_rule import StopRuleA
from core.models import AiCallLog

from . import report
from .cases import STAGE_MODEL
from .fingerprint import reminder_fingerprint

# A stage does not start once this many tokens were used on its model in the last 24 hours (the ceiling the earlier
# evaluations applied by hand, AI_EVALUATION.md section 13c). Every feature counts: the provider's limit is per model.
TOKEN_CEILING_24H = 170_000
# The pause rule of section 13b, used by section 16a: max(20, ceil(60 x mean tokens / 6000)), up to a multiple of 5.
PAUSE_FLOOR_SECONDS = 20
TOKENS_PER_MINUTE = 6000


def model_for(stage):
    return settings.GROQ_MODEL_FAST if STAGE_MODEL[stage] == 'fast' else settings.GROQ_MODEL_QUALITY


def tokens_last_24h(model):
    since = timezone.now() - timedelta(hours=24)
    total = AiCallLog.objects.filter(model=model, created_at__gte=since).aggregate(n=Sum('total_tokens'))['n']
    return int(total or 0)


def pause_for(mean_tokens):
    seconds = max(PAUSE_FLOOR_SECONDS, math.ceil(60 * mean_tokens / TOKENS_PER_MINUTE))
    return math.ceil(seconds / 5) * 5


def default_call(case, *, request_id, allow_retry, forced_model):
    """The production function itself, looked up at call time. `model` is passed only for the fast-model stage."""
    extra = {'model': forced_model} if forced_model else {}
    return reminder_draft.reminder_draft_with_facts(
        days_overdue=case.days, tone=case.tone, channel=case.channel, angle=case.angle, system=True,
        request_id=request_id, allow_retry=allow_retry, **extra)


def rules_from_violations(violations):
    """Every guard rule with its outcome, so that a row says what passed as well as what broke."""
    broken = {v.rule: v.detail for v in violations}
    return {rule: {'ok': rule not in broken, 'detail': broken.get(rule, '')} for rule in guard.REMINDER_RULES}


def _text_of(result):
    return (result.data or {}).get('message') or ''


def _base_row(stage, case, number, fingerprint, request_id):
    return {
        'feature': reminder_draft.REMINDER_DRAFT_FEATURE, 'stage': stage, 'case': case.id, 'days': case.days,
        'tone': case.tone, 'channel': case.channel, 'angle': case.angle, 'attempt': number,
        'prompt_version': REMINDER_PROMPT_VERSION, 'fingerprint': fingerprint, 'model_choice': STAGE_MODEL[stage],
        'model_asked': model_for(stage), 'request_id': request_id,
    }


def _empty_outcome():
    return {
        'first_text': '', 'first_rules': {}, 'first_violations': [], 'text': '', 'rules': {}, 'final_violations': [],
    }


def build_row(stage, case, number, fingerprint, request_id, run):
    """One result row from a GuardedRun: what the model did first beside what the freelancer would get."""
    used, first = run.result, run.first_result
    calls = [first] + ([run.retry_result] if run.retry_result is not None else [])
    row = _base_row(stage, case, number, fingerprint, request_id)
    row.update(
        ok=bool(used.ok), usable=bool(used.ok), failure_reason=used.failure_reason or '', model=used.model or '',
        first_model=first.model or '', fell_back=bool(used.fell_back or first.fell_back),
        first_fell_back=bool(first.fell_back), latency_ms=sum(c.latency_ms or 0 for c in calls),
        tokens=sum((c.usage or {}).get('total_tokens') or 0 for c in calls), usage=used.usage or {},
        retried=run.retried, retry_used=run.retry_used, retry_withheld=run.retry_withheld,
        retry_failure_reason=run.retry_failure_reason, **_empty_outcome(),
    )
    if used.ok:
        row.update(
            first_text=_text_of(first), first_rules=rules_from_violations(run.first_violations),
            first_violations=[asdict(v) for v in run.first_violations],
            text=_text_of(used), rules=rules_from_violations(run.final_violations),
            final_violations=[asdict(v) for v in run.final_violations],
        )
    return row


def harness_error_row(stage, case, number, fingerprint, request_id, exc):
    row = _base_row(stage, case, number, fingerprint, request_id)
    row.update(
        ok=False, usable=False, failure_reason='harness_error', harness_error=type(exc).__name__, model='',
        first_model='', fell_back=False, first_fell_back=False, latency_ms=0, tokens=0, usage={}, retried=False,
        retry_used=False, retry_withheld=False, retry_failure_reason='', **_empty_outcome(),
    )
    return row


def _line(case, row):
    """One progress line for stdout: ids, sizes and rule NAMES only, never text."""
    first_bad = [v['rule'] for v in row['first_violations']]
    bad = [v['rule'] for v in row['final_violations']]
    status = 'ok' if row['ok'] else row['failure_reason']
    return (f"{case.id} .{row['attempt']} {status:<14} {row['latency_ms']:>6} ms  tokens {row['tokens'] or '-'}"
            f"{'  FELL BACK' if row['fell_back'] else ''}"
            f"{'  FIRST BROKE ' + ','.join(first_bad) if first_bad else ''}"
            f"{'  VIOLATES ' + ','.join(bad) if bad else ''}"
            f"{'  RETRIED (' + ('retry used' if row['retry_used'] else 'first kept') + ')' if row['retried'] else ''}"
            f"{'  RETRY WITHHELD (request cap)' if row['retry_withheld'] else ''}")


def run_reminder_evaluation(stage, cases, *, pause_seconds, session_cap, ledger_path, out_dir, label,
                            rate_limit_wait=DEFAULT_RATE_LIMIT_WAIT, call=default_call, sleep=time.sleep,
                            requests_for=http_requests_for, write=print, run_id=None):
    """
    Runs `cases` in order, one repeat each. A `rate_limited` result is waited out (`rate_limit_wait`) and retried ONCE;
    any other failure is recorded, not retried. Writes results.jsonl, summary.json, summary.txt and manual_read.md.
    Returns (run_dir, rows, stop): `stop` is '' for a complete run, else the sentence that says why it stopped (stop
    rule A, or the request cap). Raises RuntimeError before any call if the planned calls would exceed the ledger cap or
    the model's token ceiling is already reached. It does NOT check the fingerprint: the command does, before this.
    """
    forced_model = model_for(stage) if STAGE_MODEL[stage] == 'fast' else ''
    ledger = read_ledger(ledger_path)
    planned = len(cases)
    if ledger['total_calls'] + planned > session_cap:
        raise RuntimeError(
            f"Refusing to start: {planned} planned + {ledger['total_calls']} already used > cap {session_cap}.")
    spent = tokens_last_24h(model_for(stage))
    if spent >= TOKEN_CEILING_24H:
        raise RuntimeError(
            f'Refusing to start: {spent} tokens used on {model_for(stage)} in the last 24 hours, at or above the '
            f'ceiling of {TOKEN_CEILING_24H}.')
    fingerprint = reminder_fingerprint()
    run_id = run_id or f"{timezone.now():%Y%m%d-%H%M%S}-{label}"
    run_dir = Path(out_dir) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    entry = {'run_id': run_id, 'label': label, 'calls': 0}
    ledger['runs'].append(entry)

    rows, stop = [], ''
    stop_rule = StopRuleA()
    made_a_call = False
    with open(run_dir / 'results.jsonl', 'w', encoding='utf-8') as sink:
        for case in cases:
            for number in (1, 2):
                if ledger['total_calls'] >= session_cap:
                    stop = f'Request cap {session_cap} reached; stopping cleanly.'
                    write(stop)
                    break
                if made_a_call and number == 1:
                    sleep(pause_seconds)
                made_a_call = True
                request_id = build_request_id(run_id, case.id, 1, number)
                model_calls = 1
                try:
                    run = call(case, request_id=request_id, allow_retry=ledger['total_calls'] + 2 <= session_cap,
                               forced_model=forced_model)
                    model_calls += int(run.retried)
                    row = build_row(stage, case, number, fingerprint, request_id, run)
                except Exception as exc:  # noqa: BLE001 - class name only, a message could carry a URL
                    row = harness_error_row(stage, case, number, fingerprint, request_id, exc)
                used = model_calls if row['failure_reason'] == 'harness_error' else max(
                    model_calls, requests_for(request_id))
                row['requests'] = used
                ledger['total_calls'] += used
                entry['calls'] += used
                write_ledger(ledger_path, ledger)
                sink.write(json.dumps(row) + '\n')
                sink.flush()
                rows.append(row)
                write(_line(case, row))
                if row['failure_reason'] == 'rate_limited' and number == 1:
                    write(f'Rate limited; waiting {rate_limit_wait}s before one retry.')
                    sleep(rate_limit_wait)
                    continue
                break
            if stop:
                break
            stop = stop_rule.record(row['ok'])
            if stop:
                write(stop)
                break

    summary = report.summarize(rows)
    summary['stopped'] = stop
    if stage == 'pilot' and summary['tokens']['mean']:
        summary['suggested_pause_seconds'] = pause_for(summary['tokens']['mean'])
    (run_dir / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (run_dir / 'summary.txt').write_text(report.format_text(summary), encoding='utf-8')
    (run_dir / 'manual_read.md').write_text(report.build_manual_read(rows)[0], encoding='utf-8')
    return run_dir, rows, stop

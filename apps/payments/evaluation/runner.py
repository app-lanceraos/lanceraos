# apps/payments/evaluation/runner.py
"""
Runs the labelled cases through the PRODUCTION function (expense_ai.service.suggest_category_with_ai, system=True) and
writes one result row per attempt. The evaluation never builds a request itself: nothing here talks to Groq, and there
is no URL, key, header or HTTP client. The only thing read from the database is core.AiCallLog's counts and token sums;
no expense, client or user is read.

The request ledger, the request id, the one recorded wait after a `rate_limited` result and stop rule A are the ones the
proposals evaluation already decided (apps/proposals/evaluation/), imported from there. There is no corrective retry in
this feature, so there is nothing to withhold under the request cap. The cap counts the requests of ONE command run (17a
"Sample"); the ledger still records every live request of every run.

A reply's text is never stored or printed: a row holds only the parsed word. An unexpected exception is recorded by
class name only (its message could carry a URL). The results folder is gitignored (eval_runs/).
"""
import json
import math
import time
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from apps.payments.expense_ai import service
from apps.payments.expense_ai.prompts import EXPENSE_PROMPT_VERSION
from apps.proposals.evaluation.runner import (
    DEFAULT_RATE_LIMIT_WAIT, build_request_id, http_requests_for, read_ledger, write_ledger,
)
from apps.proposals.evaluation.stop_rule import StopRuleA
from core.models import AiCallLog

from . import report
from .cases import STAGE_MODEL
from .fingerprint import expense_fingerprint

# A stage does not start once this many tokens were used on its model in the last 24 hours (the ceiling the earlier
# evaluations applied, AI_EVALUATION.md section 13c). Every feature counts: the provider's limit is per model.
TOKEN_CEILING_24H = 170_000
# The pause rule of 17a "Sample": max(10, ceil(60 x mean tokens / 6000)), up to a multiple of 5.
PAUSE_FLOOR_SECONDS = 10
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


def default_call(case, *, request_id, model):
    """The production function itself, looked up at call time."""
    return service.suggest_category_with_ai(
        vendor=case.vendor, description=case.description, system=True, request_id=request_id, model=model)


def _base_row(stage, case, number, fingerprint, request_id):
    return {
        'feature': service.EXPENSE_CATEGORY_FEATURE, 'stage': stage, 'case': case.id, 'kind': case.kind,
        'attempt': number, 'prompt_version': EXPENSE_PROMPT_VERSION, 'fingerprint': fingerprint,
        'model_choice': STAGE_MODEL[stage], 'model_asked': model_for(stage), 'request_id': request_id,
    }


def build_row(stage, case, number, fingerprint, request_id, result):
    """One result row from an AiResult. Of the reply only the parsed word is kept."""
    suggestion = result.data['category'] if result.ok else None
    usage = result.usage or {}
    row = _base_row(stage, case, number, fingerprint, request_id)
    row.update(
        model=result.model or '', fell_back=bool(result.fell_back), ok=bool(result.ok),
        failure_reason=result.failure_reason or '', suggestion=suggestion,
        outcome=report.outcome_for(case, suggestion), latency_ms=result.latency_ms or 0,
        prompt_tokens=usage.get('prompt_tokens'), completion_tokens=usage.get('completion_tokens'),
        tokens=usage.get('total_tokens') or 0,
    )
    return row


def harness_error_row(stage, case, number, fingerprint, request_id, exc):
    row = _base_row(stage, case, number, fingerprint, request_id)
    row.update(
        model='', fell_back=False, ok=False, failure_reason='harness_error', harness_error=type(exc).__name__,
        suggestion=None, outcome=None, latency_ms=0, prompt_tokens=None, completion_tokens=None, tokens=0,
    )
    return row


def _line(case, row):
    """One progress line for stdout: ids, sizes and the parsed word only."""
    status = 'ok' if row['ok'] else row['failure_reason']
    return (f"{case.id:<6} .{row['attempt']} {status:<16} {row['latency_ms']:>6} ms  tokens {row['tokens'] or '-'}"
            f"{'  ' + row['suggestion'] + ' (' + row['outcome'] + ')' if row['ok'] else ''}"
            f"{'  FELL BACK' if row['fell_back'] else ''}")


def run_expense_evaluation(stage, cases, *, pause_seconds, session_cap, ledger_path, out_dir, label,
                           rate_limit_wait=DEFAULT_RATE_LIMIT_WAIT, call=default_call, sleep=time.sleep,
                           requests_for=http_requests_for, write=print, run_id=None):
    """
    Runs `cases` in order. A `rate_limited` result is waited out (`rate_limit_wait`) and retried ONCE; any other failure
    is recorded, not retried. Writes results.jsonl, summary.json, summary.txt and manual_read.md. Returns
    (run_dir, rows, stop): `stop` is '' for a complete run, else the sentence that says why it stopped (stop rule A, or
    the request cap). Raises RuntimeError before any call if the planned calls exceed the run's request cap or the
    model's token ceiling is already reached. It does NOT check the fingerprint: the command does, before this.
    """
    model = model_for(stage)
    if len(cases) > session_cap:
        raise RuntimeError(f'Refusing to start: {len(cases)} planned call(s) > the run cap of {session_cap}.')
    spent = tokens_last_24h(model)
    if spent >= TOKEN_CEILING_24H:
        raise RuntimeError(
            f'Refusing to start: {spent} tokens used on {model} in the last 24 hours, at or above the ceiling of '
            f'{TOKEN_CEILING_24H}.')
    fingerprint = expense_fingerprint()
    run_id = run_id or f"{timezone.now():%Y%m%d-%H%M%S}-{label}"
    run_dir = Path(out_dir) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    ledger = read_ledger(ledger_path)
    entry = {'run_id': run_id, 'label': label, 'calls': 0}
    ledger['runs'].append(entry)

    rows, stop = [], ''
    stop_rule = StopRuleA()
    with open(run_dir / 'results.jsonl', 'w', encoding='utf-8') as sink:
        for case in cases:
            for number in (1, 2):
                if entry['calls'] >= session_cap:
                    stop = f'Request cap {session_cap} reached; stopping cleanly.'
                    write(stop)
                    break
                if rows and number == 1:
                    sleep(pause_seconds)
                request_id = build_request_id(run_id, case.id, 1, number)
                try:
                    result = call(case, request_id=request_id, model=model)
                    row = build_row(stage, case, number, fingerprint, request_id, result)
                except Exception as exc:  # noqa: BLE001 - class name only, a message could carry a URL
                    row = harness_error_row(stage, case, number, fingerprint, request_id, exc)
                used = max(1, requests_for(request_id))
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

    summary = report.summarize(rows, stopped=stop)
    if stage == 'pilot' and summary['tokens']['mean']:
        summary['suggested_pause_seconds'] = pause_for(summary['tokens']['mean'])
    (run_dir / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (run_dir / 'summary.txt').write_text(report.format_text(summary), encoding='utf-8')
    (run_dir / 'manual_read.md').write_text(report.build_manual_read(rows)[0], encoding='utf-8')
    return run_dir, rows, stop

# apps/dashboard/evaluation/runner.py
"""
Runs the cases through the PRODUCTION function (insights.generate_insight_texts, system=True) and writes one result row per
attempt. The evaluation never builds a request itself: nothing here talks to Groq, and there is no URL, key, header or HTTP
client. The only thing read from the database is core.AiCallLog's counts and token sums; no invoice, client or user is read.
Every returned text goes through the production guard (insights.check_insight), the same function get_insights calls.

The request ledger, the request id, the one recorded wait after a `rate_limited` result and stop rule A are the ones the
proposals evaluation already decided (apps/proposals/evaluation/), imported from there. There is no corrective retry in this
feature. The cap counts the requests of ONE command run (18a "Sample"); the ledger still records every live request of every
run.

A reply's text is never printed: stdout carries case ids, sizes, counts and rule names only. The generated texts go into
results.jsonl and manual_read.md in the gitignored run folder (eval_runs/). An unexpected exception is recorded by class
name only (its message could carry a URL).
"""
import json
import math
import time
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from apps.dashboard import insights
from apps.dashboard.prompts import PROMPT_VERSION
from apps.proposals.evaluation.runner import (
    DEFAULT_RATE_LIMIT_WAIT, build_request_id, http_requests_for, read_ledger, write_ledger,
)
from apps.proposals.evaluation.stop_rule import StopRuleA
from core.models import AiCallLog

from . import report
from .cases import STAGES
from .fingerprint import insights_fingerprint

# A stage does not start once this many tokens were used on its model in the last 24 hours (the ceiling the earlier
# evaluations applied, AI_EVALUATION.md section 13c). Every feature counts: the provider's limit is per model.
TOKEN_CEILING_24H = 170_000
# The pause rule of 18a "Sample": max(10, ceil(60 x mean tokens / 6000)), up to a multiple of 5.
PAUSE_FLOOR_SECONDS = 10
TOKENS_PER_MINUTE = 6000
RAW_REPLY_LIMIT = 4000


def model_for(choice):
    return settings.GROQ_MODEL_FAST if choice == 'fast' else settings.GROQ_MODEL_QUALITY


def tokens_last_24h(model):
    since = timezone.now() - timedelta(hours=24)
    total = AiCallLog.objects.filter(model=model, created_at__gte=since).aggregate(n=Sum('total_tokens'))['n']
    return int(total or 0)


def pause_for(mean_tokens):
    seconds = max(PAUSE_FLOOR_SECONDS, math.ceil(60 * mean_tokens / TOKENS_PER_MINUTE))
    return math.ceil(seconds / 5) * 5


def default_call(case, *, request_id, model):
    """The production function itself, looked up at call time."""
    return insights.generate_insight_texts(list(case.facts), system=True, request_id=request_id, model=model)


def _base_row(stage, choice, case, number, fingerprint, request_id, subset):
    return {
        'feature': insights.AI_FEATURE, 'stage': stage, 'case': case.id, 'attempt': number,
        'prompt_version': PROMPT_VERSION, 'fingerprint': fingerprint, 'model_choice': choice,
        'model_asked': model_for(choice), 'request_id': request_id, 'subset': subset,
    }


def fact_rows(case, result):
    """One entry per fact of the case: accepted, or rejected with the guard's reason, or missing."""
    rows = []
    for number, fact in enumerate(case.facts, start=1):
        texts = result.data.get(number) if result.ok else None
        if texts is None:
            rows.append({'fact': fact.key, 'accepted': False, 'reason': report.REASON_MISSING})
            continue
        reason = insights.check_insight(fact, *texts)
        rows.append({'fact': fact.key, 'accepted': reason is None, 'reason': reason or '',
                     'observation': texts[0], 'suggestion': texts[1]})
    return rows


def build_row(stage, choice, case, number, fingerprint, request_id, subset, result):
    """One result row from an AiResult."""
    usage = result.usage or {}
    row = _base_row(stage, choice, case, number, fingerprint, request_id, subset)
    row.update(
        model=result.model or '', fell_back=bool(result.fell_back), ok=bool(result.ok),
        failure_reason=result.failure_reason or '', latency_ms=result.latency_ms or 0,
        prompt_tokens=usage.get('prompt_tokens'), completion_tokens=usage.get('completion_tokens'),
        tokens=usage.get('total_tokens') or 0, facts=fact_rows(case, result),
    )
    if not result.ok and result.failure_reason == 'invalid_output':
        row['raw_reply'] = (getattr(result, 'raw_text', '') or '')[:RAW_REPLY_LIMIT]
    return row


def harness_error_row(stage, choice, case, number, fingerprint, request_id, subset, exc):
    row = _base_row(stage, choice, case, number, fingerprint, request_id, subset)
    row.update(
        model='', fell_back=False, ok=False, failure_reason='harness_error', harness_error=type(exc).__name__,
        latency_ms=0, prompt_tokens=None, completion_tokens=None, tokens=0,
        facts=[{'fact': fact.key, 'accepted': False, 'reason': report.REASON_MISSING} for fact in case.facts],
    )
    return row


def _line(case, row):
    """One progress line for stdout: ids, sizes, counts and rule names only."""
    status = 'ok' if row['ok'] else row['failure_reason']
    accepted = sum(1 for fr in row['facts'] if fr['accepted'])
    rejected = sorted({fr['reason'] for fr in row['facts'] if not fr['accepted']}) if row['ok'] else []
    return (f"{case.id:<8} .{row['attempt']} {status:<16} {row['latency_ms']:>6} ms  tokens {row['tokens'] or '-'}  "
            f"facts {accepted}/{len(case.facts)} accepted"
            f"{'  rejected: ' + ','.join(rejected) if rejected else ''}"
            f"{'  FELL BACK' if row['fell_back'] else ''}")


def run_insight_evaluation(stage, model_choice, cases, *, pause_seconds, session_cap, ledger_path, out_dir, label,
                           rate_limit_wait=DEFAULT_RATE_LIMIT_WAIT, call=default_call, sleep=time.sleep,
                           requests_for=http_requests_for, write=print, run_id=None):
    """
    Runs `cases` in order. A `rate_limited` result is waited out (`rate_limit_wait`) and retried ONCE; any other failure is
    recorded, not retried. Writes results.jsonl, summary.json, summary.txt and manual_read.md. Returns (run_dir, rows,
    stop): `stop` is '' for a complete run, else the sentence that says why it stopped (stop rule A, or the request cap).
    Raises RuntimeError before any call if the planned calls exceed the run's request cap or the model's token ceiling is
    already reached. It does NOT check the fingerprint: the command does, before this.
    """
    model = model_for(model_choice)
    if len(cases) > session_cap:
        raise RuntimeError(f'Refusing to start: {len(cases)} planned call(s) > the run cap of {session_cap}.')
    spent = tokens_last_24h(model)
    if spent >= TOKEN_CEILING_24H:
        raise RuntimeError(
            f'Refusing to start: {spent} tokens used on {model} in the last 24 hours, at or above the ceiling of '
            f'{TOKEN_CEILING_24H}.')
    fingerprint = insights_fingerprint()
    subset = len(cases) != len(STAGES[stage])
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
                    row = build_row(stage, model_choice, case, number, fingerprint, request_id, subset, result)
                except Exception as exc:  # noqa: BLE001 - class name only, a message could carry a URL
                    row = harness_error_row(stage, model_choice, case, number, fingerprint, request_id, subset, exc)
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
    (run_dir / 'manual_read.md').write_text(report.build_manual_read([(label, rows)])[0], encoding='utf-8')
    return run_dir, rows, stop


def cases_by_ids(stage, wanted):
    """The cases of `stage` named in `wanted` (a list of ids), in the order given, without repeats."""
    known = {c.id: c for c in STAGES[stage]}
    return [known[c] for c in dict.fromkeys(wanted)]


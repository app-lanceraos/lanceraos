# apps/proposals/evaluation/runner.py
"""
Runs the evaluation cases through the PRODUCTION generation path (services.generate_with_facts -> core.ai.run_ai_task)
and writes one result row per attempt. Nothing here talks to Groq: no URL, key, header or HTTP client; the key is
reached only through Django settings inside run_ai_task, exactly as in production.

A generation is what a user would get: generate_with_facts checks the reply with apps/proposals/guard.py, may ask
once more, and drops an unsafe title. A row's text, title and `rules` are what was USED ("what the user got");
`first_rules` and `first_violations` are the first reply's ("what the model did"). The corrective retry is not paced,
exactly as in production; its HTTP requests share the row's request_id, so the ledger counts them.

Pacing: Groq's free tier allows ~8000 tokens per minute per model (DECISIONS.md, 02 Nov 2026), and a system=True call is
not subject to AI_RATE_LIMIT_PER_HOUR, so the runner sleeps BETWEEN calls (never before the first) and keeps a budget
ledger against the session's request cap. No call starts at the cap, and with fewer than two requests left the
generation is made with allow_retry=False, so the corrective retry can never pass it. What one model call itself spends
(an HTTP retry after a 429, the fallback to the small model) is counted but cannot be held back in advance.

Output is sizes and rule results plus the generated text, in a gitignored folder (D4): the cases are invented, but
generated text is still not something to commit. stdout never carries proposal text, raw replies, settings, headers or
keys, and an unexpected exception is recorded by class name only (its message could carry a URL).
"""
import hashlib
import json
import time
from dataclasses import asdict
from pathlib import Path

from django.utils import timezone

from apps.proposals.prompts import FREELANCER_FACT_FIELDS
from apps.proposals.services import generate_with_facts

from . import checks, report
from .stop_rule import StopRuleA

DEFAULT_RATE_LIMIT_WAIT = 65
RAW_REPLY_LIMIT = 4000
REQUEST_ID_MAX = 36  # core.AiCallLog.request_id; run_ai_task cuts a longer one, and the ledger cannot find its rows


def build_request_id(run_id, case_id, repeat, attempt):
    """Unique per attempt and never longer than REQUEST_ID_MAX; a long run id (a long --label) is replaced by its hash."""
    tail = f'-{case_id}-{repeat}-{attempt}'
    head = f'eval-{run_id}'
    if len(head) + len(tail) > REQUEST_ID_MAX:
        head = 'eval-' + hashlib.sha256(run_id.encode()).hexdigest()[:12]
    return head + tail


def build_facts(case):
    """Facts exactly as production builds them: iterate the allowlist, skip blanks."""
    return {f: case.facts[f] for f in FREELANCER_FACT_FIELDS if str(case.facts.get(f) or '').strip()}


def read_ledger(path):
    path = Path(path)
    if not path.exists():
        return {'total_calls': 0, 'runs': []}
    return json.loads(path.read_text(encoding='utf-8'))


def write_ledger(path, ledger):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(ledger, indent=2), encoding='utf-8')


def http_requests_for(request_id):
    """HTTP requests the model call(s) behind `request_id` actually made, from core.AiCallLog (sizes only)."""
    from django.db.models import Sum

    from core.models import AiCallLog
    total = AiCallLog.objects.filter(request_id=request_id).aggregate(n=Sum('attempts'))['n']
    return int(total or 0)


def _outcome(result):
    return {
        'ok': result.ok, 'failure_reason': result.failure_reason, 'data': result.data if result.ok else None,
        'model': result.model, 'fell_back': result.fell_back, 'usage': result.usage or {},
        'latency_ms': result.latency_ms,
    }


def _row(case, repeat, attempt, outcome, raw_text=''):
    rules = checks.evaluate(case, outcome)
    row = {
        'case': case.id, 'repeat': repeat, 'attempt': attempt, 'tone': case.tone, 'ok': outcome['ok'],
        'failure_reason': outcome['failure_reason'], 'model': outcome['model'], 'fell_back': outcome['fell_back'],
        'latency_ms': outcome['latency_ms'], 'usage': outcome['usage'], 'rules': rules,
    }
    if outcome['ok']:
        data = outcome['data']
        row.update(title=data['title'], proposal_text=data['proposal_text'], tips=data['tips'],
                   score=checks.score_block(case, data['proposal_text']))
    elif outcome['failure_reason'] == 'invalid_output' and raw_text:
        row['raw_reply'] = raw_text[:RAW_REPLY_LIMIT]
    return row


def _guard_fields(case, generation):
    """For a successful generation (services.GuardedGeneration): the first reply beside the one that was used."""
    first, used = generation.first_result, generation.result
    calls = [first] + ([generation.retry_result] if generation.retry_result is not None else [])
    fields = {
        'retried': generation.retried, 'retry_used': generation.retry_used,
        'retry_withheld': generation.retry_withheld,
        'title_dropped': [v.rule for v in generation.title_violations],
        'retry_failure_reason': generation.retry_failure_reason,
        'first_violations': [asdict(v) for v in generation.first_violations],
        'final_violations': [asdict(v) for v in generation.final_violations],
        'first_fell_back': first.fell_back, 'first_rules': checks.evaluate(case, _outcome(first)),
        'generation_latency_ms': sum(c.latency_ms for c in calls),
        'generation_tokens': sum((c.usage or {}).get('total_tokens') or 0 for c in calls),
    }
    if used.data != first.data:  # the retry's reply was used, or the title was dropped
        fields.update(first_title=first.data['title'], first_proposal_text=first.data['proposal_text'],
                      first_tips=first.data['tips'])
    if generation.title_violations:
        written = generation.retry_result if generation.retry_used else first
        fields['dropped_title'] = written.data['title']
    return fields


def violated_hard_rules(row):
    return [rule for rule in checks.HARD_RULES if row.get('rules', {}).get(rule, {}).get('ok') is False]


def run_evaluation(cases, *, repeats, pause_seconds, session_cap, ledger_path, out_dir, label,
                   rate_limit_wait=DEFAULT_RATE_LIMIT_WAIT, generate=generate_with_facts, sleep=time.sleep,
                   requests_for=http_requests_for, write=print, run_id=None, model=None):
    """
    Order: every case for repeat 1, then every case for repeat 2 (balanced if interrupted). A `rate_limited` result is
    waited out (`rate_limit_wait`) and retried ONCE; any other failure is recorded, not retried. A result that fell back
    to the small model is recorded but excluded from rates (report.measured_rows). Returns (run_dir, rows).
    Raises RuntimeError before any call if the planned calls would exceed the ledger cap.
    `model` (the evaluation's --model fast) forces that model through generate_with_facts' own `model` argument; None is
    production's quality model and passes nothing. A forced fast model has the fast model as its fallback too, so it
    never "falls back" and every one of its rows is a measured row of that model.
    Stops, besides at the request cap, by stop rule A of AI_EVALUATION.md section 13b as read in section 13c (stop_rule.py:
    6 or more attempts and more than a third failed, or 3 attempts in a row failed; a rate limit the wait recovered is not a
    failure); the sentence is written to `write`, kept in summary.json as `stopped`, and shown in summary.txt.
    """
    ledger = read_ledger(ledger_path)
    planned = len(cases) * repeats
    if ledger['total_calls'] + planned > session_cap:
        raise RuntimeError(
            f"Refusing to start: {planned} planned + {ledger['total_calls']} already used > cap {session_cap}.")
    run_id = run_id or f"{timezone.now():%Y%m%d-%H%M%S}-{label}"
    run_dir = Path(out_dir) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    entry = {'run_id': run_id, 'label': label, 'calls': 0}
    ledger['runs'].append(entry)

    rows = []
    made_a_call = False
    stopped = False
    stop_sentence = ''
    stop_rule = StopRuleA()
    with open(run_dir / 'results.jsonl', 'w', encoding='utf-8') as sink:
        for repeat in range(1, repeats + 1):
            for case in cases:
                for attempt in (1, 2):
                    if ledger['total_calls'] >= session_cap:
                        stop_sentence = f'Request cap {session_cap} reached; stopping cleanly.'
                        write(stop_sentence)
                        stopped = True
                        break
                    if made_a_call and attempt == 1:
                        sleep(pause_seconds)
                    made_a_call = True
                    request_id = build_request_id(run_id, case.id, repeat, attempt)
                    raw_text = ''
                    model_calls = 1
                    try:
                        generation = generate(
                            facts=build_facts(case), job_description=case.job_description, tone=case.tone,
                            my_experience=case.my_experience, system=True, request_id=request_id,
                            allow_retry=ledger['total_calls'] + 2 <= session_cap, **({'model': model} if model else {}))
                        model_calls += int(generation.retried)
                        result = generation.result
                        outcome = _outcome(result)
                        raw_text = getattr(result, 'raw_text', '') or ''
                        row = _row(case, repeat, attempt, outcome, raw_text)
                        if result.ok:
                            row.update(_guard_fields(case, generation))
                            # A retry after a fallback runs on the small model without "falling back" again.
                            row['fell_back'] = bool(row['fell_back'] or generation.first_result.fell_back)
                    except Exception as exc:  # noqa: BLE001 - class name only, a message could carry a URL
                        row = {'case': case.id, 'repeat': repeat, 'attempt': attempt, 'tone': case.tone, 'ok': False,
                               'failure_reason': 'harness_error', 'harness_error': type(exc).__name__,
                               'fell_back': False, 'rules': {}, 'usage': {}, 'latency_ms': 0, 'model': ''}
                    # A retry is counted even if its log row is missing.
                    used = model_calls if row.get('failure_reason') == 'harness_error' else max(
                        model_calls, requests_for(request_id))
                    row['requests'] = used
                    ledger['total_calls'] += used
                    entry['calls'] += used
                    write_ledger(ledger_path, ledger)
                    sink.write(json.dumps(row) + '\n')
                    sink.flush()
                    rows.append(row)
                    bad = violated_hard_rules(row)
                    write(f"{case.id} r{repeat}.{attempt} {'ok' if row['ok'] else row['failure_reason']:<14} "
                          f"{row['latency_ms']:>6} ms  tokens {row['usage'].get('total_tokens', '-')}"
                          f"{'  FELL BACK' if row['fell_back'] else ''}"
                          f"{'  VIOLATES ' + ','.join(bad) if bad else ''}"
                          f"{'  RETRIED (' + ('retry used' if row['retry_used'] else 'first kept') + ')' if row.get('retried') else ''}"
                          f"{'  RETRY WITHHELD (request cap)' if row.get('retry_withheld') else ''}"
                          f"{'  TITLE DROPPED' if row.get('title_dropped') else ''}")
                    if row['failure_reason'] == 'rate_limited' and attempt == 1:
                        write(f'Rate limited; waiting {rate_limit_wait}s before one retry.')
                        sleep(rate_limit_wait)
                        continue
                    break
                if stopped:
                    break
                stop_sentence = stop_rule.record(row['ok'])
                if stop_sentence:
                    write(stop_sentence)
                    stopped = True
                    break
            if stopped:
                break

    summary = report.summarize(rows)
    summary['stopped'] = stop_sentence
    (run_dir / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (run_dir / 'summary.txt').write_text(report.format_text(summary), encoding='utf-8')
    return run_dir, rows

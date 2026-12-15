# apps/help/picker_eval/runner.py
"""
Runs the labelled questions through the PRODUCTION picker (picker.run_picker, system call) and writes one result row per
request. The harness never builds a request itself: nothing here talks to Groq, and there is no URL, key, header or HTTP
client. The only thing read from the database is core.AiCallLog's counts and token sums.

It calls the picker on EVERY question, not service.answer_question: the search gate would skip the model on exactly the
hard questions the picker exists for (AI_EVALUATION.md section 19, 19a A.3). The question is prepared by service.prepare, the
same redaction production uses.

One request per question, never repeated here: a request that failed with rate_limited or model_unavailable is run once more
by a separate `--cases` invocation (19a B.d). Four failed requests in a row stop a stage (B.e). `session_cap` is a hard
ceiling on the model requests of one invocation.

A row holds the parsed status and library ids, sizes and the failure reason. Only when a reply could not be parsed are its
first 300 characters kept, in results.jsonl alone (never on stdout); an unexpected exception is recorded by class name only.
The results folder is gitignored (eval_runs/).
"""
import contextlib
import hashlib
import json
import math
import time
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from apps.help import picker, service
from apps.help.picker_prompts import PICKER_PROMPT_VERSION
from core.models import AiCallLog

from . import report
from .fingerprint import picker_fingerprint

TOKEN_CEILING_24H = 170_000
REQUEST_ID_MAX = 36  # core.AiCallLog.request_id; a longer id is cut by run_ai_task and the request count cannot find its rows
RAW_HEAD_CHARS = 300
STAGE_CASES = {'pilot': report.PILOT_BY_ID, 'main': report.CASE_BY_ID}
MODEL_CHOICES = ('fast', 'quality')


def model_for(choice):
    return settings.GROQ_MODEL_FAST if choice == 'fast' else settings.GROQ_MODEL_QUALITY


def tokens_last_24h(model):
    since = timezone.now() - timedelta(hours=24)
    total = AiCallLog.objects.filter(model=model, created_at__gte=since).aggregate(n=Sum('total_tokens'))['n']
    return int(total or 0)


def http_requests_for(request_id):
    """HTTP requests the model call behind `request_id` actually made, from core.AiCallLog (sizes only)."""
    return int(AiCallLog.objects.filter(request_id=request_id).aggregate(n=Sum('attempts'))['n'] or 0)


def build_request_id(run_id, case_id):
    """Unique per request and never longer than REQUEST_ID_MAX; a long run id (a long --label) is replaced by its hash."""
    tail = f'-{case_id}'
    head = f'eval-{run_id}'
    if len(head) + len(tail) > REQUEST_ID_MAX:
        head = 'eval-' + hashlib.sha256(run_id.encode()).hexdigest()[:12]
    return head + tail


class _RawHead:
    """Remembers the head of a reply that the parser refused, by wrapping picker.parse_reply for the length of one call."""

    def __init__(self):
        self.value = ''

    @contextlib.contextmanager
    def watching(self):
        original = picker.parse_reply

        def parse(text):
            try:
                return original(text)
            except ValueError:
                self.value = (text or '')[:RAW_HEAD_CHARS]
                raise

        picker.parse_reply = parse
        try:
            yield
        finally:
            picker.parse_reply = original


def default_call(case, *, request_id, model):
    """The production picker on the redacted question. Returns (PickerRun, raw head of an unparseable reply)."""
    question, earlier = service.prepare(case['q'], case.get('previous', ''))
    watcher = _RawHead()
    with watcher.watching():
        run = picker.run_picker(question.for_model, earlier.for_model, user=None, request_id=request_id, model=model)
    return run, watcher.value


def _base_row(stage, case, fingerprint, request_id, model_choice, model_asked):
    return {
        'feature': report.FEATURE, 'stage': stage, 'case': case['id'], 'kind': case.get('kind', 'pilot'),
        'prompt_version': PICKER_PROMPT_VERSION, 'fingerprint': fingerprint, 'index_version': picker.INDEX_VERSION,
        'model_choice': model_choice, 'model_asked': model_asked, 'request_id': request_id,
    }


def build_row(stage, case, fingerprint, request_id, model_choice, model_asked, run, raw_head):
    usage = run.usage or {}
    row = _base_row(stage, case, fingerprint, request_id, model_choice, model_asked)
    row.update(
        ok=bool(run.ok), failure_reason=run.failure_reason or '', status=run.status or '', slugs=list(run.slugs),
        invented=int(run.invented), over_limit=int(run.over_limit), model=run.model or '', latency_ms=run.latency_ms or 0,
        prompt_tokens=usage.get('prompt_tokens'), completion_tokens=usage.get('completion_tokens'),
        tokens=usage.get('total_tokens') or 0)
    if raw_head and run.failure_reason == 'invalid_output':
        row['raw_head'] = raw_head
    return row


def harness_error_row(stage, case, fingerprint, request_id, model_choice, model_asked, exc):
    row = _base_row(stage, case, fingerprint, request_id, model_choice, model_asked)
    row.update(ok=False, failure_reason='harness_error', harness_error=type(exc).__name__, status='', slugs=[], invented=0,
               over_limit=0, model='', latency_ms=0, prompt_tokens=None, completion_tokens=None, tokens=0)
    return row


def _line(row):
    """One progress line for stdout: the id, the outcome word, sizes. Never a reply, never a picked id."""
    outcome = row['status'] if row['ok'] else row['failure_reason']
    extra = f"  {len(row['slugs'])} id(s)" if row['ok'] and row['slugs'] else ''
    extra += f"  invented {row['invented']}" if row['ok'] and row['invented'] else ''
    return f"{row['case']:<5} {outcome:<16} {row['latency_ms']:>6} ms  tokens {row['tokens'] or '-'}{extra}"


def run_picker_evaluation(stage, cases, *, model_choice, pause_seconds, session_cap, out_dir, label, call=default_call,
                          sleep=time.sleep, requests_for=http_requests_for, write=print, run_id=None):
    """
    Runs `cases` (dicts of cases.py) in order, one request each. Writes results.jsonl, summary.json and summary.txt into a
    run folder. Returns (run_dir, rows, stop): `stop` is '' for a run that went to its end, else the sentence that says
    why it stopped (four failed in a row, or the request cap). Raises RuntimeError before any call when the planned
    requests exceed the cap or the model's token ceiling is already reached. It does NOT check the fingerprint: the command
    does, before this.
    """
    model = model_for(model_choice)
    if len(cases) > session_cap:
        raise RuntimeError(f'Refusing to start: {len(cases)} planned request(s) > the run cap of {session_cap}.')
    spent = tokens_last_24h(model)
    if spent >= TOKEN_CEILING_24H:
        raise RuntimeError(f'Refusing to start: {spent} tokens used on {model} in the last 24 hours, at or above the '
                           f'ceiling of {TOKEN_CEILING_24H}.')
    fingerprint = picker_fingerprint()
    run_id = run_id or f"{timezone.now():%Y%m%d-%H%M%S}-{label}"
    run_dir = Path(out_dir) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    rows, stop, used, failed_in_a_row = [], '', 0, 0
    with open(run_dir / 'results.jsonl', 'w', encoding='utf-8') as sink:
        for case in cases:
            if used >= session_cap:
                stop = f'Request cap {session_cap} reached; stopping cleanly.'
                write(stop)
                break
            if rows:
                sleep(pause_seconds)
            request_id = build_request_id(run_id, case['id'])
            try:
                run, raw_head = call(case, request_id=request_id, model=model)
                row = build_row(stage, case, fingerprint, request_id, model_choice, model, run, raw_head)
            except Exception as exc:  # noqa: BLE001 - class name only, a message could carry a URL
                row = harness_error_row(stage, case, fingerprint, request_id, model_choice, model, exc)
            used += max(1, requests_for(request_id))
            sink.write(json.dumps(row) + '\n')
            sink.flush()
            rows.append(row)
            write(_line(row))
            failed_in_a_row = 0 if row['ok'] else failed_in_a_row + 1
            if failed_in_a_row >= report.STOP_AFTER_FAILURES_IN_A_ROW:
                stop = f'{failed_in_a_row} failed requests in a row; the stage stops here.'
                write(stop)
                break

    summary = report.summarize(rows, stopped=stop)
    (run_dir / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (run_dir / 'summary.txt').write_text(report.format_text(summary), encoding='utf-8')
    return run_dir, rows, stop


def minutes_of_pausing(planned, pause):
    return math.ceil(max(0, planned - 1) * pause / 60)

# apps/help/picker.py
"""
The Help guide picker (Prompt HELP-2, AI_EVALUATION.md section 19). The model reads a one-line index of ALL guides
(slug | title | summary) and one question and answers with up to MAX_GUIDES guide ids, NONE or OFF_TOPIC. It never writes a
sentence a person sees: code checks every id against the library and the app shows the guides' own text.

Frozen by the fingerprint of apps/help/picker_eval/preregistered.py together with picker_prompts.py and
picker_eval/cases.py. A change here, a comment included, needs a new evaluation (section 19a D.3).
"""
import hashlib
import re
from dataclasses import dataclass, field

from django.conf import settings

from core.ai import run_ai_task, strip_model_reply_wrapper

from .library import BY_SLUG, LIBRARY
from .picker_prompts import (
    FEATURE, MAX_GUIDES, MAX_TOKENS, PER_HOUR, REASONING_EFFORT, REPLY_FORMAT, SYSTEM_PROMPT, TOTAL_BUDGET_SECONDS,
)

END_MARKER = '===END==='
_PICK_LINE_RE = re.compile(r'^\s*PICK\s*:(.*)$', re.IGNORECASE)
_TOKEN_SPLIT_RE = re.compile(r'[,;\s]+')
_WHOLE_STRIP = ' \t"\'`‘’“”.'
_TOKEN_STRIP = '"\'`‘’“”*[](){}<>.'


def render_index():
    """One line per guide in library order, `slug | title | summary`, joined by newlines (no trailing newline)."""
    return '\n'.join(f'{g.slug} | {g.title} | {g.summary}' for g in LIBRARY)


INDEX_TEXT = render_index()
INDEX_VERSION = hashlib.sha256(INDEX_TEXT.encode('utf-8')).hexdigest()[:12]


def build_messages(question, previous_question=''):
    """[system, user]. `question` and `previous_question` are the redacted, markup-stripped for_model texts of the service."""
    parts = ['<guides>', render_index(), '</guides>', '']
    if previous_question:
        parts.append(f'<earlier_question>{previous_question}</earlier_question>')
    parts.append(f'<question>{question}</question>')
    parts.append('')
    parts.append(REPLY_FORMAT)
    return [{'role': 'system', 'content': SYSTEM_PROMPT}, {'role': 'user', 'content': '\n'.join(parts)}]


@dataclass(frozen=True)
class ParsedPick:
    status: str                 # 'PICKS', 'NONE' or 'OFF_TOPIC'
    slugs: tuple = ()
    invented: int = 0
    over_limit: int = 0


def parse_reply(text):
    """The reply as a ParsedPick, or ValueError. Rules 1 to 5 of Prompt HELP-2 A.2; every step is linear in the text."""
    cleaned = strip_model_reply_wrapper(text or '').replace('\r\n', '\n').replace('\r', '\n')
    first = None
    for line in cleaned.split('\n'):
        if line.strip().upper() == END_MARKER:
            break
        if line.strip():
            first = line
            break
    if first is None:
        raise ValueError('no PICK line')
    match = _PICK_LINE_RE.match(first)
    if match is None:
        raise ValueError('the first line is not a PICK line')
    rest = match.group(1)
    whole = rest.strip(_WHOLE_STRIP).upper()
    if whole == 'NONE':
        return ParsedPick(status='NONE')
    if whole in ('OFF_TOPIC', 'OFF TOPIC'):
        return ParsedPick(status='OFF_TOPIC')
    kept, invented = [], 0
    for token in _TOKEN_SPLIT_RE.split(rest):
        token = token.strip(_TOKEN_STRIP).lower()
        if not token:
            continue
        if token in BY_SLUG:
            if token not in kept:
                kept.append(token)
        else:
            invented += 1
    if not kept:
        raise ValueError('no known guide id')
    return ParsedPick(status='PICKS', slugs=tuple(kept[:MAX_GUIDES]), invented=invented,
                      over_limit=max(0, len(kept) - MAX_GUIDES))


@dataclass(frozen=True)
class PickerRun:
    ok: bool
    status: str = ''
    slugs: tuple = ()
    invented: int = 0
    over_limit: int = 0
    failure_reason: str = ''
    usage: dict = field(default_factory=dict)
    model: str = ''
    latency_ms: int = 0


def picker_model_id():
    """The model the picker asks first: the fast model, or the quality model when HELP_PICKER_PRIMARY_MODEL is 'quality'."""
    if settings.HELP_PICKER_PRIMARY_MODEL == 'fast':
        return settings.GROQ_MODEL_FAST
    return settings.GROQ_MODEL_QUALITY


def run_picker(question, previous_question='', *, user=None, request_id=None, model=None):
    """One model request. Never raises, never writes a cache, never falls back to another model."""
    try:
        ai = run_ai_task(
            feature=FEATURE, messages=build_messages(question, previous_question), model=model or picker_model_id(),
            fallback_model=None, max_tokens=MAX_TOKENS, reasoning_effort=REASONING_EFFORT,
            total_budget=TOTAL_BUDGET_SECONDS, rate_limit_per_hour=PER_HOUR, parse=parse_reply, user=user,
            system=(user is None), request_id=request_id)
    except Exception:  # noqa: BLE001 - the picker must never break a request; the caller shows the search's guides
        return PickerRun(ok=False, failure_reason='upstream_error')
    usage = dict(ai.usage or {})
    if not ai.ok:
        return PickerRun(ok=False, failure_reason=ai.failure_reason or 'upstream_error', usage=usage, model=ai.model or '',
                         latency_ms=ai.latency_ms)
    parsed = ai.data
    return PickerRun(ok=True, status=parsed.status, slugs=parsed.slugs, invented=parsed.invented,
                     over_limit=parsed.over_limit, usage=usage, model=ai.model or '', latency_ms=ai.latency_ms)

# apps/proposals/polish.py
"""
The two smaller AI features of Proposals: a suggested REWRITE of the freelancer's own text, and a FOLLOW-UP message to
a client who has not answered. Both are suggestions only: neither changes a Proposal row and neither sends anything
(the one row written is core.AiCallLog's). Model words, code checks, human reads: the reply is checked by
polish_guard.py, asked for once more through core.ai_guarded when it breaks a rule, and what is still broken is
returned beside the text as warnings. Of the two replies, the one with fewer HARD violations (polish_guard's own
*_HARD_RULES) is used, then the one with fewer violations in all; a tie keeps the first.

refine_with_source() and follow_up_with_facts() are the ONE place each request is built, sent and checked: the views
and the evaluation call these, so what is measured is what ships. Neither may be called inside transaction.atomic().

The follow-up model is told no name, address or amount: it gets the proposal's title, the days since it was sent and
fixed instructions, and writes two placeholders that finish_follow_up() fills in AFTER the checks.

refine_blocker() and follow_up_blocker() are the ONE definition of "may this be offered": the detail serializer's
`ai_actions` and the two views read the same functions, so they cannot disagree.
"""
import re
from functools import partial

from django.conf import settings
from django.utils import timezone

from core.ai import can_use_ai, run_ai_task, strip_model_reply_wrapper
from core.ai_guarded import run_guarded
from core.email_html import one_line

from . import polish_guard
from .models import AWAITING_RESPONSE_STATUSES, BODY_MAX
from .prompts import build_followup_messages, build_refine_messages, sanitize_title
from .services import clean_model_text

REFINE_FEATURE = 'proposal_refine'
REFINE_MIN_CHARS = 120
REFINE_MAX_TOKENS = 3500      # reasoning tokens count against this; the reply can be as long as a proposal
REFINE_REASONING_EFFORT = 'low'
REFINE_RATE_LIMIT_PER_HOUR = 30
REFINE_RESULT_MIN_PERCENT = 40  # of the input's characters: less than this is not a rewrite of it

FOLLOW_UP_FEATURE = 'proposal_follow_up'
FOLLOWUP_MAX_TOKENS = 1500
FOLLOWUP_REASONING_EFFORT = 'low'
FOLLOW_UP_RATE_LIMIT_PER_HOUR = 15
FOLLOW_UP_PARSE_WORDS_MIN, FOLLOW_UP_PARSE_WORDS_MAX = 25, 140  # outside this the reply is unusable
FOLLOW_UP_MIN_DAYS = 2
FOLLOW_UP_QUESTIONS_FROM_DAYS = 5
FOLLOW_UP_CLOSE_LOOP_FROM_DAYS = 10
SUBJECT_PREFIX = 'Following up'
SUBJECT_TITLE_MAX = 100
NAME_MAX = 80
NO_CLIENT_NAME = 'there'

_MARKER_RE = {
    name: re.compile(rf'^[ \t]*=+[ \t]*{name}[ \t]*=+[ \t]*$', re.IGNORECASE | re.MULTILINE)
    for name in ('PROPOSAL', 'MESSAGE', 'END')
}


# ── may it be offered ────────────────────────────────────────────────────

def refine_enabled():
    """The per-feature switch AND the global AI switch."""
    return bool(settings.PROPOSAL_REFINE_AI_ENABLED and settings.AI_ENABLED)


def follow_up_enabled():
    """The per-feature switch AND the global AI switch."""
    return bool(settings.PROPOSAL_FOLLOWUP_AI_ENABLED and settings.AI_ENABLED)


def whole_days_since_sent(proposal):
    """Whole days since the proposal was sent (naive Pakistan time on both sides). Needs sent_at."""
    return (timezone.now() - proposal.sent_at).days


def refine_blocker(proposal, user=None):
    """None, or why a rewrite is not offered: 'not_draft' | 'ai_off' | 'not_allowed' (checked in that order)."""
    if proposal.status != 'draft':
        return 'not_draft'
    if not refine_enabled():
        return 'ai_off'
    if not can_use_ai(user or proposal.user):
        return 'not_allowed'
    return None


def follow_up_blocker(proposal, user=None):
    """
    None, or why a follow-up is not offered. The proposal's own state first ('not_sent' | 'not_awaiting_response' |
    'expired' | 'too_early'), then 'ai_off' | 'not_allowed'.
    """
    if proposal.status == 'draft':
        return 'not_sent'
    if proposal.status not in AWAITING_RESPONSE_STATUSES:
        return 'not_awaiting_response'
    if proposal.sent_at is None:
        return 'not_sent'
    if proposal.is_expired:
        return 'expired'
    if whole_days_since_sent(proposal) < FOLLOW_UP_MIN_DAYS:
        return 'too_early'
    if not follow_up_enabled():
        return 'ai_off'
    if not can_use_ai(user or proposal.user):
        return 'not_allowed'
    return None


def ai_actions_for(proposal):
    """What the UI may offer for this proposal, computed on every read."""
    return {'refine': refine_blocker(proposal) is None, 'follow_up': follow_up_blocker(proposal) is None}


def warnings_for(violations, messages):
    """The same [{rule, message, detail}] shape as the draft's ai_warnings."""
    return [{'rule': v.rule, 'message': messages[v.rule], 'detail': v.detail} for v in violations]


# ── parsing ──────────────────────────────────────────────────────────────

def _delimited_block(text, name):
    """
    The cleaned text between the one `===<name>===` line and the first `===END===` line after it. Markers are whole
    lines, case-insensitive, spaces tolerated, as in services.parse_proposal_reply; both are required, a second opening
    marker (an echo of injected text) or an END before it is invalid, and anything outside the pair is ignored.
    """
    text = strip_model_reply_wrapper(text or '').replace('\r\n', '\n').replace('\r', '\n')
    openers = list(_MARKER_RE[name].finditer(text))
    if len(openers) != 1:
        raise ValueError(f'Expected exactly one {name} marker.')
    ends = list(_MARKER_RE['END'].finditer(text))
    if not ends or ends[0].start() < openers[0].end():
        raise ValueError('Expected an END marker after the text.')
    return clean_model_text(text[openers[0].end():ends[0].start()])


def parse_refine_reply(text, *, source_chars):
    """{"text"} from a rewrite reply; ValueError (-> invalid_output) on any violation."""
    rewritten = _delimited_block(text, 'PROPOSAL')
    if not rewritten or len(rewritten) * 100 < source_chars * REFINE_RESULT_MIN_PERCENT or len(rewritten) > BODY_MAX:
        raise ValueError('rewritten text has an unusable length.')
    return {'text': rewritten}


def parse_followup_reply(text):
    """{"message"} from a follow-up reply, the placeholders left as written; ValueError on any violation."""
    message = _delimited_block(text, 'MESSAGE')
    if not FOLLOW_UP_PARSE_WORDS_MIN <= len(message.split()) <= FOLLOW_UP_PARSE_WORDS_MAX:
        raise ValueError('message has an unusable length.')
    return {'message': message}


# ── the two requests ─────────────────────────────────────────────────────

def refine_with_source(*, text, action, user=None, system=False, request_id=None, allow_retry=True, model=None):
    """
    A suggested rewrite of `text`. Returns core.ai_guarded.GuardedRun; result.data is {"text"}, final_violations are
    polish_guard's. `system` is forwarded only when true; `model` is for the evaluation only (production never passes
    it). Falls back to the fast model like proposal generation does.
    """
    extra = {'system': True} if system else {}
    call = dict(
        feature=REFINE_FEATURE, user=user, model=model or settings.GROQ_MODEL_QUALITY,
        messages=build_refine_messages(text, action), max_tokens=REFINE_MAX_TOKENS,
        reasoning_effort=REFINE_REASONING_EFFORT, parse=partial(parse_refine_reply, source_chars=len(text)),
        request_id=request_id, rate_limit_per_hour=REFINE_RATE_LIMIT_PER_HOUR,
        fallback_model=settings.GROQ_MODEL_FAST, **extra,
    )
    return run_guarded(
        call, run=run_ai_task, allow_retry=allow_retry, hard_rules=polish_guard.REFINE_HARD_RULES,
        check=lambda data: polish_guard.check_refined_text(data['text'], source_text=text, action=action),
        build_retry_args=lambda first, violations: {
            'messages': build_refine_messages(text, action, retry_rules=[v.rule for v in violations])},
    )


def follow_up_with_facts(*, title, days_since_sent, tone, angle, user=None, system=False, request_id=None,
                         allow_retry=True, model=None):
    """
    A follow-up message. These keyword arguments are everything the model is told about the proposal. Returns
    core.ai_guarded.GuardedRun; result.data is {"message"} WITH the placeholders still in it (finish_follow_up fills
    them in). `system` and `model` as in refine_with_source.
    """
    prompt = (title, days_since_sent, tone, angle)
    shown_title = sanitize_title(title)  # the title as the model was shown it: the guard judges against the same text
    extra = {'system': True} if system else {}
    call = dict(
        feature=FOLLOW_UP_FEATURE, user=user, model=model or settings.GROQ_MODEL_QUALITY,
        messages=build_followup_messages(*prompt), max_tokens=FOLLOWUP_MAX_TOKENS,
        reasoning_effort=FOLLOWUP_REASONING_EFFORT, parse=parse_followup_reply, request_id=request_id,
        rate_limit_per_hour=FOLLOW_UP_RATE_LIMIT_PER_HOUR, fallback_model=settings.GROQ_MODEL_FAST, **extra,
    )
    return run_guarded(
        call, run=run_ai_task, allow_retry=allow_retry, hard_rules=polish_guard.FOLLOW_UP_HARD_RULES,
        check=lambda data: polish_guard.check_follow_up_text(
            data['message'], days_since_sent=days_since_sent, title=shown_title),
        build_retry_args=lambda first, violations: {
            'messages': build_followup_messages(*prompt, retry_rules=[v.rule for v in violations])},
    )


# ── what code adds around the model's words ──────────────────────────────

def default_angle(days):
    if days >= FOLLOW_UP_CLOSE_LOOP_FROM_DAYS:
        return 'close_loop'
    if days >= FOLLOW_UP_QUESTIONS_FROM_DAYS:
        return 'questions'
    return 'check_in'


def follow_up_subject(title):
    cleaned = one_line(title, SUBJECT_TITLE_MAX)
    return f'{SUBJECT_PREFIX}: {cleaned}' if cleaned else SUBJECT_PREFIX


def _without_sender_token(text):
    """With no sender name: the token goes, and so does a line that is left with no letter or digit."""
    lines = []
    for line in text.split('\n'):
        if polish_guard.MY_NAME_TOKEN in line:
            line = ' '.join(line.replace(polish_guard.MY_NAME_TOKEN, '').split())
            if not any(ch.isalnum() for ch in line):
                continue
        lines.append(line)
    return '\n'.join(lines).rstrip()


def finish_follow_up(text, *, client_name, sender_name):
    """
    Puts the names into a checked message. Each name is one line without control characters, at most NAME_MAX
    characters; no client name becomes "there"; no sender name leaves the sign-off without a name line. The text is
    split at the client token BEFORE either name goes in, so a name that itself looks like a token is never replaced.
    """
    client = one_line(client_name, NAME_MAX) or NO_CLIENT_NAME
    sender = one_line(sender_name, NAME_MAX)
    if not sender:
        text = _without_sender_token(text)
    parts = text.split(polish_guard.CLIENT_NAME_TOKEN)
    return client.join(part.replace(polish_guard.MY_NAME_TOKEN, sender) for part in parts)

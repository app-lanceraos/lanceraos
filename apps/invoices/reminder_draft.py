# apps/invoices/reminder_draft.py
"""
A DRAFT of an overdue-invoice reminder, for the freelancer to copy and send themselves (Prompt AI-2A). It sends nothing
and changes nothing: no email, no InvoiceReminder row, no Invoice field, no event, no counter. The one row written is
core.AiCallLog's. The automatic reminders and the formal notice stay fixed templates and are not touched.

Model words, code facts: the model is told the days overdue, the tone, the channel and the angle and nothing else
(prompts.py); it writes six placeholders; guard.py checks that text, core.ai_guarded asks once more when a rule is
broken, and only then finish_reminder_draft() puts in the names, the invoice number, the OUTSTANDING amount, the due
date and the link.

reminder_draft_with_facts() is the ONE place the request is built, sent and checked: the view and the evaluation call
it, so what is measured is what ships. It must not be called inside transaction.atomic().

reminder_draft_blocker() is the ONE definition of "may this be offered": the detail serializer's `ai_actions` and the
view read the same function, so they cannot disagree.

OFF by default (INVOICE_REMINDER_DRAFT_AI_ENABLED) until its live evaluation passes (AI_EVALUATION.md section 16).
"""
import re

from django.conf import settings

from core.ai import can_use_ai, run_ai_task, strip_model_reply_wrapper
from core.ai_guarded import run_guarded
from core.email_html import one_line

from . import guard
from .email_service import _fmt_money
from .kpis import ACTIVE_STATUSES
from .prompts import build_reminder_messages

REMINDER_DRAFT_FEATURE = 'invoice_reminder_draft'
# Reasoning tokens count against this, so it is far above the longest message (200 words): a smaller cap ends in
# `truncated` when the model thinks for a while. The same value as the proposal follow-up, which is of the same size.
REMINDER_DRAFT_MAX_TOKENS = 1500
REMINDER_DRAFT_REASONING_EFFORT = 'low'
REMINDER_DRAFT_RATE_LIMIT_PER_HOUR = 15  # per user; a corrective retry counts

# channel -> (fewest, most) words: outside this the reply is unusable (guard.py's narrower range is only a warning).
PARSE_WORDS = {'whatsapp': (15, 110), 'email': (30, 200)}
# The default angle follows the days overdue: 1-6 nudge, 7-20 follow_up, 21 or more ask_for_date.
FOLLOW_UP_FROM_DAYS = 7
ASK_FOR_DATE_FROM_DAYS = 21
SUBJECT_MAX = 100
NAME_MAX = 80
NO_CLIENT_NAME = 'there'
DUE_DATE_FORMAT = '%d %b %Y'  # the same as email_service.build_reminder_email

_MARKER_RE = {
    name: re.compile(rf'^[ \t]*=+[ \t]*{name}[ \t]*=+[ \t]*$', re.IGNORECASE | re.MULTILINE)
    for name in ('MESSAGE', 'END')
}
# Control characters other than tab and line feed.
_CONTROL_CHARS_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
# A non-breaking hyphen and non-breaking spaces become plain ones, so that word rules still see the words.
_ASCII_FOLD = str.maketrans({'‑': '-', ' ': ' ', ' ': ' '})
_TOKEN_RE = re.compile(r'\{(?:CLIENT_NAME|MY_NAME|INVOICE_NUMBER|AMOUNT_DUE|LINK|DUE_DATE)\}')


# ── may it be offered ────────────────────────────────────────────────────

def reminder_draft_enabled():
    """The per-feature switch AND the global AI switch."""
    return bool(settings.INVOICE_REMINDER_DRAFT_AI_ENABLED and settings.AI_ENABLED)


def reminder_draft_blocker(invoice, user=None):
    """
    None, or why a draft is not offered, checked in this order: 'not_sent' (draft, created), 'not_unpaid' (any other
    status outside ACTIVE_STATUSES, bad debt included: it has the formal notice; and an invoice in an active status
    with nothing outstanding, since a draft would say that zero is still unpaid), 'not_overdue' (also no due date),
    'ai_off', 'not_allowed'.
    """
    if invoice.status in ('draft', 'created'):
        return 'not_sent'
    if invoice.status not in ACTIVE_STATUSES:
        return 'not_unpaid'
    if invoice.outstanding_amount <= 0:
        return 'not_unpaid'
    if invoice.days_overdue < 1:
        return 'not_overdue'
    if not reminder_draft_enabled():
        return 'ai_off'
    if not can_use_ai(user or invoice.user):
        return 'not_allowed'
    return None


def ai_actions_for(invoice):
    """What the UI may offer for this invoice, computed on every read and never stored."""
    return {'reminder_draft': reminder_draft_blocker(invoice) is None}


def default_angle(days):
    if days >= ASK_FOR_DATE_FROM_DAYS:
        return 'ask_for_date'
    if days >= FOLLOW_UP_FROM_DAYS:
        return 'follow_up'
    return 'nudge'


def warnings_for(violations):
    """The same [{rule, message, detail}] shape as the proposal suggestions' warnings."""
    return [
        {'rule': v.rule, 'message': guard.REMINDER_WARNING_MESSAGES[v.rule], 'detail': v.detail} for v in violations]


# ── the request ──────────────────────────────────────────────────────────

def parse_reminder_reply(text, *, channel):
    """
    {"message"} from a reply, the placeholders left as written; ValueError (-> invalid_output) on any violation. The
    message is the text between the one `===MESSAGE===` line and the first `===END===` line after it (whole lines,
    case-insensitive, spaces tolerated): a second MESSAGE marker or an END before it is invalid, and anything outside
    the pair is ignored. The same rules as the proposal follow-up's parser.
    """
    text = strip_model_reply_wrapper(text or '').replace('\r\n', '\n').replace('\r', '\n')
    openers = list(_MARKER_RE['MESSAGE'].finditer(text))
    if len(openers) != 1:
        raise ValueError('Expected exactly one MESSAGE marker.')
    ends = list(_MARKER_RE['END'].finditer(text))
    if not ends or ends[0].start() < openers[0].end():
        raise ValueError('Expected an END marker after the text.')
    block = text[openers[0].end():ends[0].start()]
    message = _CONTROL_CHARS_RE.sub('', block.translate(_ASCII_FOLD)).strip()
    fewest, most = PARSE_WORDS[channel]
    if not fewest <= len(message.split()) <= most:
        raise ValueError('message has an unusable length.')
    return {'message': message}


def reminder_draft_with_facts(*, days_overdue, tone, channel, angle, user=None, system=False, request_id=None,
                              allow_retry=True, model=None):
    """
    A reminder draft. These keyword arguments are everything the model is told. Returns core.ai_guarded.GuardedRun;
    result.data is {"message"} WITH the placeholders still in it (finish_reminder_draft fills them in). `system` is
    forwarded only when true; `model` is for the evaluation only (production never passes it). Falls back to the fast
    model like proposal generation does.
    """
    prompt = (days_overdue, tone, channel, angle)
    extra = {'system': True} if system else {}
    call = dict(
        feature=REMINDER_DRAFT_FEATURE, user=user, model=model or settings.GROQ_MODEL_QUALITY,
        messages=build_reminder_messages(*prompt), max_tokens=REMINDER_DRAFT_MAX_TOKENS,
        reasoning_effort=REMINDER_DRAFT_REASONING_EFFORT,
        parse=lambda text: parse_reminder_reply(text, channel=channel), request_id=request_id,
        rate_limit_per_hour=REMINDER_DRAFT_RATE_LIMIT_PER_HOUR, fallback_model=settings.GROQ_MODEL_FAST, **extra,
    )
    return run_guarded(
        call, run=run_ai_task, allow_retry=allow_retry, hard_rules=guard.REMINDER_HARD_RULES,
        check=lambda data: guard.check_reminder_text(data['message'], days_overdue=days_overdue, channel=channel),
        build_retry_args=lambda first, violations: {
            'messages': build_reminder_messages(*prompt, retry_rules=[v.rule for v in violations])},
    )


# ── what code adds around the model's words ──────────────────────────────

def reminder_subject(invoice_number):
    """The subject of the email draft, made by code: one line, at most SUBJECT_MAX characters."""
    number = one_line(invoice_number)
    return one_line(f'Reminder: invoice {number} is overdue', SUBJECT_MAX) if number else 'Payment reminder'


def _without_sender_token(text):
    """With no sender name: the token goes, and so does a line that is left with no letter or digit."""
    lines = []
    for line in text.split('\n'):
        if guard.MY_NAME_TOKEN in line:
            line = ' '.join(line.replace(guard.MY_NAME_TOKEN, '').split())
            if not any(ch.isalnum() for ch in line):
                continue
        lines.append(line)
    return '\n'.join(lines).rstrip()


def finish_reminder_draft(text, *, client_name, sender_name, invoice_number, amount_due, due_date, link):
    """
    Puts the facts into a checked message, in ONE pass: a value is never scanned again, so a client called "{LINK}" or
    a sender called "{AMOUNT_DUE}" comes out as written. Each name and the invoice number are one line without control
    characters, at most NAME_MAX characters; no client name becomes "there"; no sender name leaves the sign-off without
    a name line; with no due date the {DUE_DATE} token is simply removed. `amount_due` is already formatted (the caller formats the
    OUTSTANDING amount); `due_date` is a date or None.
    """
    sender = one_line(sender_name, NAME_MAX)
    if not sender:
        text = _without_sender_token(text)
    values = {
        guard.CLIENT_NAME_TOKEN: one_line(client_name, NAME_MAX) or NO_CLIENT_NAME,
        guard.MY_NAME_TOKEN: sender,
        guard.INVOICE_NUMBER_TOKEN: one_line(invoice_number, NAME_MAX),
        guard.AMOUNT_DUE_TOKEN: amount_due,
        guard.LINK_TOKEN: link,
        guard.DUE_DATE_TOKEN: due_date.strftime(DUE_DATE_FORMAT) if due_date else '',
    }
    return _TOKEN_RE.sub(lambda match: values[match.group(0)], text)


def finish_for_invoice(text, invoice, *, sender_name):
    """finish_reminder_draft() with this invoice's own facts: the amount is what is still unpaid, never the total."""
    return finish_reminder_draft(
        text, client_name=invoice.client_name, sender_name=sender_name, invoice_number=invoice.invoice_number,
        amount_due=_fmt_money(invoice.outstanding_amount, invoice.currency), due_date=invoice.due_date,
        link=invoice.portal_view_url,
    )

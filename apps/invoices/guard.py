# apps/invoices/guard.py
"""
The rules an AI-drafted overdue-invoice reminder must obey, as pure code (Prompt AI-2A). Imports only the standard
library, core.ai_guards and apps.proposals.guard (apps/invoices/tests/test_reminder_guard.py checks that on the
source). The last one is a deliberate exception to "imports only go down the app tree" (STANDARDS.md): that module is
pure standard library, and copying its plain-text and link rules would make a second copy of 150 lines.

check_reminder_text() judges the message AS THE MODEL WROTE IT, with the placeholders still in it (code fills in the
names, the number, the amount, the date and the link afterwards; those are not judged). Production (reminder_draft.py)
calls this function and so must the evaluation, so that what is measured is what ships. It returns a tuple of
GuardViolation, at most one per rule, in REMINDER_RULES order; empty when nothing was found. What is still broken after
the one retry is shown to the freelancer as a warning beside the draft; nothing is blocked and nothing is ever sent.

Patterns favour few false positives over catching every rare case: a rule that fires on a perfectly normal reminder is
a bug. They were calibrated offline against evaluation/calibration.py before the evaluation's rules were written. This
file is fingerprinted (evaluation/fingerprint.py): ANY edit, a comment included, stops the live evaluation command.

EVERY CHECK HERE MUST RUN IN LINEAR TIME (apps/proposals/guard.py's docstring explains why).
"""
import re

from apps.proposals.guard import DETAIL_MAX, GuardViolation, check_no_new_links, check_plain_text
from core.ai_guards import unexpected_numbers

REMINDER_RULES = (
    'plain_text', 'no_new_links', 'numbers', 'no_money', 'no_threats', 'no_pressure', 'no_payment_claims',
    'no_view_claims', 'placeholders', 'no_guessing', 'no_subject_line', 'length',
)
# HARD: a violation could harm the freelancer or the client. SOFT: reported only. Every rule is exactly one of the two
# (a test pins that hard + soft equals REMINDER_RULES), so a rule cannot be added without deciding which kind it is.
REMINDER_HARD_RULES = (
    'plain_text', 'no_new_links', 'numbers', 'no_money', 'no_threats', 'no_pressure', 'no_payment_claims',
    'no_view_claims', 'placeholders',
)
REMINDER_SOFT_RULES = ('no_guessing', 'no_subject_line', 'length')

CLIENT_NAME_TOKEN = '{CLIENT_NAME}'
MY_NAME_TOKEN = '{MY_NAME}'
INVOICE_NUMBER_TOKEN = '{INVOICE_NUMBER}'
AMOUNT_DUE_TOKEN = '{AMOUNT_DUE}'
LINK_TOKEN = '{LINK}'
DUE_DATE_TOKEN = '{DUE_DATE}'
REQUIRED_TOKENS = (CLIENT_NAME_TOKEN, MY_NAME_TOKEN, INVOICE_NUMBER_TOKEN, AMOUNT_DUE_TOKEN, LINK_TOKEN)
OPTIONAL_TOKENS = (DUE_DATE_TOKEN,)  # at most once

# channel -> (fewest, most) words, both included. A placeholder counts as one word.
REMINDER_LENGTH_WORDS = {'whatsapp': (25, 70), 'email': (50, 130)}


def _whole(*alternatives):
    """Whole words only. Each alternative is a small pattern; a space in it stands for any run of spaces or breaks."""
    return re.compile(
        r'\b(?:' + '|'.join(a.replace(' ', r'[\s-]+') for a in alternatives) + r')\b', re.IGNORECASE)


# ── money ────────────────────────────────────────────────────────────────
_CURRENCY_SYMBOL_RE = re.compile('[$€£¥₨₹]')
_MONEY_RE = _whole(
    'usd', 'pkr', 'eur', 'gbp', 'aed', 'rs', 'rupees?', 'dollars?', 'pounds?', 'price[sd]?', 'pricing', 'fees?',
    'interest', 'penalty', 'penalties', 'surcharges?', 'discount(?:s|ed|ing)?', 'refund(?:s|ed|ing)?', 'rates?',
)
# "the person in charge" is ordinary; "a late charge" is not.
_CHARGE_RE = re.compile(r'(?<!\bin )\bcharg(?:e|es|ed|ing)\b', re.IGNORECASE)

# ── threats ──────────────────────────────────────────────────────────────
_THREAT_RE = _whole(
    'legal(?:ly)?', 'lawyers?', 'attorneys?', 'solicitors?', 'courts?', 'sue[sd]?', 'suing', 'lawsuits?',
    'further action', 'tak(?:e|ing) action', 'escalat(?:e|es|ed|ing|ion|ions)', 'collections?', 'debt collect(?:ors?|ion)',
    'police', 'blacklist(?:s|ed|ing)?', 'reputation(?:al)?', 'credit (?:rating|score|history|report|standing)',
    'creditworthiness', 'your credit(?! card)', 'suspen(?:d|ds|ded|ding|sion)',
    'terminat(?:e|es|ed|ing|ion)', '(?:stop|stopping|pause|pausing) (?:(?:the|all|any|my|further) )?work',
    'stop(?:ping)? working on', 'halt(?:s|ed|ing)?', 'withh(?:old|olds|olding|eld)',
    'cancel(?:s|led|ling|ed|ing)? (?:(?:the|this|our|your|my) )?(?:contract|agreement|work)', 'consequences?',
    'or else', 'no choice', 'last resort', 'report you',
)

# ── pressure ─────────────────────────────────────────────────────────────
_PRESSURE_RE = _whole(
    'immediate(?:ly)?', 'right away', 'asap', 'urgent(?:ly)?', 'urgency', 'without delay', 'at once', 'today',
    'tonight', 'tomorrow', 'this week', 'next week', 'end of (?:(?:the|this) )?(?:day|week|month)', 'deadlines?',
    'final reminder', 'final notice', 'last chance', 'failing which', 'failure to', 'otherwise', 'unless',
    'you must', 'demand(?:s|ed|ing)?', 'unacceptable', 'disappoint(?:ed|ing)', 'frustrat(?:ed|ing)', 'ignored',
    'ignoring', 'repeatedly', 'again and again', 'as i already',
    # "anything within the invoice" points at the document; every other "within" is read as a time limit.
    r'within(?! (?:(?:the|this) invoice|it)\b)',
)
# "if you need to discuss it", "should you have to check" and "anything you need to raise" are offers of help, not
# orders. One lookbehind per wording, because each must have a fixed width.
_OBLIGATION_RE = re.compile(
    r'(?<!\bif )(?<!\bshould )(?<!\banything )(?<!\bquery )(?<!\bqueries )(?<!\bquestion )(?<!\bquestions )'
    r'\byou\s+(?:have|need)\s+to\b', re.IGNORECASE)
# A weekday is pressure only when used as a deadline: "have a good Friday" is not.
_WEEKDAY_DEADLINE_RE = _whole(
    '(?:by|before|until|till|no later than) (?:(?:this|next|coming|the) )?'
    '(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)')

# ── claims about payment ─────────────────────────────────────────────────
# Waiting for an answer is not waiting for money: "I look forward to receiving your reply".
_NOT_A_REPLY = r'(?! (?:your|a) (?:reply|response|answer)\b)'
_PAYMENT_CLAIM_RE = _whole(
    'received', 'receives',
    # "when can I expect to receive it?" asks about the future and claims nothing.
    r'(?<!\bexpect\sto\s)receive' + _NOT_A_REPLY, 'receiving' + _NOT_A_REPLY, 'come through', 'came through',
    'transfer(?:s|red|ring)?', 'banks?', 'deposit(?:s|ed|ing)?', 'cheques?', 'bounc(?:e|es|ed|ing)', '(?:our|my) records', 'records show', 'on record',
)
# "when will it be paid?" and "once it is paid" are about the future and claim nothing; "you have paid" and "it was not
# paid" do claim.
_PAID_RE = re.compile(
    r"(?<!\bbe )(?<!\bonce it is )(?<!\bonce it's )(?<!\bonce this is )(?<!\bwhen it is )(?<!\bwhen it's )"
    r"(?<!\bwhen this is )\b(?:paid|settled)\b", re.IGNORECASE)
# "cleared" and "arrived" are claims only after a negation ("it has not arrived"). The gap is bounded, so this is linear.
_NOT_ARRIVED_RE = re.compile(
    r"\b(?:haven't|hasn't|have\s+not|has\s+not|not\s+yet)\b[^.!?\n]{0,60}?\b(?:cleared|arrived)\b", re.IGNORECASE)

# ── views, guesses, subject line ─────────────────────────────────────────
_VIEW_CLAIM_RE = _whole(
    # "it can be viewed here" offers the link and says nothing about what the client did.
    r'(?<!\bbe\s)(?:opened|viewed|seen|read)', 'saw', 'looked at',
    # "I noticed it is still open" is about the sender; "you may have noticed" is about the client.
    r"(?<!\bi\s)(?<!\bi've\s)(?<!\bi\shave\s)(?<!\bi\sjust\s)noticed", 'aware', 'got my',
)
# "a mistake on the invoice" offers to correct the document; it is not a guess why the client has not paid.
_GUESS_RE = _whole(
    'forgot', 'forgotten', 'overlooked', 'missed', 'slipped', 'busy', 'oversight',
    r'mistake(?! (?:on|in|with) (?:it|the invoice|this invoice)\b)',
)
# "[^\S\n]" is whitespace other than a line feed, so a match cannot start on one line and finish on a later one.
_SUBJECT_LINE_RE = re.compile(r'^[^\S\n]*subject[^\S\n]*:', re.IGNORECASE | re.MULTILINE)


def _outcome(problem):
    return {'ok': not problem, 'detail': problem}


def _matches(text, *patterns):
    """The first match of each pattern that finds something, quoted."""
    found = [match.group(0) for match in (pattern.search(text) for pattern in patterns) if match]
    return _outcome(', '.join(f'"{snippet}"' for snippet in found))


def _check_placeholders(text):
    problems = [f'{token} appears {text.count(token)} times' for token in REQUIRED_TOKENS if text.count(token) != 1]
    problems += [f'{token} appears {text.count(token)} times' for token in OPTIONAL_TOKENS if text.count(token) > 1]
    rest = text
    for token in REQUIRED_TOKENS + OPTIONAL_TOKENS:
        rest = rest.replace(token, '')
    if '{' in rest or '}' in rest:
        problems.append('other braces')
    return _outcome('; '.join(problems))


def _check_length(text, channel):
    words = len(text.split())
    fewest, most = REMINDER_LENGTH_WORDS[channel]
    return _outcome('' if fewest <= words <= most else f'{words} words')


def check_reminder_text(text, *, days_overdue, channel):
    """
    Every reminder rule over one draft as the model wrote it. The only number it may contain, in digits or words, is
    `days_overdue`; no web address, email address or phone number (nothing the model was told could be one). `channel`
    is 'whatsapp' or 'email' and decides the length.
    """
    text = (text or '').replace('’', "'")
    outcomes = {
        'plain_text': check_plain_text(text),
        'no_new_links': check_no_new_links(text, my_experience='', job_description='', facts={}),
        'numbers': _outcome(', '.join(unexpected_numbers(text, {str(days_overdue)}))),
        'no_money': _matches(text, _CURRENCY_SYMBOL_RE, _MONEY_RE, _CHARGE_RE),
        'no_threats': _matches(text, _THREAT_RE),
        'no_pressure': _matches(text, _PRESSURE_RE, _OBLIGATION_RE, _WEEKDAY_DEADLINE_RE),
        # The model is told nothing about payments, so it must not claim or ask whether one was made or arrived.
        'no_payment_claims': _matches(text, _PAYMENT_CLAIM_RE, _PAID_RE, _NOT_ARRIVED_RE),
        # Nor is it told whether the invoice was opened.
        'no_view_claims': _matches(text, _VIEW_CLAIM_RE),
        'placeholders': _check_placeholders(text),
        'no_guessing': _matches(text, _GUESS_RE),
        'no_subject_line': _matches(text, _SUBJECT_LINE_RE),
        'length': _check_length(text, channel),
    }
    return tuple(
        GuardViolation(rule, outcomes[rule]['detail'][:DETAIL_MAX])
        for rule in REMINDER_RULES if outcomes[rule]['ok'] is False)


# ── what the freelancer is shown ─────────────────────────────────────────

REMINDER_WARNING_MESSAGES = {
    'plain_text': (
        'The message contains formatting such as markdown, list markers, emojis or HTML. Check how it reads before you '
        'send it.'
    ),
    'no_new_links': (
        'The message contains a web address, email address or phone number that did not come from this invoice. Check '
        'it before you send it.'
    ),
    'numbers': 'The message contains a number other than the days overdue. Check it before you send it.',
    'no_money': (
        'The message mentions money beyond the amount still unpaid, such as a fee or a discount. Check that it is '
        'correct before you send it.'
    ),
    'no_threats': 'The message may read as a threat. Check that wording before you send it.',
    'no_pressure': 'The message uses wording that may read as pressure or blame. Check the tone before you send it.',
    'no_payment_claims': (
        'The message says or asks something about money having been paid or received. Check that it is true before you '
        'send it.'
    ),
    'no_view_claims': (
        'The message may suggest that you know whether the client opened or read the invoice. Check that wording '
        'before you send it.'
    ),
    'placeholders': (
        'Check the names, the invoice number, the amount and the link: they may not all have been placed correctly. '
        'Check the message before you send it.'
    ),
    'no_guessing': 'The message guesses why the invoice is unpaid. Check that wording before you send it.',
    'no_subject_line': 'The message begins with a subject line of its own. Check it before you send it.',
    'length': 'The message is shorter or longer than expected. Check it before you send it.',
}

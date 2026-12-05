# apps/proposals/polish_guard.py
"""
The rules for the two smaller AI texts of a proposal, as pure code: a suggested REWRITE of the freelancer's own text,
and a FOLLOW-UP message to a client who has not answered. Imports only the standard library, apps.proposals.guard and
core.ai_guards (apps/proposals/tests/test_polish_guard.py checks that on the source). Production (polish.py) and the
evaluation call THESE functions, so what is measured is what ships. guard.py's rules for a generated proposal are not
changed by anything here.

check_refined_text(text, source_text=..., action=...) and check_follow_up_text(text, days_since_sent=...) each return
a tuple of guard.GuardViolation, at most one per rule, in the order of REFINE_RULES / FOLLOW_UP_RULES; empty when
nothing was found. What is still broken after the one retry is shown to the freelancer as a warning beside the text;
nothing is blocked. Patterns favour few false positives over catching every rare case.

EVERY CHECK HERE MUST RUN IN LINEAR TIME (guard.py's docstring explains why).
"""
import re

from core.ai_guards import numbers_in, unexpected_numbers

from .guard import DETAIL_MAX, GuardViolation, check_no_new_links, check_no_unlisted_tools, check_plain_text

REFINE_RULES = ('plain_text', 'no_new_links', 'no_unlisted_tools', 'no_new_numbers', 'length', 'changed')
FOLLOW_UP_RULES = (
    'plain_text', 'no_new_links', 'numbers', 'no_money', 'no_pressure', 'no_view_claims', 'placeholders', 'length',
)

# ── the rewrite ──────────────────────────────────────────────────────────

# action -> (least, most) words of the rewrite as a percentage of the words of the original, both ends included.
REFINE_LENGTH_PERCENT = {
    'shorter': (40, 85),
    'clearer': (60, 115),
    'professional': (70, 130),
    'friendly': (70, 130),
    'technical': (70, 130),
}


def _collapsed(text):
    # U+2011 (a non-breaking hyphen) is folded to "-" in model replies, so it must not count as a change.
    return ' '.join(text.replace('‑', '-').split()).casefold()


def _outcome(problem):
    return {'ok': not problem, 'detail': problem}


def _own_text_sources(source_text):
    """The freelancer's own text is the only source of a link or a tool name in a rewrite."""
    return {'my_experience': source_text, 'job_description': '', 'facts': {}}


def _check_new_numbers(text, source_text):
    return _outcome(', '.join(unexpected_numbers(text, numbers_in(source_text))))


def _check_refine_length(text, source_text, action):
    before, after = len(source_text.split()), len(text.split())
    least, most = REFINE_LENGTH_PERCENT[action]
    fits = least * before <= after * 100 <= most * before
    return _outcome('' if fits else f'{after} words against {before} in the original')


def _check_changed(text, source_text):
    return _outcome('the same text as the original' if _collapsed(text) == _collapsed(source_text) else '')


def _violations(rules, outcomes):
    return tuple(
        GuardViolation(rule, outcomes[rule]['detail'][:DETAIL_MAX]) for rule in rules if outcomes[rule]['ok'] is False)


def check_refined_text(text, *, source_text, action):
    """Every rewrite rule over one suggestion, judged against the text the freelancer asked to have rewritten."""
    text, source_text = text or '', source_text or ''
    return _violations(REFINE_RULES, {
        'plain_text': check_plain_text(text),
        'no_new_links': check_no_new_links(text, **_own_text_sources(source_text)),
        'no_unlisted_tools': check_no_unlisted_tools(text, **_own_text_sources(source_text)),
        # Instead of guard's no_money_time: the freelancer's own text may rightly state a price or a duration.
        'no_new_numbers': _check_new_numbers(text, source_text),
        'length': _check_refine_length(text, source_text, action),
        'changed': _check_changed(text, source_text),
    })


# ── the follow-up message ────────────────────────────────────────────────

CLIENT_NAME_TOKEN = '{CLIENT_NAME}'
MY_NAME_TOKEN = '{MY_NAME}'
FOLLOW_UP_WORDS_MIN, FOLLOW_UP_WORDS_MAX = 40, 110

PRESSURE_WORDS = (
    'urgent', 'urgently', 'asap', 'hurry', 'last chance', 'limited time', 'act now', 'expires', 'expiry', 'deadline',
    'final notice', 'running out',
)
VIEW_CLAIM_WORDS = ('opened', 'viewed', 'seen it', 'read it', 'noticed you', 'tracking', 'i saw that')


def _phrases(words):
    """Whole words only; the words of a phrase may be separated by any run of spaces, line breaks or hyphens."""
    alternatives = (r'[\s-]+'.join(re.escape(part) for part in phrase.split()) for phrase in words)
    return re.compile(r'\b(?:' + '|'.join(alternatives) + r')\b', re.IGNORECASE)


_PRESSURE_RE = _phrases(PRESSURE_WORDS)
_VIEW_CLAIM_RE = _phrases(VIEW_CLAIM_WORDS)
_CURRENCY_SYMBOL_RE = re.compile('[$€£¥₨₹]')
_MONEY_WORD_RE = re.compile(
    r'\b(?:rs|pkr|usd|eur|gbp|dollars?|rupees?|discount(?:s|ed|ing)?)\b', re.IGNORECASE)


def _check_matches(patterns, text):
    found = [match.group(0) for match in (pattern.search(text) for pattern in patterns) if match]
    return _outcome(', '.join(f'"{snippet}"' for snippet in found))


def _check_follow_up_numbers(text, days_since_sent):
    return _outcome(', '.join(unexpected_numbers(text, {str(days_since_sent)})))


def _check_placeholders(text):
    problems = [
        f'{token} appears {text.count(token)} times' for token in (CLIENT_NAME_TOKEN, MY_NAME_TOKEN)
        if text.count(token) != 1
    ]
    rest = text.replace(CLIENT_NAME_TOKEN, '').replace(MY_NAME_TOKEN, '')
    if '{' in rest or '}' in rest:
        problems.append('other braces')
    return _outcome('; '.join(problems))


def _check_follow_up_length(text):
    words = len(text.split())
    return _outcome('' if FOLLOW_UP_WORDS_MIN <= words <= FOLLOW_UP_WORDS_MAX else f'{words} words')


def check_follow_up_text(text, *, days_since_sent):
    """
    Every follow-up rule over one message AS THE MODEL WROTE IT, with the two placeholders still in it (the names are
    put in by code afterwards and are not judged). The only number it may contain is the days since the proposal was
    sent, and it may contain no web address, email address or phone number at all.
    """
    text = text or ''
    return _violations(FOLLOW_UP_RULES, {
        'plain_text': check_plain_text(text),
        'no_new_links': check_no_new_links(text, my_experience='', job_description='', facts={}),
        'numbers': _check_follow_up_numbers(text, days_since_sent),
        'no_money': _check_matches((_CURRENCY_SYMBOL_RE, _MONEY_WORD_RE), text),
        'no_pressure': _check_matches((_PRESSURE_RE,), text),
        # The model is not told whether the proposal was opened, so it must never say or hint that anyone knows.
        'no_view_claims': _check_matches((_VIEW_CLAIM_RE,), text),
        'placeholders': _check_placeholders(text),
        'length': _check_follow_up_length(text),
    })


# ── what the freelancer is shown ─────────────────────────────────────────

REFINE_WARNING_MESSAGES = {
    'plain_text': (
        'The rewrite contains formatting such as markdown, list markers, emojis or HTML. Proposals are shown as plain '
        'text, so check how it reads before you use it.'
    ),
    'no_new_links': (
        'The rewrite contains a web address, email address or phone number that is not in the original text. Check it '
        'before you use it.'
    ),
    'no_unlisted_tools': (
        'The rewrite names a tool or product that is not in the original text. Check that you want to commit to it.'
    ),
    'no_new_numbers': 'The rewrite contains a figure that is not in the original text. Check it before you use it.',
    'length': 'The rewrite is much longer or shorter than expected for this kind of change. Check that nothing was '
              'added or lost.',
    'changed': 'The rewrite is the same as the original text.',
}

FOLLOW_UP_WARNING_MESSAGES = {
    'plain_text': (
        'The message contains formatting such as markdown, list markers, emojis or HTML. Check how it reads before you '
        'send it.'
    ),
    'no_new_links': 'The message contains a web address, email address or phone number. Check it before you send it.',
    'numbers': (
        'The message contains a number other than the days since you sent the proposal. Check it before you send it.'
    ),
    'no_money': 'The message mentions money or a discount. Check that it is correct and that you want to say it.',
    'no_pressure': 'The message uses wording that may read as pressure. Check the tone before you send it.',
    'no_view_claims': (
        'The message may suggest that you know whether the client opened or read the proposal. Check that wording '
        'before you send it.'
    ),
    'placeholders': 'Check the greeting and the sign-off: the names may not have been placed correctly.',
    'length': 'The message is shorter or longer than expected for a follow-up. Check it before you send it.',
}

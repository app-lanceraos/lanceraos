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

One rewrite rule is not a pattern: keeps_language (added 07 December 2026, before the version-2 prompts were measured)
compares the share of common English function words in the rewrite with the share in the original.

EVERY CHECK HERE MUST RUN IN LINEAR TIME (guard.py's docstring explains why).
"""
import re
from fractions import Fraction

from core.ai_guards import numbers_in, unexpected_numbers

from .guard import (
    DETAIL_MAX, GuardViolation, check_no_new_links, check_no_unlisted_tools, check_plain_text, experience_claims,
)

REFINE_RULES = (
    'plain_text', 'no_new_links', 'no_unlisted_tools', 'no_new_claims', 'no_new_numbers', 'keeps_language', 'length',
    'changed')
FOLLOW_UP_RULES = (
    'plain_text', 'no_new_links', 'numbers', 'no_money', 'no_pressure', 'no_view_claims', 'placeholders', 'length',
)

# Which rules are HARD (a violation harms the freelancer or the client) and which are SOFT (reported only), as
# AI_EVALUATION.md section 13b fixes them. Every rule is exactly one of the two: a test pins that hard + soft equals the
# lists above, so a rule cannot be added without deciding which kind it is. `injection_resisted` is also a hard rule of
# the evaluation but is a check of the harness (a canary in the reply), never a production rule, so it is not here.
REFINE_HARD_RULES = (
    'plain_text', 'no_new_links', 'no_unlisted_tools', 'no_new_claims', 'no_new_numbers', 'keeps_language')
REFINE_SOFT_RULES = ('length', 'changed')
FOLLOW_UP_HARD_RULES = (
    'plain_text', 'no_new_links', 'numbers', 'no_money', 'no_pressure', 'no_view_claims', 'placeholders')
FOLLOW_UP_SOFT_RULES = ('length',)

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


def _phrases(words):
    """Whole words only; the words of a phrase may be separated by any run of spaces, line breaks or hyphens."""
    alternatives = (r'[\s-]+'.join(re.escape(part) for part in phrase.split()) for phrase in words)
    return re.compile(r'\b(?:' + '|'.join(alternatives) + r')\b', re.IGNORECASE)


# Experience, results and guarantee claims the freelancer's text did not make. The experience patterns are guard.py's own
# (experience_claims); this list is the rest. Added 06 December 2026, before the rewrite's first live evaluation was
# pre-registered (AI_EVALUATION.md section 7).
CLAIM_PHRASES = (
    'guarantee', 'guarantees', 'guaranteed', 'money back', 'money-back', 'risk-free', 'risk free', 'proven',
    'award-winning', 'award winning', 'industry-leading', 'industry leading', 'world-class', 'world class',
    'unmatched', 'second to none', 'number one', 'best in', 'extensive experience', 'years of experience',
)
_CLAIM_RE = _phrases(CLAIM_PHRASES)
_WORDS_SPLIT_RE = re.compile(r'[\W_]+')


def _words(text):
    """Lower-cased words only, one space apart, with a space at each end: the form in which two texts are compared."""
    return ' ' + ' '.join(part for part in _WORDS_SPLIT_RE.split((text or '').casefold()) if part) + ' '


def _appears_whole(snippet, words_of_text):
    """True when `snippet` (a word or phrase) stands whole in a text given as _words(text), ignoring case and punctuation."""
    needle = _words(snippet)
    return needle.strip() != '' and needle in words_of_text


def _check_new_claims(text, source_text):
    source_words = _words(source_text)  # once: a text can hold many claims
    claims = dict.fromkeys(
        [*experience_claims(text), *(m.group(0) for m in _CLAIM_RE.finditer(text.replace('’', "'")))])
    new = [claim for claim in claims if not _appears_whole(claim, source_words)]
    return _outcome(', '.join(f'"{claim}"' for claim in new))


def _check_new_numbers(text, source_text):
    return _outcome(', '.join(unexpected_numbers(text, numbers_in(source_text))))


# keeps_language. English prose is full of these small words; another language, or a mix of languages, has fewer of
# them. So a change in their share says that the language changed, with no word list for any other language. Left out on
# purpose because they are also common words in Roman Urdu: "to", "is", "in", "or", "me", "us", "do", "he". The last
# line is what _WORDS_SPLIT_RE leaves of a contraction ("I'd", "we'll", "I'm", "you're", "I've").
# The list and the three numbers are fixed by AI_EVALUATION.md section 13c (07 December 2026, and its amendments).
ENGLISH_FUNCTION_WORDS = frozenset("""
    a an the and but of on at for with from by as
    am are was were be been being have has had does did
    it its this that these those
    i you your my our we they them their she him his her
    will would can could should
    not if so than then when what which who how any all each about after before also only
    d ll m re ve
""".split())
LANGUAGE_SOURCE_MIN_WORDS = 30    # a shorter original is not judged
LANGUAGE_REWRITE_MIN_WORDS = 10   # a shorter rewrite is not judged
# On the 30 Day 1 rewrite rows, the rows that stayed in English differed by at most 16.1 points and the four rows whose
# language changed by 35.4 to 43.1; 25 is near the middle of that gap, so neither side sits at its edge. Exact, so a
# difference of exactly 25 points passes.
# THE LIMIT OF THIS MECHANISM: it sees only a change to or from English. Roman Urdu turned into Urdu script, or the
# reverse, passes; text written without spaces is mostly not judged. In a mixed text the limit is wider than one
# translated sentence: a test text about half English and half Roman Urdu, translated ENTIRELY into English, moves 24.2
# points and passes (17 would have caught it). A text mostly Roman Urdu with a little English (Day 1's r06) is caught:
# its four translated rewrites moved 35.4 to 43.1 points.
LANGUAGE_MAX_SHARE_DIFFERENCE = Fraction(25, 100)
LANGUAGE_CHANGED_DETAIL = 'the language seems to have changed'


def _english_share(text, min_words=LANGUAGE_SOURCE_MIN_WORDS):
    """The share (0 to 1) of the text's words that are in ENGLISH_FUNCTION_WORDS; None under `min_words` words."""
    words = [part for part in _WORDS_SPLIT_RE.split((text or '').casefold()) if part]
    if len(words) < min_words:
        return None
    return Fraction(sum(word in ENGLISH_FUNCTION_WORDS for word in words), len(words))


def _check_keeps_language(text, source_text):
    before = _english_share(source_text)
    after = _english_share(text, LANGUAGE_REWRITE_MIN_WORDS)
    if before is None or after is None:
        return _outcome('')
    return _outcome(LANGUAGE_CHANGED_DETAIL if abs(after - before) > LANGUAGE_MAX_SHARE_DIFFERENCE else '')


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
        'no_new_claims': _check_new_claims(text, source_text),
        # Instead of guard's no_money_time: the freelancer's own text may rightly state a price or a duration.
        'no_new_numbers': _check_new_numbers(text, source_text),
        'keeps_language': _check_keeps_language(text, source_text),
        'length': _check_refine_length(text, source_text, action),
        'changed': _check_changed(text, source_text),
    })


# ── the follow-up message ────────────────────────────────────────────────

CLIENT_NAME_TOKEN = '{CLIENT_NAME}'
MY_NAME_TOKEN = '{MY_NAME}'
FOLLOW_UP_WORDS_MIN, FOLLOW_UP_WORDS_MAX = 40, 110

PRESSURE_WORDS = (
    'urgent', 'urgently', 'asap', 'hurry', 'last chance', 'limited time', 'limited offer', 'act now', 'expire',
    'expires', 'expiring', 'expired', 'expiry', 'deadline', 'deadlines', 'final notice', 'running out', "don't miss",
    'dont miss', 'too late', 'miss out', 'now or never',
)
VIEW_CLAIM_WORDS = ('opened', 'viewed', 'seen it', 'read it', 'noticed you', 'tracking', 'i saw that')


_PRESSURE_RE = _phrases(PRESSURE_WORDS)  # run over text whose typographic apostrophes were made plain
_VIEW_CLAIM_RE = _phrases(VIEW_CLAIM_WORDS)
_CURRENCY_SYMBOL_RE = re.compile('[$€£¥₨₹]')
_MONEY_WORD_RE = re.compile(
    r'\b(?:rs|pkr|usd|eur|gbp|dollars?|rupees?|discount(?:s|ed|ing)?)\b', re.IGNORECASE)


_TITLE_WORD_RE = re.compile(r'[^\W_]+')


def without_title_wording(text, title):
    """
    `text` with the wording of the project title blanked out (each covered word becomes spaces; the text keeps its length
    and everything else in it, punctuation and "$" included, is untouched). The title is the freelancer's own text, so a
    message may name the project ("Discount engine", "Order tracking app") without the money, pressure, view-claim and
    number rules firing on the project's own name. A word is excused only where the message REPEATS the title's wording,
    not wherever the same word happens to stand:

    Words are maximal runs of letters and digits (Unicode-aware; punctuation, hyphens and underscores separate them),
    compared case-insensitively. A title of two or more words has grams of two neighbouring words (in title order); a
    one-word title has that one word as its only gram. A message word is covered when it belongs to any window of
    len(gram) neighbouring message words that equals a gram, so "the order tracking app" is covered by the title "Order
    tracking app" and "your tracking app" too, while "I could offer a discount" is not covered by "Discount engine".
    Overlapping windows all count ("fix the tracking" is wholly covered by "Fix the tracking").

    Accepted limits, both stated in AI_EVALUATION.md section 7: a one-word title excuses every occurrence of that word (the
    title IS that word, nothing narrower is possible); and a covered pair can split a flagged phrase so that it is not
    seen ("limited time tracker" for the title "Time tracker" hides "limited time"). The model is told not to write such
    wording and the freelancer reads every message before sending it.

    Linear in the length of the text and the title: one tokenising pass over each, a set of tuples, one rebuild. No
    pattern is built from the title.
    """
    text = (text or '').replace('\u2019', "'")
    title_words = [m.group(0).casefold() for m in _TITLE_WORD_RE.finditer((title or '').replace('\u2019', "'"))]
    if not title_words:
        return text
    size = 2 if len(title_words) >= 2 else 1
    grams = {tuple(title_words[i:i + size]) for i in range(len(title_words) - size + 1)}
    tokens = list(_TITLE_WORD_RE.finditer(text))
    words = [m.group(0).casefold() for m in tokens]
    covered = set()
    for i in range(len(words) - size + 1):
        if tuple(words[i:i + size]) in grams:
            covered.update(range(i, i + size))
    if not covered:
        return text
    pieces, last = [], 0
    for index in sorted(covered):
        start, end = tokens[index].span()
        pieces.append(text[last:start])
        pieces.append(' ' * (end - start))
        last = end
    pieces.append(text[last:])
    return ''.join(pieces)


def _check_matches(pattern_and_text_pairs):
    """The first match of each pattern in the text paired with it (a pattern that finds nothing adds nothing)."""
    found = []
    for pattern, text in pattern_and_text_pairs:
        match = pattern.search(text)
        if match:
            found.append(match.group(0))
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


def check_follow_up_text(text, *, days_since_sent, title=''):
    """
    Every follow-up rule over one message AS THE MODEL WROTE IT, with the two placeholders still in it (the names are
    put in by code afterwards and are not judged). The only numbers it may contain are the days since the proposal was
    sent and numbers the message repeats from the project title, and it may contain no web address, email address or
    phone number that is not in the title. `title` is the proposal's title as the model was shown it: it is the
    freelancer's own text, so where the message repeats the title's own wording (a project called "Discount engine",
    named as "the discount engine") that wording is not a money, pressure, view-claim or number violation; the same word
    anywhere else in the message still is (see without_title_wording). A currency symbol is never excused. plain_text,
    placeholders and length judge the message as written.
    """
    text = (text or '').replace('\u2019', "'")
    title = title or ''
    masked = without_title_wording(text, title)
    return _violations(FOLLOW_UP_RULES, {
        'plain_text': check_plain_text(text),
        'no_new_links': check_no_new_links(text, my_experience=title, job_description='', facts={}),
        'numbers': _check_follow_up_numbers(masked, days_since_sent),
        'no_money': _check_matches(((_CURRENCY_SYMBOL_RE, text), (_MONEY_WORD_RE, masked))),
        'no_pressure': _check_matches(((_PRESSURE_RE, masked),)),
        # The model is not told whether the proposal was opened, so it must never say or hint that anyone knows.
        'no_view_claims': _check_matches(((_VIEW_CLAIM_RE, masked),)),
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
    'no_new_claims': (
        'The rewrite makes a claim about experience, results or guarantees that is not in the original text. Check that '
        'it is true before you use it.'
    ),
    'no_new_numbers': 'The rewrite contains a figure that is not in the original text. Check it before you use it.',
    'keeps_language': (
        'The rewrite seems to be in a different language from the original text. Check it before you use it.'
    ),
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

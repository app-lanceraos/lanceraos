# core/ai_guards.py
"""
Pure number checks over AI text, shared by feature guards. Standard library only: no Django, no database, no network,
no model call, and nothing from apps/. Every check runs in linear time (core/tests/test_regex_linear.py).

"AI explains, code calculates": a model may repeat a figure it was given and nothing else. A guard gives
unexpected_numbers() the set of figures the text is allowed to contain and shows the user whatever else it found.

The semantics are those of the Dashboard insights guard (number tokens, their normal form and the spelled number words),
which first lived in apps/dashboard/insights.py; that guard now imports them from here, so there is ONE implementation
(DECISIONS.md, 05 December 2026, Prompt AI-1B, and 14 December 2026, Prompt AI-4A).

Nothing is exempt: a bare year such as 2026 is a number like any other; a caller that wants to allow it puts it in
the allowed set.
"""
import re

_NUMBER_RE = re.compile(r'\d+(?:[.,]\d+)*')
_WORD_RE = re.compile(r'[a-z]+')

# Numbers spelled as words ("six invoices", "a nine-day cycle") are numbers too. The live evaluation (AI_EVALUATION.md
# section 14) showed the model writing them, and a digits-only guard cannot see them. Each word is checked against the
# allowed figures like a digit would be. "one" is deliberately absent: it is an ordinary pronoun/article far more
# often than a count ("one client", "one small change"). A compound such as "twenty-three" is read as 20 and 3, neither
# of which is 23, so it is rejected: conservative, and the model is told to copy digits.
NUMBER_WORDS = {
    'zero': 0, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
    'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
    'eighteen': 18, 'nineteen': 19, 'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70,
    'eighty': 80, 'ninety': 90,
}


def normalise_number(token):
    """'412,000' -> '412000'; '18.0' -> '18'; '18.50' -> '18.5'."""
    token = token.replace(',', '')
    if '.' in token:
        token = token.rstrip('0').rstrip('.')
    return token


def number_tokens(text):
    """Every number written with digits, in its normal form, in order."""
    return [normalise_number(t) for t in _NUMBER_RE.findall(text or '')]


def spelled_numbers(text):
    """Every number written as a word of NUMBER_WORDS, lower-cased, in order."""
    return [w for w in _WORD_RE.findall((text or '').lower()) if w in NUMBER_WORDS]


def numbers_in(text):
    """The set of normal forms of every number in the text, digits and words alike: what a source text allows."""
    return set(number_tokens(text)) | {str(NUMBER_WORDS[w]) for w in spelled_numbers(text)}


def unexpected_numbers(text, allowed):
    """
    The numbers in `text` that are not in `allowed` (a set of normal forms): first the digit tokens (normal form), then
    the spelled words, each listed once. Empty when every number is allowed.
    """
    found = [token for token in number_tokens(text) if token not in allowed]
    found += [word for word in spelled_numbers(text) if str(NUMBER_WORDS[word]) not in allowed]
    return list(dict.fromkeys(found))

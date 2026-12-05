# apps/help/text.py
"""
Text tools for a person's question (Prompt 24, Part 3): normalise, strip markup, redact. Pure: no Django, no apps.*.
What leaves the server for the model is the output of redact(strip_markup(normalise(question))) and nothing else (decision H7).
"""
import re
import unicodedata
from dataclasses import dataclass

REMOVED_WORD = '(removed)'

_WS_RE = re.compile(r'\s+')
# The three redaction patterns below must be linear, so each one consumes a run it has judged instead of letting the
# search try again from the next character of it. A group named "keep" (or a missing "at") marks a run that is not to be
# redacted; _replace_unless_kept puts it back as it was.
_EMAIL_RE = re.compile(r'[A-Za-z0-9._%+\-]+(?P<at>@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+)?')
_TLDS = r'(?:com|pk|io|org|net|co|app|dev|me|info|biz|edu|gov|ai|xyz|us|uk)'
# The second branch: a dotted run that is not an address, consumed up to any "www." or "http://" inside it (those are
# addresses by themselves). If the first branch fails where a run's first word starts, it fails at every later word too.
_URL_RE = re.compile(
    r'(?:https?://\S+|www\.\S+|\b[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.' + _TLDS + r'\b(?:/\S*)?)'
    r'|\b(?P<keep>[A-Za-z0-9\-](?:(?!www\.|https?://)(?:[A-Za-z0-9\-]|\.(?=[A-Za-z0-9\-])))*)', re.IGNORECASE)
# seven or more digits, with single spaces, dashes or dots allowed between them, and an optional leading plus
# (a letter and a dash right before the run - "INV-2026-0042" - means an invoice-style id, which is not removed)
_DIGIT_RUN_RE = re.compile(r'(?<![A-Za-z0-9])(?<![A-Za-z]-)\+?\d(?:[ \-.]?\d){6,}(?![A-Za-z0-9])')
# 24+ unbroken characters: letters/digits/underscore (an IBAN, a key), or with hyphens only when a digit is in it
# (sk-... keys), so an ordinary long hyphenated phrase is not mistaken for a secret. The first branch is tried only from
# the start of a run: from inside it, it can never succeed where it failed at the start.
_LONG_TOKEN_RE = re.compile(r'(?<![A-Za-z0-9_\-])(?=[A-Za-z0-9_\-]*\d)[A-Za-z0-9_\-]{24,}|[A-Za-z0-9_]{24,}')


def normalise(text):
    """None / non-string -> ''. NFKC; every control character and line break becomes a space; whitespace collapsed; stripped."""
    if not isinstance(text, str):
        return ''
    text = unicodedata.normalize('NFKC', text)
    text = ''.join(' ' if unicodedata.category(ch).startswith('C') or ch in '\n\r\t  ' else ch for ch in text)
    return _WS_RE.sub(' ', text).strip()


def strip_markup(text):
    """Removes < > and backticks entirely: a question has no use for them, and without them no delimiter tag can be forged."""
    return re.sub(r'[<>`]', '', text or '')


@dataclass(frozen=True)
class Redacted:
    for_model: str
    for_search: str
    redacted: bool


def redact(text):
    """
    Replaces email addresses, web addresses, digit runs (seven or more digits), and long unbroken tokens (24+ letters/digits).
    `for_model` uses the word "(removed)"; `for_search` uses a space, so a redaction never matches a guide.
    Short numbers ("3 invoices", "2026") and invoice-style ids are untouched.
    """
    def apply(value, replacement):
        value = _replace_unless_kept(_EMAIL_RE, value, replacement, lambda m: m['at'] is None)
        value = _replace_unless_kept(_URL_RE, value, replacement, lambda m: m['keep'] is not None)
        for rx in (_DIGIT_RUN_RE, _LONG_TOKEN_RE):
            value = rx.sub(replacement, value)
        return value

    base = text or ''
    redacted_for_model = apply(base, REMOVED_WORD)
    model = _WS_RE.sub(' ', redacted_for_model).strip()
    search = _WS_RE.sub(' ', apply(base, ' ')).strip()
    # No pattern can match "(removed)" itself, so the text changed exactly when something was redacted.
    return Redacted(for_model=model.replace('<', '').replace('>', '').replace('`', ''), for_search=search,
                    redacted=redacted_for_model != base)


def _replace_unless_kept(pattern, value, replacement, kept):
    return pattern.sub(lambda m: m[0] if kept(m) else replacement, value)


def phrase_regex(phrase):
    """Whole-word, case-insensitive match of a word or phrase (a letter next to it on either side is not a match)."""
    return re.compile(r'(?<![A-Za-z])' + re.escape(phrase) + r'(?![A-Za-z])', re.IGNORECASE)

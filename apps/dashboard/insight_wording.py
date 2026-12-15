# apps/dashboard/insight_wording.py
"""
The wording rules for the Dashboard insights text (AI_EVALUATION.md sections 18 and 18a). PURE: standard library only, no
Django, no database, no network, nothing from apps/. check_insight (insights.py) calls wording_problem() last, after
the format, number, direction and banned-word checks; a text that breaks a rule here is never shown, the card shows that
fact's own fixed sentences instead.

Why these rules exist. The numbers of a fact are checked by code, but a model can still state something the fact does
not state while every figure is right: it can call a "typical" time an "average", say "this month" of a month that is
over, give a reason for a change, name a company or predict the next month. Each rule below is a list of whole words or
whole phrases that say one of those things; none of them can find a claim made in words it does not list, and the manual
read of the evaluation looks for the rest.

  statistic    average, averages, averaged, avg (no fact states an average; the days-to-pay fact says "typical")
  period       "this month", "this year", "this week", "so far", "year to date", "month to date" (every fact is about a
               period that is already over)
  cause        because, caused, contributed, "due to", "as a result", "driven by" ... (no fact says why anything happened)
  name         a capitalised word that is not the first word of a sentence and is not capitalised in the fact's own
               text (a company, platform, tool, person or place; month names and currency codes come from the fact)
  prediction   will, forecast, expect, likely, probably, "going to" ... (a fact states what happened, never what will)

Matching is on whole words, case-insensitive, and a phrase is its words in a row with only spaces or hyphens between them
(a comma, full stop or any other mark breaks it). Every pattern is linear in the text: one letter-run pattern with no
nesting, and plain loops over the tokens it finds.
"""
import re

REASON_STATISTIC = 'statistic'
REASON_PERIOD = 'period'
REASON_CAUSE = 'cause'
REASON_NAME = 'name'
REASON_PREDICTION = 'prediction'
WORDING_REASONS = (REASON_STATISTIC, REASON_PERIOD, REASON_CAUSE, REASON_NAME, REASON_PREDICTION)

STATISTIC_WORDS = frozenset(('average', 'averages', 'averaged', 'avg'))
PERIOD_PHRASES = (
    ('this', 'month'), ('this', 'year'), ('this', 'week'), ('so', 'far'),
    ('year', 'to', 'date'), ('month', 'to', 'date'),
)
CAUSE_WORDS = frozenset((
    'because', 'caused', 'causing', 'contributed', 'contributing', 'contribute', 'contributes', 'resulted', 'resulting',
))
CAUSE_PHRASES = (
    ('due', 'to'), ('thanks', 'to'), ('as', 'a', 'result'), ('result', 'of'), ('driven', 'by'), ('led', 'to'),
    ('reason', 'for'), ('reasons', 'for'), ('reason', 'why'), ('explains', 'why'),
)
PREDICTION_WORDS = frozenset((
    'will', 'forecast', 'forecasts', 'predict', 'predicts', 'predicted', 'expect', 'expects', 'expected', 'likely',
    'probably',
))
PREDICTION_PHRASES = (('going', 'to'),)

NAME_MIN_LETTERS = 2

# A run of letters (any alphabet); digits and the underscore are not letters. One class repeated: linear.
_LETTERS_RE = re.compile(r'[^\W\d_]+')


class _Token:
    __slots__ = ('word', 'lowered', 'start', 'end')

    def __init__(self, word, start, end):
        self.word, self.lowered, self.start, self.end = word, word.lower(), start, end


def _tokens(text):
    return [_Token(m.group(), m.start(), m.end()) for m in _LETTERS_RE.finditer(text)]


def _joined_by_spaces(text, left, right):
    """True when the text between two tokens is only whitespace and hyphens."""
    return not text[left.end:right.start].replace('-', '').strip()


def _has_word(tokens, words):
    return any(token.lowered in words for token in tokens)


def _has_phrase(text, tokens, phrases):
    """True when one of `phrases` (tuples of lower-case words) stands in the text as whole, consecutive words."""
    for phrase in phrases:
        length = len(phrase)
        for index in range(len(tokens) - length + 1):
            if all(tokens[index + offset].lowered == phrase[offset] for offset in range(length)) and all(
                    _joined_by_spaces(text, tokens[index + offset], tokens[index + offset + 1])
                    for offset in range(length - 1)):
                return True
    return False


def _starts_sentence(text, token, is_first):
    """The first word of the text, or the first word after a full stop, '!' or '?' and at least one space."""
    if is_first:
        return True
    position = token.start
    while position > 0 and text[position - 1].isspace():
        position -= 1
    return 0 < position < token.start and text[position - 1] in '.!?'


def capitalised_words(texts):
    """The capitalised words (two letters or more) of the given strings, exactly as written."""
    found = set()
    for text in texts:
        for token in _tokens(text):
            if len(token.word) >= NAME_MIN_LETTERS and token.word[0].isupper():
                found.add(token.word)
    return found


def _name_problem(text, tokens, allowed_capitalised):
    for index, token in enumerate(tokens):
        if len(token.word) < NAME_MIN_LETTERS or not token.word[0].isupper():
            continue
        if token.word in allowed_capitalised or _starts_sentence(text, token, index == 0):
            continue
        return True
    return False


def _one_text_problem(text, allowed_capitalised):
    tokens = _tokens(text)
    if _has_word(tokens, STATISTIC_WORDS):
        return REASON_STATISTIC
    if _has_phrase(text, tokens, PERIOD_PHRASES):
        return REASON_PERIOD
    if _has_word(tokens, CAUSE_WORDS) or _has_phrase(text, tokens, CAUSE_PHRASES):
        return REASON_CAUSE
    if _name_problem(text, tokens, allowed_capitalised):
        return REASON_NAME
    if _has_word(tokens, PREDICTION_WORDS) or _has_phrase(text, tokens, PREDICTION_PHRASES):
        return REASON_PREDICTION
    return None


def wording_problem(fact, observation, suggestion):
    """
    None, or the first wording rule the two texts break, in the order statistic, period, cause, name, prediction (a rule
    broken by either text counts). `fact` is used only for `allowed_text`, the strings whose capitalised words (month
    names, currency codes) the model may repeat.
    """
    allowed = capitalised_words(fact.allowed_text)
    problems = {_one_text_problem(observation, allowed), _one_text_problem(suggestion, allowed)}
    for reason in WORDING_REASONS:
        if reason in problems:
            return reason
    return None

# apps/payments/expense_ai/guard.py
"""
What a reply to the category prompt must be (Prompt AI-3A): exactly one "CATEGORY: <key>" line, with a key the prompt
offers or `unsure`. A pure function.

There is no second, softer check here (no list of violations and no corrective retry): a reply is one key, so it is
usable or it is `invalid_output`. Nothing is repaired: no fuzzy match and no "take the first one", because a guess made
by code about what the model meant would be shown to the person as the model's suggestion.
"""
import re

from core.ai import strip_model_reply_wrapper

from .prompts import CATEGORY_KEYS, UNSURE

ALLOWED_ANSWERS = (*CATEGORY_KEYS, UNSURE)
_CATEGORY_LINE_RE = re.compile(r'^[ \t]*CATEGORY[ \t]*:[ \t]*([A-Za-z_]+)[ \t]*$', re.IGNORECASE | re.MULTILINE)


def parse_category_reply(text):
    """
    {"category": key or "unsure"} from a reply; ValueError (-> invalid_output) otherwise. Lines that are not a
    CATEGORY line are ignored; two CATEGORY lines are refused even when they agree.
    """
    text = strip_model_reply_wrapper(text or '').replace('\r\n', '\n').replace('\r', '\n')
    values = _CATEGORY_LINE_RE.findall(text)
    if len(values) != 1:
        raise ValueError('Expected exactly one CATEGORY line.')
    category = values[0].lower()
    if category not in ALLOWED_ANSWERS:
        raise ValueError('The category is not one that was offered.')
    return {'category': category}

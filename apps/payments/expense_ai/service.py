# apps/payments/expense_ai/service.py
"""
A suggested category for one expense (Prompt AI-3A), for the person to accept or ignore. It selects and saves nothing:
the only row written is core.AiCallLog's.

suggest_category_with_ai() is the ONE place the request is built, sent and checked: the view and the evaluation call it,
so what is measured is what ships. It is one call, not core.ai_guarded.run_guarded(): there is nothing to check after
the parser and nothing to ask again for. It must not be called inside transaction.atomic().

It does not look at the feature's own switch, so that an evaluation can run while the feature is off: the caller asks
ai_blocker() first. core.ai applies the global AI switch, the plan seam and the hourly limit whoever calls.

Whether the feature is on by default is not said here: see config/settings.py (EXPENSE_CATEGORY_AI_ENABLED).
"""
from django.conf import settings

from core.ai import can_use_ai, run_ai_task

from .guard import parse_category_reply
from .prompts import build_category_messages

EXPENSE_CATEGORY_FEATURE = 'expense_category_suggestion'
# Reasoning tokens count against this, so it is far above the one line that is wanted: a smaller cap ends in
# `truncated` when the model thinks for a while.
MAX_TOKENS = 700
REASONING_EFFORT = 'low'
TEMPERATURE = 0  # the same two texts should give the same suggestion
RATE_LIMIT_PER_HOUR = 30  # per user


def category_ai_enabled():
    """The per-feature switch AND the global AI switch."""
    return bool(settings.EXPENSE_CATEGORY_AI_ENABLED and settings.AI_ENABLED)


def ai_blocker(user):
    """None, or why the model may not be asked, checked in this order: 'ai_off', 'not_allowed'."""
    if not category_ai_enabled():
        return 'ai_off'
    if not can_use_ai(user):
        return 'not_allowed'
    return None


def suggest_category_with_ai(*, vendor, description, user=None, system=False, request_id=None, model=None):
    """
    One model call. `vendor` and `description` are everything the model is told. Returns core.ai.AiResult;
    result.data is {"category": key or "unsure"}. `system` is forwarded only when true; `model` is for the evaluation
    only (production never passes it). Falls back to the fast model when the first is rate-limited or unavailable.
    """
    extra = {'system': True} if system else {}
    return run_ai_task(
        feature=EXPENSE_CATEGORY_FEATURE, user=user, model=model or settings.GROQ_MODEL_QUALITY,
        messages=build_category_messages(vendor, description), max_tokens=MAX_TOKENS,
        reasoning_effort=REASONING_EFFORT, temperature=TEMPERATURE, parse=parse_category_reply, request_id=request_id,
        rate_limit_per_hour=RATE_LIMIT_PER_HOUR, fallback_model=settings.GROQ_MODEL_FAST, **extra,
    )

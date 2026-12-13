# core/ai_http.py
"""
The responses every AI view gives for the outcomes that are not a suggestion (Prompt AI-2A): switched off, not allowed,
and a failed model call. Nothing from the upstream body ever reaches the client: only our own message and reason id.

The first user is apps/invoices/views_reminder_draft.py. apps/proposals/views.py still has its own copy of the same
three; moving it here is listed under "Hardening" in DECISIONS.md (12 December 2026).
"""
from rest_framework import status
from rest_framework.response import Response

from .ai import AI_USER_MESSAGES

# AiResult.failure_reason -> HTTP status. Anything not listed is a 503.
AI_FAILURE_STATUS = {
    'user_rate_limited': status.HTTP_429_TOO_MANY_REQUESTS,
    'not_allowed': status.HTTP_403_FORBIDDEN,
    'request_too_large': status.HTTP_400_BAD_REQUEST,
}


def ai_switched_off(**empty):
    """The Help convention: a feature that is switched off is a 200 that says so, never an HTTP error."""
    return Response({**empty, 'reason': 'ai_off', 'notice': AI_USER_MESSAGES['disabled']})


def ai_not_allowed():
    return Response(
        {'error': AI_USER_MESSAGES['not_allowed'], 'reason': 'not_allowed'}, status=status.HTTP_403_FORBIDDEN)


def ai_failure_response(result):
    """The response for a core.ai.AiResult that is not ok."""
    return Response(
        {'error': result.user_message, 'reason': result.failure_reason},
        status=AI_FAILURE_STATUS.get(result.failure_reason, status.HTTP_503_SERVICE_UNAVAILABLE),
    )

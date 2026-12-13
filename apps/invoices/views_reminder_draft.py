# apps/invoices/views_reminder_draft.py
"""
POST /api/invoices/<pk>/reminder-draft-ai/ — a suggested overdue reminder the freelancer copies and sends themselves
(Prompt AI-2A). It writes nothing but core.AiCallLog's row and sends nothing. Kept out of views.py, which is already
very large. The rules of who may be offered it are reminder_draft.reminder_draft_blocker().
"""
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.ai_http import ai_failure_response, ai_not_allowed, ai_switched_off
from core.observability import no_request_body_log

from . import reminder_draft
from .models import Invoice
from .serializers import ReminderDraftRequestSerializer

# The invoice's own state: a 409 with the blocker as `reason`. 'ai_off' and 'not_allowed' are about AI, not the invoice.
_REFUSALS = {
    'not_sent': 'This invoice has not been sent yet.',
    'not_unpaid': 'This invoice is not waiting for payment.',
    'not_overdue': 'This invoice is not overdue yet.',
}


def _validation_error(errors):
    """DRF's field-keyed errors, plus a flat `error` string with the first message."""
    first = next(iter(errors.values()), None)
    body = dict(errors)
    body['error'] = str(first[0]) if isinstance(first, list) and first else 'Invalid input.'
    return Response(body, status=status.HTTP_400_BAD_REQUEST)


@no_request_body_log
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def invoice_reminder_draft_ai(request, pk):
    """
    A draft reminder for an overdue, sent and unpaid invoice. Body, all optional: {"tone": friendly|professional|firm,
    "channel": whatsapp|email, "angle": nudge|follow_up|ask_for_date}; the defaults are professional, whatsapp and an
    angle chosen from the days overdue. 409 with a `reason` when the invoice is not eligible (not_sent, not_unpaid,
    not_overdue). 200: {subject, message, days_overdue, angle, tone, channel, warnings, model}; `subject` is null for
    whatsapp. With the feature switched off, 200 {subject: null, message: null, reason: "ai_off", notice}. Nothing is
    stored or sent. 15 model calls/hour per user (a corrective retry counts).
    """
    invoice = get_object_or_404(Invoice, pk=pk, user=request.user)
    blocker = reminder_draft.reminder_draft_blocker(invoice, request.user)
    if blocker in _REFUSALS:
        return Response({'error': _REFUSALS[blocker], 'reason': blocker}, status=status.HTTP_409_CONFLICT)
    serializer = ReminderDraftRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return _validation_error(serializer.errors)
    if blocker == 'ai_off':
        return ai_switched_off(subject=None, message=None)
    if blocker == 'not_allowed':
        return ai_not_allowed()

    days = invoice.days_overdue
    tone = serializer.validated_data['tone']
    channel = serializer.validated_data['channel']
    angle = serializer.validated_data.get('angle') or reminder_draft.default_angle(days)
    run = reminder_draft.reminder_draft_with_facts(
        days_overdue=days, tone=tone, channel=channel, angle=angle, user=request.user,
        request_id=getattr(request, 'request_id', None),
    )
    result = run.result
    if not result.ok:
        return ai_failure_response(result)
    message = reminder_draft.finish_for_invoice(
        result.data['message'], invoice, sender_name=request.user.profile.display_name)
    return Response({
        'subject': reminder_draft.reminder_subject(invoice.invoice_number) if channel == 'email' else None,
        'message': message, 'days_overdue': days, 'angle': angle, 'tone': tone, 'channel': channel,
        'warnings': reminder_draft.warnings_for(run.final_violations), 'model': result.model,
    })

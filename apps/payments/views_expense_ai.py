# apps/payments/views_expense_ai.py
"""
POST /api/expenses/suggest-category/ — one suggested category for the expense being typed (Prompt AI-3A). It selects and
saves nothing. The person's own earlier filing answers first (expense_ai/history.py); only when that has nothing is a
model asked (expense_ai/service.py). Kept out of views_expenses.py, which is the ledger itself.
"""
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.ai_http import ai_failure_response, ai_not_allowed, ai_switched_off
from core.observability import no_request_body_log
from core.ratelimit import rate_limited

from .expense_ai import history, prompts, service
from .http import bad_request, no_store, too_many_requests

# The whole endpoint, answers from history included. Model calls have their own, lower limit (expense_ai/service.py).
SUGGESTIONS_PER_HOUR = 120
EMPTY_MESSAGE = 'Type who you paid or what it was for first.'
UNSURE_NOTICE = 'There is not enough in what you typed to choose a category. Choose one yourself.'


class CategorySuggestionRequestSerializer(serializers.Serializer):
    """The two texts of the form, and the expense being edited (if any) so that history leaves it out."""
    vendor = serializers.CharField(max_length=200, required=False, allow_blank=True, default='')
    description = serializers.CharField(max_length=300, required=False, allow_blank=True, default='')
    expense_id = serializers.UUIDField(required=False, default=None)


def _validation_error(errors):
    """DRF's field-keyed errors, plus a flat `error` string with the first message."""
    first = next(iter(errors.values()), None)
    body = dict(errors)
    body['error'] = str(first[0]) if isinstance(first, list) and first else 'Invalid input.'
    return Response(body, status=status.HTTP_400_BAD_REQUEST)


def _answer(*, category=None, source=None, based_on=None, reason=None, notice=None, model=None):
    return Response({
        'category': category, 'source': source, 'based_on': based_on, 'reason': reason, 'notice': notice,
        'model': model,
    })


@no_store
@no_request_body_log
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def expense_category_suggestion(request):
    """
    Body: {"vendor"?: str, "description"?: str, "expense_id"?: uuid}; one of the two texts is needed. 200:
    {category, source, based_on, reason, notice, model}. `source` is "history" (with `based_on`, the number of the
    person's own expenses it rests on) or "ai" (with `model`). No category: `reason` "unsure", or "ai_off" when history
    has nothing and the model may not be asked. 120 requests/hour per user, of which 30 may ask a model.
    """
    if rate_limited(f'expenses:suggest:{request.user.pk}', SUGGESTIONS_PER_HOUR):
        return too_many_requests()
    serializer = CategorySuggestionRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return _validation_error(serializer.errors)
    vendor = serializer.validated_data['vendor']
    description = serializer.validated_data['description']
    # Judged on what the model would be sent, so "<>" or a lone control character is as empty as nothing at all.
    if not (prompts.prepare_text(vendor, limit=prompts.VENDOR_LIMIT)
            or prompts.prepare_text(description, limit=prompts.DESCRIPTION_LIMIT)):
        return bad_request(EMPTY_MESSAGE)

    hit = history.history_suggestion(request.user, vendor, exclude_id=serializer.validated_data['expense_id'])
    if hit:
        return _answer(category=hit['category'], source='history', based_on=hit['count'])

    blocker = service.ai_blocker(request.user)
    if blocker == 'ai_off':
        return ai_switched_off(category=None, source=None, based_on=None, model=None)
    if blocker == 'not_allowed':
        return ai_not_allowed()
    result = service.suggest_category_with_ai(
        vendor=vendor, description=description, user=request.user, request_id=getattr(request, 'request_id', None))
    if not result.ok:
        return ai_failure_response(result)
    category = result.data['category']
    if category == prompts.UNSURE:
        return _answer(reason='unsure', notice=UNSURE_NOTICE, model=result.model)
    return _answer(category=category, source='ai', model=result.model)

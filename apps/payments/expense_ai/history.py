# apps/payments/expense_ai/history.py
"""
The first of the two layers of the category suggestion (Prompt AI-3A): what this person has filed this vendor under
before. Code only: no model is asked, nothing leaves the server, and it works with AI switched off.
"""
from django.db.models import Count

from apps.payments.models import Expense

HISTORY_MIN_ROWS = 2
HISTORY_MIN_SHARE = 0.8


def history_suggestion(user, vendor, *, exclude_id=None):
    """
    {"category", "count"} when `user` has at least HISTORY_MIN_ROWS expenses paid to `vendor` and at least
    HISTORY_MIN_SHARE of them are in one category; else None. `count` is how many expenses that rests on.

    Only the user's own rows. The whole vendor text is matched, ignoring case, after doubled spaces in what was typed
    are collapsed; the description is never used (it says what was bought this time, not who was paid). `exclude_id`
    is the expense being edited, so that it does not vote for itself. Every category counts, `other` too: it is what
    the person chose.
    """
    name = ' '.join((vendor or '').split())
    if not name:
        return None
    rows = Expense.objects.filter(user=user, vendor__iexact=name)
    if exclude_id is not None:
        rows = rows.exclude(pk=exclude_id)
    counts = list(rows.values('category').annotate(n=Count('pk')).order_by('-n'))
    total = sum(row['n'] for row in counts)
    if total < HISTORY_MIN_ROWS or counts[0]['n'] / total < HISTORY_MIN_SHARE:
        return None
    return {'category': counts[0]['category'], 'count': total}

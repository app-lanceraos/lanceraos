# apps/dashboard/demo_seed/registry.py
"""
Which rows the seed command made. The marker, in full:

  * every seeded CLIENT has an email ending in `@demo-clients.example.com` (a reserved name that never delivers);
    invoices, proposals, contracts and their payments hang off those clients, so they are marked by that link;
  * every other seeded row (an expense, a ledger payment that no invoice owns) is listed in a registry: one
    core.AuditLog row per row, event `demo_seed_row`, metadata {kind, id}. It is invisible in the product (the bell
    shows only its own allowlist of events) and needs no migration and no visible prefix on a vendor or a note, which
    would show on the showcase screens. One `demo_seed_run` row records when each run started and finished.

Nothing in this module changes a business row.
"""
from datetime import datetime

from django.utils import timezone

from core.models import AuditLog

from .plan import EMAIL_DOMAIN

ROW_EVENT = 'demo_seed_row'
RUN_EVENT = 'demo_seed_run'


def is_marked_client_email(email):
    return (email or '').lower().endswith('@' + EMAIL_DOMAIN)


def register(user, kind, row_id):
    AuditLog.objects.create(user=user, event=ROW_EVENT, metadata={'kind': kind, 'id': str(row_id)})


def registered_ids(user, kind):
    """The ids (as text) of every row of `kind` ('expense', 'payment') the command registered for this user."""
    rows = AuditLog.objects.filter(user=user, event=ROW_EVENT, metadata__kind=kind).values_list('metadata', flat=True)
    return {meta['id'] for meta in rows}


def record_run(user, started, finished):
    AuditLog.objects.create(user=user, event=RUN_EVENT, metadata={
        'started': started.isoformat(), 'finished': finished.isoformat(),
    })


def run_windows(user):
    """[(started, finished)] of every earlier run, as naive datetimes."""
    windows = []
    for meta in AuditLog.objects.filter(user=user, event=RUN_EVENT).values_list('metadata', flat=True):
        windows.append((datetime.fromisoformat(meta['started']), datetime.fromisoformat(meta['finished'])))
    return windows


def has_been_seeded(user):
    return AuditLog.objects.filter(user=user, event=RUN_EVENT).exists()


def now():
    return timezone.now()

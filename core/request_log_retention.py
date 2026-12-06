# core/request_log_retention.py
"""
Emptying the bodies stored in core.ApiRequestLog (5 December 2026, DECISIONS.md). The ONE implementation behind the daily
Celery task (core.tasks.scrub_old_request_bodies) and the one-off management command (scrub_request_bodies), so the two
cannot disagree about what is removed.

Only the two JSON columns are set to NULL; the row itself (time, address, status, IP, browser, duration) is never deleted
here. Every function works in batches of primary keys with a single UPDATE per batch, so no long lock is held, logs
nothing but counts, and is idempotent: a second run finds nothing left to clear.
"""
from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.urls import Resolver404, resolve
from django.utils import timezone

from .models import ApiRequestLog

BATCH_SIZE = 5000
PATH_CHUNK = 500

HAS_REQUEST_BODY = Q(request_body__isnull=False)
HAS_RESPONSE_BODY = Q(response_body__isnull=False)


def retention_cutoff():
    """Rows created before this moment have lost their bodies (settings.REQUEST_BODY_RETENTION_DAYS)."""
    return timezone.now() - timedelta(days=settings.REQUEST_BODY_RETENTION_DAYS)


def clear_in_batches(queryset, fields, *, batch_size=BATCH_SIZE, dry_run=False):
    """
    Sets `fields` (names of ApiRequestLog columns) to NULL on every row of `queryset`, `batch_size` rows per UPDATE,
    oldest primary key first, and returns how many rows were changed (counted, not changed, with dry_run). The
    queryset must select only rows that still hold something in those fields, which is what makes the loop end.
    """
    if dry_run:
        return queryset.count()
    changed = 0
    while True:
        ids = list(queryset.order_by('pk').values_list('pk', flat=True)[:batch_size])
        if not ids:
            return changed
        ApiRequestLog.objects.filter(pk__in=ids).update(**{field: None for field in fields})
        changed += len(ids)


def ai_paths_with_bodies():
    """
    The distinct paths of failed requests that still hold a request body and resolve to a view marked
    @no_request_body_log. Resolved with Django's own URL resolver, so it follows the real routes and needs no list of
    paths that could fall out of date. A path that resolves to nothing (a 404 for a mistyped address) is skipped.
    """
    paths = (
        ApiRequestLog.objects.filter(status_code__gte=400).filter(HAS_REQUEST_BODY)
        .values_list('path', flat=True).distinct()
    )
    found = []
    for path in paths.iterator(chunk_size=PATH_CHUNK):
        try:
            match = resolve(path)
        except Resolver404:
            continue
        if getattr(match.func, 'no_request_body_log', False):
            found.append(path)
    return found


def scrub_old(*, batch_size=BATCH_SIZE, dry_run=False):
    """Empties both bodies of every row older than the retention window. Returns the number of rows changed."""
    qs = ApiRequestLog.objects.filter(created_at__lt=retention_cutoff()).filter(HAS_REQUEST_BODY | HAS_RESPONSE_BODY)
    return clear_in_batches(qs, ('request_body', 'response_body'), batch_size=batch_size, dry_run=dry_run)


def scrub_all(*, batch_size=BATCH_SIZE, dry_run=False):
    """
    The one-off cleanup after the 5 December 2026 change, in three steps whose counts never overlap:
      1. request bodies of requests that SUCCEEDED (status below 400), which are no longer stored;
      2. request bodies of failed requests to a view marked @no_request_body_log;
      3. both bodies of every other row older than the retention window.
    Returns {'successful': n, 'ai_paths': n, 'old': n}. With dry_run nothing is changed and the same counts are
    reported (step 3 is then counted on what steps 1 and 2 WOULD leave).
    """
    ai_paths = ai_paths_with_bodies()
    succeeded = Q(status_code__lt=400) & HAS_REQUEST_BODY
    on_ai_path = Q(status_code__gte=400, path__in=ai_paths) & HAS_REQUEST_BODY
    # A request body that steps 1 and 2 clear is not counted again here; what is left of it is a failed request on any
    # other path. A response body is always step 3's.
    kept_request_body = Q(status_code__gte=400) & ~Q(path__in=ai_paths) & HAS_REQUEST_BODY
    old = Q(created_at__lt=retention_cutoff()) & (HAS_RESPONSE_BODY | kept_request_body)

    objects = ApiRequestLog.objects
    return {
        'successful': clear_in_batches(
            objects.filter(succeeded), ('request_body',), batch_size=batch_size, dry_run=dry_run),
        'ai_paths': clear_in_batches(
            objects.filter(on_ai_path), ('request_body',), batch_size=batch_size, dry_run=dry_run),
        'old': clear_in_batches(
            objects.filter(old), ('request_body', 'response_body'), batch_size=batch_size, dry_run=dry_run),
    }

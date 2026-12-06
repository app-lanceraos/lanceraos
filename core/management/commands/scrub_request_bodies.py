# core/management/commands/scrub_request_bodies.py
"""
One-off cleanup after the 5 December 2026 request-log change (DEPLOYMENT.md): empties the request/response bodies that the
new rules no longer allow. Run once after deploying, first with --dry-run. Prints counts only, never a body. Idempotent.
"""
from django.core.management.base import BaseCommand

from core import request_log_retention


class Command(BaseCommand):
    help = (
        'Sets request_body to NULL for successful requests and for requests to AI views, and both bodies to NULL for '
        'rows older than REQUEST_BODY_RETENTION_DAYS. The rows themselves are kept.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Only count; change nothing.')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        counts = request_log_retention.scrub_all(dry_run=dry_run)
        verb = 'Would empty' if dry_run else 'Emptied'
        self.stdout.write(f'{verb} the request body of {counts["successful"]} successful requests.')
        self.stdout.write(f'{verb} the request body of {counts["ai_paths"]} failed requests to AI views.')
        self.stdout.write(f'{verb} the bodies of {counts["old"]} further rows older than retention.')
        if dry_run:
            self.stdout.write('Dry run: nothing was changed.')

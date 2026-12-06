# core/middleware.py
"""
One middleware class doing two jobs on purpose. CLAUDE.md's observability
rules ask for (a) a request_id assigned per request and attached to
everything that request touches, and (b) every request logged to
api_request_logs. Splitting these into two separate middleware classes
would create an ordering dependency in the MIDDLEWARE setting (the ID
must be assigned before the logger can use it) that's one settings.py
edit away from silently breaking — installing them in the wrong order
wouldn't error, it would just log every request with request_id=None.
Keeping them as one class removes that failure mode entirely.

What a log row keeps of a body (5 December 2026, DECISIONS.md): a request body only for a request that FAILED
(status >= 400), redacted by key name and then shortened (core.observability.shorten_for_log); never for a view marked
@no_request_body_log (every view that can start a model call); a response body only for a 5xx, shortened the same way.
A successful request stores no body at all. core.tasks.scrub_old_request_bodies empties what is left after
REQUEST_BODY_RETENTION_DAYS.
"""
import json
import logging
import time
import uuid

from core.health import HEALTH_CHECK_PATH
from core.models import ApiRequestLog
from core.observability import (
    get_client_ip, get_user_agent, redact_sensitive_fields, request_body_log_disabled, shorten_for_log,
)

logger = logging.getLogger(__name__)


class RequestLoggingMiddleware:
    # Don't try to log multi-MB bodies (file uploads, PDF payloads, etc.) —
    # not useful for debugging and wasteful to store.
    MAX_BODY_BYTES = 20_000

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = str(uuid.uuid4())

        # The platform's health probe hits this every 10-30s for the life of
        # the deployment. Logging it would bury api_request_logs under rows
        # nobody will ever investigate. The one deliberate exception to
        # "every request is logged" (CLAUDE.md rule 11); X-Request-ID is still
        # returned so a probe failure can be correlated with server logs.
        if request.path == HEALTH_CHECK_PATH:
            response = self.get_response(request)
            response['X-Request-ID'] = request.request_id
            return response

        # The raw bytes are read BEFORE the view (Django caches request.body, so the view still gets them); whether
        # they are parsed and kept is decided after the response, when the status is known.
        raw_body = self._read_json_body(request)
        started_at = time.perf_counter()

        response = self.get_response(request)

        duration_ms = int((time.perf_counter() - started_at) * 1000)
        response['X-Request-ID'] = request.request_id
        self._log(request, response, raw_body, duration_ms)
        return response

    def _read_json_body(self, request):
        content_type = request.META.get('CONTENT_TYPE', '')
        if not content_type.startswith('application/json'):
            return None  # multipart/form-data (file uploads) etc. — never captured
        body = request.body
        if not body or len(body) > self.MAX_BODY_BYTES:
            return None
        return body

    @staticmethod
    def _parse_for_log(raw):
        """Redacted, shortened JSON for the log, or None when `raw` is not JSON (or is nested too deeply to read)."""
        if raw is None:
            return None
        try:
            return shorten_for_log(redact_sensitive_fields(json.loads(raw)))
        except (ValueError, UnicodeDecodeError, RecursionError):
            return None

    def _extract_response_body(self, response):
        if getattr(response, 'streaming', False):
            return None
        if 'application/json' not in response.get('Content-Type', ''):
            return None
        content = getattr(response, 'content', b'')
        if not content or len(content) > self.MAX_BODY_BYTES:
            return None
        return self._parse_for_log(content)

    def _log(self, request, response, raw_body, duration_ms):
        try:
            user = getattr(request, 'user', None)
            if user is not None and not getattr(user, 'is_authenticated', False):
                user = None

            request_body = None
            if response.status_code >= 400 and not request_body_log_disabled(request):
                request_body = self._parse_for_log(raw_body)

            response_body = None
            if response.status_code >= 500:
                response_body = self._extract_response_body(response)

            ApiRequestLog.objects.create(
                request_id=request.request_id,
                user=user,
                method=request.method,
                path=request.path.replace('\x00', '')[:500],
                status_code=response.status_code,
                ip_address=get_client_ip(request),
                user_agent=get_user_agent(request),
                request_body=request_body,
                response_body=response_body,
                duration_ms=duration_ms,
            )
        except Exception:
            logger.exception(
                'Failed to write ApiRequestLog for request_id=%s',
                getattr(request, 'request_id', None),
            )

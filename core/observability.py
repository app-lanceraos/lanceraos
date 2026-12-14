# core/observability.py
"""
Logging helpers used by every app. Centralized here so that:
  - get_client_ip / get_user_agent / normalize_user_agent aren't
    reimplemented per-app (v1 only needed these in apps/users, but
    Session.device_name and TrustedDevice.device_name need the exact
    same UA-parsing logic, and future modules will too).
  - log_event() is the one place that writes to AuditLog, so every
    caller gets the same "never raise, always log the failure instead
    of crashing the request" behavior for free for free.
"""
import json
import logging
import re

from .models import AuditLog

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════
# REQUEST METADATA
# ══════════════════════════════════════════════════════════════════

def get_client_ip(request):
    """
    Only trusts X-Forwarded-For's LAST entry (the one closest to Django —
    i.e. the one the trusted reverse proxy itself appended), never the
    first entry, which is fully client-controlled and trivially spoofed
    to defeat IP-based rate limiting and poison the audit trail. This
    assumes exactly one trusted reverse proxy sits in front of Django
    (Railway's edge) — if that topology ever changes (e.g. a CDN added
    in front of Railway), this needs revisiting, since "last entry" only
    reflects "closest proxy," not "the one you trust," once there's more
    than one hop.
    """
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[-1].strip()
    return request.META.get('REMOTE_ADDR', '') or None


def get_user_agent(request):
    # NUL is stripped: PostgreSQL text columns cannot store it, and a header containing one would
    # otherwise make the ApiRequestLog / AuditLog / Session write fail for that request.
    return request.META.get('HTTP_USER_AGENT', '').replace(NUL, '')[:500]


def normalize_user_agent(ua):
    """
    Strips version numbers, returns 'Browser on OS'. Used for:
      - Session.device_name / TrustedDevice.device_name (human-readable
        device list in the Sessions UI)
      - new-device login detection (comparing normalized UA prevents a
        false "new device" alert every time a browser auto-updates)
    """
    if not ua:
        return 'Unknown device'

    browser = 'Unknown browser'
    for pattern, name in [
        (r'Edg(?:e|/)', 'Edge'),
        (r'Firefox/', 'Firefox'),
        (r'OPR/', 'Opera'),
        (r'Chrome/', 'Chrome'),
        (r'Safari/', 'Safari'),
    ]:
        if re.search(pattern, ua):
            browser = name
            break

    os_name = 'Unknown OS'
    for pattern, name in [
        (r'Windows NT', 'Windows'),
        (r'Mac OS X', 'macOS'),
        (r'Linux', 'Linux'),
        (r'Android', 'Android'),
        (r'iPhone|iPad', 'iOS'),
    ]:
        if re.search(pattern, ua):
            os_name = name
            break

    return f'{browser} on {os_name}'


# ══════════════════════════════════════════════════════════════════
# REDACTION — for ApiRequestLog.request_body (core.middleware)
# ══════════════════════════════════════════════════════════════════

# Matched case-insensitively against dict keys at any nesting depth.
SENSITIVE_KEYS = {
    'password', 'old_password', 'new_password', 'confirm_password',
    'token', 'access', 'refresh', 'credential', 'otp', 'otp_code',
    'session_id', 'trusted_device_token', 'secret', 'api_key',
    'smtp_password', 'custom_smtp_password',
    'cnic', 'ntn', 'pseb', 'cnic_number', 'ntn_number',
    'authorization', 'cookie',
}
REDACTED_PLACEHOLDER = '***REDACTED***'

# PostgreSQL text and jsonb columns cannot store U+0000; an insert containing one raises. Every string
# that reaches a log sink goes through here first (see redact_sensitive_fields).
NUL = '\x00'

# Key-based redaction (below) only catches sensitive values that arrive
# under a sensitive KEY NAME. It does nothing for a secret typed into an
# otherwise-innocuous free-text field — e.g. an admin's search query, or
# a suspension reason, both logged verbatim into AuditLog.metadata by
# core.observability.log_event. This pattern catches the common
# "key=value" / "key: value" shape of an accidentally-pasted credential
# inside such a string, independent of which dict key it's nested under.
_SENSITIVE_VALUE_PATTERN = re.compile(
    r'(?i)\b(' + '|'.join(re.escape(k) for k in SENSITIVE_KEYS) + r')\s*[:=]\s*\S+'
)


def _redact_value_content(value):
    if isinstance(value, str):
        # Stripped BEFORE the pattern runs, so 'pass\x00word=x' cannot slip past it.
        value = value.replace(NUL, '')
        return _SENSITIVE_VALUE_PATTERN.sub(
            lambda m: f'{m.group(1)}={REDACTED_PLACEHOLDER}', value,
        )
    return value


def redact_sensitive_fields(data):
    """
    Recursively redacts sensitive dict keys (at any nesting depth) AND
    sensitive-looking content inside string values (see
    _redact_value_content) from a dict/list/string structure — used both
    for ApiRequestLog.request_body (core.middleware) and AuditLog.metadata
    (log_event, below). Returns a new structure — never mutates the
    input, since request-body callers still need the original,
    un-redacted data to actually process the request.

    Also removes every NUL character from string values AND dict keys (and
    nothing else): PostgreSQL jsonb cannot store U+0000, and a request body
    containing one used to make the ApiRequestLog insert fail, leaving that
    request with no log row at all. This is the one shared point in front of
    every JSON log sink (request_body, response_body, AuditLog.metadata). Keys
    are stripped before the sensitive-key check, so a NUL cannot dodge it.
    """
    if isinstance(data, dict):
        clean = {}
        for key, value in data.items():
            if isinstance(key, str):
                key = key.replace(NUL, '')
                clean[key] = REDACTED_PLACEHOLDER if key.lower() in SENSITIVE_KEYS else redact_sensitive_fields(value)
            else:
                clean[key] = redact_sensitive_fields(value)
        return clean
    if isinstance(data, list):
        return [redact_sensitive_fields(item) for item in data]
    return _redact_value_content(data)


# ══════════════════════════════════════════════════════════════════
# REQUEST-LOG BODIES — what ApiRequestLog may keep of a request body
# ══════════════════════════════════════════════════════════════════
#
# The owner's decision (5 December 2026, DECISIONS.md): a request body is kept ONLY for a request that failed, shortened,
# deleted after REQUEST_BODY_RETENTION_DAYS (core.tasks.scrub_old_request_bodies), and NEVER for a request that can start
# a model call. Redaction by key name (above) stays the first step; shortening is the second.

LOG_STRING_MAX = 200     # characters kept of any one string value (then "…")
LOG_LIST_MAX = 20        # items kept of any one list
LOG_DEPTH_MAX = 4        # containers nested deeper than this become "…"
LOG_TOTAL_MAX = 4000     # characters of the whole stored JSON; over it, only the top-level keys with sizes are kept
LOG_SUMMARY_KEYS = 40    # most top-level keys in the summary form
LOG_SUMMARY_KEY_MAX = 60
LOG_ELLIPSIS = '…'


def _shorten_value(value, depth):
    if isinstance(value, str):
        return value if len(value) <= LOG_STRING_MAX else value[:LOG_STRING_MAX] + LOG_ELLIPSIS
    if isinstance(value, (dict, list)):
        if depth > LOG_DEPTH_MAX:
            return LOG_ELLIPSIS
        if isinstance(value, dict):
            return {_shorten_value(str(k), depth + 1): _shorten_value(v, depth + 1) for k, v in value.items()}
        return [_shorten_value(item, depth + 1) for item in value[:LOG_LIST_MAX]]
    return value


def _describe(value):
    """A value's type and size, never its content: "<str 1832>", "<list 40>", "<int>"."""
    name = type(value).__name__
    return f'<{name} {len(value)}>' if isinstance(value, (str, list, dict)) else f'<{name}>'


def shorten_for_log(data):
    """
    A size-limited copy of already-redacted JSON data for ApiRequestLog: strings cut to LOG_STRING_MAX characters
    (with "…"), lists cut to their first LOG_LIST_MAX items, containers nested deeper than LOG_DEPTH_MAX replaced by
    "…". When the result as JSON would still exceed LOG_TOTAL_MAX characters, only the top-level keys are kept, each
    value replaced by its type and length. Pure and linear in the size of the input; never mutates it.
    """
    shortened = _shorten_value(data, 1)
    if len(json.dumps(shortened, ensure_ascii=False, default=str)) <= LOG_TOTAL_MAX:
        return shortened
    if isinstance(data, dict):
        return {
            str(key)[:LOG_SUMMARY_KEY_MAX]: _describe(value)
            for key, value in list(data.items())[:LOG_SUMMARY_KEYS]
        }
    return _describe(data)


# The functions that can start a model call. A view that calls one of them (directly, or through a helper in its own
# module) must carry @no_request_body_log: core/tests/test_ai_view_logging.py reads every view with ast and fails when
# one does not. ADD A NEW AI SERVICE'S ENTRY POINT HERE when it is written.
AI_ENTRY_POINT_NAMES = frozenset({
    'call_groq', 'run_ai_task', 'run_guarded',
    'run_generation', 'generate_with_facts',        # apps.proposals: the proposal text
    'refine_with_source', 'follow_up_with_facts',   # apps.proposals.polish: the rewrite and the follow-up
    'reminder_draft_with_facts',                    # apps.invoices: the overdue-reminder draft
    'suggest_category_with_ai',                     # apps.payments: the expense category suggestion
    'generate_insight_texts', 'get_insights',       # apps.dashboard
    'answer_question',                              # apps.help
})


def no_request_body_log(view):
    """
    Marks a view whose request body is NEVER stored in ApiRequestLog, whatever the status (a job post, a text to
    rewrite, a question). It sets a flag on the view object and returns it unchanged: the middleware reads it from
    `request.resolver_match.func` after the response, which also covers a request that is refused before the view runs
    (401, 403, 405, a CSRF failure), a case a flag set inside the view would miss.

    Put it ABOVE @api_view (like core.public_http.no_store). Below it, the flag lands on the plain function that
    @api_view wraps, which the URL never points at, and is silently ignored: the AST test rejects that order.
    """
    view.no_request_body_log = True
    return view


def request_body_log_disabled(request):
    """True when the view this request resolved to carries @no_request_body_log."""
    match = getattr(request, 'resolver_match', None)
    return bool(match is not None and getattr(match.func, 'no_request_body_log', False))


# ══════════════════════════════════════════════════════════════════
# AUDIT LOG WRITER
# ══════════════════════════════════════════════════════════════════

def log_event(event, user=None, actor=None, client=None, request=None, ip_address=None, user_agent=None, metadata=None):
    """
    Writes a row to AuditLog. Never raises — an audit-logging failure
    must not take down the request that triggered it. Logs the failure
    via the standard logging module instead (STANDARDS.md: no print()
    statements anywhere).

    Pass `request` when available and it supplies ip/user_agent/request_id
    automatically; pass ip_address/user_agent directly for the cases with
    no request object (e.g. a Celery task running the deletion sweep).

    Pass `actor` only when someone other than `user` performed the
    action — an admin acting on someone else's account. Leave it unset
    for every self-service event, where the actor and the subject are
    already the same person captured in `user`.

    Pass `client` (a Client Portal Redesign, Phase 5 addition) instead of
    `user` for a CLIENT-facing notification — e.g. a client-scoped
    'client_invoice_sent'/'client_comment_posted' row. Never pass both:
    every real caller picks one or the other, matching AuditLog.client's
    own docstring.
    """
    request_id = None
    if request is not None:
        ip_address = ip_address or get_client_ip(request)
        user_agent = user_agent or get_user_agent(request)
        request_id = getattr(request, 'request_id', None)

    try:
        audit_log = AuditLog.objects.create(
            user=user,
            actor=actor,
            client=client,
            event=event,
            request_id=request_id,
            ip_address=ip_address or None,
            user_agent=(user_agent or '')[:500],
            metadata=redact_sensitive_fields(metadata or {}),
        )
    except Exception:
        logger.exception('Failed to write AuditLog entry for event=%s user=%s actor=%s client=%s', event, user, actor, client)
        return None

    # Lazy import — avoids coupling this module's import-time behavior to
    # core.notifications (DRF views + channel-layer plumbing) for the vast
    # majority of log_event() calls that write events never destined for
    # the bell. This is the ONE generalization point: every app's calls to
    # log_event() get a real-time push for free the moment their event
    # name is added to core.notifications.NOTIFICATION_EVENTS, with no
    # further wiring anywhere else — see DECISIONS.md.
    from .notifications import broadcast_notification
    broadcast_notification(audit_log)

    return audit_log
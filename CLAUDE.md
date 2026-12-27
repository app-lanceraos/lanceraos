# LanceraOS - v2 — Complete AI Chat Context Document
Please confirm you have read and understood this context before we begin."
---

## 1. What Is LanceraOS

LanceraOS is a production-grade, commercial SaaS platform — not a
university project, not a prototype. It is an AI-powered financial
management and business operations platform built exclusively for
Pakistani freelancers who earn income from international clients
through platforms like Upwork, Fiverr, Toptal, and direct contracts.

The platform is the only product in the Pakistani market that combines:
- Professional invoicing with PKR conversion and FBR tax compliance
- Payoneer and Wise CSV income import
- IT export tax rate check (0.25% for PSEB-registered exporters, 1% otherwise) and tax estimates
- AI-powered proposal writing
- Financial health scoring
- Digital contract signing

Competitors either serve the global market without Pakistani localisation
(FreshBooks, Bonsai, Wave) or address only tax filing without business
management (Befiler). LanceraOS occupies the gap between them.

Target user: Pakistani freelancer aged 18-35, earning USD 500-5000/month
from international clients, receiving payments via Payoneer or Wise,
operating as a sole proprietor, with limited FBR tax knowledge.

Business model: Freemium. Free tier covers basics. Pro tier at
5$/month unlocks all AI features, unlimited invoices, CSV import,
and advanced reporting. (CSV import is built as of 08 November 2026 — engine in Prompt 12, screens in Prompt 13 — but
NOT Pro-gated yet: gating arrives with the Subscriptions module, which does not exist.)

Domain: lanceraos.com
GitHub: github.com/lanceraos
Developer: Solo founder - Ali Amir

---

## 2. Tech Stack — Exact Versions, No Deviations

### Backend
- Language: Python 3.13
- Framework: Django 5.2 LTS + Django REST Framework 3.15
- Database: PostgreSQL 17
- Cache / Broker: Redis 8
- Background tasks: Celery 5 + Celery Beat
- ASGI server: Daphne
- WebSockets: Django Channels 4
- Authentication: djangorestframework-simplejwt
- Admin brute-force protection: django-axes (added after a security audit
  found /admin/ had none of the app's own account-lockout protections —
  see DECISIONS.md)
- OAuth: hand-rolled, Google only (Facebook sign-in was removed in
  Prompt 27, 13 November 2026 — the Meta app was never created). Not
  django-allauth: v1's working Google flow was hand-rolled and already
  handled account-linking collisions correctly; allauth would mean
  re-deriving that same logic inside its own hooks for no benefit. The
  account-linking code stays provider-agnostic. See DECISIONS.md.
- Email: Resend HTTP API (platform emails) + Custom SMTP per user (client-facing emails)
- PDF generation: WeasyPrint
- Media storage: Cloudinary
- AI inference: Groq API
- AI model (fast tasks): openai/gpt-oss-20b, env-overridable via GROQ_MODEL_FAST
- AI model (complex writing): openai/gpt-oss-120b, env-overridable via GROQ_MODEL_QUALITY
  (changed from llama-3.3-70b-versatile in Phase 0, 06 September 2026 — that model was found
  to already be decommissioned by Groq on 16 August 2026; see DECISIONS.md)
- AI model (vision — image classify, Step 9): qwen/qwen3.8-27b, env-overridable via
  GROQ_MODEL_VISION (changed from qwen/qwen3.6-27b in the same Phase 0 pass — that model is
  being decommissioned by Groq 14 September 2026; see DECISIONS.md for the live-tested
  evaluation behind the replacement). All three model ids are now env-readable via the same
  pattern (Phase 0 fixed a real asymmetry where only VISION was env-read).
- Encryption: cryptography library (Fernet)
- Node.js: 24 LTS


### Frontend
- Framework: React 19
- Build tool: Vite
- State management: Zustand
- Routing: React Router v7
- Charts: Recharts
- Styling: Inline styles + CSS custom properties (NO Tailwind, NO CSS modules)
- HTTP client: Axios with cookie-based auth (withCredentials), silent 401 refresh
- Icons: lucide-react exclusively — never emojis or bare Unicode symbols
  (⚠✓✗ etc.) anywhere in rendered UI. See DESIGN.md Section 0b.

### Infrastructure
- Backend hosting: Railway
- Frontend hosting: Vercel
- Database hosting: Railway managed PostgreSQL
- DNS: Cloudflare
- Domain: Hostinger (lanceraos.com)

---

## 3. Architecture Rules — Follow These Without Being Asked

These are non-negotiable decisions made at the project level.
Every module must follow them exactly.

### Backend rules
1. All API views use @api_view and @permission_classes decorators.
   Never use class-based views (ModelViewSet, APIView, etc.)
2. USE_TZ = False in settings. The platform stores and operates on
   Pakistan Standard Time only, with zero server-side timezone
   conversion anywhere. FreelancerProfile.timezone (user-set, defaults
   to Asia/Karachi) is used exclusively for FRONTEND display
   formatting — it never drives any backend conversion logic.
3. All emails go through a shared send_email() utility that calls
   the Resend HTTP API on port 443. Never use Django's email backend
   or SMTP directly for LanceraOS's own platform emails. (Django's SMTP
   backend IS still used, deliberately, inside apps/users/views/smtp.py's
   save_custom_smtp() — but that tests a USER'S OWN mail server, a
   different operation from LanceraOS sending its own mail.)
4. All AI calls go through a shared call_groq() utility function
   in core/ai.py. Never call the Groq API directly from views.
   Feature code calls core.ai.run_ai_task() (never raw HTTP), and never
   inside transaction.atomic() or while holding select_for_update() locks.
   A feature that asks again when a reply breaks a rule goes through core/ai_guarded.run_guarded (05 December 2026:
   ONE retry/deadline/selection implementation, never a second copy); its checks are pure guards, and number checks
   start from core/ai_guards.py (digits and spelled-out numbers). The Dashboard insights import it too (since
   Prompt AI-4A, 14 December 2026).
   run_ai_task takes an optional fallback_model: if the first model is rate_limited or
   model_unavailable (only those two) it retries once on the smaller model inside the same
   time budget, one AiCallLog row per model call. There is deliberately NO second API key
   (Groq limits are per organization; see DECISIONS.md, 02 November 2026).
   AI features so far: Proposals (the first; of its rewrite suggestion and follow-up message, 05 December 2026, the
   follow-up is ON by default since 11 December 2026 and the rewrite is OFF, see Module 6; since 05 December 2026 its proposal text is checked by the pure guard
   apps/proposals/guard.py, asked for once more when it breaks a rule, and what is still broken is shown as a warning
   computed on read. The principle is "measured = shipped": a rule the prompt promises is checked at runtime by the same
   function the evaluation uses) and the Dashboard insights card (the second, 06 November 2026 —
   facts and numbers computed by code, model text number-checked before it is shown, a per-feature kill switch
   DASHBOARD_INSIGHTS_AI_ENABLED, ON by default since 15 December 2026 with the QUALITY model and NO model fallback, see DECISIONS.md and AI_EVALUATION.md
   sections 18b, 18c and 18d (version 1's section 14 had left it off); version 2 —
   a wording guard `apps/dashboard/insight_wording.py`, prompt version 2, number checks on `core/ai_guards.py` — was evaluated under the
   pre-registered rules of section 18; `DASHBOARD_INSIGHTS_AI_ENABLED=False` switches it off, but a result already cached for a user is still served until it expires);
   and Help (the third, 11 November 2026 — a code-run search over hand-written guides picks the guides, a GATE decides whether the model is
   called at all, the model only words an answer from those guides, a GUARD checks it before anything is shown, a per-feature switch
   HELP_AI_ENABLED; see Module 10, DECISIONS.md and AI_EVALUATION.md section 15).
   ON by default since 20 December 2026: the Help GUIDE PICKER (`apps/help/picker.py`, switch `HELP_PICKER_ENABLED`, the fast model only): ONE model
   request on an explicit Ask that only chooses guide ids; code checks every id against the library and the page shows the guides' own text, never a
   sentence of the model (AI_EVALUATION.md sections 19 to 19c; `HELP_PICKER_ENABLED=False` returns Help to search only). The written-answer path above
   stays OFF and unmaintained.
   ON by default since 13 December 2026: a DRAFT of an overdue-invoice reminder that the freelancer copies and sends themselves
   (apps/invoices/reminder_draft.py, guard.py, `POST /api/invoices/<id>/reminder-draft-ai/`; nothing is sent or stored). The model is told
   four values only (days overdue, tone, channel, angle) and code fills in the facts. It was switched on after its live evaluation and
   manual read passed (AI_EVALUATION.md 16b, 16c, 16d); `INVOICE_REMINDER_DRAFT_AI_ENABLED=False` switches it off (the docstring of
   reminder_draft.py still says OFF: it is under the fingerprint, config/settings.py is the truth). It has an evaluation harness (`python manage.py evaluate_reminder_draft_ai`, `apps/invoices/evaluation/`) and frozen pre-registered rules (section 16a), and the live command refuses to run if its three files (`prompts.py`, `guard.py`, `reminder_draft.py`) change.
   ON by default since 14 December 2026: a CATEGORY SUGGESTION for the expense form (`apps/payments/expense_ai/`, `POST /api/expenses/suggest-category/`): the person's own earlier filing of that vendor first (no model), else the model, which sees only "Paid to" and "What it was for". The card (`ExpenseCategorySuggestion.jsx`, `useCategorySuggestion.js`) never selects a category without a click. It was switched on after its live evaluation and manual read passed (AI_EVALUATION.md 17b, 17c, 17d); `EXPENSE_CATEGORY_AI_ENABLED=False` switches the model half off and history keeps answering.
   It has an evaluation command (`python manage.py evaluate_expense_category_ai`, `apps/payments/evaluation/`) and frozen pre-registered rules (section 17a); the live command refuses to run if its three files (`expense_ai/prompts.py`, `guard.py`, `service.py`) change.
5. All prompts live in a prompts.py file inside the relevant app.
   Never hardcode prompt strings inside view functions.
6. Sensitive fields (SMTP passwords, API keys stored per user) are
   encrypted with Fernet before saving. Never store them in plain text.
   Fields that also need a uniqueness constraint (CNIC, NTN, PSEB
   registration number) additionally carry an HMAC blind-index column
   (`*_hash`, unique=True) using a SEPARATE key (BLIND_INDEX_KEY) from
   the Fernet encryption key (ENCRYPTION_KEY) — see DECISIONS.md.
7. Passwords are hashed with Argon2. Never bcrypt, never plain text.
8. All database queries go through Django ORM. No raw SQL anywhere.
9. All background tasks use @shared_task decorator, not @app.task.
10. Every state-changing action writes a row to the shared core.AuditLog
    table (replaces the pattern of one audit table per app).
11. Every API request is logged by middleware to core.ApiRequestLog.
    Since 06 December 2026 a request body is stored ONLY for a request that failed (status >= 400): redacted by key name,
    then shortened (`core.observability.shorten_for_log`: strings cut to 200 characters, lists to 20 items, nesting beyond 4
    levels dropped, the whole body at most 4,000 characters), and emptied by the daily Celery task
    `core.tasks.scrub_old_request_bodies` after `REQUEST_BODY_RETENTION_DAYS` (30). A successful request stores no body.
    A view that can start a model call carries `@no_request_body_log` (above `@api_view`): its request body is never stored,
    whatever the status; `core/tests/test_ai_view_logging.py` fails the build when an AI view lacks it. `User.anonymize()`
    empties the bodies of the person's rows. Response bodies are only logged when status_code >= 500 (shortened the same
    way). The rows themselves are not deleted by any of this.
12. Rate limiting is applied at three tiers:
    - Strict: auth endpoints (login, register, OTP)
    - Moderate: data-mutation endpoints
    - Generous: read-only endpoints
    Implemented via explicit Django-cache checks inside each view, not
    DRF's scoped-throttle mechanism (declaring throttle rates without
    attaching throttle_scope to a view does nothing — confirmed as dead
    config in v1 and not carried forward).
13. UUIDs as primary keys for all models (not auto-increment integers).
    This prevents enumeration attacks on a financial application.
14. CSRF protection is mandatory because auth uses httpOnly cookies.
15. Input validation uses DRF serializers with explicit field definitions.
    Never trust client-side validation alone.

### Custom Email (SMTP) Rules

Every email sent TO A CLIENT byt the LanceraOS user goes through this decision chain:
  1. Does this user have custom SMTP configured and verified? 
     YES → send via their SMTP server
     NO  → send via Resend HTTP API from noreply@lanceraos.com

2. Client-facing emails that use custom SMTP when configured:
   - Invoice delivery
   - Invoice reminders
   - Payment receipts
   - Proposal delivery
   - Contract delivery
   - Client portal PIN
   - Client messages

3. Emails that ALWAYS come from lanceraos.com regardless of custom SMTP:
   - User registration / email verification
   - Password reset
   - 2FA OTP codes
   - Security alerts (new login, password changed etc)
   - Subscription notifications
   These are platform security emails. They must never come from
   a user-controlled address.

4. If custom SMTP fails (wrong credentials, server down, timeout):
   - Immediately fall back and resend via Resend HTTP API
   - Send an in-app notification to the user:
     "Your email to [client] was sent from noreply@lanceraos.com
      because your custom email failed. Check your SMTP settings."
   - Log the failure with: user_id, smtp_host, error_message,
     fallback_used=True, timestamp
   - Do NOT tell the client the email came from a fallback

5. Custom SMTP credentials storage:
   - Host, port, username stored as plain text in user_profile
   - Password encrypted with Fernet before saving
   - Password never returned in any API response
   - Password only decrypted inside the email sending utility,
     never in views or serializers

6. SMTP settings the user configures:
   - SMTP host (e.g. smtp.gmail.com)
   - SMTP port (587 recommended, 465 also supported)
   - Username (usually their email address)
   - Password (app password for Gmail, regular password for others)
   - From name (e.g. "Ali Amir - Web Developer")
   - From email (e.g. ali@mybusiness.com)

7. Before saving SMTP settings, always send a test email to the
   user's own registered email address to verify credentials work.
   If the test fails, reject the settings with a clear error message.

### Observability Rules

Every operation that crosses a service boundary gets a request_id.
This is how you investigate "why didn't this happened?"

1. Every incoming HTTP request gets a UUID assigned by middleware
   (core.middleware.RequestLoggingMiddleware). This request_id is:
   - Added to every log line for that request
   - Passed to every Celery task spawned by that request
   - Returned in the response header as X-Request-ID
   - Stored in core.ApiRequestLog (request body only for a failed request, shortened, never for an AI view; rule 11)

2. Every Celery task logs:
   - task_id (Celery's own ID)
   - request_id (from the HTTP request that spawned it)
   - started_at, completed_at
   - success or failure with error detail

3. Every email sent logs:
   - request_id
   - recipient email
   - subject
   - sent_via (resend or custom_smtp)
   - smtp_host (if custom)
   - provider_message_id (Resend's ID if used)
   - status (sent / failed / fallback_used)
   - timestamp

4. Every PDF generated logs:
   - request_id
   - document_type (invoice / contract / statement / certificate / pnl / tax_summary)
   - generated_at
   - duration_ms
   - success or error
   Generating a report PDF also writes one core.AuditLog row where the report is a document the person may hand to
   someone else: `income_statement_generated` and `tax_summary_generated` (ids, dates and booleans only, never an amount,
   a name, a CNIC or an NTN).

5. When investigating a support issue:
   - Find the request_id from core.ApiRequestLog by user + timestamp
   - Search all logs for that request_id
   - You get a complete timeline: HTTP request → task queued →
     PDF generated → email attempted → fallback or success

### Frontend rules
1. All styling uses inline style={{}} objects with CSS custom
   properties (variables). Never Tailwind utility classes in JSX.
   Never separate CSS files per component. ONE documented exception: the landing page's `pages/landing/landing.css`.
2. All CSS tokens (colors, spacing, fonts, transitions) live in
   src/styles/theme.css as CSS custom properties on :root.
3. API calls go through a shared Axios instance in src/lib/api.js
   that automatically attaches cookies (withCredentials: true) and
   handles silent token refresh on 401 responses via the httpOnly
   refresh cookie. Never handles raw access/refresh token strings —
   those never appear in JS-visible storage or in any response body.
   Only a 401/403 from the server means "logged out" (one shared rule:
   src/lib/authErrors.js, classifyAuthError). A network error, timeout,
   408, 429 or 5xx — including from the refresh call itself — never logs
   a user out or clears local auth; it just rejects that request. The
   refresh POST is not auto-retried on a network error (a lost response
   could mean the server already rotated the token). Refresh is
   coordinated across tabs (src/lib/refreshCoordinator.js: a Web Lock
   plus a non-secret localStorage timestamp) so two tabs never rotate the
   same refresh cookie at once. Public pages that need no CSRF and no
   refresh (the client's proposal page, /proposal/:token) use the bare
   `publicApi` export from the same file instead: no request interceptor and
   no 401 handler, so they can never trigger the /auth/csrf/ prefetch or a
   forced logout. Safe requests (GET/HEAD only) are retried twice, after
   about 300 ms then 900 ms, when the connection itself fails or the tunnel
   answers 502/503/504 (src/lib/retryPolicy.js; applies to `api` and
   `publicApi`; `{ retry: false }` opts out); never a timeout, a cancel, or
   any POST/PUT/PATCH/DELETE. A failed /auth/csrf/ prefetch is retried the
   same way and is never cached, so the next write tries again. A CSRF 403
   on the refresh call (isCsrfFailure) re-fetches the CSRF cookie and
   retries the refresh once, and never logs a user out.
4. Auth state (user object, loading, isAuthenticated, initError) lives in
   src/store/authStore.js using Zustand. initialize() retries /auth/me/
   (3 attempts, 8s each) and only treats 401/403 as logged out; if the
   server cannot be reached it sets initError: 'network' (nothing is
   cleared) and PrivateRoute shows a "Can't reach LanceraOS" screen with
   Try again, not a redirect to /login.
5. The AppShell layout component (src/components/AppShell.jsx)
   owns the sidebar, header, and main content frame. Page components
   render inside it via App.jsx passing them as children. Page components
   never define their own layout frame.
   CURRENT STATE: AppShell.jsx is now the full, v1-faithful
   implementation — collapsible sidebar with the liquid-glass nav pill,
   every nav item pointing at a real route and carrying its own icon (a
   sidebar item without a route is not allowed, and no two items share an
   icon — both enforced by AppShell.nav.test.jsx, Prompt 27; the unbuilt
   Skill Analyzer item was removed), a real notification bell/panel backed by
   core/notifications.py (GET/POST /api/notifications/...) with a real
   WebSocket push (core/consumers.py's NotificationConsumer) — the badge
   is fetched immediately on mount, updated live, and stays in sync
   across multiple open tabs (see DECISIONS.md's 16 August 2026 entry),
   profile popup (Profile/Settings/Help/Sign out), theme toggle.
   Shell colors (header/sidebar/nav/popup) follow the light/dark theme
   toggle — see DESIGN.md Section 2.8 for the single source of truth.
6. JWT tokens are stored in httpOnly cookies, never localStorage.
7. WebSocket connection is managed by a shared hook
   src/hooks/useWebSocket.js. Never open WebSocket connections
   directly inside page components.
8. Tooltips: put `data-tooltip="Text"` on an element and nothing else. ONE
   delegated controller (src/hooks/useAppTooltip.js, installed once in
   src/main.jsx — `installTooltipController()`) owns the single shared
   `.app-tooltip` div: it shows after a 500ms mouse/pen hover or on keyboard
   focus (`:focus-visible` only — programmatic focus never shows one), NEVER on
   touch, and dismisses on click, any key (Escape included), scroll, wheel,
   resize, orientation change, route change, tab hide, window blur, the
   pointer leaving, or the target being removed from the DOM (a
   MutationObserver, active only while one is visible). Never bind tooltip
   listeners per element and never call a "bind tooltips" function after a
   render (the old `initTooltipBindings()`, removed 03 October 2026, scanned the
   whole document on every render and could not see targets that unmounted).
   A tooltip is a mouse/keyboard convenience for icon-only controls, never the
   only home of information — essential text is visible text, and an
   icon-only control also gets an `aria-label`. The collapsed sidebar rail is
   the one separate mechanism: pure CSS, keyed off `data-tip`, gated to
   `(hover: hover) and (pointer: fine)` + `:focus-visible`; its items must not
   also carry `data-tooltip` (they used to, which showed two tooltips at once).
   Hover effects: JS-driven ones use `hoverProps` (src/lib/hoverProps.js, pointer
   events, touch ignored), never `onMouseEnter`/`onMouseLeave`; CSS `:hover` on a
   tappable control sits inside `@media (hover: hover)` — a touch tap leaves
   `:hover`/`mouseenter` state stuck otherwise. See DECISIONS.md, 03 October 2026.

9. Status text colours (`--status-*-text`) differ by theme ON PURPOSE (26 December 2026, FIX-2): darker steps on the light theme so small words reach 4.5 to 1,
   the original values on dark; the fills (`--status-*`, `-bg`) are shared. Pinned by `src/styles/__tests__/statusContrast.test.js`, measured by
   `scripts/themeContrast.mjs`. Never a status hex used as text; see DESIGN.md Section 2.5.
10. The saved-clients pickers (invoice form, proposal and contract pages) share `hooks/useClientPicker.js` and `components/ClientPickerList.jsx`: a line for
   "No matching clients", a failed search and "more than eight", and the combobox keyboard and ARIA behaviour (DESIGN.md Section 2.6). The client portal's invoice list
   shows what is still owed, with "of <total>", only for an active part-paid invoice (`listAmount` in `ClientPortal.jsx`).
11. Date-like inputs (`date`, `time`, `month`, `datetime-local`) share ONE rule in `theme.css` (no native appearance, `min-width: 0`, `max-width: 100%`, a text field's height) and sit only in grid tracks `minmax(0, 1fr)` and flex cells with `min-width: 0` (FIX-3, 27 December 2026; DESIGN.md "Phones").
12. Every fixed dialog frame uses `.fos-modal-overlay` + `.fos-modal-card` (or `.fos-panel`): `max-height: calc(100vh - 32px)` then `calc(100dvh - 32px)`, scrolls inside itself, never sideways, `overscroll-behavior: contain`; never a `vh` height on a card. A source-scan test fails when a new frame lacks them.
13. A dialog frame calls `hooks/useBodyScrollLock.js` while mounted (reference-counted `overflow: hidden` on html, body and AppShell's `[data-scroll-lock-target]`).
14. On touch devices and phone widths every input, select and textarea is 16px (one media block in `theme.css`, `.fos-font-keep` opts out a larger field); the viewport meta tag never gets `maximum-scale` or `user-scalable`. `frontend/scripts/phoneLayoutAudit.mjs` checks the phone layouts (honest limit: it cannot draw iOS Safari's own date control).

### Database Design Rules

Before writing any Django model, answer these 6 questions for every table:

1. MUTABLE?
   Can existing records be updated, or are they append-only?
   Financial records (payments, invoices) should be append-only
   where possible. Use status fields and new records instead of
   editing existing ones.

2. SOFT DELETED?
   When a user "deletes" this record, do we actually delete it
   or just hide it? Default to soft delete (deleted_at timestamp)
   for anything with financial or legal significance.
   Hard delete only for things with no business consequence.

3. AUDIT TRAIL?
   Does every change to this record need to be tracked?
   If yes, write to core.AuditLog on every create/update/delete.

4. INDEXED?
   Which fields will be used in WHERE clauses or ORDER BY?
   Those need database indexes. At minimum: user_id on every
   user-owned table, status on lifecycle tables, created_at
   on tables that are queried by date range.

5. ENCRYPTED?
   Does this field contain PII or credentials that must be
   encrypted at rest? SMTP passwords, NTN numbers, and any
   field that would cause legal or financial harm if the
   database were breached. If the field also needs a uniqueness
   constraint, add a separate HMAC blind-index column rather than
   trying to enforce uniqueness on the encrypted value directly
   (Fernet's randomized IV makes that impossible).

6. CASCADE BEHAVIOR?
   What happens to this record when a related record is deleted?
   PROTECT (block deletion) for financial records.
   SET_NULL for optional relationships.
   CASCADE only when child records have no independent meaning.

### Security baseline (applies to every module)
- SQL injection: ORM parameterised queries only, no raw SQL
- XSS: React JSX escaping handles output; never use
  dangerouslySetInnerHTML with user content
- CSRF: CSRF tokens on all state-changing requests
- Secrets: all API keys and credentials in environment variables,
  never hardcoded, never committed to git
- Slow patterns (ReDoS): every regular expression that runs on text a user or a model controls is
  linear-time (STANDARDS.md "Regular expressions"; `core/tests/test_regex_linear.py` sweeps every one
  in `apps/` and `core/`; DECISIONS.md, 05 December 2026)
- Auth: every protected endpoint requires @permission_classes([IsAuthenticated])
- HTTPS: enforced in production; Secure flag on all cookies

---

### Architecture Decision Rule

All decisions in this document are current best decisions,
not permanent commitments. When a better approach is found:
- Update CLAUDE.md
- Add an entry to DECISIONS.md explaining what changed and why
- Never silently change the architecture without recording the reason

## 4. Project Structure

lanceraos/                          <- Django project root
├── config/
│   ├── settings.py                 <- Django settings
│   ├── urls.py                     <- Root URL configuration
│   ├── celery.py                   <- Celery configuration
│   ├── asgi.py                     <- ASGI config (Daphne + Channels)
│   └── wsgi.py                     <- WSGI fallback entrypoint
├── core/
│   ├── ai_guarded.py      ← run_guarded: the ONE guarded run (check, one corrective retry, deadline, choose the better
│   │                         reply) every retrying AI feature uses; imports nothing from apps/ (05 December 2026)
│   ├── ai_guards.py       ← pure number checks over AI text (digits and spelled numbers), standard library only
│   ├── ai.py              ← The ONLY module that talks to Groq: call_groq (hard time budget, typed
│   │                         AiError reasons), run_ai_task (the one function features call — kill
│   │                         switch, can_use_ai plan seam, per-user hourly limit, AiCallLog row,
│   │                         always returns an AiResult), parse_json_object. No feature uses it
│   │                         yet — 02 November 2026, see DECISIONS.md
│   ├── email.py            ← Resend HTTP API sender (send_email)
│   ├── email_html.py        ← html_wrapper + one_line: the branded email wrapper and the one-line subject helper
│   │                         (promoted out of apps/proposals/emails.py, Prompt 22, so Contracts has no second copy)
│   ├── public_http.py        ← no_store (Cache-Control: no-store on every response) + safe_ip (a validated client IP or
│   │                         None) for no-login public pages (promoted out of apps/proposals/views_public.py, Prompt 22)
│   ├── encryption.py        ← Fernet + HMAC blind-index helpers
│   ├── health.py              ← GET /api/health/ platform probe (no auth, no throttle, no
│   │                            ApiRequestLog row) — 31 October 2026, see DEPLOYMENT.md
│   ├── events.py             ← Minimal on()/emit() event registry — apps.clients is its first
│   │                            real consumer; apps.users deliberately not retrofitted (see
│   │                            DECISIONS.md, 08 August 2026)
│   ├── money.py               ← Immutable Money value object (USD-anchored currency conversion)
│   ├── middleware.py        ← Request ID injection + API request logging
│   ├── models.py            ← AuditLog, ApiRequestLog, NotificationRead, AiCallLog (sizes only, never content)
│   ├── tasks.py             ← scrub_old_request_bodies (daily; empties request/response bodies past retention, keeps the rows)
│   ├── request_log_retention.py ← the ONE implementation behind that task and `manage.py scrub_request_bodies [--dry-run]`
│   ├── management/commands/check_ai_models.py ← verifies the configured Groq models still work
│   │                         (apps/proposals/management/commands/: evaluate_proposal_ai — dry-run-by-default AI
│   │                         evaluation, see AI_EVALUATION.md; export_proposal_send_cases — regenerates the
│   │                         frontend send pre-flight fixture from the real backend rule)
│   ├── observability.py     ← Logging/request-metadata helpers used by all modules
│   ├── ratelimit.py         ← rate_limited(): the one atomic fixed-window limiter (promoted from
│   │                         apps/proposals/ratelimit.py, 07 November 2026, so apps.payments can use it)
│   ├── parsers.py            ← SafeJSONParser: a too deeply nested JSON body is a 400, not a 500 (default parser, 06 December 2026)
│   └── permissions.py       ← Shared DRF permission classes [not yet built]
├── apps/
│   ├── users/                      <- Auth, profile, settings — BUILT (owner_probe.py, Prompt 22: request_is_owner, "is the
│   │                                  person looking at this public page its owner?", shared by Proposals and Contracts)
│   ├── admin_panel/                <- Admin panel backend (admin.lanceraos.com's API) — BUILT.
│   │   │                              Separate session/cookie/auth-class stack from apps.users —
│   │   │                              see Section 5, Module 1's admin-panel subsection.
│   │   ├── models.py                <- AdminSession (own table, own concurrency cap)
│   │   ├── authentication.py         <- AdminCookieJWTAuthentication (requires admin_sid claim)
│   │   ├── permissions.py             <- IsSuperAdmin (gates grant/revoke admin access)
│   │   ├── cookies.py                  <- Admin-only cookie names, distinct from apps.users.cookies
│   │   ├── token_service.py             <- Mints AdminSession + admin JWT pair
│   │   ├── constants.py                  <- ADMIN_EMAIL_DOMAIN
│   │   ├── views.py                       <- Login (mandatory 2FA) / logout / refresh / me
│   │   ├── views_users.py                  <- Search/detail/sessions/suspend/reactivate/grant/revoke
│   │   ├── views_audit.py                   <- Audit log viewer (filterable)
│   │   └── views_deletion.py                 <- Deletion-queue management
│   ├── invoices/                   <- BUILT (kpis.py, 04 Nov 2026: the Outstanding/Overdue/Collected/month-over-month
│   │                                  maths, shared by invoice_summary and the Dashboard): models.py (9 tables — Invoice/InvoiceItem/
│   │                                  InvoicePartialPayment/InvoiceReminder/InvoiceViewEvent/
│   │                                  InvoiceComment/PaymentClaim/InvoicePreset/
│   │                                  InvoicePresetItem; InvoiceDesign was removed 12 September 2026) + serializers.py/views.py/urls.py
│   │                                  (CRUD + lifecycle endpoints, incl. real GET .../pdf/ —
│   │                                  only /send/ excluded, see Module 2) + pdf_generator.py
│   │                                  (WeasyPrint render pipeline) + the LanceraOS Template
│   │                                  Builder — design_schema.py/design_renderer.py/
│   │                                  design_templates.py/design_canvas.py (the live, production
│   │                                  design_data contract/canonical renderer/builtin seeds/canvas
│   │                                  adapter) + views_design_editor.py (editor support endpoints)
│   │                                  + design_migration.py (legacy->production converter) +
│   │                                  legacy_design_schema.py/legacy_design_renderer.py/
│   │                                  design_seeds.py (the retired zone_1/zone_2 system, kept
│   │                                  read-only for pre-existing data — see Module 2's own Template
│   │                                  Builder section and DECISIONS.md's 29 August 2026 production
│   │                                  cutover entry) +
│   │                                  ai_design.py (Step 9 — classify-only AI design seeding via
│   │                                  core.ai.call_groq) + signature_tool.py (Step 9 — classical
│   │                                  Pillow background removal, not AI) +
│   │                                  report_pdf.py/views_reports.py/templates/invoices/reports/ (08 Nov 2026,
│   │                                  Prompt 16 — the two money-report PDFs, the P&L and the Statement of Income,
│   │                                  registered at /api/payments/... in config/urls.py because WeasyPrint and the
│   │                                  fonts live here and apps.payments may not import this app).
│   ├── clients/                    <- Client CRM — BUILT. Client/ClientNote/ClientTag,
│   │                                  scoring.py (reliability-score formula, pure/testable
│   │                                  independent of Invoice — see DECISIONS.md)
│   ├── payments/                   <- BUILT so far: ExchangeRateSnapshot + daily fetch task (the
│   │                                  currency-conversion anchor) AND the income ledger (07 Nov 2026,
│   │                                  "Payments core"): Payment model, rates.py (nearest-snapshot rate +
│   │                                  trust label), services.py (create/update/delete rules), ledger.py
│   │                                  (shared income maths, summary), selectors.py, serializers.py, views.py
│   │                                  (list/CRUD/summary), validators.py (validate_currency_code, promoted
│   │                                  here). The BOTTOM of the dependency tree: imports only core.* and
│   │                                  itself. Linking a payment to an invoice lives in apps/invoices/
│   │                                  views_payment_link.py. Payments PAGE built, 08 Nov 2026 (frontend only,
│   │                                  plus one read-only view: GET /api/payments/currencies/, the distinct
│   │                                  currencies in the user's own payments). The payment IMPORT ENGINE is built
│   │                                  (08 Nov 2026, Prompt 12, backend) and its import SCREENS are built (08 Nov 2026,
│   │                                  Prompt 13, frontend only — see PaymentImport* below): importing/ (errors, reader,
│   │                                  parsing, mapping, classify, plan, commit — Wise preset + column-mapping engine
│   │                                  for Payoneer/custom CSVs, duplicate detection, stateless preview/commit, undo),
│   │                                  views_import.py, rates.RateResolver, PaymentImportBatch, sample_exports/ (synthetic
│   │                                  CSVs). The EXPENSE ledger (the money-out mirror of Payment) is built, backend only
│   │                                  (08 Nov 2026, Prompt 14): Expense model, constants.EXPENSE_CATEGORY_CHOICES (12 fixed
│   │                                  categories), expense_services.py, expense_ledger.py (summary + duplicate notice),
│   │                                  expense_serializers.py, views_expenses.py, expense_urls.py (mounted at /api/expenses/),
│   │                                  and rollup.py — the ONE rollup engine both summaries run on (promoted out of
│   │                                  ledger.py; the income output is pinned byte for byte by a golden master);
│   │                                  http.py now also holds the shared bad_request / parse_date_param / parse_paging.
│   │                                  The Expenses PAGE is built (08 Nov 2026, Prompt 15, frontend only — see the frontend
│   │                                  tree: pages/Expenses.jsx, Expense*.jsx). Expense receipts, recurring/imported expenses,
│   │                                  The REPORTS backend is built (08 Nov 2026, Prompt 16): rollup.summarize_range (one period,
│   │                                  one or more target currencies), report.py (pnl, income_statement, validate_range),
│   │                                  views_reports.py (the two JSON endpoints), ledger.income_rows / expense_ledger.expense_rows,
│   │                                  http.parse_range_params, and ONE rounding rule in rollup.convert_row. The /pnl and
│   │                                  /income-certificate PAGES are built (09 Nov 2026, Prompt 17, frontend only: pages/ProfitAndLoss.jsx,
│   │                                  pages/IncomeStatement.jsx). Tax figures, period comparison, export, receipts, recurring
│   │                                  expenses and exchange-rate alerts are NOT YET BUILT.
│   ├── tax/                        <- FBR tax — BUILT, backend only, 10 November 2026 (Prompt 20). No models, no migration, no environment
│   │                                  variable, no Celery: law.py (EVERY rate, band, date, source and fact sentence, with LAST_VERIFIED; the twin of
│   │                                  TAX_LAW.md), calc.py (pure slab maths + the per-payment deduction, one rounding rule), domain.py, facts.py (the
│   │                                  ONLY module that reads the database), copy.py (pure: every sentence), service.py (assembles the payloads and
│   │                                  parses tax_year), views.py/urls.py (GET /api/tax/overview/, GET /api/tax/law/, POST /api/tax/calculator/). The
│   │                                  summary PDF is apps/invoices/tax_pdf.py + views_tax_pdf.py + templates/invoices/reports/tax_summary.html
│   │                                  (GET /api/tax/summary/pdf/). Sits ABOVE apps.payments; imports only core.* and apps.payments non-view modules;
│   │                                  nothing imports it except config/urls.py and those two PDF modules (AST-tested). The Tax PAGE is built (10 November 2026, Prompt 21,
│   │                                  frontend only apart from ONE backend sentence, overview note 3: see the frontend tree, pages/Tax.jsx).
│   ├── health/                     <- Financial health score — BUILT: backend 09 November 2026 (Prompt 18), the /health page and the Dashboard
│   │                                  widget 09 November 2026 (Prompt 19, frontend only). No models, no migration, no
│   │                                  environment variable: constants.py (every number, named), domain.py (Facts/AreaResult/Overall/Action),
│   │                                  facts.py (the ONLY module that reads the database), scoring.py + tips.py + copy.py (pure: no Django, no
│   │                                  apps.*), service.py (assembles the payload), views.py/urls.py (GET /api/health/score/, /api/health/mini/).
│   │                                  Sits ABOVE apps.payments: imports only core.* and apps.payments non-view modules; NO app imports it
│   │                                  (AST-tested). The page, the radar chart and the widget are in frontend/ (pages/HealthScore.jsx, Health*.jsx,
│   │                                  DashboardHealthCard.jsx).
│   ├── help/                       <- Help / AI assistant — BUILT, backend only, 11 November 2026 (Prompt 24). No models, no migration: guides/ (48
│   │                                  hand-written guides as validated Python data, 12 topic modules + the p/steps/note/link builders), library.py (LIBRARY,
│   │                                  LIBRARY_VERSION, problems()), links.py (LINK_TARGETS), search.py (BM25, stemmer, synonyms, the gate), prompts.py,
│   │                                  answers.py (parser, guard, blocks), service.py (answer_question), text.py (normalise/redact), views.py/urls.py (5
│   │                                  endpoints), checks.py (system check), eval_cases.py/evaluation.py, management/commands/ (check_help_library,
│   │                                  evaluate_help_retrieval, evaluate_help_assistant, export_help_fixtures). Imports only stdlib, Django, DRF and core.*;
│   │                                  NO app imports it (AST-tested). Prompt 25 (11 Nov 2026): short-query search (a title rule in search.py, keyword
│   │                                  and synonym fixes, three guide mistakes fixed, the short evaluation sets in eval_cases.py) and `answers_enabled` on
│   │                                  the guide index. The page is built (Prompt 26, 13 Nov 2026: frontend only, see the frontend tree and Module 10).
│   ├── dashboard/                  <- Dashboard — BUILT (04 November 2026). No models, no migration:
│   │                                  services.py (one builder per section), views.py (GET
│   │                                  /api/dashboard/summary/, per-section isolation), urls.py.
│   │                                  AI insights card (06 Nov 2026): prompts.py, insight_facts.py (the four facts),
│   │                                  insights.py (parser, number guard, cache, generate_insight_texts), GET
│   │                                  /api/dashboard/insights/, evaluation.py + evaluate_dashboard_insights command.
│   │                                  Sits at the TOP of the dependency tree: imports models and
│   │                                  shared helpers (apps.invoices.kpis, core.*) from other apps;
│   │                                  NO other app may import it (AST-tested).
│   ├── proposals/                  <- Proposals + AI writer (guard.py: the pure rules over AI proposal text, run by
│   │                                  production and by evaluation/ alike, 05 December 2026; polish.py: the rewrite suggestion
│   │                                  and the follow-up message, checked by the pure polish_guard.py; the follow-up ON by default, the rewrite OFF)
│   ├── contracts/                  <- Contracts + digital signing — BUILT (backend 10 November 2026, Prompt 22; pages and four backend follow-ups Prompt 23: send-check, the 600/hour PATCH limit, the per-status PDF note, management/commands/export_contract_fixtures.py): models.py (one
│   │                                  table, Contract), clauses.py (the five templates as data, CLAUSE_LIBRARY_VERSION), integrity.py (the
│   │                                  SHA-256 fingerprint: pure), services.py (create from a template or an accepted proposal, text
│   │                                  normalisation, send_problem, numbering), copy.py (every shared sentence + the banned-word lists),
│   │                                  serializers.py (the public payload is an ALLOWLIST), views.py (owner API), views_public.py (token
│   │                                  page: read, sign, decline), notifications.py (audit + bell), emails.py (four emails), tasks.py
│   │                                  (send_signed_copies). The two PDF routes are apps/invoices/contract_pdf.py + views_contract_pdf.py
│   │                                  + templates/invoices/contracts/ (registered in config/urls.py BEFORE the apps.contracts include).
│   │                                  Imports only core.*, apps.users, apps.clients, apps.proposals (models), apps.invoices (models).
│   └── subscriptions/              <- Free/Pro plans and enforcement
├── frontend/                       <- React application (the main, freelancer-facing app)
│   ├── src/
│   │   ├── App.jsx                 <- Routing root (BrowserRouter + all routes). `/` is components/RootRoute.jsx: the public
│   │   │                              LANDING PAGE for a signed-out visitor, a redirect to /dashboard for a signed-in person
│   │   │                              (12 December 2026). The unknown-address route goes to `/`.
│   │   ├── pages/landing/          <- The landing page (lazy chunk, outside AppShell): LandingPage.jsx, sections/ (static markup),
│   │   │                              hooks/ (the original page's scripts), landing.css (the ONE page with its own stylesheet),
│   │   │                              heroDashboard.js (the dashboard picture: the one place to change it), heroPhone.js (the phone picture),
│   │   │                              heroModuleIcons.jsx (the five module icons, shared by both hero lists), assets/ (incl. dashboard-mobile.png), fonts/.
│   │   │                              At 720px and below the hero shows a tilted phone and the five modules, not the desktop picture
│   │   │                              (DESIGN.md Section 15, "Phone hero").
│   │   │                              RULE: the landing's copy is final. Never edit its text; never add university, demo or
│   │   │                              "made by" wording, the maker's name, or pricing. DESIGN.md Section 15.
│   │   ├── components/
│   │   │   ├── AppShell.jsx        <- Layout: header, nav, frame — full, v1-faithful
│   │   │   │                          implementation, see rule 5
│   │   │   ├── PrivateRoute.jsx    <- Redirects to /login if not authenticated
│   │   │   ├── ClientTable.jsx     <- Desktop client list table (Clients.jsx); mirrors InvoiceTable.jsx
│   │   │   ├── DashboardCard.jsx, DashboardKpiStrip.jsx, DashboardIncomeChart.jsx, DashboardAttentionCard.jsx,
│   │   │   │   DashboardComingUpCard.jsx, DashboardRatesRow.jsx, DashboardHealthCard.jsx, DashboardInsightsCard.jsx, DashboardUnavailable.jsx
│   │   │   │                          <- Dashboard surfaces (pages/Dashboard.jsx + pages/dashboardHelpers.js — the /dashboard
│   │   │   │                             landing page, redesigned 26 December 2026, Prompt DASH-1: SIX surfaces plus a closed "Exchange rates"
│   │   │   │                             <details> row; all wording, links, the headline sentence and greeting rules live in the helpers)
│   │   │   ├── ProposalTable.jsx, ProposalStatusBadge.jsx, ProposalClientFields.jsx, ProposalFields.jsx,
│   │   │   │   ProposalItemsEditor.jsx, ProposalScopeEditor.jsx, ProposalScoreCard.jsx, ProposalTipsCard.jsx,
│   │   │   │   ProposalSaveIndicator.jsx, ProposalColumns.jsx, ProposalReadOnlyView.jsx
│   │   │   │                          <- Proposals frontend part A (flat, `Proposal` prefix, like InvoiceTable/ClientTable)
│   │   │   ├── ProposalDialog.jsx, ProposalHeader.jsx, ProposalBanners.jsx, ProposalSentPage.jsx,
│   │   │   │   SendProposalDialog.jsx, WithdrawProposalDialog.jsx, ConvertProposalDialog.jsx,
│   │   │   │   ProposalTimeline.jsx, ProposalLinkCard.jsx, ProposalAnswerCard.jsx,
│   │   │   │   ProposalDocument.jsx, ProposalPreviewModal.jsx
│   │   │   │                          <- Proposals frontend part B (send, sent view, the document the client reads, preview)
│   │   │   ├── PaymentsKpiStrip.jsx, PaymentsIncomeChart.jsx, PaymentsSourceCard.jsx, PaymentTable.jsx (+ PaymentCard,
│   │   │   │   LinkBadge, SourceBadge, RateInfo), PaymentDialog.jsx, PaymentFormModal.jsx, PaymentDetailPanel.jsx,
│   │   │   │   PaymentLinkModal.jsx, InvoiceLinkPaymentForm.jsx
│   │   │   ├── PaymentImportDialog.jsx, PaymentImportFileStep.jsx, PaymentImportHistory.jsx, PaymentImportColumns.jsx,
│   │   │   │   PaymentImportReview.jsx, PaymentImportDone.jsx
│   │   │   │                          <- The payment IMPORT dialog (08 Nov 2026, Prompt 13): choose file + source with "Past imports"
│   │   │   │                             and Undo, check columns (only when needed), review every row, done. A wide PaymentDialog
│   │   │   │                             rendered through a portal to <body> (it must sit above the sidebar/header), full-screen
│   │   │   │                             at <= 768 px. All flow logic is in hooks/usePaymentImport.js; pure logic in
│   │   │   │                             pages/paymentImportHelpers.js; network in pages/paymentImportApi.js
│   │   │   │                          <- The Payments page (08 Nov 2026): KPI strip, 12-month chart, by-source card, list table/cards,
│   │   │   │                             the feature-local dialog frame, add/edit dialog (with the after-saving duplicate step), the
│   │   │   │                             slide-in panel for one payment, "link to invoice", and the third choice of the invoice's
│   │   │   │                             Add Payment popup ("Use a Payment I Already Recorded"; rendered inside InvoiceDetailPanel's own ModalShell)
│   │   │   ├── ExpensesKpiStrip.jsx, ExpensesSpendingChart.jsx, ExpensesCategoryCard.jsx, ExpenseTable.jsx (+ ExpenseCard,
│   │   │   │   CategoryBadge), ExpenseFormModal.jsx, ExpenseDeleteDialog.jsx
│   │   │   │                          <- The Expenses page (08 Nov 2026, Prompt 15): a deliberate mirror of the Payments page with
│   │   │   │                             Expense* twins of its components (classes prefixed `exp-`), NO side panel (a row opens the
│   │   │   │                             edit dialog; a row-actions menu holds Edit / Duplicate / Delete), neutral colours (spending
│   │   │   │                             is not a status), a required category with no default, and a visible fee double-counting
│   │   │   │                             warning. Reuses PaymentDialog, usePaymentCurrencies and paymentsHelpers unchanged
│   │   │   ├── BreakdownCard.jsx   <- The shared "one row per group with a thin bar" card (09 Nov 2026, Prompt 17): promoted when the
│   │   │   │                          by-source card (Payments), the by-category card (Expenses) and the P&L's two cards became the same
│   │   │   │                          component. PaymentsSourceCard and ExpensesCategoryCard are thin wrappers (whole units); the P&L passes
│   │   │   │                          `formatAmount={formatExact}` (exact cents)
│   │   │   ├── PeriodSelector.jsx, ReportNote.jsx, MonthlyTable.jsx, PnlKpiStrip.jsx, PnlMonthlyChart.jsx,
│   │   │   │   StatementOptions.jsx, StatementIdentityCard.jsx, StatementPreview.jsx
│   │   │   │                          <- The report pages (09 Nov 2026, Prompt 17, frontend only): one period <select> of presets + custom dates,
│   │   │   │                             the P&L's headline numbers and income-vs-expenses chart, the shared real month table (shows the SERVER's
│   │   │   │                             total row), and the Income Statement's options card, "details printed on the statement" card and preview
│   │   │   ├── TaxViewNav.jsx, TaxYearPicker.jsx, TaxEstimate.jsx, TaxKpiStrip.jsx, TaxRateCard.jsx, TaxDownloadCard.jsx, TaxNextStepsCard.jsx,
│   │   │   │   TaxCalculator.jsx, TaxCalculatorResult.jsx, TaxSources.jsx
│   │   │   │                          <- The Tax page (10 Nov 2026, Prompt 21, frontend only): a row of three real links (Estimate / Calculator / How this
│   │   │   │                             works, `?view=`), the shared tax-year pills (from GET /tax/law/), the Estimate view (three headline numbers, the
│   │   │   │                             rate, the summary PDF with an OFF-by-default "Show my NTN" box, month and currency tables, a checklist whose status
│   │   │   │                             is always a written word, what is not covered, the server's notes), the calculator (an explicit form, one request
│   │   │   │                             per press) and the sourced facts with confidence words. Every tax sentence and number is the SERVER's
│   │   │   ├── HealthScoreCard.jsx, HealthRadar.jsx, HealthTipsCard.jsx, HealthAreaCard.jsx, HealthGradeBadge.jsx, HealthWindowPicker.jsx,
│   │   │   │   DashboardHealthCard.jsx
│   │   │   │                          <- The Health Score page and the Dashboard "Financial health" widget (09 Nov 2026, Prompt 19, frontend only):
│   │   │   │                             the big score + grade word, a Recharts radar of the five areas (only with 3+ scored areas; an unscored
│   │   │   │                             area is drawn at the centre and labelled "not scored"), the ranked "Where to start" list, one card per area,
│   │   │   │                             four window pills, and the widget (own request to /health/mini/, like the Insights card)
│   │   │   ├── listTableStyles.js  <- Shared th/td/wrapper/row-hover styles for InvoiceTable + ClientTable
│   │   │   ├── PublicRoute.jsx     <- Redirects logged-in users away from Login/Register
│   │   │   ├── Card.jsx, FormField.jsx, FormSelect.jsx,
│   │   │   │   FosAlert.jsx, SaveButton.jsx  <- Shared authenticated-app primitives,
│   │   │   │   wrapping the .fos-* classes (see DESIGN.md Section 6 exception)
│   │   │   └── AuthField.jsx, AuthButton.jsx, AuthAlert.jsx,
│   │   │       AuthSelect.jsx, AuthLayout.jsx  <- Auth-page-only equivalents
│   │   │       (fixed orbit palette, never theme-responsive — see DESIGN.md)
│   │   ├── pages/                  <- One file per module page (Proposals.jsx, ProposalNew.jsx, ProposalEditor.jsx +
│   │   │                              proposalHelpers.js — routed pages /proposals, /proposals/new, /proposals/:id;
│   │   │                              ProposalPublic.jsx — the PUBLIC route /proposal/:token, no login, no AppShell;
│   │   │                              proposalLifecycle.js — pure logic: actions per status, timeline, pre-send checklist;
│   │   │                              Payments.jsx — the routed page /payments (the sidebar's Payments item) +
│   │   │                              paymentsHelpers.js — pure logic: integer-cent money, form/list/link rules, labels, error mapping;
│   │                              Expenses.jsx — the routed page /expenses (the sidebar's Expenses item) +
│   │                              expensesHelpers.js — pure logic: the 12 categories (mirrored from the server, drift-tested), form
│   │                              rules, list params, notes, error mapping;
│   │                              ProfitAndLoss.jsx — the routed page /pnl (the sidebar's "P&L" item) and IncomeStatement.jsx — the routed
│   │                              Tax.jsx — the routed page /tax (the sidebar's "Tax" item; three views chosen by `?view=`, all mounted, the inactive
│   │                              ones `hidden`; the tax year is page state shared by Estimate and Calculator) + taxHelpers.js — pure logic: views, year
│   │                              params, usable-payload tests, COUNT tests only (no money maths), the calculator input rules, every static sentence
│   │                              (drift-tested against the real server sentences; a test scans them for percent figures, dates and banned words);
│   │                              HealthScore.jsx — the routed page /health (the sidebar's "Health Score" item) + healthHelpers.js — pure logic:
│   │                              the window, usable-payload and radar-gate tests, grade tones, radar rows and label, extra steps, every static sentence
│   │                              (all figures and money sentences are the SERVER's; nothing here computes a score);
│   │                              page /income-certificate (the sidebar's "Income Statement" item) + reportsHelpers.js — pure logic: the
│   │                              period presets (calendar and July-June tax year), the server's four period sentences, request builders,
│   │                              the notes (the PDF's own sentences, drift-tested), the identity allowlist, block reasons, error mapping)
│   │   │   └── settings/           <- Settings page's 7 sections, one file each,
│   │   │       plus validators.js  <- imported by Settings.jsx as a thin shell
│   │   ├── store/
│   │   │   └── authStore.js        <- Zustand auth state
│   │   ├── lib/
│   │   │   ├── api.js              <- Shared Axios instance (+ the bare `publicApi` export for public pages)
│   │   │   ├── downloadBlob.js     <- downloadBlob(blob, name) (temporary <a download>, URL revoked after 10 s) and blobToText(blob)
│   │   │   └── hoverProps.js       <- Touch-safe props for JS-driven hover effects (replaces onMouseEnter/Leave)
│   │   ├── hooks/
│   │   │   ├── useWebSocket.js     <- Shared WebSocket hook
│   │   │   ├── useDraftAutosave.js <- The GENERIC draft autosave (Prompt 23): diff-only, 1.5 s debounce, 10 s max wait, one request in flight,
│   │   │   │                              back-off, 429 pause, 403/404 stop, `readiness()` says whether the server holds everything the person
│   │   │   │                              sees. Driven by a `spec` ({url, method, saveKeys, buildSavePayload, diffPayload, validateForm,
│   │   │   │                              fieldErrorsFromResponse, errorMessage, notDraftStatuses})
│   │   │   ├── useProposalAutosave.js <- A thin WRAPPER over useDraftAutosave (PUT /proposals/<id>/); same exports and behaviour as before
│   │   │   ├── useContractAutosave.js <- The same wrapper for contracts (PATCH /contracts/<id>/, 403 and 409 both mean "not a draft")
│   │   │   ├── useContractActions.js, useContractPdf.js, useContractSendCheck.js, usePublicContract.js <- Contracts (Prompt 23): duplicate / delete /
│   │   │   │                              copy link / owner PDF; a blob PDF download that takes its Axios instance as an argument; the Send dialog's
│   │   │   │                              server checklist; and EVERYTHING the client's signing page asks of the server (only publicApi, one request
│   │   │   │                              per answer, an unknown outcome is settled by READING the contract, never by resending)
│   │   │   ├── useProposalActions.js, useFocusTrap.js, useFlashMessage.js, usePublicPageMeta.js  <- Proposals part B
│   │   │   ├── usePaymentImport.js, usePaymentImportBatches.js <- The import dialog's flow (stateless server: the File is kept in the
│   │   │   │                              browser and re-sent on commit; request-id guard, unmount guard, commit double-click lock;
│   │   │   │                              a 409 re-checks once) and its "Past imports" list with inline Undo
│   │   │   ├── useTaxCalculator.js <- The Tax calculator's request (POST /tax/calculator/): a ref lock (a double press is ignored), a request-id guard,
│   │   │   │                              clear() for a year change, a failure keeps nothing of the old result, no retry loop
│   │   │   ├── useReportData.js, useReportDownload.js, useStatementProfile.js <- The report pages' hooks (09 Nov 2026, Prompt 17): load one
│   │   │   │                              report (request-id guard, no retry loop), download a PDF as a BLOB request (error body read as text,
│   │   │   │                              one at a time), and read /auth/profile/ keeping only the printed identity + two booleans (the CNIC and
│   │   │   │                              NTN digits are discarded in the same function). useReportData also loads the Health Score page and the
│   │   │   │                              Dashboard widget (an optional `errorMessage` says "your health score" in the 429 sentence)
│   │   │   ├── usePaymentCurrencies.js <- The add/edit dialog's currency codes: GET /invoices/exchange-rate/ once per page visit, USD always, fallback to the common four
│   │   │   └── useAppTooltip.js    <- The one delegated tooltip controller (installTooltipController, called once in main.jsx)
│   │   ├── test-fixtures/payments/ <- TRACKED test data generated from the real Payments views (list, summary, candidates,
│   │   │                              duplicates, currencies, detail, the import previews/commit/batches, an imported payment);
│   │   │                              README.md says how
│   │   ├── test-fixtures/expenses/ <- TRACKED test data generated from the real Expenses views (list, summary, empty summary,
│   │   │                              create-with-duplicates, currencies, and the category list that the drift test reads);
│   │   │                              README.md says how
│   │   ├── test-fixtures/tax/      <- TRACKED test data generated from the real /api/tax/overview/, /law/ and /calculator/ endpoints (10 overview
│   │                              personas, the law, 9 calculator cases, the real 400 sentences, PAYMENT_COUNTS, an index.js loader); README.md says
│   │                              how, the rows left behind (none) and the NTN/PSEB assertion
│   │   ├── pages/Help.jsx + helpHelpers.js, components/Help*.jsx (HelpCard, HelpBlocks, HelpSearchBox, HelpGuideLinks, HelpTopics, HelpAnswer, HelpRating,
│   │   │   HelpGuideView), hooks/useHelpAsk.js, useHelpRating.js, useDebouncedValue.js
│   │   │                          <- Help (BUILT 13 November 2026, Prompt 26, frontend only): the routed page `/help/:slug?` (ONE route, so the page stays mounted
│   │   │                             when a guide opens), opened from the profile menu's Help item (no sidebar item). helpHelpers.js is the pure logic and every
│   │   │                             static sentence (the limits are drift-tested against constants.json; a scan checks every sentence and every rendered state
│   │   │                             against the BACKEND's banned lists); the mode comes from `answers_enabled === true` and fails closed to search mode
│   │   ├── test-fixtures/help/     <- TRACKED test data generated from the real /api/help/ endpoints by `python manage.py export_help_fixtures` (27 files; the
│   │   │                              `constants` fixture carries the four limits, LIBRARY_VERSION, POPULAR_SLUGS, GUIDE_COUNT, AI_TOTAL_BUDGET_SECONDS,
│   │   │                              BANNED_PHRASES and STYLE_WORDS); README.md says how
│   │   ├── test-fixtures/health/   <- TRACKED test data generated from the real /api/health/score/ and /mini/ endpoints (12 score personas, 7 mini,
│   │   │                              the months=7 error body, an index.js loader); README.md says how, the rows left behind (none) and the NTN assertion
│   │   ├── pages/Contracts.jsx, ContractNew.jsx, ContractEditor.jsx, ContractPublic.jsx + contractCopy.js, contractHelpers.js, contractLifecycle.js
│   │   │                              <- Contracts (BUILT 10 November 2026, Prompt 23): the routed pages /contracts, /contracts/new, /contracts/:id and the
│   │   │                                 PUBLIC /contract/:token (no login, no AppShell, fixed light palette, publicApi only). contractCopy.js is every
│   │   │                                 static sentence (scanned for the words the module never uses; the sentences that mirror the server's are
│   │   │                                 drift-tested), contractHelpers.js the pure logic (limits, blanks, payload/diff/validation, signer-name check,
│   │   │                                 the document model), contractLifecycle.js the action table per status, the timeline and send-failure rules
│   │   ├── components/Contract*.jsx, SendContractDialog.jsx, WithdrawContractDialog.jsx <- ContractDocument (the ONE component the client's page, the
│   │   │                                 owner's sent view and the draft preview all render), ContractSectionsEditor (accordion cards, blanks),
│   │   │                                 ContractSentPage (+ LinkCard, Timeline, SignatureCard), ContractHeader, ContractTable, ContractStatusBadge,
│   │   │                                 ContractTemplatePicker, ContractPreviewModal. They reuse the generic Proposals primitives by import
│   │   │                                 (ProposalFields, ProposalDialog, ProposalColumns, ProposalBanners, ProposalSaveIndicator, ProposalClientFields)
│   │   ├── test-fixtures/contracts/ <- TRACKED test data generated from the REAL owner and public endpoints by `python manage.py
│   │   │                              export_contract_fixtures` (DEBUG only; one rolled-back transaction; nothing sent, nothing queued): every
│   │   │                              status, the 7 failing send checks, the public payloads, the real error bodies, the signer-name oracle; README.md
│   │   ├── test-fixtures/reports/  <- TRACKED test data generated from the real report views and PDF builders (P&L and statement
│   │   │                              samples for every state, the four period sentences, the PDF 400 bodies, the notes oracle, three
│   │   │                              profiles with invented CNIC/NTN, the purposes table); README.md says how
│   │   ├── test-fixtures/proposals/ <- TRACKED test data (the *.test.* files are gitignored): the 360-case send
│   │   │                              pre-flight oracle generated from the real backend, and the pinned lifecycle/public tables
│   │   └── styles/
│   │       └── theme.css           <- All CSS custom properties
│   └── index.html
├── admin-frontend/                 <- Admin panel's React app — a fully separate Vite project
│   │                                  from frontend/ (own package.json, own deployment target,
│   │                                  own dev server), not a route inside the main app. Mirrors
│   │                                  frontend/'s conventions (Zustand store, shared Axios
│   │                                  instance, inline-style theming) rather than sharing code
│   │                                  with it directly.
│   ├── src/
│   │   ├── App.jsx                 <- Routing root for admin.lanceraos.com
│   │   ├── components/
│   │   │   ├── AdminLayout.jsx     <- Admin shell (sidebar/header), admin_panel's AppShell analog
│   │   │   ├── AdminPrivateRoute.jsx <- Redirects to admin login if not authenticated
│   │   │   └── Brand.jsx
│   │   ├── pages/                  <- AdminLogin, AdminTwoFAVerify, AdminUserSearch,
│   │   │                              AdminUserDetail, AdminAuditLog, AdminDeletionQueue
│   │   ├── store/
│   │   │   └── adminAuthStore.js   <- Zustand auth state, separate from the main app's authStore
│   │   ├── lib/
│   │   │   └── api.js              <- Separate Axios instance, admin cookie-aware
│   │   └── styles/
│   │       └── theme.css
│   └── index.html
├── CLAUDE.md                       <- Master context file (this document)
├── DEPLOYMENT.md                   <- Owner's deploy runbook (Cloudflare/Railway/Vercel/Resend/
│                                      Google/Cloudinary), smoke tests, rollback, HSTS ladder
├── Dockerfile                      <- ONE backend image for the web/worker/beat Railway services
├── .dockerignore                   <- Keeps frontend/, secrets, backups/, archive/ out of the image
├── railway/                        <- Config-as-code, one file per Railway service
│   ├── web.json                    <- Daphne + pre-deploy `migrate` + /api/health/ healthcheck
│   ├── worker.json                 <- Celery worker (--pool=solo; prefork verified on arm64 Linux only, see Section 8c)
│   └── beat.json                   <- Celery Beat (exactly ONE instance, ever)
├── deploy/                         <- Docker Compose stack for a single small Linux machine (a free always-on
│   │                                  VM until public launch, behind a Cloudflare Tunnel; 31 October 2026 —
│   │                                  see DEPLOYMENT.md Appendix D and DECISIONS.md). Host-agnostic: runs
│   │                                  unchanged on a Mac, an arm64 VM or an x86-64 VM.
│   ├── docker-compose.yml          <- db, redis, migrate (one-shot), web, worker (solo), beat (+ named volume
│   │                                  `beatdata` at /app/beat-data holding its last-run file), cloudflared
│   │                                  (profile `tunnel`); one image; per-service mem_limit for a 2 GiB host
│   ├── env.example                 <- Template for deploy/.env (CHANGE_ME placeholders only; real file gitignored)
│   ├── make-test-env.sh            <- Writes deploy/.env.test: throwaway secrets for a separate test project
│   └── backup.sh                   <- pg_dump -Fc to ~/lanceraos-backups/, keeps newest 14, verifies the archive
├── frontend/vercel.json            <- SPA rewrite so deep links don't 404 on Vercel
├── frontend/.env.example           <- The VITE_* vars the frontend actually reads
├── .env                            <- Environment variables (never committed)
├── .env.example                    <- Template with all backend keys (local + production values)
├── requirements.txt
└── manage.py

---

## 5. Modules — What Exists and What Each Does

### Module 1 — Users (Authentication + Profile + Settings)
Status: Backend complete. Frontend complete (17 pages, 123 tests passing).
Includes the admin panel (backend + its separate admin-frontend/ app — see
its own subsection below) — the admin panel is part of this module's
"Complete" status, not separately tracked.
App: apps/users/ (+ apps/admin_panel/ for the admin panel — see below)

Handles all authentication and user account management.

Registration: 3-step wizard (name + birthdate -> email + username ->
password), submitted as a single API call after the wizard completes.
Age must be >= 18 (`MIN_AGE_YEARS` in apps/users/serializers.py, raised from 16 on
15 November 2026: 18 is the age of majority in Pakistan and a minor's contract is void;
checked at registration, in Settings > Account and at Google onboarding, where an
under-18 account is closed and anonymized). Email verification required before login.
check-availability suggests a real, available alternative username
(base+2, base+3, ... up to base+99, then a random suffix) when the
requested one is taken or reserved, not just "not available" — the
suggestion is clickable in the wizard and re-validates. Immediately
before that final submit, a confirm-your-email modal ("We'll send your
verification link to X — is this correct?") catches typos before a
wasted send; declining sends the user back to the email/username step.

Auth providers: Email/password and Google OAuth (hand-rolled — see
DECISIONS.md). Facebook sign-in was removed in Prompt 27: migration
users.0018 deleted any `facebook` rows in user_social_accounts (none
existed), and an account that had only a Facebook link is an ordinary
account recovered with "Forgot password".
Account linking: if a user registers via email then tries Google OAuth
with the same email, it auto-links to the existing account. Never
creates duplicate accounts.

JWT strategy: access token 15 minutes, refresh token 30 days (90 days
if Remember Me), stored in httpOnly cookies (never localStorage,
never returned in any JSON response body). Silent background refresh
works even when the access-token cookie has already expired. Rotation
keeps the PREVIOUS refresh token valid for 30 more seconds
(REFRESH_GRACE_SECONDS), and only POST /api/auth/token/refresh/ honours
it, under a row lock, so a lost refresh response or two simultaneous
refreshes do not log anyone out (see DECISIONS.md, 13 November 2026).
Maximum 3 concurrent sessions per account, tracked via a first-class Session
model (device, IP, refresh-token hash, timestamps) — 4th login evicts
the least-recently-used session. Sessions listable/individually
revocable at GET/DELETE /api/auth/sessions/ (frontend: Settings > Sessions).

2FA: OTP via email. Optional but available — requires a real password,
so an OAuth-only account must add one first (see below) before 2FA can
be enabled at all. A trusted-device cookie (httpOnly, 30 days) can skip
2FA on a recognized device. Enabling 2FA is password-only (security-
increasing action, no second factor needed to gate it). Disabling 2FA
requires password + OTP (20 September 2026 fix — a correct password
alone used to be sufficient to disable 2FA, defeating the protection
it exists to supplement; see DECISIONS.md): Settings > Security's
Disable action calls POST /api/auth/2fa/disable/request/ (password,
emails a 6-digit code) then POST /api/auth/2fa/disable/confirm/
(session_id + otp_code), mirroring the account-deletion
password -> OTP -> confirm pattern below. POST /api/auth/2fa/toggle/
now only accepts action=enable; the old action=disable branch on that
endpoint was removed rather than left as a second working path.

OAuth-only accounts adding a password: an account that signed up via
Google and never set a password (is_oauth_only()) can add one
from Settings > Security. Requires an email-confirmation step rather
than setting the password directly from the already-authenticated
session — if that session were ever hijacked (XSS, stolen cookie),
setting a password directly would hand an attacker a persistent
password-login backdoor surviving the OAuth session ending; email
confirmation means they'd also need the real inbox. Completing this
flow sets password_changed_at, which — via the same pca mechanism
change_password uses — invalidates every existing token including the
caller's own, so the person is signed out and must sign in again with
the new password (the success screen says so honestly; an earlier
attempt to silently refresh the session in place was reverted, since
complete_add_password is deliberately unauthenticated-by-design and has
no way to identify and spare "the caller's own" session — see
DECISIONS.md). Adding a password unlocks 2FA and, per the deletion
flow below, unlocks password+OTP-based deletion in place of the
OAuth-only re-authentication path.

Account deletion for OAuth-only accounts: since there's no password to
confirm with, initiate-deletion-oauth re-authenticates via the OAuth
provider itself (a fresh Google sign-in) instead of a password
prompt, then proceeds through the same OTP -> confirm -> 30-day-recovery
pipeline as the password path below.

Frontend information architecture — Profile and Settings are two
separate pages, not one (v1 had a single monolithic Profile page mixing
personal identity with account configuration; this was a deliberate
product decision to split them — see DECISIONS.md):
  - Profile (/profile): light personal identity only — logo/photo
    (with crop-and-zoom), display name, business name, phone, and a
    profile-completion indicator.
  - Settings (/settings): 7 sections — Account (email/username/name/DOB),
    Business (address, currency, payment terms, bank/JazzCash/Easypaisa/
    Payoneer), Tax & PSEB (CNIC/NTN/PSEB), Security (password — including
    an "Email Me a Reset Link" action for someone signed in who doesn't
    know their current password, 2FA, add-password for OAuth-only
    accounts, danger-zone deletion),
    Sessions, Notifications, Email Sending (SMTP). Email-change is
    hidden entirely (not shown-but-disabled) inside Account for an
    OAuth-only account — with no password to confirm the change with,
    the flow doesn't apply until a password exists.
  - SaveButton (shared across all seven Settings sections) renders
    nothing at all until a real change has been made, rather than the
    earlier convention of always showing a disabled "No Changes" button
    — see DECISIONS.md.

Notification preferences: exactly 3 real per-category toggles (Invoice
Events, Client Messages, Payments) — notif_invoice_events,
notif_client_messages, notif_payments on FreelancerProfile. Security
Alerts has no toggle anywhere in the UI or the backend — cannot be
disabled, by omission of any control rather than a disabled-but-visible
one. Every notification a user receives beyond security alerts is one
they have explicitly enabled; nothing is opt-out.

What each category actually gates (Settings > Notifications hint text
corrected to match this, 20 September 2026 — see DECISIONS.md): Invoice
Events gates recurring-invoice generation/failure/pause,
client-acknowledgment, severe-overdue-escalation, and the weekly
stale-drafts-digest notifications (apps/invoices/notifications.py's
_get_user_and_gate handlers) — NOT Sent/Viewed (deliberately no handler
exists for either; see InvoiceSent's own self-trigger-exclusion
docstring) and NOT Paid (invoice_paid/invoice_partially_paid are
AuditLog-only, not gated by this toggle at all). Payments gates only a
client submitting a payment claim via the portal for the freelancer to
review (PaymentClaimSubmitted) — not any payment being recorded, by
anyone. Client Messages gates a client-authored portal comment
(comment_posted) — the freelancer's own comments never self-notify,
same self-trigger-exclusion reasoning. It also gates the bell and email when
a client accepts or declines a proposal (the Settings > Notifications hint
says so, 04 November 2026).

Account deletion: password -> OTP -> confirm -> 30-day recovery window
-> anonymize (never hard-delete) -> financial records (future modules)
retain a PROTECT relationship to the now-anonymized user, in anonymized
form. Confirming deletion revokes every session and clears cookies
immediately. Frontend: Settings > Security > Danger Zone initiates the
password+OTP steps (or the OAuth-reauthentication step for an
OAuth-only account, see above), then hands off to the standalone
(shell-less) DeletionReview page with the resulting one-time token.

Legal pages (15 November 2026): the final Privacy Policy and Terms of Service, one shared
version string. `frontend/src/pages/PrivacyPolicy.jsx` (`/privacy`, 16 sections) and
`TermsOfService.jsx` (`/terms`, 22 sections) render the legal texts VERBATIM through
`components/LegalContent.jsx` (a contents block, `Section`/`SubHeading`, `MailLink`, no draft
banner). `CURRENT_TERMS_VERSION` in `apps/users/constants.py` (`2026-12-06` since 06 December 2026: the request log keeps a shortened body
of a FAILED request for 30 days and never the text of an AI request; before that `2026-12-05`, section 6 gained the rewrite and
follow-up data flows; an ISO date)
is the "Version" shown on both pages and what `User.terms_version` records at registration
and Google onboarding; it is bumped whenever a right or a duty in either document changes.
STANDING RULE (STANDARDS.md, "Legal pages stay true"): any change to a cookie, a third-party
service or script, a stored personal field, an AI data flow, a log, a retention rule or the
minimum age updates the Privacy Policy (and the Terms when a right or duty changes) in the
SAME change. Drift tests enforce it: `frontend/src/pages/__tests__/legalPages.test.jsx`,
`legalPagesDrift.test.js` and `apps/users/tests/test_terms_version.py`. Known gaps stated in
the pages and in DECISIONS.md (15 November 2026): anonymization does not scrub clients,
invoices, payments, proposals, contracts or the signature image; the audit, request and AI
logs have no retention task; the two mailboxes (`privacy@` and `support@lanceraos.com`)
must exist before the pages are public.

Key API endpoints:
- POST /api/auth/register/
- POST /api/auth/check-availability/ (live email/username availability
  during the registration wizard; suggests an alternative when taken)
- GET /api/auth/verify-email/<uid>/<token>/
- POST /api/auth/resend-verification/
- GET /api/auth/check-verification-status/
- POST /api/auth/login/
- POST /api/auth/logout/
- POST /api/auth/token/refresh/
- GET /api/auth/csrf/ (triggers Django's CSRF cookie issuance)
- GET /api/auth/me/ (session check on app load)
- POST /api/auth/google/
- GET/PUT /api/auth/account/ (Settings > Account: name/username/DOB)
- GET/PUT /api/auth/profile/ (Profile page + Settings > Business/Tax —
  same FreelancerProfile object, partial=True so each page/section can
  save independently without clobbering the others)
- POST /api/auth/profile/upload-logo/ (multipart; Cloudinary-backed)
- GET/PUT /api/auth/settings/notifications/
- GET /api/auth/sessions/ + DELETE /api/auth/sessions/<id>/
  + POST /api/auth/sessions/<id>/rename/
- POST /api/auth/2fa/verify/ + /api/auth/2fa/resend/ + /api/auth/2fa/toggle/
  (action=enable only) + /2fa/disable/request/ + /2fa/disable/confirm/
  (disable's own password -> OTP -> confirm pair, 20 September 2026)
- POST /api/auth/change-password/
- POST /api/auth/forgot-password/ + /api/auth/reset-password/<uid>/<token>/
- POST /api/auth/security/password-reset/request/ (21 September 2026 — the AUTHENTICATED second entry
  point into the same reset mechanism: no body, no current password needed; rejects an OAuth-only
  account (400, points at add-password) and an unverified one (403, `email_not_verified`); 3/hour per
  user. Both entry points call one shared `auth.send_password_reset_link(user, request, trigger,
  *, synchronous)` — same `password_reset_token`, email, and `password_reset_request` audit event
  (`metadata.trigger` = `forgot_password` | `settings_security`) — and both are completed at the
  unchanged `reset_password`, which still wipes every session, the requesting one included. They
  DELIBERATELY differ in dispatch: `forgot_password` passes `synchronous=False` (queued via
  `send_password_reset_email_task.delay()` — anonymous + uniform response, so the real send must stay
  off the request thread or response timing reveals which emails are registered); this endpoint passes
  `synchronous=True` (sent inline; the caller is authenticated so there's no timing oracle, and a send
  failure returns a real 503 "Failed to send the reset email" instead of a false "check your email" —
  the first version inherited `.delay()` and reported success with no worker running, corrected
  21 September 2026, see DECISIONS.md). `synchronous` has no default: each caller must choose.)
- POST /api/auth/security/add-password/request/
  + /security/add-password/validate/<uidb64>/<token>/ (GET)
  + /security/add-password/complete/<uidb64>/<token>/ (OAuth-only accounts)
- POST /api/auth/email-change/request/ + /validate/<ecr_uid>/<token>/ (GET)
  + /complete/<ecr_uid>/<token>/ + /activate/<ecr_uid>/<token>/ + /cancel/
- POST /api/auth/deletion/initiate/ + /deletion/initiate-oauth/
  + /verify-otp/ + /confirm/ + /cancel/
- GET /api/auth/smtp/status/ + POST /api/auth/smtp/save/ + /disable/

#### Admin panel (apps/admin_panel/ + admin-frontend/)

A separate, purpose-built admin surface at admin.lanceraos.com — not
Django's raw /admin/, which stays reserved for direct database
administration. Built, audited, and had its audit findings closed (see
DECISIONS.md's 02-04 August 2026 entries); see ADMIN.md for the living
per-module coverage tracker and DATABASE.md for the admin_sessions
schema entry.

Architecture, deliberately independent from the main app's own
auth/session stack end to end, not layered on top of it:
- Access is gated by can_access_admin_panel on User — deliberately
  separate from Django's own is_staff/is_superuser. A second field,
  is_super_admin, gates the two most consequential actions (granting
  and revoking someone else's admin access) behind a stricter check
  than every other admin endpoint uses — a regular admin can search,
  view, suspend/reactivate, and read the audit log, but only a
  super-admin can change who else has admin access.
- Sessions use their own model (AdminSession, apps/admin_panel/models.py)
  and their own cookies (lanceraos_admin_access/lanceraos_admin_refresh
  — names deliberately distinct from the main app's cookies, since both
  sets travel to the same api.lanceraos.com), not apps.users.Session —
  an admin login must never compete for the regular app's 3-session cap.
  Capped at 2 concurrent admin sessions (tighter than the main app's 3),
  1-day token lifetime (vs. 30/90 days).
- AdminCookieJWTAuthentication requires an admin_sid claim, embedded
  only by admin token minting — this is what stops a stolen regular
  access token from being replayed against admin endpoints (or vice
  versa), since without it a valid JWT for the same user ID would
  otherwise be accepted by either surface.
- 2FA is mandatory, not optional, for admin access: admin_login rejects
  any account with two_fa_enabled=False outright, and login is always
  two-step (email+password issues an emailed OTP; only verifying that
  OTP actually mints an admin session).
- admin_login's own IP-keyed rate limit is deliberately NOT the same
  counter as the main app's increment_failed_attempts() — sharing it
  would let anyone who merely knows an admin's email lock that person
  out of their entire regular account with no password needed at all
  (a real finding from the admin-panel security audit, since fixed).

What's built (frontend + backend, verified end to end): login with
mandatory 2FA; user search/detail; per-user session list + individual
revoke; suspend/reactivate (protected — nobody can suspend their own
account, and only a super-admin can suspend another admin account,
enforced at the backend, not just hidden in the UI); the two-tier
is_super_admin grant/revoke model; the audit log viewer (filterable by
user/actor/event/date range, paginated, with self-view exclusion from
the default view and an admin-only filter); deletion-queue management
(restore action); resend-verification. Every consequential mutating
admin action shares the _admin_action_rate_limited convention — 30/hour
per acting admin, independent of admin_login's own limit.
admin-frontend/ is its own Vite project (see Section 4), not a route
inside the main frontend/ app.

---

### Module 2 — Invoices + Client CRM + Client Portal
Status: In progress. Foundations (`core/events.py`, `core/money.py`, `apps/payments/`'s
`ExchangeRateSnapshot` + daily fetch task), the Client CRM backend (`apps/clients/`), the Invoice
Core (data layer + CRUD/lifecycle endpoints + the real PDF render pipeline), the design system's
backend contract (`InvoiceDesign.design_data`'s schema, validation, and CRUD), the design system's
real drag-and-drop canvas editor and template gallery (Step 8b), AND Path 3 (AI-seeded designs,
Step 9 — classify-only against a real Groq vision call, `core/ai.py` + `apps/invoices/ai_design.py`)
plus the signature tool (Step 9, classical image processing, `apps/invoices/signature_tool.py`) are
all built and tested, plus a real frontend for invoices (list/detail/lifecycle actions, aging
report, autosave) — see Section 4's `frontend/` tree. Invoice creation (Step 9b) was reworked from
an eagerly-created empty draft to a delayed-creation, 3-stage wizard (`NewInvoiceWizard.jsx`) — no
backend row exists until a real threshold (a valid client) is crossed; see DECISIONS.md's
09 August 2026 entry for the full reversal reasoning. The one-time PDF render+store also moved
this pass from mark-sent to finalise (`_finalise_invoice`, `apps/invoices/views.py`) — `created`-
and-beyond invoices now always redirect to the frozen `pdf_url` rather than live-rendering on every
`GET`; a "Preview PDF" wizard action covers the pre-finalise case via the same live-render endpoint
still available at `status='draft'`. `Invoice.finalised_at` (new field, Step 9b) backs both the PDF
freeze point and a real `invoice_timeline` (now surfaces created/finalised/sent lifecycle events,
not just views/reminders/payments — including WHO sent it, Step 9c: "Sent by LanceraOS" vs "Marked
as sent by you", no new actor field needed since a manual mark-sent only ever has one possible human
actor). Step 9c (10 August 2026) reworked the wizard further: it now doubles as the edit surface for
an already-existing draft (`editInvoiceId` prop) — every status=draft invoice opens here instead of
`InvoiceDetailPanel`, pre-filled with real saved data; the client step is search-driven against the
real `GET /clients/?search=` endpoint (no more Existing/One-Time toggle) with an opt-in "save as new
client" flow backed by real server-side duplicate-email validation
(`ClientSerializer.validate_email`); currency/tax/discount moved into stage 2 alongside line items;
Mark-as-Sent was removed from the wizard entirely (stays in `InvoiceDetailPanel` only). Reminders
default is a two-part lifecycle rule as of 10 August 2026's second entry (superseding this same day's
earlier "default False everywhere" note): the wizard's own creation-time default is back to `True`
(what a user sees while creating), but `_finalise_invoice` now unconditionally forces the stored
value to `False` the moment an invoice actually leaves draft, regardless of what was submitted —
`Invoice.reminders_enabled`'s bare model-field default stays `False`, unrelated to the wizard and moot
post-finalise either way. Step 9c also fixed 3 real, confirmed bugs
found this pass — the "hasn't been sent" banner showing on every post-created status instead of just
`sent`; a new `InvoicePreset` never appearing in "From Preset" without a full reload; the 3 dashboard
KPI cards wrapping to one-per-row on phone widths — and renamed `created`'s DISPLAY label to
"Finalised" everywhere (the stored status value is untouched). See DECISIONS.md's 10 August 2026
entry for the full reasoning on each. The real `/send/` is now built (Step 10, 11 August 2026 —
`apps/invoices/email_service.py`'s custom-SMTP-vs-Resend routing chain, `core/email.py`'s
attachment/cc/reply_to/message-id extensions, `apps/invoices/tasks.py`'s day-3/7/14/30 reminder
Celery task, `apps/invoices/notifications.py`'s first-ever `@on(...)` handlers) — the reminder
*background task* now exists and runs daily at 9AM (`config/celery.py`'s beat_schedule), gated on
`sent_via_platform=True` (only the real send sets this; the manual mark-sent flip never does). The
client portal, payment claims *workflow* (confirm/reject), comments *delivery* (including the
inbound reply-to receiving endpoint — the OUTBOUND `reply+<view_token>@lanceraos.com` address is now
set correctly on every sent/reminder email, but nothing receives a reply to it yet, deliberately —
that's Step 13), recurring-invoice *generation*, and per-invoice design override at creation time
still don't exist yet — their tables/fields/backend contracts do (or, for the per-invoice override,
don't even have a UI field to plug into yet — confirmed directly against `InvoiceFormFields.jsx`,
flagged in DECISIONS.md rather than added) — but nothing calls them on a schedule, serves them
publicly, or wires them into invoice creation yet. The signature tool's own frontend (an upload UI
in Settings/Profile) also isn't built yet — Step 9 built the backend endpoint only, per this
project's established backend-first build order; flagged in DECISIONS.md rather than silently
added. 11 August 2026: the reload-feel complaint (10 August's
fix was real but incomplete) traced to status/Overdue filtering still being a real server round-trip
on every pill click — ported v1-reference's actual architecture for this one interaction
(`Invoices.jsx`'s `visibleInvoices`, a pure client-side filter over the already-loaded list, zero
network calls; `Clients.jsx`'s filter pills deliberately stay server-side, since v1's own Clients
page never had this client-side pattern to port). Both `Invoices.jsx` and `Clients.jsx` also gained a
mobile filter dropdown (`.filter-row-mobile`, ≤768px) collapsing the pill row into a single `<select>`
next to the existing sort dropdown. `InvoiceDetailPanel.jsx` gained a real "Send" action (Step 10,
second 11 August 2026 entry) at `status='created'`, alongside — not replacing — the existing manual
"Mark as Sent" flip; the 3-state send banner's third case (`sent_via_platform=True` → no warning) is
now exercised by real data for the first time. 13 August 2026 (Step 11) built Client Portal
Authentication (`apps/clients/models.py`'s `ClientPortalSession`, `apps/clients/portal.py`,
`apps/clients/cookies.py`, `apps/clients/views_portal.py`) — magic-link entry via the existing
`Client.portal_token`, self-serve link resend (rate-limited), logout/logout-everywhere, and a
standalone (not-yet-wired) freelancer-preview-mode guard — plus, as a required prerequisite, promoted
the custom-SMTP-vs-Resend routing chain out of `apps/invoices/email_service.py` into
`core/email.py` (`send_client_facing_email`) so `apps.clients` never needs to import `apps.invoices`.
Deliberately excludes Invoice.view_token as an alternate portal-entry credential, the portal's
invoice list, and wiring the preview guard into real call sites — all Step 12's job, since they need
real Invoice data this app doesn't reach into. 13 August 2026 (Step 12) closed every one of those
gaps, in `apps/invoices/` (importing FROM `apps.clients.portal`, never the reverse — confirmed with
the same AST-based zero-import check Step 11 ran on itself): `GET /api/invoices/portal/me/` +
`.../portal/<pk>/` (a real, minimal client-facing serializer, never the freelancer-facing one) +
`.../portal/view/<view_token>/` (the actual rendered HTML page — `build_portal_context`/
`render_invoice_portal_html`, `pdf_generator.py`, reuse the exact same template `_select_template_name`
picks for the PDF, with real `/static/...` font URLs swapped in for WeasyPrint's `file://` ones — the
"one HTML/CSS renderer, three outputs" principle, see DECISIONS.md); Invoice.view_token is now a
second real portal-entry credential alongside `Client.portal_token`, mints/renews the same
`ClientPortalSession` for a saved client and creates none at all for a one-time client (scoped to that
one invoice's own token only); `is_freelancer_previewing_portal` is wired to its first real call
sites — the Sent->Viewed transition and `InvoiceViewEvent` logging, both newly firing on a real
request path for the first time, gated by one shared check; Preview-as-Client
(`invoice_preview_as_client`) is a structurally separate, freelancer-authenticated endpoint reusing the
same renderer but never minting a session or logging a view; the "View Invoice Online" link (closing a
gap Step 10/11 explicitly flagged as stale) now appears in both the real send and every reminder tier.
A real, necessary frontend fix landed alongside this: `src/lib/api.js`'s global 401-refresh interceptor
would otherwise hard-redirect a session-less portal visitor to the freelancer's own `/login` — fixed by
adding `/clients/portal/`/`/invoices/portal/` to its existing `SKIP_REFRESH_URLS` allowlist. 14 August
2026 (Step 13) built Comments — `InvoiceComment`'s two real write paths (`invoice_comments`, `views.py`,
freelancer; `portal_invoice_comments`, `views_portal.py`, client — both immutable, no edit/delete
endpoint anywhere), the inbound email-reply webhook (`views_email.py`, a new `CLOUDFLARE_WEBHOOK_SECRET`
shared-secret setting, no prior scaffolding existed), and this codebase's first real WebSocket feature
(`apps/invoices/consumers.py`'s `ClientThreadConsumer`, dual freelancer-JWT/portal-session auth, routed
by `view_token` not `pk` — see DECISIONS.md for the full reasoning on all three). Real-time delivery
reuses Channels' own standard type-dispatch convention (no pre-existing `NotificationConsumer` was
found anywhere in this codebase to mirror, despite that being assumed — confirmed directly). The
unread-after-1hr batched email (`apps/invoices/tasks.py`'s `notify_unread_comments`, every 15 min, ONE
email per invoice) is symmetric by direction — a deliberate generalization beyond CLAUDE.md's own
original Client Messaging paragraph below, which only described client-authored comments; the
immediate in-app bell ping stays client-authored-only as originally written, and there's a real,
flagged gap where a SECOND bell ping at the 1-hour mark (the original paragraph's own wording) wasn't
built, only the email — see DECISIONS.md's 14 August entry. Frontend: a real `CommentThread.jsx`
(shared by both sides) and `src/hooks/useWebSocket.js` (built for real this pass — it existed only as
an empty placeholder file before, despite CLAUDE.md's frontend rules already describing it as
established convention). 15 August 2026 (Step 14) built Payment Claims — portal submission
(`portal_invoice_claims`, `views_portal.py`, reachable for a saved client via its portal session OR
a one-time client via that invoice's own `view_token`), freelancer list/confirm/reject (`invoice_claims`/
`invoice_claim_confirm`/`invoice_claim_reject`, `views.py` — confirm reuses the exact
`InvoicePartialPaymentSerializer` + `update_paid_status()` path `invoice_add_payment`/`invoice_mark_paid`
already use, never a third parallel payment-recording implementation), both real notification tiers
(`payment_claim_submitted` bell+email to the freelancer, `payment_claim_confirmed` email-only to the
client), and a real Step 13 gap closed alongside it — `portal_invoice_comments` never had the
freelancer-preview guard wired in; it does now, and so does the new claims endpoint. Also added
`PaymentClaim.review_note` (new field, v1 had no equivalent — see DECISIONS.md). Frontend: a real
"Report a Payment" form in `ClientPortal.jsx` (saved-client session path only — the one-time-client
`view_token` path is real and tested at the API layer with no frontend surface reaching it yet, same
honest gap Step 11's own portal-entry point had before Step 12) and a Claims tab in
`InvoiceDetailPanel.jsx` with confirm/reject actions. 15 August 2026 (second pass) built the module's
final three pieces. Step 15, Client Acknowledgment: `POST /invoices/portal/<pk>/acknowledge/`
(`portal_invoice_acknowledge`) — same saved-client-session-or-one-time-client-view_token access model
as claims (now shared via a `_resolve_portal_write_access` helper both endpoints call), idempotent
(a repeat call returns the existing timestamp with 200, never an error), no unacknowledge path
anywhere. Step 16, Recurring Invoices: `apps/invoices/tasks.py`'s `generate_recurring_invoices`
(daily, 8:30 AM PKT) — series settings (interval/auto_send/design) are read LIVE from the invoice's
own recurring root (`Invoice.get_recurring_root()`) at generation time, never copied onto a generated
child; `_duplicate_invoice_core` (extracted from `invoice_duplicate`, reused by both) creates each
occurrence, auto-send reuses `_finalise_invoice`/`_send_invoice_now` from Step 10/10b; calendar-month-
accurate advancement via `dateutil.relativedelta` for the 2-month/quarterly/annual intervals (a new
explicit dependency, `python-dateutil`); per-invoice failure isolation with 3-strikes auto-pause
(`recurring_failure_count`, new field); "edit the whole series" is a narrow allowance on the EXISTING
`PUT /api/invoices/<pk>/` (a recurring root, past its own draft status, may still change exactly
`recurring_interval_days`/`recurring_auto_send` via a new `RecurringSeriesSettingsSerializer`).
Step 17, Escalation + Formal Notice: confirmed `escalation_required` was already being set correctly
by Step 10's reminder task — only the notification handler was missing, now built
(`invoice_escalation_required`, bell+email); `POST /invoices/<pk>/dismiss-escalation/` clears the
prompt without erasing the historical flag; Formal Notice (`POST /invoices/<pk>/send-formal-notice/`,
manual-only, `confirm:true`, gated on `escalation_required OR status='bad_debt'`, and since 12 December 2026 only while the
invoice is still `sent`/`viewed`/`partially_paid`/`bad_debt`) is a real, distinct
firmer-toned email reusing the same send-email routing chain, trackable via a new
`Invoice.formal_notice_sent_at` (never blocks a deliberate re-send) and a real, enforced
`FreelancerProfile.formal_notice_enabled` kill switch (checked server-side, not just hidden in the
UI). Frontend: acknowledge button/permanent-state in `ClientPortal.jsx`; an escalation banner +
dismiss + Formal Notice actions, an "Edit Series" modal for a recurring root, and acknowledgment/
escalation/formal-notice timeline entries in `InvoiceDetailPanel.jsx`; the Formal Notice toggle in
Settings > Business's "Invoicing Defaults" card. 15 August 2026 (third pass) built the module's last
two functionally-new steps before bug-hardening + Admin. Step 18, Analytics: a weekly stale-draft
digest (`apps.invoices.tasks.notify_stale_drafts`, Monday 9:30 AM PKT, one batched notification per
user, per-currency breakdown never summed across currencies) and a real cross-invoice analytics
dashboard (`GET /api/invoices/analytics/`) distinct from `invoice_summary`'s own KPI strip —
month-over-month invoiced/collected trends (real grouping queries), top clients by revenue (a real
ORM ranking, reusing `Client.payment_stats` only for the reliability-score half), and a currency
breakdown with one genuine anchor-currency-unified USD total via `core.money.Money` — that value
object's first real consumer anywhere in this codebase (built in Foundations, never actually used
until now). Found and fixed a real, blocking gap along the way:
`InvoicePartialPayment.rate_to_usd` was never populated by any call site despite its own `help_text`
claiming otherwise — fixed via a new `_lookup_rate_to_usd` helper wired into `invoice_add_payment`/
`invoice_mark_paid`/`invoice_claim_confirm`. Frontend: Recharts installed for real (CLAUDE.md's tech
stack already named it, just never installed) — a new `/invoices/analytics` page with a real,
validated 2-color trend chart, a top-clients list, and a currency-breakdown card, reached via a new
"Analytics" header button in `Invoices.jsx`. Step 19, Client Statement PDF: `GET /api/clients/<pk>/statement/pdf/?start=&end=`
(freelancer-facing only — confirmed directly, no client-portal-facing equivalent is named anywhere in
the spec), live-rendered on every call (no frozen-artifact concept, unlike a sent invoice), reusing
the same WeasyPrint pipeline/font-sourcing convention and the same anchor-currency mechanism
`Invoice.client_currency_conversion` is built on (generalized to total/paid/outstanding via a new
`_invoice_amounts_in_client_currency` helper). A running balance is the cumulative outstanding total
across the listed invoices in chronological order. Frontend: a "Generate Statement" action + date-
range modal in `ClientDetailPanel.jsx`, downloading via a plain browser navigation (the httpOnly
session cookie already travels on a same-site top-level GET). See `INVOICES_CLIENTS_TECHNICAL_SPEC.md`
for the full design this is being built against, and `DECISIONS.md` for each step's reasoning as it lands.
16 August 2026 (verification pass) — a full pass against a real bug report/QA guide covering the whole
module, not a new Step. Two real REVERSALS of earlier rules (see DECISIONS.md for full reasoning on
both): (1) `invoice_summary`'s Outstanding/Past-Due no longer gate on `sent_via_platform` at all —
every invoice in `ACTIVE_STATUSES` counts regardless of how it was sent, since the old gate read a
near-permanent $0 for most real invoices (manually-marked-sent ones); `sent_via_platform`'s only two
remaining real uses anywhere are the `created`-status banner and the timeline's "sent by you" vs "sent
by LanceraOS" label. (2) `NewInvoiceWizard.jsx`'s stage-3 "Reminders enabled" toggle removed entirely —
it never actually controlled anything (standalone Finalise always forces it off; Finalise & Send has
its own separate confirm-step checkbox), so it was dead UI. Real, confirmed-by-reproduction bugs fixed:
a partially-paid overdue invoice missing from Past-Due (fully explained by reversal 1); a blank white
screen visiting the Timeline tab of a paid/partially-paid invoice (a real `ReferenceError` in
`invoiceHelpers.js` — `formatMoney` was only ever re-exported, never locally imported, so
`timelineLabel`'s own call to it threw; a new general-purpose `ErrorBoundary` component now also wraps
the Timeline tab); the PDF/portal "Pay online" link/QR pointed at a `/pay/<token>` frontend route that
never existed (`payment_page_url` now IS `portal_view_url` — SUPERSEDED 21 September 2026, it is now its own dedicated `/invoice/<token>/pay/` page, see that entry below); Preview-as-Client silently failed to
render in its own iframe (Django's own clickjacking protection, `X_FRAME_OPTIONS`, blocked it in both
DEBUG and production — fixed with a single-view `@xframe_options_exempt`); a freelancer previewing
their own client's real portal link could falsely mark their own messages "seen by the client" (GET's
read-marking never checked `is_freelancer_previewing_portal`, only POST did); all 3 PDF/portal
templates showed a "Tax (0%) — $0.00" row even with no tax, and an empty "Payment methods" header with
nothing under it when none were configured; `professional.html` alone never rendered `signature_url`
despite this document's own earlier claim that all three did. `invoice_summary` and
`invoice_analytics`'s currency breakdown used to sum raw Decimals across every invoice's own currency
with zero conversion (e.g. "$64 + Rs.100" showing as "164") and the analytics unified total was
hardcoded to USD regardless of `FreelancerProfile.default_currency` — both fixed via one new shared
`_unify_amounts_to_currency` utility built on a new `Money.to_currency()` method. Finalise/Finalise &
Send were measurably slow (a real, profiled ~1.7s Cloudinary round trip synchronous inside the request)
— fixed by moving PDF render+store into a real Celery task fired via `.delay()`, with
`fetch_invoice_pdf_bytes`'s existing self-heal chain now also covering a routinely-blank `pdf_url`, not
just a failed fetch of a real one. Accounts Receivable Aging removed entirely (`invoice_aging_report`
view/URL/tests deleted, confirmed unused anywhere else first) — the "and the AR aging report" sentence
two paragraphs up is now historical, not current. List pagination reworked to a real tiered shape: 10
most recent by default, Show More to 20 (client-side append), real server-paged navigation (`Page X of
Y`) beyond that, Show fewer collapses back to 10 — status/Overdue filtering stays a pure client-side
operation with zero network calls at every depth, unchanged from the 11 August reload-feel fix.
`InvoiceDetailPanel`'s action-button footer reorganized into 3 groups (primary lifecycle / secondary
utility / destructive-terminal); comment threads gained real seen/sent double-check indicators and now
accept PDF attachments (not images only) with real server-side content validation for both, rendered
inline (thumbnail or document icon) via a shared click-to-view modal instead of a raw Cloudinary link.
`Invoice.issue_date` added to the wizard (was previously write-only reachable, never exposed) and
`due_date` made required + validated strictly after `issue_date`, both client- and server-side. See
DECISIONS.md's 16 August 2026 (verification pass) entry for the full reasoning behind every item above.
16 August 2026 (verification pass, second round) — another real REVERSAL (see DECISIONS.md): non-"All"
invoice-list filters (a specific status, or Overdue) are real, independently-paginated server queries
again (`?status=X`/`?overdue=true`, same tiered pagination shape as "All", own real `total`) — safe now
that the 11 August reload-feel fix's actual root cause (the loading skeleton unmounting the whole grid
on every refetch) is fixed on its own terms, so a real network call per filter click no longer feels
like a reload; "All" itself is unchanged (client-side window over the loaded page). Real bugs found and
fixed: notification click-through for comment/claim/acknowledgment/escalation/recurring-generation
events landed nowhere real — `core.notifications.EVENT_ACTION_URLS` built a `/invoices/{id}` path that
has never matched any real route (`Invoices.jsx`'s detail view is a state-driven panel, not a routed
page); now builds `/invoices?invoice={id}` (+ `&tab=comments`/`&tab=claims` for the two tab-specific
events), read by a new mount effect in `Invoices.jsx` that opens the target invoice directly on the
right tab via a new `initialTab` prop on `InvoiceDetailPanel`. Comment seen/sent status required a
manual refresh to update — `ClientThreadConsumer` already broadcast new comments but never read-state
changes; a new `read_state.update` WS message (`apps.invoices.comments.broadcast_read_state`) fixes
this, verified with a real 2-connection test. Payment claims could be submitted for more than the
invoice's real outstanding balance (accepted, then only rejected later at freelancer-review time) — now
capped at submission via the same real-balance-check pattern `InvoicePartialPaymentSerializer` already
established. New UX: the notification panel's bulk-select control no longer renders with zero
notifications; the Details-tab reminders toggle is hidden entirely on `paid`/`bad_debt`/`refunded`/
`cancelled` (terminal — nothing left to remind about); bulk delete in the invoice list (checkbox only on
draft/created invoices, Select-all scoped to only those, a real confirm step, client-side loop over the
existing single-delete endpoint — no bulk endpoint existed to reuse) alongside the detail panel's own
single-delete action (already correctly built in the prior round, confirmed unchanged); the client
portal's existing "Report a Payment" modal now also shows real claim history (status + the freelancer's
own rejection reason if applicable) via a new GET on `portal_invoice_claims`, and is reachable even once
an invoice is fully paid (it doubles as "check your claim status", not just "report a new payment"). See
DECISIONS.md's second 16 August 2026 entry for the full reasoning behind every item above.

17 August 2026 (List/Table restructure) — a real, large layout restructure of both `Invoices.jsx` and
`Clients.jsx` plus a new AppShell mechanism, not a component-by-component patch. Pagination: the tiered
"10 -> Show More -> 20 -> server-paged" system (and "All"'s client-side-window carve-out from the
previous entry) is GONE on both pages — every filter/search/sort/currency combination is now a
uniform, real server-paginated query at `PAGE_SIZE=20` (`Pagination.jsx`, real numbered nav desktop,
compact "Page X of Y" mobile), since the root cause the tiered system existed to work around was
already fixed on its own terms two entries ago. `invoice_summary` (KPI strip) gained a real
`?period=this_month|last_6_months|this_year|all_time` (default `this_month`) and `?currency=` param,
scoped ONLY to the 3 KPI cards, never the list below: Outstanding/Overdue scope to `issue_date` within
the window, Collected scopes to `InvoicePartialPayment.payment_date` instead (money that actually
arrived, regardless of the invoice's own issue period) via a new `_collected_amount` helper;
`all_time` keeps the exact pre-existing amount_paid-minus-refunded_amount math for backward
compatibility (refunds have no per-transaction date to scope into a window — a real, flagged gap, see
DECISIONS.md). Collected alone gets a real month-over-month delta, shown only at period=this_month.
"Total Paid"/"Past-Due" are now labeled "Collected"/"Overdue" (display-only; JSON keys unchanged). Both
list endpoints (`invoice_list`/`client_list`) gained a real `?currency=` WHERE-clause filter, backed by
new `GET /api/invoices/currencies/` + `GET /api/clients/currencies/` distinct-value endpoints for each
dropdown's real option list — deliberately separate from the KPI strip's own fixed-list currency
selector. Frontend: a real measured-width filter-row overflow (`useFilterOverflow.js`) into a "More
filters" dropdown rather than a fixed breakpoint; a real AppShell header-action-injection mechanism
(`usePageHeaderActions.js` + `PageHeaderActionsContext`, confirmed no such mechanism existed before
building it) that both pages' header actions (Analytics/More/New Invoice; Add Client) now use instead
of each page rendering its own inline header row, folding into AppShell's mobile 3-dot menu where
applicable. Two real bugs found and fixed during this pass (both in DECISIONS.md): a fresh-JSX-node-
every-render infinite loop in the new header-injection hook, and an invisible icon in `DropdownMenu`'s
default icon-only trigger caused by `.fos-btn`'s own padding colliding with a small fixed-size box
under this app's border-box reset. Verified with real backend + frontend tests (issue-date-vs-payment-
date fixtures, the delta calculation, both currency filters, the overflow arithmetic via a synthetic-
width harness) and real Playwright screenshots at 375/768/1280/1920, light and dark, against the actual
running dev servers with a seeded demo account. See DECISIONS.md's 17 August 2026 entry for full
reasoning on every item above.

17 August 2026 (InvoiceDetailPanel redesign) — a full rebuild of `InvoiceDetailPanel.jsx`'s header,
tabs, reminders UI, and action footer, plus a change to how the invoice list opens a row. Preview-as-
Client (the in-app iframe modal) is removed entirely — "View Invoice" now opens the real
`portal_invoice_view_html` page directly in a new tab; the freelancer-own-session guard
(`apps.clients.portal.is_freelancer_previewing_portal`) is untouched and re-verified by a new regression
test hitting that real endpoint directly. Header gained a real due-date countdown ("X days remaining" /
red "X days overdue", `dueDateCountdown()` in `invoiceHelpers.js`). Tabs reordered to Details/Timeline/
Claims/Comments. Reminders is now exactly one of two states — a top warning banner with a real "Turn on
reminders" button (`RemindersOffBanner`) when off, a plain on/off toggle in the Details tab when on,
never both — never either on a terminal invoice. The action footer collapsed to one real primary +
secondary pair per status (Send/Mark as Sent when `created`; Add Payment + View Invoice when active and
not overdue; Add Payment + a real new "Send Reminder N" when active and overdue, N computed from
`InvoiceReminder` rows and reusing the exact scheduled-task code path via a new `_send_reminder` helper,
disappearing entirely once all 4 are sent; Download Invoice + View Invoice once resolved), with
everything else — Duplicate, Save as Preset, a new Change Due Date (narrow-PUT allowance mirroring the
recurring-series pattern), Copy Invoice Link, Download Invoice, Refund, Undo Payment, a new Resend
Invoice (repeatable, scoped to `sent`/`viewed`/`partially_paid`, reuses the `/send/` email chain without
touching `status`/`sent_at`), Cancel, Mark Bad Debt, Formal Notice, and Delete folded into a "More"
dropdown that only ever shows what's actually reachable for the current status. Add Payment is now one
unified two-path popup ("Mark Fully Paid" / "Add a Partial Amount") replacing two separate modals. The
Comments tab gained its own fixed-recap/scrollable-thread/fixed-input internal layout (reusing
`CommentThread.jsx`'s own already-correct internal flex structure, just given real height for the first
time); the whole panel's outer container changed from one scrolling region to a real 3-region flex
column (fixed header/tabs, flexible per-tab content, fixed footer) to support it. Separately: the
invoice list's whole row is now the open-affordance (`InvoiceTable.jsx`'s dedicated Action column is
gone, matching `InvoiceCard`'s existing mobile pattern; the row checkbox stops click propagation so
selecting for bulk-delete can't also open the panel), and bulk delete's own trigger moved to the
existing floating action bar, unified this round to render at every width instead of being mobile-only.
Two real mobile bugs caught by this round's own Playwright screenshots (not assumed, not separately
requested, fixed alongside): the 4-tab row overflowing unreadable at 375px (now horizontally scrollable)
and `DropdownMenu.jsx`'s CSS-only positioning overflowing off-screen when its trigger sits near a
viewport edge (now viewport-clamped via `useLayoutEffect`, the same approach `useAppTooltip.js` already
uses) — the second fix is general, benefiting every other consumer of that shared component, not just
this one call site. See DECISIONS.md's 17 August 2026 (InvoiceDetailPanel redesign) entry for the full
reasoning on every item above, including the deliberate More-menu scoping calls (Edit and Archive
omitted as non-functional; Refund/Undo Payment/Delete included despite not being explicitly named).

18 August 2026 (real frontend-domain invoice view page + Download proxy fix) — a real, reported issue
fixed: every client-facing invoice link (the "View Invoice Online" email link, the portal list's own
row link, the PDF's QR code/"Pay online" link, "View Invoice"/Copy Invoice Link in InvoiceDetailPanel)
used to point at the raw backend/API host, never the actual product domain. `Invoice.portal_view_url`
(`apps/invoices/models.py`) now builds `{FRONTEND_URL}/invoice/<token>/` instead of the old
`{BACKEND_URL}/api/invoices/portal/view/<token>/` — every consumer flows through this one property
automatically. A real new React route, `/invoice/:token` (`frontend/src/pages/InvoiceView.jsx`, no
AppShell — shell-less like `DeletionReview.jsx`/`PortalEnter.jsx`), serves it: fetches the exact same
backend-rendered HTML `portal_invoice_view_html` already produces (unchanged — still every real
access-control side effect, `is_freelancer_previewing_portal` etc., entirely server-side) and displays
it in a fully sandboxed `<iframe srcDoc>`, with a real `<base href>` fix for a genuine bug this pass
caught (srcDoc content's relative `/static/...` font URLs otherwise resolve against the FRONTEND's own
origin, not the backend's, silently falling back to system fonts). This supersedes the earlier
"non-SPA-navigation exception" (`App.jsx`/`ClientPortal.jsx`/`PortalEnter.jsx` comments all updated) for
a purely cosmetic/branding reason — the one-shared-renderer principle itself is unchanged.
`InvoiceListSerializer` gained a real `portal_view_url` field so the frontend reads this authoritative
URL directly instead of re-deriving it from `view_token` (the exact drift that let the backend host leak
back in previously). Separately, `GET /api/invoices/<pk>/pdf/`'s old sent-or-beyond behavior — a bare 302
redirect straight to the stored Cloudinary `secure_url` — is what surfaced this account's real, already-
confirmed raw/PDF-delivery ACL restriction directly to the browser as a broken download; reworked to
proxy the actual bytes through the endpoint via `fetch_invoice_pdf_bytes` (the same self-heal chain
`/send/`/`/resend/` already use) with a real `Content-Disposition: attachment`, making Download resilient
regardless of that Cloudinary Console setting. A genuinely new public endpoint,
`GET /api/invoices/portal/view/<token>/pdf/` (`portal_invoice_pdf_download`), gives `InvoiceView.jsx`'s
own Download button something to call — the shared templates had no download link of their own, and the
freelancer-facing `/pdf/` is authenticated/owner-scoped, unreachable by an actual client. Verified live
against the real dev Cloudinary account's actual ACL restriction (not simulated): Copy Invoice Link/View
Invoice both produce the new frontend URL, the rendered page shows correct custom typography (not a
font-fallback), and Download on both the public and freelancer-authenticated paths produced a real, valid
PDF file even though a raw redirect to the same stored asset would 401. See DECISIONS.md's 18 August 2026
entry for the full reasoning.

18 August 2026 (second pass, same day) — closed a real gap the first pass's own `<iframe srcDoc>` HTML
approach left open: `build_portal_context`/`render_invoice_portal_html` were still being called on
EVERY view (just via a fetch instead of a direct navigation), still pulling the freelancer's CURRENT
`FreelancerProfile` fresh each time — a profile edit after sending an invoice could still silently
change what "View Invoice" showed a client later, even though the real downloadable PDF stayed frozen.
`portal_invoice_view_html` (`apps/invoices/views_portal.py`) no longer calls that renderer at all — it
now serves the ACTUAL FROZEN PDF inline (same bytes `portal_invoice_pdf_download` serves), with a real
503 "isn't ready to view yet" when nothing's frozen yet, never a live-render fallback.
`InvoiceView.jsx` was rewritten to match: fetches via blob (not `srcDoc` HTML text), shows the PDF in
the browser's own native viewer via a same-origin `blob:` object URL, and Download does the same (a
programmatic `<a download>` click, never a plain `<a href>`/`<iframe src>` pointing at the backend
host) — this is also what fully closes the backend-host-hiding item the first pass's Download button
alone didn't finish (`CORS_EXPOSE_HEADERS = ['Content-Disposition']` added so the real filename still
comes through). Two more real bugs fixed the same pass: `portal_invoice_list` (`GET .../portal/me/`)
used to return every invoice for the resolved client with no status filtering at all — a client with
portal access via one real sent invoice could see every OTHER invoice from that freelancer too,
including drafts; now excludes `draft`/`created` (the same "actually delivered by some real means"
boundary this app already draws elsewhere). `portal_invoice_claims`
(`apps/invoices/views_portal.py`) gained a real duplicate-pending-claim rejection, and — tracing the
actual failure path rather than assuming new logic was needed — a fix to the real reason an
already-fully-paid invoice's rejection (and every OTHER validation error on that endpoint) was showing
a generic "Could not submit" instead of its own real message: DRF's default field-keyed error shape was
never something `ClientPortal.jsx`'s `ClaimModal` could read at all (it only checks a flat top-level
`error` key) — now fixed at the source for every case on that endpoint, not just the two new ones. See
DECISIONS.md's second 18 August 2026 entry for the full reasoning, including an honest, live-tested
finding: the `fetch_invoice_pdf_bytes` self-heal chain's own live-render fallback (pre-existing,
unchanged, out of this pass's scope) still carries a narrower, infrastructure-failure-only version of
the same drift risk when this account's real Cloudinary ACL restriction forces it to trigger — a
materially separate, larger fix than this pass's own scope.

18 August 2026 (fifth pass, same day) — a real console-error bug fix plus another InvoiceDetailPanel
bug-hardening round, frontend-only. Fixed the root cause of a real, reported "WebSocket connection ...
failed: WebSocket is closed before the connection is established" console error on every fast mount/
unmount: `useWebSocket.js`'s cleanup used to call `ws.close()` even while the socket was still
CONNECTING — fixed at the hook level (`onopen` now defers to a `stopped` guard and closes itself once
the handshake actually completes) so both real consumers (`useNotificationSocket.js`, `CommentThread.jsx`)
inherit the fix with no changes of their own; added this hook's first-ever dedicated test file
(`useWebSocket.test.jsx`) since both existing consumers mock it away in their own tests. In
`InvoiceDetailPanel.jsx`: the reminders on/off toggle moved out of the Details tab's own scrolling flow
to a docked position directly above the footer; the footer's real buttons were sized more compactly
(`FOOTER_BTN_STYLE`) so primary + secondary + "More" fit one line at normal desktop width even for the
longest realistic combination, with no button going icon-only; Duplicate now replaces View Invoice as
the footer's secondary button everywhere View Invoice used to appear there (View Invoice stays reachable
from the header), removed from the More menu only for the specific statuses where the footer now shows
it (kept in More for `created` and for an overdue-active invoice with reminders still available, since
Duplicate has no other way to be reached in those two states — see DECISIONS.md for the full reasoning);
the mobile header's invoice-number/due-date lines and the mobile tab row both got real responsive font/
padding shrink at ≤480px instead of wrapping/requiring horizontal scroll (never truncation for the
invoice number). `AppShell.jsx`'s page-level "More actions" mobile menu trigger swapped from
`MoreHorizontal` to lucide-react's own `SlidersHorizontal` (a real matching icon already in this
codebase's exclusive icon library — no custom SVG introduced), a visual-only change. See DECISIONS.md's
fifth 18 August 2026 entry for the full reasoning on every item above, including an honest note that no
live browser/Playwright tool was available this pass to screenshot-verify the 375px sizing.

18 August 2026 (sixth pass, same day) — a real performance fix plus a third InvoiceDetailPanel/AppShell
bug-hardening round, this one actually screenshot-verified (a real Playwright + Chromium session was
available this pass, correcting the previous pass's own honest gap). `apps/invoices/email_service.py`'s
`fetch_invoice_pdf_bytes` gained a short-lived, per-invoice circuit breaker
(`PDF_REUPLOAD_BREAKER_TTL_SECONDS = 300`, `django.core.cache.cache`) — real terminal evidence showed every
view/download of an invoice affected by this account's confirmed Cloudinary ACL restriction paying for a
full render PLUS a doomed re-upload PLUS a doomed retry fetch on every single request; the breaker skips
straight from the render to the live-render fallback once a re-upload+retry has failed for that invoice
within the last 5 minutes, a real measured 65-66% speed-up (~0.17s -> ~0.06s per the new
`PdfReuploadCircuitBreakerTests`' own timing test). This does not fix the underlying Cloudinary Console
setting — that's still Ali's own separate, non-code fix. Frontend: the RemindersOffBanner and the
reminders-on toggle (both `InvoiceDetailPanel.jsx`) were genuinely oversized despite the previous round's
own claims — both redesigned to real compact pills/inline rows, sized to their actual content. The
footer's previous single `FOOTER_BTN_STYLE` (an inline style, which can't respond to a media query) either
looked cramped at desktop or still wrapped at real 375px — split into a moderate desktop baseline plus a
genuinely separate `.idp-footer-btn` CSS class with its own `@media (max-width: 480px)` override, verified
this time with real screenshots against every real per-status footer combination. `AppShell.jsx`'s mobile
"More actions" icon reverted from the previous round's `SlidersHorizontal` back to `MoreVertical` (a real
vertical three-dot ellipsis) — the previous swap was confirmed directly not what was wanted. Mobile header
spacing got real, measured reductions (logo-to-title gap 26px -> 14px; icon-row gap 6px -> 4px; each
mobile icon button's own box shrunk too, e.g. the bell 38px -> 34px). The desktop logo/wordmark got a real,
checked-first increase: `LogoSVG size={32}` -> `size={38}`, `WordmarkSVG width={107} height={16}` ->
`width={128} height={19}`. See DECISIONS.md's sixth 18 August 2026 entry for the full reasoning and the
real screenshot-verification details (375/768/1280/1920, light and dark, against the running dev servers
with the seeded `screenshot-demo@example.com` account).

19 August 2026 (production audit + first fix round) — `LANCERAOS_CLIENTS_INVOICES_PRODUCTION_AUDIT.md`
(dated 19 August 2026, project root) is a full production-readiness audit of this module, executed live
against a real running instance under the `superadmin` account — not a code-review-only pass. It found 3
CRITICAL, live-reproduced financial-data-corruption bugs (concurrent payments jointly overpaying an invoice
with no lock; a reachable "Undo Payment" action corrupting a refunded invoice into an impossible state) plus
9 further HIGH findings spanning concurrency, the freelancer-portal-preview guard, missing CSRF on client-
portal writes, and a systemic gap where the majority of invoice lifecycle events never reach `core.AuditLog`
despite CLAUDE.md's own Rule 10. Verdict: NOT READY. Two intentionally-corrupted invoices from the audit's
own live testing — `c6559f99-48b1-45e8-a562-76ab950f6500` / `INV-2026-0031` (`amount_paid=2100.00` on a
`1000.00` total) and `76472345-cdb5-4800-a2f0-6cc8ba1547e8` / `INV-2026-0025` (`status=refunded,
amount_paid=0.00, refunded_amount=300.00, outstanding_amount=900.00`) — remain in the database, deliberately
untouched, as historical before-evidence for the fixes below; they are not repaired by this pass (a real,
separate data-repair task, not undertaken here).

This same-day follow-up closed the audit's 4 top-priority findings (its own §26 "must fix before launch"
items 1-4; item 5, the WeasyPrint/Celery production-container verification, is an operational check outside
this pass's scope): **INV-003/DB-002** (concurrent payments overpaying an invoice) — every payment-recording/
status-mutating endpoint (`invoice_add_payment`, `invoice_mark_paid`, `invoice_claim_confirm`,
`invoice_cancel`, `invoice_refund`, `invoice_mark_bad_debt`) now runs its full read-check-write sequence
under a real, shared `select_for_update()` lock (`_get_locked_invoice`, `apps/invoices/views.py`), one
helper reused by all 6 rather than 6 independently-written locking blocks. **INV-009/FE-001** (Undo Payment
reachable on a terminal-status invoice) — `invoice_undo_payment` gained the same status guard its sibling
payment endpoints already had (reject cancelled/bad_debt/refunded/draft), and the frontend's own dead
`NO_PAYMENT_STATUSES` constant (defined, never actually used — the real gate had separately drifted and
omitted `refunded`) is now the single source of truth the More-menu gate reads from, not a second hand-
rolled copy. **INV-004** (invoice-number generation race) — a first attempt at a bounded retry (the audit's
own offered approach (b)) proved insufficient under real 8-way concurrent-request testing (independent
retries kept colliding with each other); switched to `select_for_update()` on the invoice's own `User` row
during number generation, the identical pattern `apps.users.models.Session.create_for_user` already
established for the same class of per-user-counter race. **INV-001** (stale total after clearing all line
items) — `recalculate_totals()`'s `if item_total > 0` guard is now unconditional, so a zero-item invoice
always resolves to a zero subtotal/tax/total, not a stale pre-edit value. All 4 fixes verified with GENUINE
concurrent-request tests (real Python threads, real separate DB connections, `TransactionTestCase` — not
sequential calls dressed up as concurrent) reconstructing the audit's own exact scenarios at higher
concurrency than originally reproduced, in a new `apps/invoices/tests/test_concurrency.py`; full
`apps.invoices` backend suite (646 tests) and frontend suite (220 tests, up from 215) both pass with no
regressions, production `vite build` clean. See DECISIONS.md's four 19 August 2026 "audit fix" entries
(one per finding) for the full before/after evidence and the alternatives each one considered.

19 August 2026 (production audit fix round 2 — INV-002, PORTAL-001, PORTAL-002) — closed 3 more findings
from the same 19 August 2026 audit (`LANCERAOS_CLIENTS_INVOICES_PRODUCTION_AUDIT.md`), backend-only this
round. **INV-002** (the AuditLog gap) — `apps/invoices/notifications.py` gained 8 real `@on(...)` handlers
(`InvoiceCreated`/`InvoiceFinalised`/`InvoicePaid`/`InvoicePartiallyPaid`/`InvoiceCancelled`/
`InvoiceRefunded`/`InvoiceMarkedBadDebt`/`InvoiceResent`), each reusing the pre-existing `InvoiceSent`
handler's exact shape (`User.objects.get` + `log_event(event, user=user, metadata={...})`), closing the gap
where 7 of 8 real lifecycle events left zero forensic trail — live-reconstructed and confirmed via a new
`apps/invoices/tests/test_audit_trail.py` querying `core.AuditLog` directly. **PORTAL-001** (the
freelancer-preview guard not checking ownership) — `apps.clients.portal.is_freelancer_previewing_portal`
now takes a required `owner_user_id` parameter and only returns `True` when the authenticated freelancer
session's own user actually matches it, closing the gap where a freelancer's own session combined with an
UNRELATED client's portal-session cookie was incorrectly treated as preview mode; all 5 real call sites in
`apps/invoices/views_portal.py` updated to pass `owner_user_id=invoice.user_id`. Verified with two genuinely
distinct real accounts (`apps/clients/tests/test_portal.py`'s new same-owner-vs-different-owner test, and a
new `CrossAccountFreelancerPreviewGuardTests` class in `apps/invoices/tests/test_portal.py` proving a real
client view/comment/claim/acknowledgment from an unrelated-freelancer-plus-portal-session combination now
behaves as a genuine client action, not suppressed or 403'd — the exact scenario the original audit flagged
as plausible but live-unverified). **PORTAL-002** (missing CSRF) — `portal_invoice_comments`/
`portal_invoice_claims`/`portal_invoice_acknowledge` (`apps/invoices/views_portal.py`) now call
`enforce_csrf_standalone(request)`, matching `apps/clients/views_portal.py`'s own established
`portal_logout`/`portal_logout_everywhere` pattern exactly; a new `PortalWriteEndpointsCSRFEnforcementTests`
class proves both directions — a real 403 with zero database side effect when the CSRF header is missing,
and unaffected real traffic when the token the frontend's shared Axios instance already sends is present.
Full backend suite: 776 passing (up from 759), no regressions; this round touched no frontend files. See
DECISIONS.md's three 19 August 2026 "audit fix, second round" entries for the full before/after evidence,
including the real test-design bug this pass's own AuditLog test caught and fixed along the way (a
loosely-scoped assertion that could grab the wrong invoice's event row).

19 August 2026 (design_data render path — closes PDF-001) — the design editor (Steps 8/8b) now
genuinely affects real invoice output, not just built-and-validated in isolation: a real, second
renderer (`apps/invoices/design_renderer.py` + `templates/invoices/dynamic_design.html`) reads
`InvoiceDesign.design_data` — every element position/size/style the canvas editor produces — and
actually renders it, closing a real audit finding (PDF-001) where `design_data`/`color_variant` were
validated and saved but never read by any real PDF/portal render path (only `base_template` was, to
pick one of the 3 static templates regardless of what a user actually built). Wired into
`pdf_generator.py`'s existing `render_invoice_pdf`/`render_invoice_portal_html` via one shared branch
(`_render_invoice_html`) — the 3 static templates remain the default, unchanged path; the dynamic
renderer only activates when a design's `design_data` is a real, structurally complete payload that
differs from the pure unedited seed for its own `base_template` (decided from `design_data` itself,
not `InvoiceDesign.source` — that field turns out not to reliably track whether a builtin design was
ever actually opened and edited, since the editor's own save call never sends it; see DECISIONS.md
for the full reasoning). Absolutely-positioned Zone 1, flow-based Zone 2 with real
`paired_side_by_side` two-column rows, the `modern.html` sidebar compromise (`style.sidebar: true`)
replicated as a real fixed, full-height, page-repeating container, and the same font-sourcing/
content-binding conventions (`FONT_CONTEXT`/`PORTAL_FONT_CONTEXT`, the same omit-when-unset rules)
the 3 static templates already established — no third, disconnected implementation. Verified with a
real 25-item multi-page stress test through this specific path and real PyMuPDF font-embedding
checks, plus zero regression to every invoice still on the 3 static templates (the overwhelming
majority of real `InvoiceDesign` rows today, since an untouched builtin pick is byte-identical to its
seed and deliberately still takes the faster static path). `color_variant` remains genuinely unused
by any render path — a pre-existing Step 8/8b gap, not touched by this pass, flagged in DATABASE.md
rather than silently left undocumented. Full `apps.invoices` suite: 700 passing (up from 671; 29 new
tests in `apps/invoices/tests/test_design_renderer.py`). See DECISIONS.md's 19 August 2026
"design_data render path" entry for the full design and reasoning.

19 August 2026 (SEV1 — the design-to-invoice assignment gap, same-day follow-up) — a real, direct
report that "NOTHING in the design editor actually works" was investigated from scratch, live, with
zero trust in any prior claim including this same document's own entry immediately above. Verdict,
stated plainly: that entry's claims were correct, and so were Step 8b's original "browser-verified"
editor claims — both re-proven live this pass (a real Chromium browser driven with Playwright against
the real dev servers, since no project run-skill existed for this app; a real drag AND a real
style-panel color change each independently survived a genuine fresh page reload). The actual, single
root cause was a third, OLDER, previously-undetected gap: `Invoice.design` was **never assigned by any
code path in the entire application** — confirmed against real production data before the fix, 82 real
invoices, 0 with `design_id` set, 13 real `InvoiceDesign` rows, 0 referenced by anything.
`InvoiceDesign.is_default` (the gallery's "Set as default" star, real since Step 8) was write-only —
set, never read, by anything, anywhere. Fixed: `invoice_create` now assigns the user's real default
design at creation time; `_finalise_invoice` backfills it for any pre-existing draft (all 32 real ones
in the database predate this fix); `_duplicate_invoice_core` carries a design forward like every other
copied field (Step 16's own recurring-generation override, reading the root's design live, still wins
unconditionally — verified with a real regression test). `DesignGallery.jsx`'s "Use this template" and
AI-seed upload now immediately set the result as the real default (matching the button's own name and
the report's own literal verification bar), and the gallery shows a real, live "Currently active for
new invoices: [Name] ([Template] — [Color])" banner — including an honest fallback state when nothing
is marked default, never silent. `InvoiceListSerializer` gained a real `design` field, previously
absent. Deliberately NOT built: a per-invoice design-override picker in the wizard (confirmed, still
genuinely absent — a real, separate, larger feature, named rather than silently added as unplanned
scope). A second, related, still-open gap surfaced but not fixed this pass: `color_variant` remains
completely inert even at design-CREATION time (a "Slate" pick produces `design_data` byte-identical to
"Sage") — real recoloring is a nontrivial content-design decision flagged for later, not rushed in.
Full `apps.invoices` suite: 710 passing (up from 700; 10 new tests in `apps/invoices/tests/
test_design_assignment.py`); full frontend suite: 224 passing; `vite build` clean. Verified live,
end to end, beyond the automated suite: a real invoice created through the actual `POST /api/invoices/`
endpoint automatically picked up a real edited (dragged + recolored) default design, and its real
rendered PDF contained the exact dragged coordinates. See DECISIONS.md's "SEV1 — the design-to-invoice
assignment gap" entry for the full investigation.

20 August 2026 (SEV1 — gallery previews + color_variant wiring) — another real, direct report:
a screenshot showing all 3 gallery template cards rendering the exact same generic thumbnail, not
reflecting the real template or the selected color swatch at all. Item 0 (verify first): base_template
selection itself already worked correctly for a genuinely new invoice — but a real, separate,
previously-undetected edge case was found and fixed: a still-`draft` invoice created BEFORE any default
design existed showed stale colors in its own LIVE preview even after a default was set, since the prior
round's backfill only ran at finalise. Fixed with `pdf_generator._effective_design`, a read-time-only
fallback to the user's current default for `draft`-status invoices exclusively — never past draft, where
the frozen-PDF guarantee holds absolutely (stated plainly, with real evidence from Ali's own account: all
29 of his non-draft invoices are permanently frozen at plain Professional colors and will never
retroactively change, by design — only his 1 remaining draft benefits). Item 1: the gallery's preview
cards (`DesignCanvasPreview.jsx`, now deleted) never received the selected color swatch at all and
rendered every element as a near-identical low-opacity gray box — fixed with a real backend HTML render
(`apps/invoices/design_preview.py`, 2 new endpoints, both `@xframe_options_exempt` like
`invoice_preview_as_client`) reusing the EXACT SAME `render_html_for_design` a real invoice uses, real
sample data, the user's own real logo — embedded via a scaled `<iframe>` (`DesignLivePreview.jsx`) that
updates live on every swatch click with zero page reload. Item 2: `color_variant` was genuinely inert
everywhere — traced to the 3 static templates using hardcoded hex throughout (not CSS custom properties,
confirmed directly), with a useful discovery along the way: each template's own hardcoded brand-accent
hex was already byte-identical to its own `COLOR_VARIANTS` `'default'` entry, making a real, contained
Django-template-variable substitution sufficient (`design_primary_color`/`design_secondary_color`,
resolved once via the same `_effective_design` + a new `design_seeds.resolve_design_colors`, shared by
both the static and dynamic render paths — plus a real pre-existing inconsistency in the dynamic
renderer's own sidebar CSS, hardcoded to Modern's colors regardless of the actual design's base_template,
caught and fixed the same pass). Verified live, all 9 real (template × color) combinations: gallery
screenshots showing 3 genuinely distinct template layouts, a live swatch-click color update with no
reload, and a real invoice created through the actual API rendering a PDF that visually matches its
gallery card exactly (plum sidebar + mint total pill, screenshotted directly). Full `apps.invoices` suite:
730 passing (up from 710; 20 new tests in `apps/invoices/tests/test_design_color_and_preview.py`); full
frontend suite: 224 passing (`DesignCanvasPreview.jsx` deleted, no test file existed for it); `vite
build` clean. See DECISIONS.md's 20 August 2026 "SEV1 — gallery previews + color_variant wiring" entry.

20 August 2026 (SEV1 — canvas editor disconnected from the real thing) — a real, direct report: the
canvas editor showed generic gray placeholder boxes (no real template, no real font, no real user
data), and resizing an element in the canvas visibly broke the real rendered invoice — investigated as
one root cause: synthetic placeholder content/fonts with zero relationship to real content/font
metrics, not a coordinate-math bug (the mm↔px conversion itself was already correct). Fixed by sourcing
each canvas element's actual editable content from the real backend-rendered HTML fragment
(`design_renderer.render_editor_canvas_html`/`render_editor_element_html`, 2 new endpoints,
`apps/invoices/design_preview.py`) — the same real freelancer profile data (`build_preview_context`)
the gallery's own preview cards already use, sample data only for genuinely invoice-specific fields
(client, line items, dates) — fetched once at editor load and again (debounced) on every style-panel
edit, using GrapesJS's own "raw content" mechanism rather than rewriting the already-correct
position/size component-tree builder. Verified live, exact match not approximate: resized Client Info
on a real "Minimal" design from 85mm×26mm to a measured 90mm×45mm target (saved as 89.96mm×44.98mm),
and the real rendered invoice's HTML showed the identical `left:17.99mm; top:47.89mm; width:89.96mm;
height:44.98mm;` — byte-for-byte. Repeated for a second, independent "Professional" design (Dates
element, 75mm×28mm target, saved as 74.88mm×28.05mm, real render showed the identical values) — two
templates, two element types, two exact matches. One honest, flagged automation gap: driving GrapesJS's
own resize-handle mouse-drag via synthetic Playwright events never registered a size change despite
correct hit-testing/rendering and an unmodified `resizable` config; the identical model-level mutation
the Resizer performs on drag-end was invoked directly to prove the save/render chain is correct
independent of how the resize is triggered — recorded as an unresolved automation limitation, not a
confirmed product bug. Backend: 752 passing (22 new, `test_design_editor_canvas.py`, incl. a full
editor-output-vs-real-invoice-output round-trip test). Frontend: `vitest` (18/18) + `vite build` clean.
See DECISIONS.md's 20 August 2026 "SEV1 — canvas editor loads a disconnected abstraction" entry.

App: apps/invoices/ (+ apps/clients/ for the Client CRM — see below; apps/payments/ supplies the
currency-conversion anchor both depend on)

The most important module. Two closely related features in one app.

Invoice Generator — built (apps/invoices/), including real PDF rendering, email delivery still not:
Invoice creation in any currency with no hardcoded choices (validated in the serializer layer via
apps.clients.serializers.validate_currency_code, reused directly rather than duplicated). Line items
(InvoiceItem) with quantity and unit price; `recalculate_totals()` derives subtotal/tax/total from
them, ported directly from v1. Tax rate and discount at invoice level, with total clamped to never
go negative if a discount exceeds subtotal+tax. Anchor-currency conversion (`rate_to_usd_at_issue` +
a snapshot FK, locked in by `invoice_finalise`/`invoice_mark_sent`) replaces v1's PKR-specific rate
tracking — conversions are computed live from ExchangeRateSnapshot history, never stored at payment
time; `capture_issue_rate()` attaches a snapshot for USD invoices too (Step 7b fix), so this line
shows correctly even when the invoice currency is USD and the client's isn't. The three PDF
templates (`apps/invoices/templates/invoices/{professional,minimal,modern}.html`) are built, wired
to real Invoice/Client/InvoiceItem/FreelancerProfile data, and actually rendered to real PDFs via
WeasyPrint (`apps/invoices/pdf_generator.py`, Step 7b) — real embedded/subsetted custom fonts
(IBM Plex Sans/Mono, Source Serif 4, Space Grotesk), a real QR code (base64 data URI, ported from
v1's `generate_qr_image`) encoding `Invoice.payment_page_url`, and `FreelancerProfile.signature_url`
(new field, mirrors `logo`'s exact pattern) rendering when set. `GET /api/invoices/<pk>/pdf/`
live-renders for draft/created invoices and redirects to a frozen, stored Cloudinary `pdf_url` for
sent-or-beyond invoices, populated exactly once by `invoice_mark_sent`. Template selection is an
interim default (`FreelancerProfile` default-template setting checked first, then `'professional'`)
until Step 8b's editor lets a real `InvoiceDesign` get picked per invoice. The real `/send/` action
and the manual `mark-sent` dropdown flip both exist now, but only the latter is built (the former
needs the email engine).

Invoices start as a draft with NO invoice number at all — `invoice_finalise` (draft -> created) is
what assigns the real INV-YYYY-NNNN, confirmed against `invoice_duplicate`'s own behavior (which
resets invoice_number on the copy it makes). Editing (PUT) and hard-deleting (DELETE) are only
permitted on draft (edit) or draft/created (delete) invoices — enforced server-side with a 403, not
frontend-trusted, and covered by a dedicated regression-test category per status value.

Invoice status lifecycle: draft -> created -> sent -> viewed -> partially_paid -> paid, with
cancelled/refunded/bad_debt as terminal states reachable from most of those (cancel/bad-debt only
from sent-or-beyond; refund only from paid/partially_paid). There is deliberately NO stored
`overdue` status — a real v1 bug (a nightly task that overwrote status to `'overdue'`, destroying
the real underlying status) is fixed by never writing that value anywhere; `days_overdue` is a pure
read-time property layered on top instead. `Invoice.update_paid_status()` (ported from v1, fix
applied) enforces every payment-driven transition. Cancelled, refunded, and bad_debt invoices are
never modified by payment operations — verified directly with tests, including for `refunded`, a
status v1 never had at all so its own guards never covered it.
The manual "mark as sent" dropdown flip (`invoice_mark_sent`) requires an explicit confirm plus a
reminders on/off choice, and deliberately never sets `sent_via_platform` — that flag is reserved for
the real `/send/` action alone (Step 10) and only gates automated reminders, confirmed against its
own field documentation.

Partial payments (InvoicePartialPayment): multiple partial payments per invoice, each tracked with
amount, currency, an anchor-currency rate_to_usd, source, and date (the date must fall between the invoice's
issue_date and today, both inclusive, PKT — one shared rule, `serializers.validate_payment_date_for_invoice`,
also applied to client payment claims; see the 21 September 2026 entry below). Status updates automatically via
update_paid_status() as payments are recorded or removed. "Mark paid" pre-fills the full outstanding
balance as a real payment record (never a bare status edit) via the same flow. Undo removes exactly
the most-recently-recorded payment and restores the exact pre-payment status — repeatable, walking
back through multiple payments one at a time; undoing a payment recorded more than 7 days ago
requires an explicit confirmation flag (this app's own judgment call, not spec-pinned). **Update, 07 November 2026
(Payments core): the `payment` FK now exists** — `InvoicePartialPayment.payment` -> `payments.Payment`, `PROTECT`,
related_name `invoice_allocations`. A partial payment is now an ALLOCATION of a ledger Payment ("money received is a
Payment; an invoice allocates it"). `InvoicePartialPayment.save()` creates the ledger row automatically for any new
allocation saved without one (so no code path can forget it), the rate comes from the payment DATE's nearest snapshot (not
today's), and Undo payment also removes the ledger row when it was created by the invoice itself (a linked manual/imported
payment survives an undo, unallocated). `views._lookup_rate_to_usd` is gone. See Module 3 below.

Dashboard KPIs (`GET /api/invoices/summary/`) — Outstanding / Total Paid this month / Past-Due —
and the AR aging report (Current/1-30/31-60/61-90/90+ days, the "broader version": every unpaid
invoice regardless of how it was sent) are both built. The summary endpoint's exact
sent_via_platform-gating rules couldn't be verified against their original source document (not
present in this repo); built fully unconditional instead, on the one piece of concrete evidence
available (`sent_via_platform`'s own field docs say it only gates reminders) — see DECISIONS.md.

Recurring invoices: model fields exist (is_recurring, recurring_interval_days — 6 options kept from
v1, recurring_auto_send, parent_invoice, next_recurring_date) and pause/resume actions are built, but
the Celery Beat generation task does NOT exist yet.

Payment reminders: InvoiceReminder table exists (ported directly from v1, unique per invoice per
reminder number), toggle-reminders is built, but the escalating-reminder Celery task does NOT exist
yet.

Public invoice page: `view_token` exists on Invoice (unique, indexed, unguessable) but the actual
public page/endpoint does NOT exist yet (needs the client portal, Step 11). InvoiceViewEvent (view
tracking) and InvoiceComment (new — the unified two-way message thread replacing v1's complete
absence of messaging) and PaymentClaim (ported directly from v1) all exist as tables with no
comment-posting/claim-confirm view layer yet either — invoice_timeline (built) surfaces views,
reminders, and payments today, and will pick up comments/claims additively once those steps land,
with no change to entries already there.

Client CRM — backend built (apps/clients/); frontend: Clients.jsx/ClientDetailPanel.jsx:
Client records with name, email, company, address, phone, country, default currency (no hardcoded
choices — validated against apps.payments' ExchangeRateSnapshot instead, so a new currency is a
data change, never a migration), default payment terms, and a freeform notes field. A separate
ClientNote model holds structured, timestamped, freelancer-authored notes (private, never
client-visible) — distinct from the single freeform field on the client record itself. ClientTag is
a minimal user-scoped label (name + hex color), many-to-many with Client.
Archive (is_active=False) instead of delete — deletion is a separate, later, invoice-preserving-by-
default action that needs apps/invoices to actually have that choice. Flag problematic clients
manually, with a reason and one of three flag types (payment_risk/communication/other); an
auto_flagged field is reserved on the model for a future score-threshold-derived version of this,
but no logic fires it yet.
Reliability score: computed via Client.payment_stats, weighted and transparent, shown with a
breakdown by outcome — +5 paid on/before the due date, -3 paid 1-30 days late, -10 paid 31+ days
late, -20 bad_debt; cancelled/refunded invoices excluded entirely (not counted at all, not scored
zero); the score itself is the NORMALIZED AVERAGE across qualifying invoices (paid or bad_debt
outcomes only), never a raw sum. See DECISIONS.md (08 August 2026) for the full formula reasoning.
Per-client money figures (02 October 2026 — Clients list alignment, Part A): `Client.payment_stats`
(`Client.compute_payment_stats()`, `apps/clients/scoring.py`) is the SINGLE source of truth behind the
client list, `GET /api/clients/{id}/analytics/`, the detail panel, and tag attach/detach responses — it
returns `currency` (the client's own `default_currency`; every money figure is denominated in it),
`total_invoiced`/`total_paid`/`invoice_count` (CORRECTED semantics: drafts, cancelled and refunded are no
longer counted, and amounts are converted per invoice instead of raw-summed across currencies — the old
figure could read "PKR 10,881" for a client invoiced in USD and PKR), plus `outstanding` (= the
`sent`/`viewed`/`partially_paid` set, same as the Invoices KPI strip), `overdue_amount`/`overdue_count`
(the same definition as `invoice_list`'s `?overdue=true`), and `unconverted_count` (invoices that cannot be
honestly converted and so contribute to no money figure — never guessed, never silently dropped). Money
values serialize as JSON numbers, as before. Conversion is `core.money.convert_amount` (frozen
`rate_to_usd_at_issue` into USD, one current snapshot out; a USD invoice needs no rate), promoted from
`apps/invoices/views.py` so `apps.clients` never imports `apps.invoices`. Invariant (02 October 2026, Part A2):
a non-draft USD invoice (`rate_to_usd_at_issue`) and every USD payment (`rate_to_usd`) always store rate exactly 1 —
`Invoice.save()`/`InvoicePartialPayment.save()` fill a missing USD rate, migration `0022_backfill_usd_rates` fixed the
legacy rows, and the analytics trend/top-clients readers now go through `convert_amount` like every other reader
(no hand-rolled `rate is None` skips). Non-USD rows with no rate stay unconverted by design — never guessed.
The status sets this depends on are
mirrored in `apps/clients/scoring.py` and guarded by `apps/invoices/tests/test_client_status_drift.py`.
List/search/filter/sort: filter by active/flagged/archived/all/new_this_month/with_overdue (clients with
at least one overdue invoice — a real annotation-based filter since 02 October 2026; it used to return an
empty list unconditionally); search by name/email/company; sort by name/recent/total_invoiced ("Highest
Value")/overdue ("Most Overdue") — the last two are real DB-level USD rankings (frozen rates, ties broken
by name then pk) since 02 October 2026, they used to silently fall back to name-sort. The list endpoint's
query count is constant regardless of page size (prefetch + one snapshot lookup per request), asserted by
a test.
Clients list UI (02 October 2026 — Clients list alignment, Part B): `Clients.jsx` now renders a real table
(`frontend/src/components/ClientTable.jsx`: Client | Tags | Invoices | Invoiced | Outstanding | Reliability |
row-actions menu) on desktop and the existing card grid at ≤768px, via the same `.list-desktop`/`.list-mobile`
CSS toggle Invoices uses — the whole row opens the detail panel, and the per-row menu holds Flag/Archive/Restore.
Every th/td/wrapper/row-hover style comes from `frontend/src/components/listTableStyles.js`, shared with
`InvoiceTable.jsx` so the two list tables cannot drift. Money is formatted with `payment_stats.currency` (via
`clientHelpers.formatClientMoney`), never `client.default_currency`; invoices excluded for lack of an exchange rate
(`unconverted_count`) show an Info icon with the same wording `InvoiceAnalytics.jsx` uses; an overdue client shows a
red "N overdue" line (amount when convertible, the count otherwise). The detail panel's stat cards follow the same
rule and say the Invoices count excludes drafts/cancelled/refunded. Known, deliberately kept inconsistencies:
the list converts with the invoice's frozen source rate + today's target rate while the statement PDF uses a
per-invoice snapshot, so their totals can differ; the loading skeleton is still a card grid on desktop (as on
Invoices); clickable table rows are not keyboard-operable (neither table).
Client panel -> Invoices page (02 October 2026 — Part C): `ClientDetailPanel.jsx`'s Invoices-tab rows are real
`<Link>`s to `/invoices?invoice=<id>` and its quick-actions row leads with a "New Invoice" `<Link>` to
`/invoices?new_for_client=<client id>` (disabled, with an explanatory title, for an archived client). `Invoices.jsx`
resolves both in ONE mount effect: `?invoice=<id>[&tab=details|timeline|claims|comments]` fetches the invoice and routes
BY STATUS exactly as a list-row click does (a draft opens `NewInvoiceWizard` in edit mode, everything else the detail
panel, on the given tab); `?new_for_client=<id>` fetches the client and opens the wizard with its new `initialClient`
prop, pre-filled via the shared `invoiceHelpers.applyClientToInvoiceForm` (the same mapping a search-pick uses; it does
NOT apply default_payment_terms). A bad/foreign id shows "That invoice/client could not be found."; an archived client
shows "Restore this client before creating an invoice for them." (the API itself would accept it). The params are
cleared with `replace`; a request id guards against stale responses. Notification `action_url`s of the form
`/invoices?invoice=` (comment_posted, payment_claim_submitted, invoice_acknowledged, invoice_escalation_required,
recurring_invoice_generated) all flow through the same effect — `recurring_invoice_generated` can target a DRAFT (auto-send
off), which now opens the wizard instead of the draft-in-panel path DECISIONS.md treats as unreachable. Also fixed:
`InvoiceTable`'s rows never showed a hover state (an inline `background: 'transparent'` beat the `:hover` rule).
Client statement PDF is built (Step 19 — see this module's own Step 19 entry above and the
Key API endpoints list below). One-time-client conversion (the spec's own `convert-one-time`
endpoint) is NOT built yet — scoped to a later step in this module's build order.

Client Portal (secure, magic-link-authenticated):
SUPERSEDED from this section's original PIN-based description — see
DECISIONS.md's 13 August 2026 entry. The real, built design (Step 11,
matching INVOICES_CLIENTS_TECHNICAL_SPEC.md's own ClientPortalSession
spec) has no PIN anywhere: Client.portal_token is a persistent,
non-expiring credential (not a 6-digit code, never re-issued) that IS
the magic link itself. Visiting it mints/renews a real
ClientPortalSession — hashed cookie token, never stored raw, sliding
60-day window from last use (not 30, and not fixed-from-issue). New
device: client self-serves a fresh copy of the SAME still-valid link via
"Resend PIN" -> now "request-link" (POST /api/clients/portal/request-
link/, rate-limited 5/email/hour + 20/IP/hour) - freelancer not
involved. Existing sessions on other devices remain active when a new
one is minted. "Log out everywhere" available (revokes every session
for that client at once). An invoice's own view_token link is the
SECOND real portal entry point (Step 12) alongside Client.portal_token —
visiting any invoice link mints/renews the same ClientPortalSession for
a saved client (one click grants access to the client's entire portal,
not just that invoice); a one-time client's invoice (client=null)
creates NO session at all, scoped to that exact invoice's own
view_token only, per the spec's "no portal, no session" rule. The
freelancer-own-session guard
(apps.clients.portal.is_freelancer_previewing_portal, built standalone
in Step 11) is now wired to its first real call sites (Step 12): the
Sent->Viewed status transition and InvoiceViewEvent logging, both gated
by one shared check inside portal_invoice_view_html
(apps/invoices/views_portal.py) — neither ever fired from any real
request path before this. Preview-as-Client (freelancer-facing, inside
the authenticated app) is a structurally separate endpoint
(invoice_preview_as_client) that reuses the same HTML renderer but never
mints a session or logs a view, with its own "You're previewing as
[client]" banner rendered as pure React chrome around an iframe.

Portal shows (Step 12, built): invoice list (GET /api/invoices/portal/me/)
and the real rendered invoice document (GET /api/invoices/portal/view/<token>/,
the SAME Django template the PDF renders, with browser-fetchable
/static/ font URLs instead of WeasyPrint's file:// ones — see
DECISIONS.md's "one HTML/CSS renderer" entry). Payment history and the
two-way message thread are NOT built yet — Steps 13/14.

Client Messaging (inside portal) — BUILT, Step 13:
Full two-way chat thread between client (in portal, ClientPortal.jsx's
per-invoice Messages panel) and freelancer (InvoiceDetailPanel's
Comments tab) — real InvoiceComment rows via GET/POST
/api/invoices/{id}/comments/ (freelancer) and
/api/invoices/portal/{id}/comments/ (client, portal-session-
authenticated), plus a real inbound email-reply webhook
(POST /api/invoices/email/incoming/, apps/invoices/views_email.py,
authenticated via a CLOUDFLARE_WEBHOOK_SECRET shared-secret header) that
turns a reply to reply+<view_token>@lanceraos.com into the same thread,
tagged source='email_reply'. No account needed for client — messages
tied to the portal session. Real-time delivery via WebSocket
(ws/invoices/thread/<view_token>/, apps/invoices/consumers.py's
ClientThreadConsumer — dual auth, freelancer JWT cookie OR portal
session cookie, see DECISIONS.md), with a 15s polling fallback in the
frontend if the socket doesn't connect. No edit/delete endpoint exists
for InvoiceComment anywhere, by design (immutable, verified with a real
405 test on both endpoints). One image attachment per comment (Cloudinary,
same validation discipline as logo/signature uploads).
When client sends a message: immediate in-app notification to freelancer
(gated by their own notif_client_messages toggle). If EITHER side's
comment is still unread after exactly 1 hour: one batched reminder email
(apps/invoices/tasks.py's notify_unread_comments, every 15 min, ONE email
per invoice covering everything unread at that threshold, never one per
comment) — routed through send_email (freelancer recipient) or
send_client_facing_email (client recipient), see DECISIONS.md for why
those differ. No further reminders (InvoiceComment.unread_reminder_sent_at
is the real "already notified" marker). NOTE: unlike this paragraph's
original wording, only ONE in-app bell notification fires per client
comment (the immediate one) — there is deliberately no SECOND bell ping
at the 1-hour mark alongside the email; see DECISIONS.md's 14 August
entry for the full reasoning and how to close this gap if it matters
later.

Key API endpoints — apps/clients/ (built, real):
- GET/POST /api/clients/ (filter/search/sort per the Client CRM section above; ?currency= added
  17 August 2026, a real WHERE-clause filter on Client.default_currency)
- GET /api/clients/currencies/ (17 August 2026 — distinct default_currency values in use, real query,
  populates the list's own currency filter dropdown)
- GET/PUT /api/clients/{id}/
- POST /api/clients/{id}/archive/ + /restore/ + /flag/
- GET/POST /api/clients/{id}/notes/ + PUT/DELETE /api/clients/{id}/notes/{note_id}/
- GET /api/clients/{id}/analytics/ (payment_stats + reliability breakdown)
- GET/POST /api/clients/tags/
- POST /api/clients/{id}/tags/{tag_id}/attach/ + DELETE /api/clients/{id}/tags/{tag_id}/

Key API endpoints — apps/clients/ portal auth (built, real — Step 11; distinct from
INVOICES_CLIENTS_TECHNICAL_SPEC.md Section 7's eventual unified /api/portal/... surface, which needs
Invoice.view_token support this app deliberately doesn't have yet — see DECISIONS.md):
- GET /api/clients/portal/{token}/ (magic-link entry via Client.portal_token; mints/renews a
  ClientPortalSession; returns client identity only, not an invoice list)
- POST /api/clients/portal/request-link/ (self-serve resend, rate-limited 5/email/hr + 20/IP/hr)
- POST /api/clients/portal/logout/ + /logout-everywhere/ (both require a valid current portal session)

Key API endpoints — apps/clients/ portal notifications (built, real — the Client Notification Bell,
Client Portal Redesign Phase 5; backend only, no frontend/WebSocket consumer built this pass):
- GET /api/clients/portal/notifications/ (this client's own notifications, newest first,
  read/dismissed state included; real 401 with no valid session)
- POST /api/clients/portal/notifications/{id}/mark-read/
- POST /api/clients/portal/notifications/mark-all-read/
- POST /api/clients/portal/notifications/dismiss/ (body: {"ids": [...]})

Key API endpoints — apps/invoices/ (built, real):
- GET/POST /api/invoices/
- GET/PUT/DELETE /api/invoices/{id}/ (PUT: draft only; DELETE: draft/created only — both 403 otherwise)
- GET /api/invoices/{id}/pdf/ (live-render for draft/created; redirect to stored pdf_url for sent+)
- POST /api/invoices/{id}/finalise/ + /mark-sent/ + /mark-paid/
- POST /api/invoices/{id}/payments/ + DELETE /api/invoices/{id}/payments/undo/
- POST /api/invoices/{id}/cancel/ + /refund/ + /bad-debt/ + /duplicate/
- POST /api/invoices/{id}/toggle-reminders/ + /pause-recurring/ + /resume-recurring/
- GET /api/invoices/{id}/timeline/
- GET /api/invoices/summary/ (?period=/?currency= added 17 August 2026 — KPI-strip-only period window
  + currency override, see this module's own 17 August entry above) + /exchange-rate/ (/aging-report/
  removed 16 August 2026 — see DECISIONS.md)
- GET /api/invoices/currencies/ (17 August 2026 — distinct invoice currencies in use, real query,
  populates the list's own currency filter dropdown; ?currency= also added to GET /api/invoices/
  itself, a real WHERE-clause filter)
- GET/POST /api/invoices/presets/ + GET/PUT/DELETE /api/invoices/presets/{id}/
- POST /api/invoices/presets/{id}/set-default/ + /create-invoice/
- ~~GET/POST /api/invoices/designs/ + GET/PUT/DELETE /api/invoices/designs/{id}/~~ /
  ~~POST /api/invoices/designs/{id}/set-default/ + /designs/duplicate/~~ / ~~POST
  /api/invoices/designs/ai-seed/~~ — **all REMOVED, Post-Reversion Polish, 12 September 2026** (the
  whole `designs/*` route group and `InvoiceDesign` itself are gone; "Use this template" is a
  direct `PUT /api/auth/profile/` — see this module's own 12 September 2026 entries and
  DECISIONS.md). Struck through here rather than deleted from this list, since the paragraphs
  immediately below still describe the Step 8/8b/9 system these endpoints belonged to as real
  history.
- GET /api/invoices/templates/ (**13 September 2026, Template Gallery Foundation** — the real
  replacement read surface: a static, `IsAuthenticated`, read-only catalog of selectable templates
  from `apps.invoices.template_manifest`, explicitly not a per-user-row endpoint like the one it
  replaces)
- POST /api/invoices/signature/ (classical Pillow background removal, not AI — preview-then-commit
  via a `commit` flag on the same call; writes FreelancerProfile.signature_url/signature_public_id,
  Step 7b's fields. Backend only — no frontend upload UI yet, see DECISIONS.md)

Key API endpoints — apps/invoices/ portal content (built, real — Step 12; imports
apps.clients.portal's session utility, never the reverse — see DECISIONS.md):
- GET /api/invoices/portal/me/ (the resolved client's own invoice list — minimal, client-safe
  serializer, never the freelancer-facing InvoiceListSerializer; excludes draft/created as of 18
  August 2026's second pass — a client only ever sees an invoice once it's actually been delivered
  by some real means, see DECISIONS.md)
- GET /api/invoices/portal/<uuid:pk>/ (a single invoice's client-visible detail; real 404, not 403,
  for another client's invoice)
- GET /api/invoices/portal/view/<str:view_token>/ (REWORKED 18 August 2026, second pass — see
  DECISIONS.md's frozen-PDF-vs-live-render entry: serves the ACTUAL FROZEN PDF inline once one
  exists — same bytes the /pdf/ sibling below serves — never a live re-render of
  build_portal_context/render_invoice_portal_html from current invoice+profile data; a real 503
  with a specific message when nothing's frozen yet, never a fallback render. Still mints/renews a
  real ClientPortalSession for a saved client, creates none for a one-time client; still where the
  Sent->Viewed transition + InvoiceViewEvent logging fire, unconditionally regardless of which
  branch produced the response, gated by the freelancer-own-session guard built ahead of time in
  Step 11. Reached today via the frontend's own /invoice/:token route, InvoiceView.jsx, which
  fetches this as a blob and hands the browser a same-origin blob: URL — never linked to directly,
  never exposing this URL itself to a client)
- GET /api/invoices/portal/view/<str:view_token>/pdf/ (18 August 2026 — real, public, side-effect-free
  PDF download for InvoiceView.jsx's own Download button; same view_token-is-the-credential trust model
  as the HTML view beside it, AllowAny, real 404 for an unknown token; proxies real bytes via
  fetch_invoice_pdf_bytes rather than redirecting, so it works even under this account's real
  Cloudinary raw/PDF-delivery ACL restriction)
- GET /api/invoices/portal/view/<str:view_token>/payment-details/ (21 September 2026 — public, read-only,
  AllowAny, view_token-is-the-credential like its two siblings above; the data behind the frontend's
  /invoice/<token>/pay/ page. Business name + invoice number/status/currency/total/outstanding +
  `accepts_payment` + `payment_methods`, only methods actually configured, only their non-blank fields.
  Reads the freelancer's LIVE FreelancerProfile — deliberately NOT frozen like the invoice document —
  and answers `Cache-Control: no-store`. NO session minting, NO Sent->Viewed, NO InvoiceViewEvent, no
  freelancer-preview guard (it changes no invoice state, so there is nothing to misattribute). draft -> 404;
  a paid/cancelled/refunded/bad_debt invoice returns an empty `payment_methods`; generous 120/hour/IP limit.
  Built by apps/invoices/payment_details.py's PAYMENT_METHOD_SPECS allowlist — never iterates profile fields,
  so wise_access_token/wise_refresh_token and other credentials cannot leak by construction)
- GET /api/invoices/{id}/preview-as-client/ (freelancer-facing, IsAuthenticated — renders the same
  HTML inside the authenticated app; never mints a session, never logs a view — the one remaining
  real consumer of render_invoice_portal_html, since portal_invoice_view_html no longer calls it)

Key API endpoints — apps/invoices/ Comments (built, real — Step 13):
- GET/POST /api/invoices/{id}/comments/ (freelancer side — IsAuthenticated; GET marks unread
  client-authored comments read_by_freelancer_at)
- GET/POST /api/invoices/portal/{id}/comments/ (client side — portal-session-authenticated, rate
  limited 15/hour per client session; GET marks unread freelancer-authored comments read_by_client_at)
- POST /api/invoices/email/incoming/ (the inbound email-reply webhook — CLOUDFLARE_WEBHOOK_SECRET
  shared-secret header required; parses reply+<view_token>@lanceraos.com, rejects untrusted/malformed
  input with real 400/403/404s, see DECISIONS.md)
- WS ws/invoices/thread/<view_token>/ (apps/invoices/consumers.py's ClientThreadConsumer — dual
  auth: freelancer JWT cookie via the existing global CookieJWTAuthMiddleware, OR a portal-session
  cookie checked inside the consumer itself; view_token, not pk — see DECISIONS.md)
- No edit/delete endpoint exists anywhere for InvoiceComment, by design (immutable)

Key API endpoints — apps/invoices/ Payment Claims (built, real — Step 14; also closed a real Step 13
gap in this same pass — the freelancer-preview guard was never wired into portal_invoice_comments,
see DECISIONS.md):
- POST /api/invoices/portal/{id}/claims/ (portal submission — portal-session-authenticated for a
  saved client, OR reachable for a one-time client via that exact invoice's own view_token supplied
  in the request body, matching Step 12's own precedent since a one-time client has no
  ClientPortalSession possible at all; rate limited 5/hour, tighter than comments; rejects the
  freelancer-preview-mode case with a real 403; payment_date must be between the invoice's issue_date and today,
  both inclusive (21 September 2026, the same shared validator freelancer payment recording uses — rejected at
  submission, never accepted as pending); amount_claimed capped at the invoice's real current
  outstanding_amount at submission time, 16 August 2026 second verification-pass fix — see DECISIONS.md.
  18 August 2026, second pass: rejects outright with a specific message when a real pending claim
  already exists for this invoice, or when outstanding_amount is already 0 — and every OTHER
  validation error on this endpoint now surfaces its real, specific message under a flat top-level
  `error` key instead of DRF's default field-keyed shape, which ClientPortal.jsx's ClaimModal was
  never actually able to read — a real, confirmed bug that silently swallowed every specific error
  message this endpoint ever built, not just the two new checks; see DECISIONS.md)
- GET /api/invoices/portal/{id}/claims/ (16 August 2026 second verification pass — real, confirmed
  gap: a client previously had no way to see whether their own submitted claim was confirmed/
  rejected. Same access model as the POST above, including the one-time-client path — via
  ?view_token= in the query string there, since a GET has no body. Reuses PaymentClaimSerializer
  directly, the same freelancer-facing read representation, since none of its fields are sensitive
  to the client who submitted them)
- GET /api/invoices/{id}/claims/ (freelancer list)
- POST /api/invoices/{id}/claims/{claim_id}/confirm/ + /reject/ (freelancer review — confirm creates
  a real InvoicePartialPayment via the exact same InvoicePartialPaymentSerializer +
  update_paid_status() path invoice_add_payment/invoice_mark_paid already use, so a stale claim that
  no longer fits the invoice's current outstanding balance is rejected with a real error rather than
  silently over-crediting; reject has zero financial effect and requires a real review_note reason;
  both require confirm:true)
- Both payment_claim_submitted (bell + immediate email to the freelancer, gated by notif_payments)
  and payment_claim_confirmed (immediate email to the client only, no bell — the freelancer
  triggered it themselves) are real, wired notification tiers.

Key API endpoints — apps/invoices/ Client Acknowledgment (built, real — Step 15):
- POST /api/invoices/portal/{id}/acknowledge/ (same saved-client-session-or-one-time-client-view_token
  access model as claims, via a shared _resolve_portal_write_access helper; idempotent — a repeat
  call returns the existing client_acknowledged_at with a 200, never an error; no unacknowledge path
  exists anywhere; rate limited 5/hour; rejects the freelancer-preview-mode case with a real 403)

Key API endpoints — apps/invoices/ Recurring Invoices (built, real — Step 16):
- Celery task apps.invoices.tasks.generate_recurring_invoices, daily at 8:30 AM PKT — series settings
  (interval/auto_send/design) read live from Invoice.get_recurring_root() at generation time, never
  copied onto a generated child; calendar-month-accurate advancement for 2-month/quarterly/annual
  intervals; per-invoice failure isolation with 3-strikes auto-pause (recurring_failure_count)
- PUT /api/invoices/{id}/ — a recurring ROOT invoice past its own draft status may still change
  exactly recurring_interval_days/recurring_auto_send here ("edit the whole series going forward"),
  via a narrow RecurringSeriesSettingsSerializer allowance; every other field/invoice still hits the
  ordinary is_editable 403

Key API endpoints — apps/invoices/ Escalation + Formal Notice (built, real — Step 17):
- escalation_required was already being set correctly by Step 10's reminder task at the real day-30
  threshold — only the notification handler (invoice_escalation_required, bell + immediate email)
  was missing; built this pass
- POST /api/invoices/{id}/dismiss-escalation/ (clears the PROMPT only — escalation_required itself,
  the historical fact, is never reset; idempotent)
- POST /api/invoices/{id}/send-formal-notice/ (manual-only, confirm:true, gated on
  escalation_required OR status='bad_debt', AND on the CURRENT status being sent, viewed, partially_paid or bad_debt — 12 December
  2026, formal_notice_status_allows(); escalation_required is never cleared, so a paid or cancelled invoice is otherwise refused
  only by this; a real, distinct, firmer-toned email reusing the same
  send-email routing chain every other invoice email uses; tracked via formal_notice_sent_at, never
  blocks a deliberate re-send; a real, server-enforced FreelancerProfile.formal_notice_enabled kill
  switch, not just hidden client-side — Settings > Business's "Invoicing Defaults" card. A successful
  send now ALSO sets escalation_dismissed=True, 20 September 2026 — see DECISIONS.md — so dismiss-
  escalation is no longer the only way the banner clears; escalation_required and this endpoint's own
  eligibility check are both untouched by that change)

Key API endpoints — apps/invoices/ Analytics (built, real — Step 18):
- GET /api/invoices/analytics/?months=<int> (default 6, clamped [1,24] — month-over-month
  invoiced/collected trend via real grouping queries, top 5 clients by USD-converted amount_paid
  reusing Client.payment_stats only for the reliability-score half, and a currency breakdown with one
  real anchor-currency-unified USD total via core.money.Money, that value object's first real
  consumer anywhere in this codebase)
- Celery task apps.invoices.tasks.notify_stale_drafts, weekly (Monday 9:30 AM PKT) — one batched
  in-app + email notification per user with any draft invoice older than 7 days, per-currency
  breakdown never summed across currencies

Key API endpoints — apps/clients/ Statement PDF (built, real — Step 19; the view lives in
apps.invoices, registered at this clients-prefixed URL directly in config/urls.py — see DECISIONS.md
for why):
- GET /api/clients/{id}/statement/pdf/?start=&end= (freelancer-facing only, confirmed directly — no
  client-portal-facing equivalent is named anywhere in the spec; both params optional, defaulting to
  a real trailing year, never "all time"; live-rendered on every call, no frozen-artifact concept;
  reuses the same WeasyPrint pipeline/font-sourcing convention and the same anchor-currency mechanism
  Invoice.client_currency_conversion is built on, generalized to total/paid/outstanding)

Key API endpoints — apps/invoices/ (deliberately NOT built — excluded, not stubbed):
- Per-invoice design override at invoice-creation time — `InvoiceFormFields.jsx` has no design-picker
  field at all yet (confirmed directly), so there's genuinely nowhere for it to plug into today —
  flagged in DECISIONS.md's Step 8b entry rather than added as unplanned scope.

**LanceraOS Template Builder (`InvoiceDesign.design_data`) — the one production visual design
system (production cutover 29 August 2026, superseding this section's own earlier Steps 8/8b/9
narrative below)**: a full design tool — free-form drag/resize for every element including the
mandatory line-items table, a real style/property panel, a Layers panel (reorder/lock/hide),
multi-select + alignment + snap-to-grid, undo/redo, non-destructive version history, and two
first-class starting modes (a genuinely blank canvas, or a fully-editable builtin) — reached
through exactly one route (`/invoices/designs/:id/edit`,
`frontend/src/pages/design-editor/DesignEditor.jsx`), linked from `DesignGallery.jsx`'s own
Create/Edit actions. There is no separate "try the new editor" concept and no dev-only sandbox
route anywhere in the product — this IS the editor a real user reaches for every design task. See
`LANCERAOS_TEMPLATE_BUILDER_ARCHITECTURE.md` (project root) for the full architecture and
DECISIONS.md's 29 August 2026 "Production cutover" entry for the full before/after of what this
replaced.

**The `design_data` contract has two generations**, distinguished by an explicit top-level
`schema_version` key (`apps/invoices/design_schema.py`'s `get_schema_version`) — absence of the key
means the original, now-retired shape. The **production shape** (`schema_version: 2`) is what every
save path produces from the cutover forward: `header`/`flow` (renamed from the original `zone_1`/
`zone_2`), every element — the mandatory table included — carrying the identical
`{kind, type, x, y, width, height, style, overrides}` shape and independently draggable/resizable,
validated with a uniform overlap check across the full combined element set rather than a
zone-specific structural guarantee. The **original shape** (`apps/invoices/legacy_design_schema.py`,
no `schema_version` key) is retired — no code path creates it anymore — but deliberately kept,
alongside `apps/invoices/legacy_design_renderer.py`, purely so a pre-existing row that still holds
it remains readable/renderable/deletable. `apps/invoices/design_migration.py`'s `migrate_v1_to_v2`
is the one deterministic converter between the two: run on-demand, in memory, the instant a user
opens a legacy-shaped design in the editor (persisted only on an explicit save — never a forced
background rewrite), and available as a one-time, dry-run-by-default bulk pass via
`python manage.py migrate_invoice_designs_to_production_schema [--apply]`. A design the mapper can't
safely convert (one already-known, documented edge case) is left completely untouched in its
original shape, safely usable, never corrupted — a real user hitting this is guided to duplicate a
ready-made template and rebuild instead of losing the design. See DATABASE.md's `invoice_designs`
entry for the full schema, validation rules, and migration mechanics.

**Rendering is one canonical path per generation**, dispatched purely on which shape a design's
`design_data` actually holds (`pdf_generator.render_html_for_design`) — never on `InvoiceDesign.source`
or any other proxy, and never a product-visible "if V2 then" branch. A production-shape design
renders through `apps/invoices/design_renderer.py` (the canonical renderer — the same one PDF,
portal, and preview-as-client output all go through); a legacy-shape design falls through to
`legacy_design_renderer.py` if genuinely customized, or one of the 3 static templates
(`professional.html`/`minimal.html`/`modern.html`) otherwise. The canvas editor
(`apps/invoices/design_canvas.py`) is an adapter, not a second renderer — it reuses the canonical
renderer's own geometry/CSS-resolution functions directly, so what the editor shows and what a real
invoice renders as can never independently drift. `color_variant` is real and wired on both render
paths (`design_seeds.COLOR_VARIANTS`/`design_templates.COLOR_VARIANTS` + `resolve_design_colors`).
The gallery's own preview cards (`DesignGallery.jsx`) render via a real backend HTML endpoint
(`apps/invoices/design_preview.py`) reusing this exact same dispatcher — never a client-side
approximation.

**Version history**: every real save creates an immutable `InvoiceDesignVersion` snapshot (skipped
when content is unchanged); `GET .../designs/<pk>/versions/` lists them, `POST .../versions/<id>/
restore/` copies one back onto the live design and saves — which itself creates a new version, so
history only ever grows and there is no destructive rollback. See DATABASE.md's own
`invoice_design_versions` entry.

**Seeds**: `apps/invoices/design_templates.py`'s `BUILTIN_DESIGNS` (production shape) is what
`design_duplicate` and the editor's "start blank" mode actually use to create every new
`InvoiceDesign` row today — both produce `schema_version: 2` from the moment of creation.
`apps/invoices/design_seeds.py`'s own `BUILTIN_DESIGNS` (the retired shape) is kept only as the
historical source `migrate_v1_to_v2` maps from and as the golden-reference comparison input for
render-fidelity tests.

Path 3 (AI-seeded designs, `apps/invoices/ai_design.py`) is unchanged in MECHANISM — upload a
reference image, one real Groq vision call (`GROQ_MODEL_VISION`, via `core/ai.py`) classifies it
against the 3 base templates plus extracted colors and a layout-density choice, deliberately
CLASSIFY-only, never full HTML generation. Its actual IMPLEMENTATION was not, as this document
previously (incorrectly) claimed here: a 29 August 2026 audit found `apply_ai_adjustments` was
still adjusting `design_seeds.py`'s retired legacy seed via `get_builtin_design_data` imported from
`.design_seeds`, and re-validating with `legacy_design_schema.validate_design_data_schema` — every
real AI-seeded design was silently saved in the retired zone_1/zone_2 shape, contradicting this
exact paragraph, discovered during a routine audit rather than a user report (a documentation-drift
bug — the claim was written once, the code drifted after, nothing re-checked it against reality).
Fixed the same day: `apply_ai_adjustments` now adjusts `design_templates.py`'s real production
`BUILTIN_DESIGNS` (`header`/`flow`, color changes applied to the table element found by
`type == 'table'` and every header text element bound to `business.name`, proportion changes
applied only to non-sidebar header elements via a safe-uniform-scale computation — see
DECISIONS.md's own entry for why an earlier version of this fix that independently clamped
overflowing elements after scaling was itself wrong, reintroducing the exact overlap risk uniform
scaling exists to avoid), and the final row is re-validated with
`design_schema.validate_design_data_schema_by_version` — confirmed directly (not assumed) to be the
exact function `InvoiceDesignSerializer.validate_design_data` calls for every real save, the same
gate every other design goes through. See DECISIONS.md's 29 August 2026 entry for the full
before/after and the two further stale docstrings (`design_schema.py`'s own
`validate_design_data_schema_v2`/`validate_design_data_schema_by_version`) this same investigation
found and corrected.

Full detail — including the pre-cutover Steps 8/8b/9 build history, the render-path/design-
assignment/color-wiring SEV1 fixes, and the full editor feature build order — lives in
`LANCERAOS_TEMPLATE_BUILDER_ARCHITECTURE.md` and DECISIONS.md's own dated entries (19-29 August
2026); DATABASE.md's `invoice_designs`/`invoice_design_versions` entries are the authoritative
schema reference.

**07 September 2026 (Phase 1 — schema extensions ahead of the editor swap)**: the standalone
invoice editor (a separate Vite/React project merged into this repo, `invoice-editor/`) is
replacing `DesignEditor.jsx` (GrapesJS) as the real Template Builder frontend in a later phase —
the canonical renderer, validation, versioning, gallery, and invoice-assignment pipeline are all
staying exactly as they are. Before that swap, the production schema (`schema_version: 2`) gained
4 additive capabilities the new editor already has and would otherwise silently lose on save:
element `rotation` (pinned elements only, with `design_schema.py`'s overlap AND page-bounds checks
both made rotation-aware — a direct Python port of the editor's own `rotatedBoundingBox` math,
byte-identical to the old axis-aligned behavior at rotation=0), a 6th generic type `ellipse`
(found and fixed a real bug along the way: the element wrapper's own generic background-color
handling was silently painting a sharp-cornered rectangle behind/around the shape, hiding an
ellipse's own rounding entirely — see `design_renderer.SHAPE_TYPES_WITH_OWN_FILL`), a
`page.footer` config object (the same real `Page X of N`/business-identity/wordmark footer the 3
static templates already show, now available to schema_version 2 designs too, via real WeasyPrint
`@page` margin boxes and the identical natural-flow-first page-count sequencing
`pdf_generator.render_invoice_pdf`'s own docstring already mandates for the static templates'
identical problem), and non-destructive image `crop` (a stored rectangle, never a re-encoded
asset). See DATABASE.md's own "Phase 1 schema additions" entry under `invoice_designs` for the
full schema shape, and DECISIONS.md's 07 September 2026 entry for the full verification evidence
(real WeasyPrint renders, not just schema validation).

**07 September 2026 (Phase 3a — editor capability parity, the reverse-direction gap)**: a
follow-up pass closing the OTHER direction of drift between the standalone editor and production's
schema/renderer — gaps where the editor already has a capability the production side would
silently drop on export, rather than Phase 1's own "the schema had a hole the editor's own math
would fall into." 5 more additive capabilities: font theming (a new, optional top-level
`design_data.theme` object — heading/body font family + weight — plus 2 new `'theme_heading_font'`/
`'theme_body_font'` sentinel values an element's `style.font`/`style.font_weight` can carry, the
direct font analog of the existing `theme_primary`/`theme_secondary` color sentinels, resolved via
new `design_renderer.resolve_theme_font_family`/`resolve_theme_font_weight`); rectangle/container
corner radius (`style.border_radius_mm`, the same field `logo` already used, now also read by
`rectangle`/`container`); 3 new table-styling `style` keys on the mandatory table element
(`column_alignments` — per-column text alignment, cycling through the list by index modulo when
its length doesn't match the real column count, rather than clamping or silently falling back;
`zebra_enabled`/`zebra_color` — alternating-row shading; `cell_padding_mm` — configurable cell
padding, previously only settable by editing a shared CSS class rule directly); image border +
corner radius (the same `border_color`/`border_width_mm`/`border_radius_mm` fields rectangle/logo
already use); and 2 new bindings, `invoice.client_currency_conversion` (reproduces the exact
"≈ {symbol}{converted} at rate {rate}" text the 3 static templates already render) and
`invoice.tax_rate` (the plain field, sibling of the already-bindable tax/discount amounts) —
`SUPPORTED_BINDINGS` grew from 26 to 28. Unlike Phase 1, this pass DID need `design_canvas.py`
changes (font theming's context threading, table styling's cell-padding/zebra mirroring) so the
editor's own live canvas preview stays in sync with the canonical renderer, and it found and fixed
2 real bugs along the way: a `TypeError` crash resolving `invoice.tax_rate` against
`design_preview.py`'s own sample invoice (whose `tax_rate` is deliberately `None`), caught by this
codebase's own pre-existing "every binding resolves without raising" test; and an un-`silent`
`{% cycle %}` tag that would have leaked a raw hex color string into the visible page body the
moment zebra shading was ever enabled. A known, deliberately unfixed gap: the StylePanel's own
single-element live-repaint endpoint (`views_design_editor.design_canvas_element`) has no
`design_data` parameter at all, so a theme-sentinel font value resolves to nothing there
specifically (correct again on the next full document reload) — flagged directly in
`design_canvas.render_canvas_element_content`'s own docstring. Full pre-existing `apps.invoices`
design-system suite (535 tests) re-verified with zero new regressions (the same 3 pre-existing,
already-documented intermittent failures, confirmed independently reproducible on the untouched
baseline first). See DATABASE.md's own "Phase 3a schema additions" entry under `invoice_designs`
for the full schema shape, and DECISIONS.md's 07 September 2026 "Phase 3a" entry for the full
verification evidence and the 2 real bugs' before/after.

**12 September 2026 (Full Reversion — back to 3 static templates only, supersedes everything above
in this "LanceraOS Template Builder" subsection).** Every part of the free-canvas system described
above — both editors (the original GrapesJS `DesignEditor.jsx` and its successor
`design-editor-v2`/`TemplateBuilderV2.jsx`), the `schema_version: 2` design_data contract and its
legacy-shape predecessor, AI-seeded design generation (Path 3), `InvoiceDesignVersion`/version
history, and per-design `color_variant` — has been removed. Zero of the 113 real invoices in the
dev database ever ended up using any InvoiceDesign row at all (confirmed directly before removal,
not assumed), which was the actual signal behind the decision, not a snap judgment. `InvoiceDesign`
is reduced to exactly `name` + `base_template` (one of the 3 static templates) + `is_default` — a
user picks a template and uses it as provided, no customization of any kind. `pdf_generator.py`'s
render path is now a single, direct static-template render with no dispatch logic; the ported
footer design (business identity left, page counter center — multi-page only — wordmark right) was
already live in all 3 static templates independently of this system and is untouched. Every file
this subsection references above (`design_renderer.py`, `design_schema.py`, `design_templates.py`,
`design_migration.py`, `legacy_design_schema.py`, `legacy_design_renderer.py`, `design_seeds.py`,
`design_preview.py`, `design_validation.py`, `ai_design.py`, `views_design_editor.py`,
`design-editor-v2/`, `DesignLivePreview.jsx`, `designTemplatesApi.js`, and their dedicated tests) is
preserved, not deleted, under `archive/free-canvas-editor-2026/` — see that folder's own
`INTEGRATION_HISTORY.md` for the full before/after and reasoning, and DECISIONS.md's 12 September
2026 entry. Everything else in this "LanceraOS Template Builder" subsection above is kept as
written — real history of what was built and why it was eventually reverted, not current state.

**12 September 2026 (Post-Reversion Polish, same day).** Three follow-ups on top of the Full
Reversion above. (1) Real, pre-generated preview images replace the abstract CSS-mockup gallery
cards from the reversion's own Part 3 — each of the 3 static templates rendered once, with
realistic sample data, through the real `render_invoice_pdf` pipeline, converted to a PNG
(`apps/invoices/management/commands/generate_template_previews.py`, output at
`frontend/public/design-previews/{template}.png`, re-run only if the templates themselves are ever
edited — never rendered live). (2) `InvoiceDesign` itself is now gone entirely, not just reduced —
since every row for the same `base_template` had become functionally identical (nothing left to
differentiate one from another), clicking "Use this template" was duplicating rows with no unique
information (confirmed: multiple "Professional (copy)" rows per user in the reversion's own Part 1
audit). Replaced by a single `FreelancerProfile.invoice_template` preference field (default
`'professional'`) and a plain frozen `Invoice.base_template` field, assigned at create time and
never reassigned — the exact same frozen-at-creation shape the old FK gave, just without a row to
point at. `Invoice.rendered_design_snapshot` was removed alongside it — its entire purpose
(protecting a finalized invoice from a later edit to a design's free-canvas content) no longer
applies to anything, since there is no free-canvas content left anywhere for a design to be edited
into. (3) The whole `designs/*` API route group, `InvoiceDesignSerializer`, and the
`design_list`/`design_create`/`design_detail`/`design_set_default`/`design_duplicate` views are
gone — "Use this template" is now a direct `PUT /api/auth/profile/` (the same general-purpose
partial-update endpoint every Settings section already uses), no invoices-app endpoint needed at
all. See DATABASE.md's `freelancer_profiles`/`invoices` entries and DECISIONS.md's second 12
September 2026 entry for the full migration/verification detail.

**13 September 2026 (Template Gallery Foundation, Pass 1 of N on the 20-template import).** Builds
the foundation the 20 incoming templates will depend on, proven against the 3 that already exist —
adds no new template itself. `apps/invoices/template_manifest.py` (`TEMPLATES`) is now the one
authoritative list of invoice templates, replacing 3 previously-independent copies
(`FreelancerProfile.INVOICE_TEMPLATE_CHOICES` stays a deliberate mirror tuple, guarded by a real
drift test, since `apps.users` cannot import `apps.invoices`; `Invoice.base_template`'s own choices
are now a direct import, same app). A new `GET /api/invoices/templates/` read-only endpoint serves
`selectable_templates()` to the renamed gallery page (`DesignGallery.jsx` → `TemplateGallery.jsx`,
route `/invoices/designs` → `/invoices/templates` with a real redirect kept at the old path). A new
`FreelancerProfile.show_lanceraos_branding` toggle (default `True`, UI on the Template Gallery page
only) is now the sole input to `pdf_generator._is_premium_branding_enabled` — the one existing hook
every render path already read through, so no template needed to change to gate on it. The footer
across all 3 static templates was rewritten to a real 4-cell rule (business info + wordmark on a
single page with branding on; NO footer at all on a single page with branding off; business info +
page counter, with or without the wordmark, on any multi-page render) and extracted to this
codebase's first shared template partial, `apps/invoices/templates/invoices/_partials/footer.html`
— real WeasyPrint capability confirmed first via an isolated spike (two-line margin-box content,
page-count parity with the footer margin removed, and 3 real 16mm-margin-derived arithmetic
dependencies found and fixed, one more than expected: `minimal.html`'s own `body.body-single`
min-height, not just `professional.html`'s `.page` and `modern.html`'s `.sidebar`). A genuine,
unrelated dead-file finding surfaced during this pass's own file inventory and is flagged, not
fixed: 5 template files from the removed free-canvas system
(`apps/invoices/templates/invoices/canonical/` and 3 loose `dynamic_*`/`_dynamic_*.html` files)
were left behind by the 12 September 2026 Full Reversion's own sweep — confirmed zero references
from any real code path, not yet deleted. See DECISIONS.md's 13 September 2026 entry for the full
Part 0 spike results, the footer rule's 4-cell table, and every alternative considered.

**14 September 2026 (20-Template Import, Batch 1 of ~5).** First real batch of the 20-template
import — a shared partial library (`apps/invoices/templates/invoices/_partials/`: 9 new HTML
partials plus `base_components.css`, a shared CSS-custom-property component stylesheet) proven
against the 4 structurally simplest incoming templates: `free_essential.html`, `free_clean.html`,
`free_classic.html`, `free_simple.html` — all real, selectable gallery entries now (5 selectable
templates total: Ledger, Nova, Essential, Clean, Classic, Simple; Minimal stays selectable, not yet
retired — see DECISIONS.md for why this pass's own instructions were wrong about that). Every
template from this pass onward uses a tier-prefixed key (`free_essential`, later `pro_atelier`) to
avoid a name collision with the 3 legacy keys and the existing `statement.html` account-statement
generator. `'professional'`/`'modern'` relabeled "Ledger"/"Nova" (tier metadata only — the stored
key, every real `Invoice.base_template` row, and every rendered PDF are byte-identical to before).
2 of the 9 partials (`payment_block.html`, `signature_block.html`) were retrofitted onto
`professional.html`/`minimal.html`/`modern.html` unchanged, adding real Wise payment-method support
and a signer-name line above "Authorised signature" everywhere — re-verified against the existing
`FooterAndSignaturePinningTests`/40-item regression suite with zero regressions. See DECISIONS.md's
14 September 2026 entry for the full Part 0 classification (including 2 real corrections to this
pass's own prompt), the Wise-field security finding (`wise_access_token`/`wise_refresh_token` are
OAuth credentials, never rendered), and a real brand-logo sizing bug found and fixed along the way.

**14-15 September 2026 (20-Template Import, Batches 2-5 — COMPLETE).** The remaining 4 batches
landed the rest of the 20-template import: Batch 2 (`free_compact`, `free_freelancer` + legacy
Minimal retired from the gallery — a same-named, structurally unrelated free-tier Minimal replaces
it in Batch 3); Batch 3 (`free_minimal`, `free_modern`, `free_professional`, `free_business`);
Batch 4 (`pro_executive`, `pro_studio`, `pro_signature`, `pro_editorial`, `pro_grid`,
`pro_commerce`, `pro_prestige` — the first 7 pro-tier templates, plus 2 new shared
`parties_row.html`/`meta_strip.html` parameters, `from_label`/`bill_to_label`/`from_only`/
`with_invoice_number`, covering real custom-party-label and header-identity deviations); Batch 5,
FINAL (`pro_atelier`, `pro_consulting`, `pro_statement` — the 3 persistent-rail/sidebar designs,
ported via the same `position: fixed` technique modern.html's own sidebar and free_minimal.html's
own rail already proved, repeating on every real page automatically rather than the prototype's
own page-1-only limitation). The gallery is now complete: **22 real, selectable templates (11
free, 11 pro)** out of 23 total manifest rows (legacy Minimal remains present but retired,
`selectable: False`, since real historical `Invoice.base_template='minimal'` rows must keep
rendering forever). Every selectable template now has a real, pre-generated gallery preview PNG
(`generate_template_previews.py` — Batch 5 also closed a real, accumulated gap here: this command
was never updated across Batches 1-4, so 16 of 19 templates were showing a broken-image icon in
the real gallery UI until Batch 5's own Part 3 fixed it, once, for the complete set, by reading the
template list from the manifest instead of a hardcoded 3-template tuple). Two real, confirmed
WeasyPrint 69.0 platform limitations were found and worked around during Batch 5 (`writing-mode`
and `filter` are both silently-ignored "unknown property" cases — no vertical text, no grayscale
filter effect are achievable in this renderer). Backend test growth across the whole import: 974 →
1086 (`python manage.py test`). See DECISIONS.md's 14-15 September 2026 entries (one per batch,
plus Batch 5's own closing summary) for the full per-batch reasoning, every real per-template
deviation found, and the 2 real corrections this final batch made to its own prompt's arithmetic
(the true final counts are 23/22, not the prompt's claimed 22/21).

**16 September 2026 (Invoice Template Review, Phase 1 — shared component fixes).** Phase 1 of a
multi-phase implementation of a full external design review of all 22 templates, covering 5
shared-mechanism defects found across the gallery (not per-template composition issues, which are
Phase 2+): numeric-column compression (`.inv-table`'s Qty/Rate/Amount had zero horizontal padding
anywhere in `base_components.css`, confirmed real and measured in 14 of 22 templates — the other 8
were only accidentally safe via their own unrelated skin CSS), undersized/inconsistent signatures
(6.5mm-17mm spread, no shared floor), 6 real artificial logo containers (a codebase-wide multi-line-
aware sweep found 4 more than the review's own starting sample, including one on `professional.html`/
Ledger itself), unnecessary business-name wrapping in the large majority of the 17 templates sharing
`brand_lockup.html`'s `.brand-name` (root cause: a real WeasyPrint flex-basis under-allocation for
wrappable-text flex children, present once a logo occupies width in the same row — the same root
cause `professional.html`'s own header already had a working fix for from an earlier pass), and a
raw `invoice.payment_page_url` shown as visible primary text next to the QR in 21 of 22 templates
(every one except `pro_statement.html`, the review's own reference implementation). Fixes: real
protected gutters on `.inv-table`'s numeric columns (`padding-left`, never `padding-right`, so the
Amount column's alignment with `.inv-totals` below never shifts); an 18mm/`max-width:52mm` signature
ceiling set as an INLINE style on `signature_block.html`'s own `<img>` (immune to any later
per-template override, and `max-width` rather than a fixed `width` specifically because a fixed
width broke `professional.html`/`minimal.html`/`modern.html`'s existing `text-align:center`
centering — caught by this codebase's own real `SignatureCenteringTests`, not assumed); the 6 logo
frames removed (verified with a real dark-ink test logo against 3 colored-background templates
before removing — stayed legible in every case); `.brand-name{white-space:nowrap}` added to
`base_components.css` (protects all 17 `brand_lockup.html` consumers in one shared rule, with one
real, confirmed exception — `free_minimal.html`'s own narrow persistent rail, where `nowrap` caused
a real collision with the "Invoice" title, fixed by overriding back to `white-space:normal` there
specifically); and a new shared `_partials/pay_online.html` (generalized from `pro_statement.html`'s
own correct "Scan to pay, no visible URL" pattern) wired into the 20 templates that shared the
identical hand-rolled markup, with `modern.html`/`pro_signature.html` keeping their own structurally
different local markup and just the text substituted. `professional.html`'s own pre-existing
`flex:1 1 0%` header fix and `pro_prestige.html`'s intentional large-serif stacked name (confirmed,
via its own flex layout, to introduce zero dead space) were both re-verified and left untouched.

A real page-count regression was found and fixed during this pass's own page-count-parity sweep
(4 item-count scenarios × all 22 templates, before/after a real git-stash baseline): the signature
size increase pushed `free_simple.html` from 1 page to 2 for a genuinely small 1-item invoice, and
broke this codebase's own previously-passing `SignatureCenteringTests` for retired `minimal.html`
the same way (its signature landed on a real page 2, so the test's own page-0-only check found
nothing) — both fixed with a small, targeted spacing trim in each template's own closing-section
CSS (not a change to the shared ceiling itself). One difference was found, isolated, and knowingly
left as-is: 9 of 22 templates shift from 3 to 4 pages specifically at this project's own
40-item/long-name stress-test boundary and nowhere else (1/3/12-item scenarios: zero differences,
all 22 templates) — isolated to a cumulative effect of several individually-correct height changes
tipping an already-exact boundary case, not a defect in any one fix. See DECISIONS.md's 16 September
2026 entry for the full Part 0 audit (every affected template, not just the review's own confirmed
starting sample), the full before/after evidence for every fix, and the full page-count sweep
results. `STANDARDS.md` gained 3 new standing conventions from this pass: numeric-column gutter
protection, the inline-style signature-size-ceiling pattern, and re-running the project's own
page-count-parity sweep after any shared-partial/stylesheet change.

**18 September 2026 (Shared-Partials Hygiene pass — footer inset symmetry + a real pay-online
hyperlink).** Two more shared-partial bugs closed across all 23 templates: `_partials/footer.html`
gained a calibrated `footer_right_inset` (mirroring `footer_left_inset`) so the "Generated by
[wordmark]" content lands at the same real absolute inset from the right edge that the business-info
text already has from the left — previously unset, so the real gap varied by up to ~22mm across
templates. `_partials/pay_online.html` and its 3 hand-rolled equivalents (`modern.html`,
`pro_signature.html`, `pro_statement.html`) are now real `<a href="{{ invoice.payment_page_url }}">`
links, not plain `<div>`s — the QR block was previously unclickable in every rendered PDF. See
DECISIONS.md's 18 September 2026 entry for the full per-template measurements, the real WeasyPrint
margin-box quirks found along the way, and the full verification evidence.

**CORRECTION, same day.** The `footer_right_inset` values above were calibrated to the wrong
element — the "Generated by " text's position, not the trailing wordmark's own real vector bounding
box, which the original measurement script couldn't see at all (`get_text()`/`get_image_info()`
both miss an SVG path fill). This shipped a real ~1.4-5.4mm wordmark overflow past the true page
edge on all 23 templates. Recalibrated the same day using a `page.get_drawings()`-based measurement
proven against the known-broken state first, with a deliberate +1.0mm safety margin added on top of
the 16mm/12mm targets (landing at 17mm/13mm) specifically because the original "exact to
sub-0.001mm" claim is what let this ship undetected. See DECISIONS.md's second 18 September 2026
entry (explicitly marked as a correction to the entry above) for the full root cause, corrected
per-template values, and re-verification evidence.

**18 September 2026 (Ledger / professional.html — per-template fix pass).** 6 real, template-
specific issues fixed on `professional.html` alone: the ledger spine (`.spine`) now bleeds on every
page (`position: fixed`, not `absolute`); continuation pages now get the same 16mm top clearance as
page 1 (moved from `.page`'s own padding to a real `@page margin-top`, which surfaced and fixed a
genuine new interaction with the spine fix — `fixed` positioning's containing block turned out to
be the `@page`-margin-inset content area, not the raw page box); the closing block (totals/notes/
payment/signature) orphaning onto its own near-empty trailing page is measurably improved (some
item counts fixed outright, others still orphan with a real, honestly-reported partial reduction —
not eliminated, matching this project's own `free_simple.html` precedent); "PAY ONLINE" no longer
wraps to two lines; the QR code got a real card treatment (white chip, accent border, modest size
increase to a measured 21mm); and `.lower` (notes/terms vs. payment methods) no longer leaves a dead
blank column when only one side has real content. See DECISIONS.md's third 18 September 2026 entry
for the full per-fix before/after evidence, including the real Fix 1 × Fix 2 interaction found and
fixed along the way.

**19 September 2026 (Ledger fix pass, continued).** Two real regressions from the pass above,
corrected same continuation: (1) a white band at the top of every page — the reclaimed `@page
margin-top` from Fix 2 wasn't covered by `body`'s own cream background, since a margin area sits
outside `body`'s box; fixed with `@page { background: #faf9f6; }` (this codebase's first real use of
that spec-correct mechanism, verified by real pixel sampling to paint edge-to-edge on every page);
(2) `.totals` (Subtotal/Tax/TOTAL DUE) could split mid-block across a page boundary, since unlike
`.lower`/`.sign-row` it's a plain block, not a flex container — fixed with `break-inside: avoid`.
Genuinely surprising, honestly-verified result: the page-count-parity sweep (1-89 items) found ZERO
page-count changes from forcing totals atomicity, even at the exact item counts that used to split —
Fix 3's own earlier margin reduction had already left enough headroom to absorb the relocation. See
DECISIONS.md's 19 September 2026 entry for full before/after evidence and the honest interaction
check against Fix 3's own still-orphaning item-count ranges.

**19 September 2026 (Nova / modern.html — per-template fix pass).** 5 real, template-specific issues
fixed, with one real mid-pass pivot: a `float: left` sidebar-width spacer (proven that same day in an
isolated spike for plain flowing content) was implemented first, then found — by real render of this
file's actual markup — to break in two confirmed ways the spike never exercised: `display:flex`
containers (`.masthead`/`.parties`/`.totals-row`/`.lower`, all four) don't avoid a preceding float in
this WeasyPrint version at all, and a real `<table>` doesn't flow beside a float either — it waits
for the float to end regardless of overlap duration, which with a near-full-page float meant the
ENTIRE item table rendered on page 2 every time, even for a 1-item invoice. Replaced with `@page
:first` — a real, spec-compliant CSS Paged Media selector that gives page 1 alone a wider left margin
while every other page (including later fragments of the same table) reverts automatically, composing
correctly with both flex and the table with zero special-casing. A real regression this pass's own
test run caught: `@page :first`'s new margin also shifted the FOOTER's own left position on page 1
(`ModernFooterMatchesTheOtherTwoTests` failed at 58mm instead of 16mm) — fixed with a counter-override
inside `@page :first`'s own `@bottom-left` block. Also fixed: continuation-page top clearance (same
`@page margin-top` move as Ledger's Fix 2); closing-content orphaning, honestly improved not
eliminated; `.totals` atomicity (real insurance — no live split was ever found, since `.totals` is
already a flex item and flex items proved atomic by construction here); and the same notes/payment
dead-column fix as Ledger's Fix 6. See DECISIONS.md's 19 September 2026 Nova entry for the full
float-vs-flex/float-vs-table evidence and every fix's real before/after.

**20 September 2026 (Invoice List & Template Gallery Polish batch — 8 items).** Pagination
(`Pagination.jsx`): the old anchor+window+ellipsis scheme (always pinned page 1 and the last page,
plus a window of 1 around the current page) is gone — numbered page buttons are now a plain sliding
window of exactly `min(3, totalPages)` consecutive pages, no ellipsis, no permanent first/last
shortcuts; Prev/Next remain the only way to reach a page outside that window. Due-date editability
(`invoice_detail`'s PUT handler): the narrow due-date-only allowance is now `created` only — no
longer also `sent`/`viewed`/`partially_paid` (that broader scope was this app's own prior judgment
call, not an explicit spec requirement — narrowing it here is a deliberate product decision, not a
bug fix); a successful due-date change on a `created` invoice now also re-renders and re-stores the
frozen PDF via the exact same background task `_finalise_invoice` uses
(`render_and_store_invoice_pdf`), so the stored document no longer shows a stale date.
`InvoiceDetailPanel.jsx`'s own "Change Due Date" More-menu item is narrowed to match; "Download"
staying in the More menu for active statuses is an unrelated, unchanged condition that happened to
share the same status set before. Escalation banner: sending a Formal Notice
(`invoice_send_formal_notice`) now ALSO sets `escalation_dismissed=True` (a real, deliberate reversal
of Step 17's original design — see DECISIONS.md for the full before/after reasoning) — the banner
clears, but `escalation_required` itself (the permanent historical record) and Formal Notice's own
eligibility check are both untouched, so a formal notice stays sendable afterward exactly as before.
Template Gallery: its own redundant in-page `<h1>Template Gallery</h1>` is removed (AppShell's shared
header already titles the page — same fix already applied once to Invoices.jsx/Clients.jsx). Template
Gallery default ordering: `template_manifest.selectable_templates()` now sorts Ledger (`professional`),
Nova (`modern`), and every `pro_*` template ahead of every `free_*` template for gallery DISPLAY only —
`TEMPLATES`' own raw list order (and everything derived from it byte-for-byte: `template_keys()`,
`Invoice.base_template`'s/`FreelancerProfile.INVOICE_TEMPLATE_CHOICES`'s own `choices=` tuples) is
untouched, to avoid any risk to `test_manifest_drift.py`'s ordered-list assertions or an avoidable
Django `choices=` migration. Invoice list: added a real "Recurring" filter pill
(`GET /api/invoices/?recurring=true` → `qs.filter(is_recurring=True)`), mutually exclusive with the
status pills and Overdue the same way those two already are with each other — implemented as a real
server-side query param, matching every other filter this list already uses (status/overdue/currency/
search are ALL real, independently-paginated server queries as of the 17 August 2026 List/Table
restructure — status/Overdue filtering is NOT client-side, despite this item's own original task
framing assuming otherwise; see DECISIONS.md for the full correction). See DECISIONS.md's 20 September
2026 "Invoice List & Template Gallery Polish batch" entry for the full per-item root cause, fix, and
verification detail (backend: 1098 tests passing; frontend: 251 tests passing; `vite build` clean; real
Playwright screenshots for the header alignment/spacing fix specifically).

**20 September 2026 (Per-Row Quick Actions on the Invoice List).** A real, deliberate PARTIAL reversal of
the 17 August 2026 InvoiceDetailPanel redesign's own "the whole row opens the panel, no dedicated Action
column" decision described just above — that decision itself stays true (clicking a row still opens the
panel), but the list gained a genuinely new 8th column, `InvoiceRowQuickActions.jsx`
(`InvoiceTable.jsx`, desktop only — mobile's `InvoiceCard` is untouched), a real per-row actions menu
(`DropdownMenu.jsx`, icon-only trigger) covering Duplicate, Copy Invoice Link, Download Invoice, Resend
Invoice, Pause/Resume Recurring, Refund, Undo Payment, Cancel, Mark Bad Debt, and Delete — reachable
without opening the full panel first. Deliberately excluded from this menu (not overlooked): Save as
Preset, Change Due Date, Formal Notice, Edit Series (need richer context than a single click), and every
footer PRIMARY action (Finalise/Send/Mark as Sent/Add Payment/Send Reminder N — the panel's own main
forward-progression actions, a different tier). Every action's eligibility rule (status/payment/recurring
gating) now lives in exactly one place, `frontend/src/pages/invoiceHelpers.js`'s `canX(invoice)` exports
(`canDuplicateInvoice`/`canCopyInvoiceLink`/`canDownloadInvoice`/`canResendInvoice`/`canCancelInvoice`/
`canMarkInvoiceBadDebt`/`canRefundInvoice`/`canUndoInvoicePayment`/`canDeleteInvoice`/
`canPauseResumeRecurring`, plus `ACTIVE_STATUSES`/`NO_PAYMENT_STATUSES`/`DELETE_ELIGIBLE_STATUSES`, all
three moved there from local consts) — `InvoiceDetailPanel.jsx`'s own footer/More menu and the new
quick-actions menu both read these same exports, following the exact lesson `NO_PAYMENT_STATUSES`'s own
history already teaches (audit finding INV-009/FE-001: a shared constant existed, but the real gate was a
separately hand-rolled condition that drifted from it). Every action needing a confirmation/input modal
reuses the identical component `InvoiceDetailPanel.jsx` already had (`ConfirmModal`/`RefundModal`/
`UndoPaymentModal`/`ResendModal`, now also exported from there) — one shared refund-amount/undo-payment/
resend UI, not a second copy. Backend: untouched — every action already had a real, working endpoint. See
DECISIONS.md's 20 September 2026 "Per-Row Quick Actions on the Invoice List" entry for the full reasoning,
including why the panel's own footer-vs-More-menu PLACEMENT logic for Duplicate/Download was deliberately
left alone (a layout choice, not a duplicated eligibility rule), the `handleInvoiceChanged`/id-passing fix
this reuse required, and the new `applyInvoiceUpdate` split (in-place update only for quick actions, no
forced refetch). Full frontend suite: 289 passing (up from 251); `vite build` clean.

**20 September 2026 (Dropdown Overflow Fix + Two Live Investigations).** `DropdownMenu.jsx` gained a
vertical equivalent of its own existing horizontal `clampedLeft` overflow correction — a real, reported bug
(screenshot evidence): `InvoiceRowQuickActions`'s per-row menu (added the same day, see the entry just
above) on a row near the bottom of a scrolled invoice list opened downward and ran off the bottom of the
screen. `placement` used to be a static, once-only choice per call site; a new `flippedPlacement` state,
computed in the same `useLayoutEffect` pass that already computes `clampedLeft`, measures the panel's real
rendered position and flips it to the opposite direction when it would overflow — including overriding an
explicit `placement="bottom"`/`"top"` prop when it genuinely would overflow, on the reasoning that a real
measurement beats a caller's static guess. Live-verified against the real running dev app: a row directly
above the pagination footer at a 700px viewport now opens its menu upward, fully on-screen (screenshot
evidence). Separately, two live investigations, one real bug found and fixed in each: (1)
`NewInvoiceWizard.jsx`'s "Preview PDF" action used to open a new tab at the raw backend host
(`api.defaults.baseURL`, e.g. `http://localhost:8000/api/...`) — live-reproduced with Playwright driving
the real wizard UI — the freelancer's own version of the backend-host-leak problem `InvoiceView.jsx`
already closed for clients; fixed with a new `/invoices/:id/preview-pdf` frontend route
(`InvoicePreviewPdf.jsx`, `PrivateRoute`-wrapped, shell-less) that fetches the PDF as a same-origin blob
inside its own document, mirroring `InvoiceView.jsx`'s already-proven pattern exactly — live-verified the
new tab now shows the frontend host with a same-origin `blob:` iframe src. `Invoice.payment_page_url`/
`portal_view_url` themselves were confirmed, live, already correct in this environment (a plain
`@property`, computed fresh on every read, never cached — real API response showed the correct frontend
URL) — that half of the original report predates the fix already on record in this doc's own
real-frontend-domain-invoice-view-page entry; no change made there. (2) A freelancer's own first-ever visit
to their own just-sent invoice's public link was live-reproduced to incorrectly flip its status to
`viewed` and log a real `InvoiceViewEvent` — `apps.clients.portal.is_freelancer_previewing_portal`'s own
guard re-derives "has a portal session" from `request.COOKIES`, but `portal_invoice_view_html` mints that
very session moments earlier in the SAME request, and a cookie set on a response can never appear in that
same request's own `request.COOKIES` — the most common real path (nobody has a portal session for a given
client until someone visits at least once), not a rare edge case. Fixed by threading the already-resolved
session `issue_or_renew_session` returns straight through to the guard instead of re-deriving it from a
stale snapshot; the other 4 real call sites of this guard are structurally immune (each requires an
already-established session just to be reachable at all) and were left untouched. A pre-existing test that
had pinned down the buggy behavior as intentional was reversed to assert the corrected outcome, with a new
sibling test keeping the "genuine client still tracked normally" guarantee explicitly covered. See
DECISIONS.md's 20 September 2026 "Dropdown Overflow Fix + Two Live Investigations" entry for the full
live-reproduction evidence (real URLs, real cookies, real before/after database state) behind every item
above. Full frontend suite: 295 passing (up from 289); full backend suite: 1099 passing (up from 1098);
`vite build` clean.

**21 September 2026 (Dropdown Portal Fix — corrects the entry just above's Item A).** The `flippedPlacement`
fix described above solved the wrong constraint and did not actually cure the reported bug: `InvoiceTable.jsx`'s
wrapper sets only `overflowX: 'auto'`, which the CSS Overflow spec forces to compute `overflow-y: auto` too
(confirmed against the real computed style), so it clips a plain `position: absolute` `DropdownMenu` panel at
the TABLE's bottom edge — well above the browser window's — while the flip check only ever compared against
`window.innerHeight`. Reproduced first in real Chromium on the old component (menu inside the window, "Mark Bad
Debt" clipped and un-clickable), then fixed at the root: `DropdownMenu.jsx` now renders the open panel through a
React portal to `document.body` with `position: fixed` viewport coordinates, so no local overflow ancestor —
this one or any future one — can clip it. `clampedLeft`/`flippedPlacement`/`effectivePlacement` are replaced by a
single measured `{top, left, maxHeight}` computed in one `useLayoutEffect` (same 8px-margin clamp and
respect-`placement`-unless-it-doesn't-fit flip decisions, plus: when neither side fits, take the roomier side
and shrink `maxHeight` so every item stays reachable). The outside-click handler now treats the portaled panel as
"inside"; scroll (capture phase, any nested container) and resize while open CLOSE the menu rather than
re-tracking a trigger that may itself be clipped or scrolled away. Verified in real Chromium against the same
geometry that reproduced the bug (all items on-screen and hit-test clickable; a real click on the formerly
clipped item works) plus the header "More", `InvoiceDetailPanel.jsx`'s footer "More" (1280px and 375px) and
AppShell's mobile 3-dot menu; jsdom tests cover only the placement arithmetic and event wiring, and say so.
Full frontend suite: 306 passing (up from 295); `vite build` clean. See DECISIONS.md's 21 September 2026
"Dropdown Portal Fix" entry.

**21 September 2026 (Public payment-details page — the QR code / "Pay online" link lands somewhere useful).**
`Invoice.payment_page_url` (the PDF's QR code and "Pay online" link) no longer equals `portal_view_url`: it is
now `{FRONTEND_URL}/invoice/<token>/pay/`, a real React page (`frontend/src/pages/PaymentDetails.jsx`,
shell-less, DESIGN.md Section 10's fixed light palette) showing who to pay, the amount still due, and every
configured payment method with a per-field Copy button (`navigator.clipboard`, a real "Copied" confirmation).
`portal_view_url` is unchanged and remains the invoice-DOCUMENT link (emails, portal list, "View Invoice"). A
live check confirmed the old link was a raw `application/pdf` in a viewer — no copyable methods, no claim form —
so the old `payment_page_url` docstring ("live-rendered page that already shows payment methods and the claim
form") had been stale since the 18 August 2026 frozen-PDF rework. The page reads the freelancer's CURRENT
payment details on purpose — the opposite of the frozen invoice document, because a client paying a
since-closed bank account is a real loss — from the new `GET .../portal/view/<token>/payment-details/`
(endpoint list above). That endpoint has no side effects, so a QR scan no longer counts as the client
"viewing" the invoice (it used to flip `sent` -> `viewed` and log an `InvoiceViewEvent`, confirmed live); the
page's own "View invoice" link still goes to the tracking document route. Known limitation: a PDF's QR is
frozen at finalise, so invoices finalised before this change still encode the old document URL and keep
working as before. Wise: the "canonical/dynamic templates omit Wise" premise was about dead code (the removed
free-canvas system's leftover files); every live template already renders Wise via the shared
`payment_block.html` and is tested, and the new page includes it too — but `wise_profile_id` has NO input
anywhere in Settings, so for a real user the Wise row can never appear on the PDF or the page (flagged, not
built). No claim/"I've paid" form on this page (out of scope; suggested in DECISIONS.md). Backend 1141 tests
passing (27 new, `test_payment_details.py`); frontend 328 passing (15 new, `PaymentDetails.test.jsx`);
`vite build` clean; live-verified in real Chromium at 375px/1280px. Note the test files are gitignored in this
repo. See DECISIONS.md's 21 September 2026 "Public payment-details page" entry.

**21 September 2026 (Two small fixes: settled invoices' due-date line, and payment-date validation).**
(1) `InvoiceDetailPanel.jsx`'s header "Due <date> · <countdown>" line is now hidden for `paid`/`refunded`/
`bad_debt` (new `DUE_DATE_HIDDEN_STATUSES` in `invoiceHelpers.js` — a deliberate standalone constant, since neither
`NO_PAYMENT_STATUSES` nor `REMINDERS_HIDDEN_STATUSES` is that set). Root cause, more precisely than first
described: the backend's `days_overdue` is already 0 for settled statuses, so `dueDateCountdown` fell through to its
date-diff branch and a settled invoice read "Due <date> · Due today" (past date) or "N days remaining" (future date),
never "N days overdue". `cancelled` is intentionally NOT included — an open product question, not decided here.
(2) A recorded payment's / claimed payment's `payment_date` is now validated: not before the invoice's `issue_date`,
not after today (`_today()`, PKT), both bounds inclusive. One shared function,
`serializers.validate_payment_date_for_invoice`, called from `InvoicePartialPaymentSerializer`
(`invoice_add_payment`/`invoice_mark_paid`/`invoice_claim_confirm`) and from `PortalClaimCreateSerializer`
(`serializers_claims.py`, the client-facing claim — so a bad date is rejected at submission, never stored as a
`pending` claim that only fails later at confirm); same plain-function-called-per-serializer sharing shape as
`validate_currency_code`. `invoice_mark_paid`'s default date now uses `_today()` (a nominal fix only — `_today()`
IS `timezone.now().date()` and the process runs on Asia/Karachi, verified live, so no real discrepancy existed).
All three payment-date inputs (`InvoiceDetailPanel.jsx` x2, `ClientPortal.jsx`'s claim modal) now default to a new
`todayInPlatformTimezone()` (PKT date) instead of the UTC date, which lags PKT by a day from 00:00-05:00 and would
have made the default fail the new before-issue-date rule on a same-day invoice. A legacy pending claim whose date
predates its invoice now fails to confirm with a clean 400 (claim stays pending, can still be rejected). Backend
1161 tests passing (20 new, `test_payment_date_validation.py`; 16 existing fixtures re-dated to be consistent with
their own invoices); frontend 345 passing (17 new); `vite build` clean. See DECISIONS.md's 21 September 2026 "Two
small fixes" entry.

**22 September 2026 (Client Portal Redesign, Phase 0 — public-page palette fix).** Frontend-only. Every file under
`frontend/src/pages/portal/` (`ClientPortal.jsx`, `PortalLayout.jsx`, `PortalEnter.jsx`,
`PortalRequestLinkForm.jsx`) was found genuinely using `theme.css`'s `var(--*)` tokens and theme-dependent shared
classes/components (`.fos-btn`/`.fos-input`/`.fos-error`, `FormField`/`FormSelect`/`FosAlert`) — a real, confirmed
violation of `DESIGN.md` Section 10's existing "public pages use ONE fixed light palette" rule (not a new rule),
which already named the Client Portal explicitly and which `InvoiceView.jsx`/`PaymentDetails.jsx` already complied
with. Fixed by replacing every token/class with the literal Section 10 palette, matching those two files'
established inline-style convention; `FormField`/`FormSelect`/`FosAlert` were replaced with local inline-styled
stand-ins rather than changing the shared components themselves (lower risk — those are used pervasively across the
authenticated app). `CommentThread.jsx` (shared between this portal and `InvoiceDetailPanel.jsx`) gained a
`palette="public"` prop, default unchanged, since it had no public/authenticated variant before. Verified live: a
`data-theme="dark"` attribute forced onto `<html>` on an already-rendered `/portal` page (the exact mutation the
freelancer's own theme toggle performs) produced zero change in any computed color, proving the fix rather than
assuming it. Backend unaffected (1126 tests, OK); frontend 345 passing (unchanged); `vite build` clean. See
DECISIONS.md's 22 September 2026 entry for the full before/after evidence.

**22 September 2026 (Client Portal Redesign, Phase 1 — Overview endpoint, freelancer branding on portal responses,
one-time portal-link email).** Backend-only, no frontend consumption built (a separate, later task). A new
`GET /api/invoices/portal/overview/` (registered next to `portal/me/`) gives the redesigned portal's Overview/home
page everything it needs in one request: freelancer identity (`business_name` falling back to `display_name`, plus
`logo`, matching `payment_details.py`/`_partials/brand_lockup.html`'s own existing convention exactly), this
client's balances grouped by currency and NEVER summed across currencies (`outstanding` scoped to
`ACTIVE_STATUSES`, `paid` netted against `refunded_amount` — both reusing `invoice_summary`'s own already-
established computations, not new ones), a needs-attention list (`unacknowledged`/`overdue`/
`payment_claim_pending`/`unread_message` — an invoice can carry several reasons at once and appears exactly once,
with every terminal status excluded from all four regardless of other field values — the brief's own named test
case, a `paid` invoice with a stale unread comment, confirmed correctly absent), and a short recent-invoices list
(`PortalInvoiceListSerializer`, reused verbatim, limit 5). A new, purpose-built `PortalOverviewNeedsAttentionSerializer`
(plain `serializers.Serializer`, not a `ModelSerializer`) carries the `reasons` field — never
`InvoiceListSerializer`/`InvoiceDetailSerializer`, matching `serializers_portal.py`'s own established discipline.
Flat query budget, measured directly (not assumed): **7 queries total, identical at 3, 20, and 50 invoices for the
same client** — the two relational needs-attention reasons are correlated `Exists()` subqueries inside one query,
never a per-invoice lookup. Separately: `Client.initial_portal_link_sent_at` (new nullable field,
`clients/0003_client_initial_portal_link_sent_at.py`) now gates a real, one-shot, PROACTIVE send of the existing
portal-link email (`apps.clients.views_portal._send_portal_link_email`, reused verbatim, never reimplemented) — it
fires exactly once, the first time ANY of a saved client's invoices is actually sent through LanceraOS itself,
hooked into the one function (`apps.invoices.views._send_invoice_now`) shared by the real `/send/` action, the
combined finalise-and-send action, AND recurring auto-send (a third real call site found during investigation, not
named in the original brief) — never the manual mark-sent path, a deliberate scope decision. Deliberately does NOT
gate on the send's own success/failure, unlike `Invoice.formal_notice_sent_at`'s own precedent — a real, stated
judgment call, since the field's own contract is an absolute at-most-once guarantee, not a retry-until-success one
(see DECISIONS.md for the full reasoning). `EMAILS.md` gained its first-ever row for this email (both trigger
paths, one function) and a correction to its own stale "Invoices module doesn't exist yet" closing note.
`DATABASE.md`'s `clients` entry gained the new field's own 6-question breakdown. Verified live against the real dev
server with real ORM-created data (7 invoices, two currencies, every needs-attention reason represented, hand-
checked against the real JSON response) and with 31 new automated tests (`test_portal_overview.py`,
`test_initial_portal_link_email.py`) — full backend suite: **1192 tests, OK, 0 failures** (up from 1161). See
DECISIONS.md's second 22 September 2026 entry for the full investigation findings, the query-budget numbers, and
every test's real evidence.

**22 September 2026 (Client Portal Redesign, Phase 1b — Payments, client-safe Timeline, My Details, and a
success-gating fix to Phase 1's own portal-link email).** Backend-only, no frontend consumption built. Three new
read endpoints plus one reversal. `GET /api/invoices/portal/payments/` (saved-client-session only, no one-time-
client path — a one-time client has no ongoing `Client` relationship to aggregate payments across): balances via
`_client_balances_by_currency`, the exact function `portal_overview` already calls (proven identical by comparing
the two real responses directly, not re-derived independently); payment history via a new `PortalPaymentSerializer`
(amount/currency/payment_date/source/invoice_number/portal_view_url — deliberately excludes `notes`, the real
freelancer-private field, per a confirmed product decision); claims via `PaymentClaimSerializer` reused verbatim,
including `review_note` (already client-safe precedent — confirmed directly at `portal_invoice_claims`'s own GET
branch, which already does this). `GET /api/invoices/portal/<pk>/timeline/` (reuses `_resolve_portal_write_access`
verbatim — saved-client session OR one-time-client `?view_token=`, the exact dual-access shape
`portal_invoice_claims`'s GET already established): a client-safe subset of the freelancer-facing `invoice_timeline`
— kept `sent`/`payment` (no notes)/`claim`/`acknowledged`/`formal_notice`; excluded `created`/`finalised`
(freelancer-private drafting stage), `view` (would need `ip_address`, forbidden), `reminder` (every field is
"reminder internals," forbidden), `comment` (Messages already shows the full thread), `escalation` (the type IS
escalation state, forbidden) — full reasoning recorded in the view module itself, next to the code. `GET/POST
/api/clients/portal/details/(request-change/)` (My Details) — placed in `apps.clients`, not `apps.invoices`, since
it's genuinely, entirely `Client`-scoped: GET returns a new, minimal `PortalClientDetailSerializer`
(name/email/company/phone/address/country only — never `ClientSerializer`/`ClientListSerializer`, which carry
`notes`/flags/`payment_stats`/`portal_token`); POST validates a proposed-changes/message payload and emits
`ClientDetailsChangeRequested` — **no persistent model** (confirmed: the `Client` row is byte-for-byte untouched
after a real request) — a new handler in `apps/clients/notifications.py` (this app's first-ever `@on(...)`
handler, registered via a new `ClientsConfig.ready()`) writes a real `AuditLog`/bell entry and sends the freelancer
a real email, mirroring `_notify_payment_claim_submitted`'s exact established pattern, gated on
`notif_client_messages` (a judgment call — this is a client communication, not a payment event). Closed a real,
previously-hardcoded constraint found along the way: `core.notifications._action_url` only ever read
`metadata['invoice_id']` — generalized to fall back to `metadata['client_id']` for this new, invoice-less event,
with a dedicated backward-compatibility test proving every existing invoice-based event still resolves identically.
Separately: `_maybe_send_initial_portal_link_email` (Phase 1) now gates on real send success — a deliberate
REVERSAL of Phase 1's own "fire and mark regardless" decision, per this task's own explicit instruction — matching
`Invoice.formal_notice_sent_at`'s established pattern; `_send_portal_link_email` now returns
`send_client_facing_email`'s own result dict instead of discarding it. Verified live against the real dev server
(real Payments/Timeline/My-Details responses hand-checked against known seeded data, a real My-Details change
request submitted through the real magic-link + CSRF flow with the `Client` row confirmed untouched afterward, and
the real notification bell checked via a real authenticated freelancer login showing the correct title/message/
`action_url`); the success-gating fix was verified via automated tests only, not by breaking the real dev server's
email config, since a real `RESEND_API_KEY` is configured in this environment. 51 new tests across four files
(`test_portal_payments.py`, `test_portal_timeline.py`, `test_portal_my_details.py`, plus 3 appended to
`test_initial_portal_link_email.py`) — full backend suite: **1243 tests, OK, 0 failures** (up from 1192). No schema
change — zero new model fields or migrations this pass. See DECISIONS.md's 22 September 2026 Phase 1b entry for
the full investigation findings and every test's real evidence.

**22 September 2026 (Client Portal Redesign, Phase 2 — Portal Shell + Overview Page).** The first frontend-facing
task in this redesign, built on Phase 0's palette fix and Phase 1's `GET /api/invoices/portal/overview/` (Phase 1b's
Payments/Timeline/My Details endpoints stay unconsumed, per this task's own scope). Frontend-only. A new
`PortalShell.jsx` (`frontend/src/pages/portal/`) is the real app shell: fetches the Overview endpoint exactly once
via a new react-router nested-route + `<Outlet/>` composition (this codebase's first use of that pattern — the
existing "wrap each route as an AppShell `children` prop" convention remounts on every navigation and can't satisfy
a fetch-once requirement across sibling routes), and provides it down via a `PortalOverviewContext` +
`usePortalOverview()` hook mirroring `AppShell`'s own `PageHeaderActionsContext`/`usePageHeaderActions.js` shape.
Renders a header (freelancer logo/business name + a "Client Portal" label + an account menu holding the relocated
Logout/Logout Everywhere actions), a responsive nav (top tabs ≥768px, a fixed bottom tab bar <768px, matching
`AppShell.jsx`'s own breakpoint check) built from one centralized nav-items list (`Overview`/`Invoices` today, ready
for Payments/Messages/My Details later), and a small "Powered by LanceraOS" footer. A new `PortalOverview.jsx` is
the index route: "Hello, {client}" greeting, per-currency balance cards (never summed), a Needs Your Attention list
rendering every reason an invoice carries (not just the first), a Recent Invoices list, and 3 real designed empty
states (zero invoices; invoices but nothing needs attention; no logo set). `ClientPortal.jsx` (the existing invoice
list) was relocated, not rewritten, to `/portal/invoices` under the new shell — its own header row (title + the two
logout buttons, now owned by the shell) removed, its fallback states un-wrapped from a second, now-redundant
`PortalLayout` card. The three duplicated palette/constant blocks across `ClientPortal.jsx`/`PortalEnter.jsx`/
`PortalRequestLinkForm.jsx` were factored into one new `portalShared.js` module, imported by all five portal files.
A real bug was found and fixed during live Playwright verification: the new account menu had no `Escape`-to-close
handling, unlike this codebase's own established `DropdownMenu.jsx` convention — fixed to match it exactly. Verified
live against the real dev servers with real seeded data on `screenshot-demo@example.com` (a zero-invoice client, an
invoice carrying all 4 real needs-attention reasons at once, and a client with real invoices but nothing needing
attention), real Playwright screenshots at 375/1280px for every state plus the account menu and the with/without-logo
header, and a live forced-dark-theme check confirming no `var(--*)` token leaked into any new file. Full frontend
suite: 357 passing (1 pre-existing, unrelated `SecuritySection.test.jsx` failure, confirmed via `git stash` against
the unmodified branch); `vite build` clean. See DECISIONS.md's 22 September 2026 Phase 2 entry for the full
investigation findings, the Escape-key bug's before/after, and every screenshot's real evidence.

**22 September 2026 (Client Portal Redesign, Phase 3 — Payments Page).** Frontend-only, consuming
`GET /api/invoices/portal/payments/` (Phase 1b) exactly as it exists — not extended. A new `PortalPayments.jsx`
(`/portal/payments`, the shell's real third nav tab, `Wallet` icon) shows per-currency balances (via a newly
extracted, shared `PortalBalances.jsx` — `BalanceCard`/`BalancesSection`, now used by both this page and
`PortalOverview.jsx`, a real pure refactor verified with a before/after screenshot showing zero change to
Overview's own rendering), a Payment History list (amount/currency/date/source, each linked to its real invoice),
and a Payment Claims list (amount/currency/date/source, a real distinct badge per `pending`/`confirmed`/`rejected`
status reusing `ClientPortal.jsx`'s own pre-existing `CLAIM_STATUS_META` — factored into `portalShared.js` rather
than duplicated — plus `review_note` when present), with two independent empty states. **A real, confirmed gap,
reported rather than worked around**: `PaymentClaimSerializer` (`apps/invoices/serializers_claims.py`) — the exact
serializer `portal_payments`'s own `claims[]` field reuses — carries no invoice-identifying field at all (built for
two endpoints already scoped to one invoice via the URL path; `portal_payments` is the first consumer that
aggregates claims ACROSS invoices, where that context is missing), so each claim row on this new page cannot link
back to its invoice — a real, named limitation, not an oversight, left for a future backend decision rather than
worked around with a second API call per this task's own explicit instruction. Verified live against the real dev
servers with real seeded data (multi-currency confirmed payments; a real mix of all 3 claim statuses including a
real rejection reason; a client with payment history but no claims; a client with neither), real Playwright
screenshots at 375/1280px for every state, a direct check of the raw payment JSON confirming no notes/memo field
exists at all (so none can render), and the same forced-dark-theme palette check as prior phases. Full frontend
suite: 369 passing (up from 357 — 11 new tests, 1 pre-existing unrelated `SecuritySection.test.jsx` failure
unchanged); `vite build` clean. See DECISIONS.md's 22 September 2026 Phase 3 entry for the full investigation
findings (including the real `AnonRateThrottle` 429 hit mid-verification and how it was resolved), the gap's full
reasoning, and every screenshot's real evidence.

**22 September 2026 (Client Portal Redesign, Phase 3.5 — Theme, Mobile Nav, and Cross-Cutting Fixes).** The
largest portal pass yet, touching every surface built so far (Phases 0/2/3) plus one small backend addition.
**A real dark/light theme for the whole Client Portal** — a wholly separate mechanism from theme.css
(`portalTheme.css`'s own `--portal-*` custom-property namespace, scoped under a `data-portal-theme` attribute
on a new `PortalThemeRoot.jsx` layout route wrapping both `/portal` and `/portal/enter/:token`, never
`<html>`/`[data-theme]` — see DESIGN.md's new Section 10a), defaulting to the visitor's OS
`prefers-color-scheme` and manually toggleable from the account menu, persisted in `localStorage` under its own
key. Every `portalShared.js` constant now resolves to a `var(--portal-*)` string instead of a literal hex, so
every existing component re-themed automatically. Dark-mode contrast was computed, not eyeballed — accent teal
needed no change (8.93:1), error and warning both needed real brightening to stay WCAG AA-legible on the dark
background. A real bug was caught and fixed along the way: `NAVY` (heading text) had been coincidentally reused
as a primary button's fill color too — fine in light mode, broken in dark mode where headings go near-white; a
dedicated `--portal-button-bg` token fixed it. **The mobile bottom nav is now a floating pill** with a raised,
accent-filled circular badge on the active tab, poking above the pill's own top edge, real 44×44 touch targets
throughout. **A real mobile audit** found and fixed concrete issues: a modal with a fixed height that could
overflow a short viewport, several touch targets under a comfortable minimum, a missing `flexWrap`/`flexShrink`
combination that risked squeezing the invoice list row, and one real inconsistency where `PortalOverview.jsx`'s
`NeedsAttentionRow` had no text-truncation handling while its own sibling `RecentInvoiceRow` already did. **The
investigated-but-not-reproduced resize bug**: the existing mobile-detection code was already correct by direct
Playwright testing (a real `setViewportSize` resize updated it fine) — switched to `matchMedia` anyway as the
more robust, documented primitive for this class of report, stated honestly as a defensible improvement rather
than a confirmed fix for a reproduced bug. **A real, narrow backend addition**: a new
`PortalPaymentClaimSerializer` (`apps/invoices/serializers_portal.py`) adds `invoice_number`/`portal_view_url` to
`GET /api/invoices/portal/payments/`'s own `claims` field — closing the Phase 3-reported gap — without touching
`PaymentClaimSerializer` itself, confirmed unaffected for its two other real consumers. **Two deliberate product
reversals**: the per-invoice "Report a Payment" button is now genuinely absent (not just hidden-but-reachable)
once an invoice has nothing outstanding — reversing the 16 August 2026 verification pass's own "always shown"
decision, since the Payments tab now covers that same "check my claim status" need across every invoice; and
the account menu's logout is now a single "Log Out" button that always invalidates every session (the old
separate single-session logout path is gone from the UI). The footer's plain text was replaced with the real
`WordmarkSVG` brand asset. Verified live: a real resize-without-reload test proving the mobile↔desktop nav
switch works; real light/dark screenshots at 375/1280px for every page; the claim button confirmed present on
unpaid invoices and genuinely absent on paid ones (two real seeded clients); the Payments claims list confirmed
linking correctly to its invoice; the single logout button confirmed to call the real logout-everywhere endpoint
end to end. Backend: full combined suite (`apps.invoices apps.clients apps.users --keepdb`) — **1209 tests, OK, 0
failures**, including the new serializer's own test and both other claim consumers, confirmed unaffected.
Frontend: 370 passing (1 pre-existing, unrelated `SecuritySection.test.jsx` failure, unchanged); `vite build`
clean. See DECISIONS.md's 22 September 2026 Phase 3.5 entry for the full investigation findings (including the
real contrast-ratio evidence behind every dark-mode color choice) and every screenshot's real evidence.

**23 September 2026 (Client Portal Redesign, Phase 3.5b — Mobile Polish From Real Review).** Frontend-only
fix pass on the mobile Invoices/Payments pages, driven by real post-Phase-3.5 screenshots. Real 375px
measurement found the `BalanceCard` figure (22.4px) rendering LARGER than both real page headings (19.2/
20.8px) — reduced to 1.05rem/16.8px; every other prominent number checked was already smaller than the
headings, so this was the one real offender. `ClientPortal.jsx`'s invoice-row info column measured only
92.98px wide (the 3-button action cluster beside it ate up to 132px on its own) — narrow enough that
"INV-2026-0100" wrapped after its own trailing hyphen; fixed with a real single-line
`nowrap`/`ellipsis` truncation on the invoice number (a short identifier, cost-free to truncate) and a
token-safe `flex-wrap` of individually-`nowrap` spans for the status/due-date/overdue line (wraps between
tokens, never inside a date). The 3 action buttons shrunk from 40×40px/1.5px-opaque-square-border to
34×34px/1px-subtle-circular-border, matching the account-menu button's own established convention — this
alone freed the column from 92.98px to 126.31px. Two items named in the originating review did NOT
reproduce on live investigation, reported honestly rather than fixed anyway: the badge's active-tab color
was already the real `ACCENT` token (not a stray literal) in both themes, and real scroll-to-bottom testing
(3 device heights, a stress-tested 22-invoice list) found no actual overlap with the fixed pill nav — the
real bug there was a `fullPage: true` Playwright screenshot artifact (a `position: fixed` element rendered
at the wrong place mid-capture), not a real app bug. The badge's own box-shadow WAS a real, confirmed
pronounced glow (`0 6px 16px rgba(0,200,150,.45)`, a hardcoded literal) — softened to `0 2px 8px
rgba(0,200,150,.3)`. `PortalShell.jsx`'s `WordmarkFooter` was found rendering on desktop only
(`{!isMobile && ...}` — confirmed via a real DOM query returning zero `<footer>` elements at 375px) — not a
wrapping footer, an ABSENT one; now rendered on mobile too, as the last item inside `<main>`'s own
scrollable content (never outside it, which would place it inside the space reserved for the fixed
`PillNav`), laid out as one real `display:flex` row instead of two stacked lines. `LogoSVG` was
deliberately NOT added alongside the wordmark despite an icon+wordmark convention existing elsewhere
(`AuthLayout.jsx`) — it has no `fill` override for this portal's isolated theme scope, and adding one means
editing a component shared by `AppShell`/`AuthLayout`/`NotFound` for a cosmetic addition. Verified live in
both themes: real before/after computed-style numbers for every change, a real scroll-to-bottom proof with
the footer as the trailing element (17.16px clearance, identical in light and dark), and a real dark-mode
badge check via the actual theme-toggle UI. `npx vitest run`: 370 passing, 1 pre-existing unrelated
`SecuritySection.test.jsx` failure (re-confirmed via `git stash` against the unmodified branch); `vite
build` clean. See DECISIONS.md's 23 September 2026 entry for the full real numbers, the false-positive
screenshot investigation, and every fix's before/after.

**23 September 2026 (Client Portal Redesign, Phase 4 — My Details + Nav Badge Fixes).** Two unrelated fixes.
(A) The mobile nav's active badge still had a visible ring and a glow after Phase 3.5b's own "softened"
pass — traced to the real root cause this time: `border: 3px solid CARD_BG` is an opaque same-color ring
(a border paints on top of an element's own background by CSS default, so it was never a true cutout), and
the box-shadow had only been reduced, not removed. Fixed with `border: 3px solid transparent` +
`backgroundClip: 'padding-box'` (the second property is what actually makes the border area show whatever's
really behind the badge, rather than the badge's own accent fill bleeding through a transparent border) and
`boxShadow: 'none'` outright — confirmed via real `getComputedStyle` (`borderColor: rgba(0,0,0,0)`,
`boxShadow: none`) and close-up screenshots in both themes: a clean solid circle, no ring artifact, no glow.
(B) **My Details** — a new `PortalMyDetails.jsx`, the real 4th nav item (`IdCard` icon), consuming Phase 1b's
already-built `GET`/`POST /api/clients/portal/details/(request-change/)` endpoints for the first time (zero
frontend consumer existed before this pass). Read view: Name/Email/Company/Phone/Address/Country, blank
optional fields render a real "Not provided," never a blank gap. Request-change form matches the real backend
shape exactly — a `proposed_*` text input per field (empty by default, current value only as a placeholder,
so an untouched field is never submitted as a "proposed change") plus a freeform message, client-side-blocked
from submitting with neither, matching the backend's own validation rule. Success state makes explicit that
nothing changed yet and the freelancer reviews it themselves. Rate-limit handling needed zero special-casing —
the existing portal-wide `e.response?.data?.error` fallback already surfaces the backend's real 429 message.
Verified live end to end against the real running dev servers: a real submission through the actual UI wrote
a real `AuditLog` row and left the `Client` row **byte-for-byte unchanged** (including `updated_at` to the
microsecond) after 5 real submissions; the freelancer's real bell notification was confirmed via an
authenticated request against the live `GET /api/notifications/` (a minted JWT cookie, not a full UI login,
since this account's real login password isn't known to this session and changing it would disrupt Ali's own
access) — 5 real matching entries, correct title/message/`action_url`; a real 6th submission hit the actual
5/hour rate limit and the UI displayed the exact backend message, confirmed by screenshot; the rate-limit
cache was cleared afterward so Ali isn't left locked out by this session's own testing. A real grammar bug
("Add a address") was caught by a screenshot and fixed. `npx vitest run`: 378 passing (up from 370 — 8 new
in `PortalMyDetails.test.jsx`), the same 1 pre-existing unrelated `SecuritySection.test.jsx` failure; `vite
build` clean. See DECISIONS.md's second 23 September 2026 entry for the full real numbers, the real POST-
shape investigation, and every verification step's evidence.

**23 September 2026 (Client Portal Redesign, Phase 4b — Real Badge Separation + Change Request
Visibility).** Two unrelated fixes. **(A) Nav badge — SUPERSEDES the entry immediately above's own badge
claim.** The Phase 4 `border: 3px solid transparent` + `backgroundClip: 'padding-box'` fix was individually
correct CSS that still didn't fix what a person actually sees, because it addressed the wrong root cause —
found this time by measuring real geometry (`getBoundingClientRect()`) instead of reading a CSS property:
the badge overlapped the pill's own rectangle by **35 of its 44px height**. A transparent border can only
reveal whatever's genuinely painted below an element — for the 80% of the badge sitting inside the pill's
own box, that's correctly the pill's own opaque background; there was never a real gap for a border to make
transparent. Fixed by removing the overlap itself (`top: -14` → `-57`, badge now floats with a real,
measured 8px gap fully above the pill, zero overlap) rather than trying to mask a non-existent gap — the
border/`backgroundClip` trick is now dead code, removed. Proven this time with actual pixel sampling (PIL,
not `getComputedStyle`): screenshots with the nav visible vs. with the entire nav hidden, sampled at 5 points
in the gap, in both themes — 3 of 5 points **byte-for-byte identical**, the remaining 2 within 5% (traced to
the pill's own separate, pre-existing elevation shadow, not a badge/pill connection). `main`'s mobile bottom
padding raised 96px → 140px to match the badge's new position; re-verified 18.16px real scroll-to-bottom
clearance. **(B) Freelancer-side change-request visibility.** The freelancer previously had no way to see
what a client's "My Details" (Phase 4) change request actually contained — the notification led to the bare
client list with no content anywhere. A new `GET /api/clients/<pk>/change-requests/` (owner- and client-
scoped, dismissed entries filtered server-side) backs a new "Requests" tab on `ClientDetailPanel.jsx` (the
panel's 4th tab), showing every real proposed field value and/or message, newest first — read + Dismiss
only, no one-click "apply" anywhere; the freelancer still uses the existing Edit button to make any real
change. Dismiss reuses the exact same `POST /api/notifications/dismiss/` the bell already uses (via
`core.models.NotificationRead`, already built for exactly this — no new model). `Clients.jsx` gained a real
`?client=<id>&tab=requests` query-param mount effect (mirroring `Invoices.jsx`'s own established pattern) —
a real, confirmed pre-existing gap: this page previously read no query params at all, so the notification's
`action_url` led nowhere real; `core/notifications.py`'s own action_url updated to match and its prior
"UNVERIFIED against the real frontend route" comment resolved. The request-change email (Phase 4) was
checked and already contains the full real content — no fix needed there. Verified live end to end: the
real notification `action_url` opens the Requests tab directly with real content (screenshot + DOM proof);
a real Dismiss click in the actual UI removed an entry from the list while the underlying `AuditLog` row
and the `Client` row itself stayed provably untouched (direct DB re-check, including `Client.updated_at`
unchanged to the microsecond). `python manage.py test --keepdb`: **1251 tests, OK, 0 failures** (new:
`test_change_requests.py`, 7 tests; also fixed one real regression this pass's own full-suite run
surfaced — a Phase 1b test in a different file still asserted the pre-Phase-4b `action_url` string).
`npx vitest run`: 383 passing (up from 378 — 5 new in `ClientDetailPanel.test.jsx`, its first-ever
dedicated test file), same 1 pre-existing unrelated `SecuritySection.test.jsx` failure; `vite build`
clean. See DECISIONS.md's second 23 September 2026 entry for the full real pixel-sampled proof table
and every verification step's evidence.

**26 September 2026 (Client Portal Redesign, Phase 5 — the Client Notification Bell, backend only).**
A parallel, additive extension of the freelancer's own bell (`core/notifications.py`), not a retrofit
of it: `AuditLog`/`NotificationRead` both gained a nullable `client` FK (string reference,
`'clients.Client'` — keeps `core/` itself free of any import from an app, matching `core/events.py`'s
own "app-agnostic" discipline) alongside their existing `user` FK; `NotificationRead.user` was loosened
to nullable to allow this. `core.observability.log_event()` gained a matching `client=` kwarg. Five new
client-facing `@on(...)` handlers landed in `apps/invoices/notifications.py` — a SECOND, independent
handler for `InvoiceSent` (fires ONLY for `via='platform'`, mirroring Phase 1's own initial-portal-link-
email scope decision exactly), `CommentPosted` (the mirror image of the freelancer's own handler:
`author_type == 'freelancer'` here, `== 'client'` there), and `PaymentClaimConfirmed`, plus a brand-new
`PaymentClaimRejected` event — the one genuinely new `emit()` call this pass adds, since
`invoice_claim_reject` (`apps/invoices/views.py`) emitted nothing at all before this pass, confirmed
directly rather than assumed. Each writes a client-scoped `AuditLog` row under a new, distinct
`client_*`-prefixed event name, skipped outright for a one-time client (no `Client` row to attach to,
no portal session to ever read it from). A new, parallel REST surface,
`apps/clients/views_portal_notifications.py` (portal-session-authenticated, mirroring
`core/notifications.py`'s own list/mark-one-read/mark-all-read/dismiss shape exactly, scoped to
`client=` instead of `user=`), is the client-facing bell's read/write API — wired into
`apps/clients/urls.py` under `/api/clients/portal/notifications/...`. `PortalInvoiceListSerializer`
also gained a real `has_unread_message` flag: the `Exists()` annotation `portal_overview`'s own
needs-attention computation already had was factored into a new shared `_annotate_unread_message`
helper (`apps/invoices/views_portal.py`), applied to both `portal_invoice_list` and (via `base_qs`)
`portal_overview`'s own `recent_invoices` — exactly one definition of "this invoice has an unread
message" anywhere in the portal now, not two independently-written ones. No client-facing email
template was added for `PaymentClaimRejected` (a real, confirmed gap — no
`build_payment_claim_rejected_email` exists anywhere, unlike its `_confirmed`/`_submitted` siblings) —
flagged rather than built unasked, since the client can already see a rejection's `review_note` via the
existing claims endpoints. Deliberately out of scope, per this task's own brief: no WebSocket consumer
(polling only), no frontend of any kind, and a client is never notified about their own action
(acknowledgment, their own claim submission). Verified with real seeded data exercising each handler
directly, one true integration test driving the real `invoice_claim_reject` HTTP view end to end (not
just the handler in isolation), a dedicated additive-migration test proving an existing user-scoped
query's result set is byte-identical before and after a client-scoped row exists (and vice versa), and
dedicated cross-client-isolation + freelancer-bell-unaffected tests. One real, pre-existing test
regression was found and fixed along the way: `test_portal_overview.py`'s own
`RecentInvoicesTests.test_same_shape_as_portal_invoice_list` pinned the exact field set
`PortalInvoiceListSerializer` returns and needed updating for the new field — not a sign of anything
broken, just the expected consequence of a genuinely additive serializer field. `python manage.py test
--keepdb`: **1290 tests, OK, 0 failures** (up from 1251 — 39 new). See DECISIONS.md's 26 September
2026 entry for the full investigation findings and every alternative considered.

**26 September 2026 (Client Portal Redesign, Phase 5b — the Client Notification Bell, frontend,
same day).** Consumes Phase 5's backend exactly as it exists — no backend changes this pass. A new
`NotificationBell.jsx` (bell icon + dropdown, real unread count capped at "9+") lives in
`PortalShell.jsx`'s header next to the account menu, not a nav tab — its own local click-outside/
Escape-to-close handling mirrors `AccountMenu`'s exactly (confirmed by reading that component first;
not a `DropdownMenu.jsx` reuse, for the identical theme-namespace-isolation reason `AccountMenu`
itself is local), and it polls every 20000ms
(`useNotificationSocket.js`'s own established `POLL_INTERVAL_MS`, reused rather than re-tuned — no
WebSocket on this side at all, so this interval is the steady state). `ClientPortal.jsx`'s per-row
Messages button gained a small unread dot from the invoice list's own real `has_unread_message` field
(Phase 5), never shifting the row's layout. A real, live-reproduced bug was found and fixed during
verification: clicking a notification fired the mark-read POST without awaiting it before navigating,
and the full-page navigation aborted the request before it completed — a real reload afterward showed
the notification still unread. Fixed by awaiting the mark-read call before navigating; re-verified
against the real backend (a seeded client, 5 real notifications, a `ClientPortalSession` cookie set
directly via Playwright) that the badge correctly persists at 4 after one mark-read + reload, and 0
after "Mark all read" + reload — real server state, not optimistic client memory that reverts. Mobile
gets a real, measurement-driven full-width sheet (not the desktop small floating panel, which a real
375px measurement showed would leave only ~11px of breathing room on either side) anchored to the
portal's own mobile header padding. Verified with real seeded data covering all 5 client-scoped event
types plus a zero-notification client, real screenshots at 375/1280px in both themes (light/dark
emulation plus a real forced-toggle check confirming no `theme.css` leakage — the bell's computed
background resolved `--portal-card-bg`'s real dark value byte-exact), and real click-through against
the live backend. `npx vitest run`: **397 passing / 398 total** (up from 383 — 15 new:
`NotificationBell.test.jsx`, its first-ever dedicated test file, plus 2 new in `ClientPortal.test.jsx`),
the same 1 pre-existing, unrelated `SecuritySection.test.jsx` failure, re-confirmed via `git stash`
against the unmodified branch; `vite build` clean. See DECISIONS.md's second 26 September 2026 entry
for the full investigation findings, the navigation-race bug's before/after, and every alternative
considered.

---

### Module 3 — Payments + Expenses + P&L
Status: IN PROGRESS. BUILT (07 November 2026, "Payments core", backend only): the income LEDGER — a `Payment` table (one row per
amount of money received), manual entry, edit/delete under rules, linking a payment to invoices (one payment may be split across
several), a list with filters/sorts, a summary endpoint, per-payment exchange rate frozen from the nearest snapshot to its own date,
an integrity command. BUILT (08 November 2026, Prompt 11): the Payments PAGE (frontend, `/payments`) and `GET /api/payments/currencies/`;
see DECISIONS.md "The Payments page". BUILT (08 November 2026, Prompt 12, BACKEND ONLY): the payment import engine —
see "BUILT (08 November 2026, Prompt 12)" below. BUILT (08 November 2026, Prompt 13, FRONTEND ONLY): the import screens (a dialog opened from
the Payments page: file + source, check columns when needed, review, import, undo; DECISIONS.md "The import screens (Prompt 13)").
BUILT (08 November 2026, Prompt 14, BACKEND ONLY): the expense ledger — an `Expense` table (one row per amount spent), the seven
`/api/expenses/` routes, the shared rollup engine; see "BUILT (08 November 2026, Prompt 14)" below and DECISIONS.md "Expenses: the
money-out ledger (Prompt 14)".
BUILT (08 November 2026, Prompt 15, FRONTEND ONLY): the Expenses PAGE (`/expenses`: three headline numbers each with how much is marked
deductible, a 12-month spending chart, a by-category card, filters, the list, add / edit / duplicate / delete, the after-saving duplicate
step; no side panel) and two fixes to the import dialog ("Past imports" was stale after an import or undo; closing the dialog mid-undo
skipped the page refresh); DECISIONS.md "The Expenses page (Prompt 15)", DESIGN.md "Expenses page".
BUILT (08 November 2026, Prompt 16, BACKEND ONLY): the money reports — the Profit and Loss and the Statement of Income (the page and the
nav call it "Income Statement" since Prompt 17), each as JSON and as a PDF, plus one rounding rule (a converted row is rounded to the cent once, in
`rollup.convert_row`, and every total is a sum of rounded rows); see "BUILT (08 November 2026, Prompt 16)" below and DECISIONS.md "Reports: the
P&L and the income statement (Prompt 16)".
BUILT (09 November 2026, Prompt 17, FRONTEND ONLY): the two report PAGES — `/pnl` (Profit and Loss: a period select and a currency select, three
headline numbers, an income-against-expenses chart and table month by month, income by source, expenses by category, the notes, a PDF
download) and `/income-certificate` (the sidebar and the page call it "Income Statement": period, purpose, "addressed to", CNIC/NTN
checkboxes that are OFF by default, a preview of exactly what will be printed, the details printed about the person, a PDF download).
Every number is the server's (the page never adds, converts or rounds money); the PDFs are fetched as blob requests; the shared
`BreakdownCard` was promoted out of the by-source and by-category cards. DECISIONS.md "The report pages (Prompt 17)", DESIGN.md "Report pages".
NOT BUILT: a Payoneer one-click preset, `.xlsx` import,
Pro gating of import and of expenses, expense receipts, recurring expenses, importing expenses from a file, an
expense CSV export, negative expenses (a vendor refund), any tax figure
(taxable income, estimated tax: the Tax module), a comparison with the previous period, CSV/Excel export of a report, emailing or saving a
report, a verification code on the statement, Urdu, exchange-rate alerts, the `GET /api/payments/exchange-rates/` endpoint, a refund ledger.
App: apps/payments/ (the bottom of the app dependency tree: imports only `core.*` and itself; the invoice-side link endpoints live in
apps/invoices/views_payment_link.py)

The ledger rules (DECISIONS.md, 07 November 2026, "Payments core: the income ledger", P1-P12): every amount received is exactly ONE
`Payment`; an invoice only ALLOCATES part or all of it (`InvoicePartialPayment.payment`); a payment with any allocation can change only
its counterparty and notes; deletion is a hard delete plus a full-snapshot `AuditLog` row; a payment recorded on an invoice is removed only
through that invoice's Undo payment; the payment's currency must equal the invoice's to link; unmatched is a normal state (no nag);
refunds are NOT in the ledger (it is gross receipts); the Dashboard's "Paid this month", its income chart and its two money Insights facts read this ledger (since 15 December 2026, Prompt PAY-1); the Invoices page's "Collected" stays invoice-based.

Income tracking:
Manual payment entry with amount, currency, source, date, notes.
Payoneer CSV import: parses Payoneer's specific CSV format, deduplicates
via external_id, supports batch rollback.
Wise CSV import: same pattern, different column mapping.
Custom spreadsheet import: flexible column alias detection (20+ synonyms
per field) to handle user-exported spreadsheets.
Payment-invoice matching: link a recorded payment to an outstanding
invoice. Outstanding balance updates automatically.

Expense tracking (BUILT as a ledger, 08 November 2026, Prompt 14 — backend only; receipts are NOT built):
Each expense has an amount, currency, date, one of 12 fixed categories (software, equipment, internet, utilities, office, fees,
marketing, education, professional, travel, contractors, other — `apps/payments/constants.py`; income tax is deliberately not a
category), an optional vendor and description (plain text), and an `is_deductible` flag (default true). The flag records the owner's
claim that the cost can reduce taxable income; the expense summary only SUMS it (`deductible_total`) and what to do with it is the
Tax module's decision. The rate of the expense's own date is frozen from the nearest snapshot, exactly like a payment, so a report of a
past month never moves. The receipt image/PDF per expense is NOT built (deferred on purpose: DECISIONS.md E6).
The gross-versus-net trap: record a platform fee as an expense only when the income was recorded BEFORE the fee came off; if the NET
payment was recorded, the fee is already out of the income and counting it again counts it twice.

Exchange rates:
Daily USD, EUR, GBP to PKR snapshots via external rate API.
Fetched by Celery Beat at 8:00 AM PKT daily (config/celery.py; the 8:30 recurring-invoice and 9:00 reminder slots are ordered around it).
Used for PKR conversion on invoices and payments.
Exchange rate alerts: user sets target rate + direction (above/below).
Celery checks hourly, sends in-app + email notification once when
threshold crossed. Alert auto-deactivates after firing.

P&L Report (backend BUILT 08 Nov 2026, Prompt 16; page BUILT 09 Nov 2026, Prompt 17):
Any period (at most 60 months, never in the future; the page offers: this month, last month, last 3/6/12 months, this year, last year,
the July-June tax year (named for the year it ends in; it only labels a period, no tax is calculated) and custom dates. No quarter
presets: "Q1" means January-March on a calendar and July-September in a Pakistani tax year). Cash basis: income = payments dated in the period, expenses = expenses dated in the period, net = income minus ALL
expenses. Shows income by SOURCE, expenses by category, the deductible and not-deductible parts of the expenses, net profit and margin,
and month by month. It shows NO taxable income and NO tax estimate: that was in this paragraph's first draft and was dropped, because
whether expenses reduce the tax of an IT exporter depends on the regime the person is under, which the Tax module must verify against
current law first. Downloadable as PDF (WeasyPrint).

Income Certificate / Statement of Income (sub-feature of this module, not a separate module; backend BUILT, Prompt 16; page BUILT, Prompt 17,
named "Income Statement" in the sidebar and on the page):
A formal PDF a freelancer can hand to a bank, an embassy or PSEB. It is titled "Statement of Income" and says "Self-declared by the
account holder": it summarises the payments the person recorded, LanceraOS certifies nothing, and the document never uses the word
"certificate" except to say it is not one. Period and purpose (bank / visa / pseb / other) and an optional "To:" line are chosen per
request. Shows the monthly income in USD and the PKR equivalent, by source and by original currency, on a letterhead, with a declaration
and blank signature and date lines. CNIC and NTN are printed only when the request opts in. Reached from its own sidebar item and linked
from the P&L page.

Key API endpoints:
- CRUD /api/payments/
- POST /api/payments/import/payoneer/
- POST /api/payments/import/wise/
- POST /api/payments/import/custom/
- DELETE /api/payments/import/{batch_id}/ (rollback)
- POST /api/payments/{id}/link-invoice/
- CRUD /api/expenses/ (BUILT, Prompt 14 — see below)
- GET /api/payments/pnl/ + /api/payments/pnl/pdf/ (BUILT, Prompt 16)
- GET /api/payments/income-certificate/ + /api/payments/income-certificate/pdf/ (BUILT, Prompt 16; the first is the JSON preview)
- GET /api/payments/exchange-rates/
- CRUD /api/payments/alerts/

An uploaded file is outside text: every pattern in `apps/payments/importing/` must stay linear-time (on 05 December 2026
the amount pattern and the date's trailing-time pattern were not: one legal 2 MB file held a worker for 47 s; DECISIONS.md).

BUILT (08 November 2026, Prompt 12) — the payment import engine (backend only; DECISIONS.md I1-I13). `Payment` gained `external_id` and
`import_batch`; new table `payment_import_batches`; `rates.RateResolver` (one query for a whole file). Multipart-only upload endpoints (a JSON
body is a 415), `IsAuthenticated`, `Cache-Control: no-store`, errors `{"error", "code"}` (400 file/selection, 404 not found, 409 conflict):
- POST /api/payments/import/preview/ (file, source, mapping JSON string; 20/hour) -> the full plan: per-row status (new / unsure /
  duplicate_exact / duplicate_probable / not_income / invalid), `mapping`, `needs_mapping` + `reasons`, `plan_fingerprint`. Writes NOTHING.
- POST /api/payments/import/ (the SAME file, source, mapping, plan_fingerprint, include_rows; 10/hour) -> 201 {batch}; 409 `plan_changed` if
  the ledger changed since the preview. One transaction, the user row locked.
- GET /api/payments/import/batches/ (newest 20, with the live `remaining` count)
- DELETE /api/payments/import/batches/<uuid>/ {"confirm": true} (10/hour) -> {removed, kept}; payments linked to an invoice are kept.
- Only money received is income: conversions, top-ups, fees, refunds, outgoing and not-completed rows are `not_income` and never importable.
  The Wise layout is a preset; Payoneer and custom CSVs go through alias detection and the person's confirmation (`Source`/`Target` are never
  auto-mapped). Wise `Description` wording is a best guess (no real export seen).

BUILT (08 November 2026, Prompt 16) — the money reports (backend only; DECISIONS.md R1-R13). All `IsAuthenticated`, function views, every
response `Cache-Control: no-store` (errors included). `start` / `end` are inclusive PKT dates, default 1 January of this year to today; refused
(400, exact sentences in `report.validate_range`): start after end, end in the future, start before 2010-01-01, more than 60 calendar months.
- GET /api/payments/pnl/ (?start= ?end= ?currency=, default the profile currency; 240/hour) -> income (total, count, by_source), expenses (total,
  count, deductible_total, not_deductible_total, by_category), net (total, margin_pct or null), monthly (every month, zero-filled),
  unconverted_count and estimated_count (each split into income and expenses)
- GET /api/payments/income-certificate/ (?start= ?end=; 240/hour) -> the Statement of Income preview: total in USD and PKR, count, by_source,
  by_currency (original amounts, unconverted payments included), monthly, unconverted_count, estimated_count; an empty period answers with zeros
- GET /api/payments/pnl/pdf/ (?start= ?end= ?currency=) and GET /api/payments/income-certificate/pdf/ (?start= ?end= ?purpose=bank|visa|pseb|other
  ?addressed_to= up to 100 plain characters ?include_cnic=true|false ?include_ntn=true|false) — both PDFs share ONE bucket of 30/hour per user; they
  live in apps/invoices (views_reports.py, report_pdf.py). The statement is refused (400) when the period has no convertible payment or when a
  requested CNIC/NTN is not saved; it writes the audit event `income_statement_generated` (period, purpose, two booleans; never an amount, a
  name, a CNIC or an NTN). Every PDF writes one `[PDF] document_type= request_id= duration_ms= success=` line.
- One rounding rule: `rollup.convert_row` rounds each converted value to the cent (ROUND_HALF_UP) and every total is a sum of rounded rows, so the
  months on a statement add up to its total and the reports agree with the Payments and Expenses cards to the paisa.

BUILT (08 November 2026, Prompt 14) — the expense ledger (backend only; DECISIONS.md E1-E13). `Expense` lives in `apps.payments`
(migration `payments.0004_expense`), a mirror of `Payment`. All `IsAuthenticated`, function views, every response `Cache-Control:
no-store`, a foreign or unknown id is the same 404, reads 240/hour, create/update/delete 60/hour per user, errors `{"error": "..."}`:
- GET /api/expenses/ (filters: search in vendor/description, category, currency, deductible=true|false, start, end; sort=recent|oldest|
  amount_high|amount_low — amount sorts rank by USD value; limit default 20, max 100, offset) -> {results, total, limit, offset}
- POST /api/expenses/ (amount, currency, expense_date, category required; vendor, description, is_deductible optional) -> 201
  {expense, possible_duplicates} (same currency, exact amount and category within 3 days; a notice, never a block)
- GET/PUT/DELETE /api/expenses/{id}/ (PUT: partial; every field editable, the rate is recomputed only when currency or date change)
- GET /api/expenses/summary/ (?currency=) -> periods (this month / last month / this year / all time, each with `deductible_total`),
  month_change_pct, by_category (this calendar year, largest first, with labels), the last 12 months, unconverted_count, estimated_count
- GET /api/expenses/currencies/ -> {currencies: [...]} (the distinct currencies in the user's own expenses)
- `python manage.py check_payment_ledger` now also checks expense rows (USD rate exactly 1; rate and rate_basis agree).
- The expense summary and the income summary run on ONE engine, `apps/payments/rollup.py`; `ledger.summary_for_user`'s output is
  unchanged (pinned by a golden master, `apps/payments/tests/test_rollup.py`).

BUILT (07 November 2026, Payments core) — the income ledger endpoints. All `IsAuthenticated`, function views, every response
`Cache-Control: no-store`, a foreign or unknown id is the same 404, reads 240/hour, writes 60/hour per user:
- GET /api/payments/ (filters: search, source, currency, origin, match=unmatched|partial|matched, start, end; sort=recent|oldest|
  amount_high|amount_low — amount sorts rank by USD value; limit default 20, max 100, offset) -> {results, total, limit, offset}
- POST /api/payments/ (manual entry, origin='manual') -> 201 {payment, possible_duplicates}
- GET/PUT/DELETE /api/payments/{id}/ (PUT: partial; an allocated payment can only change counterparty and notes. DELETE: 204 for a
  free manual/imported payment only)
- GET /api/payments/currencies/ (08 Nov 2026 — {currencies: [...]}: the distinct currencies in the user's OWN payments, ordered by code;
  the Payments list's currency filter. Read tier, `no-store`, a route before `<uuid:pk>/`)
- GET /api/payments/summary/ (this month / last month / this year / all time, by source, last 12 months, in the user's default
  currency or ?currency=; each payment converts with the snapshot it froze, so past months never move)
- GET /api/payments/{id}/link-candidates/?search= (apps/invoices/views_payment_link.py)
- POST /api/payments/{id}/link-invoice/ {invoice_id, amount?} (same file)
- DELETE /api/payments/{id}/link-invoice/{allocation_id}/ {confirm: true} (same file)
- `python manage.py check_payment_ledger` (apps/invoices/management/commands/) — read-only integrity check, mandatory after the
  ledger migrations (DEPLOYMENT.md Section 7a)

---

### Module 4 — FBR Tax
Status: BUILT. Backend 10 November 2026 (Prompt 20); the `/tax` page, the Settings text fix and one backend sentence 10 November 2026 (Prompt 21).
App: apps/tax/ (+ the summary PDF in apps/invoices/: tax_pdf.py, views_tax_pdf.py, templates/invoices/reports/tax_summary.html)

**The verified-only rule.** The tax law behind every figure was checked by hand against FBR documents on 9 November 2026 and is
written down in `TAX_LAW.md` (repo root) and, as data, in `apps/tax/law.py` (the only file that holds a rate, a band, a date, a
source or a fact sentence; a law change is a one-file edit plus `TAX_LAW.md` and a new `LAST_VERIFIED`). Anything marked UNKNOWN
there is never computed, and nothing in this module is "improved" with tax rules from memory. Every sentence says "estimate"
where it is one, never tells a person what they owe or what to choose, and says "ask a tax advisor" for the topics below.

**The one fact that matters most.** When money from a client abroad reaches a Pakistani bank, the bank takes income tax under
section 154A: 0.25% for an IT exporter registered with and certified by PSEB, 1% for everyone else (tax years 2024 to 2029). If
the person files a return this is a FINAL tax: a percentage of the gross receipts with no expense deduction. LanceraOS knows every
payment, so it estimates what the banks took, month by month.

What is built (all `IsAuthenticated`, function views, 240 requests/hour/user per JSON endpoint in separate buckets, the PDF in the
30/hour bucket shared with the two report PDFs, `Cache-Control: no-store` everywhere):
- GET /api/tax/overview/?tax_year=2026|2027 (default: the current tax year; from 1 July 2027 until `law.py` is updated the newest
  supported year with `stale_law: true`): for one tax year (1 July to 30 June, named for the year it ends in), money received from
  abroad in PKR (every payment in a currency other than PKR is treated as export money; a PKR payment is a local payment with no
  bank estimate), the rate (0.25% only when a validated PSEB NUMBER is saved, i.e. `pseb_hash`; the self-declared `pseb_registered`
  checkbox is never the basis), the estimated tax the banks took (each payment's tax is rounded half-up on its own and every total is
  the sum), month by month, the local receipts, the return due date, a short checklist, what is not covered, and plain-word notes.
- GET /api/tax/law/: the sourced facts behind the numbers (id, title, text, confidence, sources) for a "How this works" card.
- POST /api/tax/calculator/ {taxable_income, tax_year?}: normal slab tax for non-salaried individuals, band by band, plus the 10%
  surcharge above Rs 10,000,000 (tax year 2027). For tax year 2026 the surcharge rate is not verified, so an income above Rs 10,000,000
  is refused with a 400, not guessed. Pure arithmetic, nothing stored or logged.
- GET /api/tax/summary/pdf/?tax_year=&include_ntn=: a one-page "Tax Summary (estimate)" for an accountant. The NTN is printed only when
  asked for and saved; no CNIC; no signature line and no declaration; writes the audit event `tax_summary_generated`.

What is deliberately NOT built, and why: an SRO 586(I)/2022 "complete exemption" checker (no source for that notification as an IT
export exemption was found, and current law is a reduced final tax, not an exemption; the number is never cited); slab tax after
deducting expenses (a final tax is a percentage of gross receipts); a quarterly advance-tax schedule or reminders (no source says
instalments apply to income the bank already taxed); the opt-out comparison, section 65F, salaried slabs, sales tax; tax actually paid
as a stored table, bank-certificate upload; Celery tasks, notifications, Pro gating, Urdu, CSV export; AI tax answers (the old plan to
inject FBR text into AI prompts is a future idea, to be reconsidered only after the law check above exists for the text to inject).
Topics where the module says "ask a tax advisor": choosing not to be taxed this way for a year, what that does to the tax the bank
already took, the older IT-exporter tax credit, and instalments.

Known limits: only tax years 2026 and 2027; every non-PKR payment is treated as export money; today's PSEB status is applied to the
whole tax year (a certificate's validity cannot be checked); the bank's real deduction can differ; the wording of section 154A was
read from two law-text websites, not from the Ordinance, so a later amendment could be missing. **Pre-launch rule: before the Tax
pages are shown to the public, a Pakistani chartered accountant or tax lawyer reviews `TAX_LAW.md` and the wording of the facts
`final_tax`, `opt_out` and `no_expenses`** (DECISIONS.md, 09 November 2026).

**The page (BUILT 10 November 2026, Prompt 21; DECISIONS.md Q1-Q16).** `/tax` is ONE page with three views chosen by `?view=` and a row
of real links (Estimate, the default; `?view=calculator`; `?view=sources`, "How this works"; any other value is the Estimate). All three are mounted
from the first render and the inactive ones carry the `hidden` attribute, so typed calculator input and a loaded estimate survive switching views
and nothing is requested twice. The tax year (2026 or 2027, pills whose list comes from `GET /api/tax/law/`) is page state shared by the Estimate and the
Calculator; the first overview request has no `tax_year` (the server picks the current one and the page adopts it from the response). Estimate: money
received from abroad in PKR, the rate (the server's sentence says why), the estimated tax the banks took, a month table whose footer is the SERVER's totals,
local PKR receipts, the currencies received, the return date and a checklist (status always written as a word), what is not covered, the server's notes, and
the one-page summary PDF ("Show my NTN" OFF by default, disabled when none is saved). Calculator: a typed taxable income, band by band, an explicit form.
How this works: the sourced facts with their confidence words and https-only source links. **What the page never does:** compute, convert, round or
re-rank money (it tests only COUNTS), state a rate, band, date or rule of its own, reword a server sentence, colour tax red or green, offer a "use my
profit" prefill, or show a raw 400 body. Overview note 3 was reworded in Prompt 21 ("one rate, the one for your PSEB status today") because the old
wording could be read as an exchange-rate claim. Settings > Tax & PSEB no longer says "SRO 586 IT-export exemption check".

Key API endpoints:
- GET /api/tax/overview/
- GET /api/tax/law/
- POST /api/tax/calculator/
- GET /api/tax/summary/pdf/

---

### Module 5 — Financial Health Score
Status: BUILT (backend 09 November 2026, Prompt 18; the `/health` page, the radar chart and the Dashboard widget 09 November 2026, Prompt 19,
frontend only). No AI, no stored history, no caching, no notifications, no Pro gating, no Tax figure.
App: apps/health/ (no model, no migration, no environment variable; computed live on every request)

One **Health Score out of 100** across five areas, each with a plain sentence for what was measured, what is needed for a higher
score, and ranked improvement steps built from the person's own numbers. Window: `?months=` 3, 6, 12 (default) or 24.

**Windows.** Only FULL calendar months that END BEFORE the current month: with today = 2026-11-09 and 12 months the window is
2025-11-01 to 2026-10-31, and the "earlier window" is the same number of months before that. The current month is never counted (a
half-finished month always looks like a bad month). The Tax compliance area looks at the last 90 days instead, so it reacts at once.
Months before the month of the first recorded payment are dropped from every income measure ("effective months"), so someone who
started tracking 4 months ago is not scored on 8 months of "no income".

**Not enough data is not zero.** An area with too little data is `not_enough_data`: no points, and it says what it needs. The total is
`round_half_up(100 x earned / available)` over the areas that could be scored; under 50 available points there is no score at all
(`score: null` plus a `message`). Points are whole numbers (half up) so the numbers on the page add up.

The five areas, as built (the original spec's "Savings Buffer" and "FBR awareness" could not be built honestly — see DECISIONS.md):
1. Income consistency (25) - how far monthly income swings around its average: population standard deviation / mean over the effective
   months (zero months included); 15% or less is full marks, 100% or more is zero. Needs 3 effective months.
2. **Profit margin** (20) - was "Savings Buffer". LanceraOS has no balances, savings or personal spending, so a cushion cannot be measured;
   what can be is the share of income left after the business expenses recorded: 60% or more is full marks, 0% or less is zero. Not scored
   with no income, and NOT scored with no converted expense (no expenses recorded would give a fake perfect margin).
3. Tax compliance (20) - four checks: NTN saved 8, a saved PSEB registration number 4, a payment in the last 90 days 4, an expense in the last 90
   days 4. "FBR awareness" is dropped (LanceraOS does not know whether a return was filed; the Tax module may add a "return filed" check).
   Always scored. It reads only WHETHER an NTN and a PSEB number are saved (`pseb_hash`, the same fact the Tax page uses for its rate; the self-declared `pseb_registered` checkbox does not score, Prompt 27), never a digit of either.
4. Income growth (20) - the average month of the window against the average month of the earlier window: a fall of 30% is zero, flat is
   half marks, +30% is full marks. Needs 3 effective months in the earlier window and a non-zero earlier average.
5. Client diversity (15) - the biggest NAMED payer's share of named income, grouped by the "Received from" name (normalised: case,
   whitespace, Unicode compatibility): 30% or less is full marks, 80% or more is zero. Not scored when under 70% of income has a name.

Grades from the displayed total: 80+ Excellent, 60-79 Good, 40-59 Fair, below 40 Poor.

**Tips are computed, never guessed.** Every improvement is a counterfactual: the SAME scoring runs on a modified copy of the facts and the
gain is the change in the DISPLAYED total; a step worth under 1 point is dropped; ranked by gain, then area order; steps that only ask for
data to be recorded have no gain and come last; at most 5 on the page. All sentences are templates over the person's numbers (English,
whole currency units, no AI), so the Dashboard widget and the Health page cannot disagree. See `apps/health/copy.py`.

Key API endpoints (BUILT; both `IsAuthenticated`, 240 reads/hour/user in separate buckets, `Cache-Control: no-store` on every response):
- GET /api/health/score/?months=3|6|12|24 -> {currency, months, window, score, grade, grade_label, available_points, earned_points, partial,
  message, dimensions[5] (key, label, max_points, status, reason, points, percent, about, measure, needed, steps, details), tips, notes, counts}
- GET /api/health/mini/ -> {currency, months: 12, score, grade, grade_label, partial, message, top_tip} (the same service code as the page)
- (GET /api/health/ is, and stays, the platform probe in core/health.py.)

Known limits (stated, not hidden): PSEB can never be earned by someone whose work is not IT; payers are grouped by free text, so
"Acme Inc" and "Acme, Inc." are two payers and a marketplace entered as the payer counts as one client; exchange-rate moves between
payment dates add noise to the swing; unrecorded expenses make the margin look better than it is; the score is a guide and not advice,
and it cannot be compared across people.

**The page and the widget (BUILT 09 November 2026, Prompt 19, frontend only; DECISIONS.md Q1-Q16).** `/health` (the sidebar's "Health Score"):
four window pills (3, 6, 12 or 24 months, default 12, page state not URL state), the big score with the grade word (the grade is the one
judgement that may use status colours; the word is always written; area bars stay neutral), a Recharts radar of the five areas (shown only
when at least three areas are scored; an unscored area is drawn at the centre, labelled "not scored" and explained under the chart, never
as a zero), "Where to start" (the server's ranked steps, in the server's order), one card per area (what was measured, what is needed, the
extra steps not already in "Where to start", and a fold-out "How this is scored"), a fixed row of links to Payments / Expenses / Tax & PSEB,
and the server's notes. EVERY number and sentence is the server's; the page only formats and arranges (a score is never recomputed or
rescaled in JavaScript). No score (under 50 points measurable) is "No score yet" plus the server's message, never a 0. The Dashboard's
"Financial health" widget (top right, above Needs attention) shows the 12-month score, the grade word and the single best next step, and
owns its own request like the Insights card, so neither it nor the rest of the Dashboard can hide the other. Not built: score history,
comparisons, sharing, a PDF, notifications, AI text, Urdu, per-step deep links, a "dismiss this step" action.

---

### Module 6 — Proposals
Status: COMPLETE (04 November 2026). Backend (02 November): part 1 (data model, CRUD, the code-computed
quality score, AI generation) and part 2 (send, public client page, accept/decline, withdraw, duplicate,
convert to a draft invoice, audit trail, notifications and emails, proposal numbers). Frontend part A
(03 November): list, create (AI or blank), draft editor with autosave, score and tips. Frontend part B
(04 November): the Send dialog, the client's public page at `/proposal/:token`, withdraw, convert to
invoice, the activity timeline, the client's answer, the client link card and an in-app Preview — see
"Frontend part B" below. Before enabling Proposals for real clients, run DEPLOYMENT.md Section 8's
"Proposals release" notes and smoke tests 12-16 against the real deployment; Vercel's response headers
for `/proposal/*` and real email delivery have not been exercised.
App: apps/proposals/

Manual proposal creation (built):
Scope sections (max 10), line items with pricing (max 50), payment terms, validity date. The client
is OPTIONAL: link a saved client (details are snapshotted into client_name/email/company, again on
change) or type inline details, or neither while it is a draft (sending by email needs a valid
client email; sending as a link needs neither). Money arithmetic mirrors Invoice.recalculate_totals() exactly, pinned by a drift test, so
the conversion to an invoice is lossless. Only drafts can be edited, regenerated or deleted (403 otherwise).
All text fields are PLAIN TEXT, displayed escaped, never HTML.

AI proposal generation (built):
Freelancer pastes a job description (50-6000 chars). core.ai.run_ai_task (feature
'proposal_generate', GROQ_MODEL_QUALITY, reasoning_effort 'medium', no response_format, falling back
to GROQ_MODEL_FAST only on rate_limited/model_unavailable) returns a DELIMITED PLAIN-TEXT reply, not
JSON (TITLE: line, ===PROPOSAL===, the text, ===TIPS=== with bulleted tips, ===END===; parsed by
services.parse_proposal_reply — 2 of 9 live JSON replies had failed to parse): proposal text, 2-4
job-specific tips, a title. Proposal.ai_model records the model that actually wrote the text.
Three tones: Professional, Friendly, Technical.
SYNCHRONOUS (no Celery); the model is called outside any transaction, the draft is saved in one
atomic block, and only then returned. A failed generation creates/changes nothing.
CHECKED AT RUNTIME (05 December 2026, DECISIONS.md). "Measured = shipped": apps/proposals/guard.py (pure, standard
library only) holds the rules plain_text, no_money_time, no_invented_experience (judged only without experience notes),
no_unlisted_tools (a tool is "listed" only when one of its spellings stands as a WHOLE WORD in the job post, notes or profile,
case-insensitive; since 06 December 2026 "excellent" no longer permits "Excel") and no_new_links; services.generate_with_facts and the evaluation harness call the same functions.
Every check must run in linear time (it runs on each read of an AI draft; test_guard.py sweeps hostile input).
no_new_links has two classes of source: a web address with a scheme or "www.", a domain with a path, an email address and
a phone-like number (starts with "+" or "0", nine digits or more, compared by the last nine) must be in the freelancer's
OWN text (experience notes or profile facts); a bare domain ("Booking.com") may also come from the job post. Addresses
are compared whole. All five rules judge the proposal text; the model's TITLE gets plain_text and no_new_links only, and
one that breaks either is dropped (no retry, no warning; the existing title fallbacks apply; the user's own title is
never checked). Tips are not checked. A reply that breaks a rule is asked for ONCE more (same messages
plus one fixed line per broken rule, nothing from the first reply; same model, or the fast model if the first call fell
back), only if no more than 25 s have passed, inside a 60 s deadline; the reply with fewer broken rules is used, a tie
keeps the first, and a failing retry or guard never fails the generation. The retry is a second run_ai_task call: it
counts again toward AI_RATE_LIMIT_PER_HOUR and writes its own AiCallLog row. generate_with_facts takes
allow_retry=True; only the evaluation passes False, when its --session-cap has no room for a retry. The proposal detail has `ai_warnings`
([{rule, message, detail}]), computed on every read and never stored, non-empty only for an AI-written draft; it can also
fire on words the user typed. The draft editor and the send dialog show `ai_warnings` (see "The AI pieces on the pages" below).
The AI writes TEXT ONLY: never prices, rates, line items, dates or durations, never invented
experience, and never tools the freelancer did not mention. Only display_name, business_name,
profession and the user's own my_experience reach the model (allowlist in prompts.py).
Quality score (1-10) is computed by CODE, not the model (apps/proposals/scoring.py): 7 deterministic,
explainable checks. This REVERSES this section's earlier "the AI returns a quality score".

Rewrite suggestion and follow-up message (BUILT: backend 05 December 2026, Prompt AI-1B; pages Prompts AI-1D to AI-1F):
Both live in apps/proposals/polish.py (builders `refine_with_source` / `follow_up_with_facts`, the ones the evaluation
will call), are checked by the pure apps/proposals/polish_guard.py (finalised 06 December 2026, BEFORE the live evaluation is
pre-registered: the rewrite has a `no_new_claims` rule for experience, results and guarantee claims absent from the source text,
and the follow-up guard takes the project title as the freelancer's own text, so a number or a word of it is not a violation where
the message repeats the title's own wording (`polish_guard.without_title_wording`; "the discount engine" for the title "Discount
engine" passes, "I could offer a discount" does not; a currency symbol is never excused) and a link-like token in it passes
`no_new_links` (changed 06 December 2026, Prompt AI-1B.2), and its pressure list also covers expire,
expiring, expired, deadlines, don't miss, too late, miss out, now or never and limited offer), retry once through core/ai_guarded.run_guarded and
return what is still broken as `warnings`. Neither writes to a proposal and neither sends anything; the only row is
core.AiCallLog. Each has its own switch (`PROPOSAL_REFINE_AI_ENABLED`, `PROPOSAL_FOLLOWUP_AI_ENABLED`; the global
`AI_ENABLED` overrides both). **The follow-up is ON by default (11 December 2026, Prompt AI-1G); the rewrite is OFF.** Day 3,
the pre-registered evaluation of version 2: the follow-up passed every rule; the rewrite passed the automatic ones and failed the
manual read (4 of 10), so it stays off (AI_EVALUATION.md section 13c). Day 1 (version 1) did not pass the
manual read, so the prompts are at VERSION 2 (07 December 2026, Prompt AI-1H; measured on Day 3): each surface has its own
tone texts that describe the voice only (never `TONE_GUIDANCE`, which is generation's), and the rewrite has one more hard
rule, `keeps_language` (the share of common English function words may move by at most 25 points; 17 until a dated
amendment made before any version-2 call). It sees only a change to or from English: Roman Urdu into Urdu script or the
reverse passes, and text without spaces is mostly not judged. A test text that is about half English and half Roman Urdu,
translated ENTIRELY into English, moves 24.2 points and passes at 25 (17 would have caught it); a text mostly Roman Urdu with
a little English (Day 1's r06) is caught, its four translated rewrites moving 35.4 to 43.1 points. Of the first reply and the
retry, these two features keep the one with fewer HARD violations (polish_guard's `*_HARD_RULES`), then fewer in all; generation passes no hard rules. Every
evaluation row records `prompt_version`, and rows of different surfaces, models or versions are never counted together
(`--rescore` takes several results files of one surface, model and version). The Day 3 rules and their amendments are in
AI_EVALUATION.md section 13c.
The decision rules of that evaluation are AI_EVALUATION.md section 13b, committed BEFORE its first live request (06 December 2026,
Prompt AI-1C.1), with the harness (`python manage.py evaluate_proposal_polish_ai --surface refine|follow_up`, dry run unless `--yes`,
`apps/proposals/evaluation/polish_*.py`). STANDARD: a live evaluation's decision rules are committed before its first live request,
and the harness calls the production functions themselves; a rule found unworkable is noted, never rewritten.
A switched-off feature answers 200 with `reason: "ai_off"` and makes no model call (the Help convention).
The proposal detail has `ai_actions` ({refine, follow_up}), computed on read by the same functions the endpoints check.
- POST /api/proposals/{id}/refine-ai/ {action: shorter|clearer|professional|friendly|technical, text: 120-8000 chars}
  (draft only, 403 otherwise) -> {text, words_before, words_after, warnings, model}. The text is the one in the REQUEST:
  the editor autosaves, so the server never overwrites the stored body. 30 model calls/hour/user.
- POST /api/proposals/{id}/follow-up-ai/ {tone?, angle?: check_in|questions|close_loop} (sent or viewed, not expired,
  at least 2 days since sending; else 409 with reason not_sent | not_awaiting_response | expired | too_early)
  -> {subject, message, days_since_sent, angle, tone, warnings, model}. The model is told ONLY the title, the days, the
  tone and the angle; it writes {CLIENT_NAME} and {MY_NAME} and code puts the names in after the checks. The subject is
  built by code. The default angle follows the days (2-4 check_in, 5-9 questions, 10+ close_loop). 15 calls/hour/user.

The AI pieces on the pages (frontend only):
- `ai_warnings`: `ProposalAiWarnings.jsx` in the draft editor (the rewrite panel and the follow-up card reuse it for their own
  warnings). The send dialog does not use that component: `preflightSend` (proposalLifecycle.js) lists each warning's message
  under "Worth a look", and none blocks sending.
- Rewrite: `ProposalRewritePanel.jsx` + `useRewriteSuggestion.js` (draft editor). Follow-up: `ProposalFollowUpCard.jsx` +
  `useFollowUpMessage.js` (sent page). Both hooks share `aiSuggestionRequest.js`.
- Each renders nothing unless the detail's `ai_actions.refine` / `ai_actions.follow_up` is true, so each is dark while its own
  flag is off (by default: the rewrite is dark, the follow-up shows). If the follow-up request answers "switched off" while a
  message is on screen, the card keeps the message and the person's edit and shows the notice above them.
- Neither feature stores any text or sends anything to a client. Accepting a rewrite is an ordinary body edit: it does not set `ai_generated`, and
  no diff is shown (owner decisions, recorded in `claude/AI_ROADMAP.md`, which is not in this repository).
- `frontend/src/test-fixtures/proposals/ai_polish_contract.json` is pinned on both sides: `apps/proposals/tests/test_refine_contract.py`,
  and `ProposalRewritePanel.test.jsx` with `ProposalFollowUpCard.test.jsx`.
- Overdue reminder draft (Invoices, not Proposals; 13 December 2026): `InvoiceReminderDraft.jsx` (owns the request; in
  `InvoiceDetailPanel.jsx`'s Details tab, hidden rather than unmounted on the other tabs) + `ReminderDraftCard.jsx` +
  `useReminderDraft.js`. Copy-only. ON by default; renders nothing unless `ai_actions.reminder_draft` is true on the invoice
  detail. A draft made before the unpaid amount or due date changed says so and cannot be copied with the buttons (`basedOn`,
  compared in the card, never sent); it is dismissed when the invoice stops being eligible.
- `AiMessageCard.jsx` is the body the follow-up and reminder cards share (message box, copy, the "you changed this" questions,
  warnings, focus). Change it there, never in one card.

Key API endpoints — built (part 1):
- GET/POST /api/proposals/ (paginated like invoice_list; ?status= ?search=; POST = manual create)
- GET/PUT/DELETE /api/proposals/{id}/ (PUT and DELETE: draft only; detail includes `quality` and `ai_warnings`, never view_token).
  Rate limits per user per hour: PUT 600 (`UPDATES_PER_HOUR` — the editor autosaves, raised from 30 on
  03 November 2026), every other mutation (create, delete, duplicate, withdraw, convert) 30
  (`MUTATIONS_PER_HOUR`), send 10 (`SENDS_PER_HOUR`)
- POST /api/proposals/generate-ai/ (creates a NEW draft; deviation from the original spec, which listed
  only the {id} form: there is no id before the first generation and a failure must leave no empty draft)
- POST /api/proposals/{id}/generate-ai/ (regenerates a draft; a non-empty body needs "confirm_overwrite": true)

Part 2 (built, backend only):

Send: POST /api/proposals/{id}/send/ with {"method": "email"|"link", "confirm": true} moves a draft
to `sent`. By email goes through core.email.send_client_facing_email (the user's verified custom SMTP
when configured, else Resend, with fallback; reply_to = the freelancer); as a link, nothing is sent and
the freelancer pastes `public_url` (FRONTEND_URL/proposal/<view_token>) into WhatsApp, Upwork, etc.
Needs body, a valid-until date that is today or later, and (email only) a valid client email.
The row lock is held while the email is sent (a double click cannot email the client twice), status
changes only if the email succeeded (502 otherwise, the draft untouched, no number consumed), and the
number PRO-YYYY-NNNN (sequential per user per year, under the User-row lock) is assigned after the email
and is not in it. 10 sends/hour per user. Lock order is proposal row -> user row.

Public client page (apps/proposals/views_public.py, no login): GET /api/proposals/public/{view_token}/
and POST .../respond/ {"decision": "accept"|"decline", "message": optional, <= 1000 chars}. Rules: no
authentication classes (a stale freelancer cookie cannot 401 it); an unknown/over-long token and a draft
return the identical 404; an ALLOWLIST payload (PublicProposalSerializer, never exclude — no job_description,
my_experience, ai_tips, client_email, IP, ids, token, ...); `Cache-Control: no-store` on every response;
GET 120/hour and respond 10/hour per IP (explicit cache counters, DRF's AnonRateThrottle switched off on these
views); the owner opening their own link sees `preview: true`, changes nothing and cannot answer (403) —
apps.clients.portal.is_freelancer_previewing_portal could not be reused, see DECISIONS.md. The first non-owner
view flips sent -> viewed with one conditional UPDATE (race-free, one audit row). Answering takes a row lock and
checks, in order: owner 403 -> withdrawn 409 -> already answered 409 -> expired 409 -> apply; the client's
validated IP and browser string are stored only with the answer, never returned by any API. A withdrawn proposal
shows only its state.

Withdraw: POST /api/proposals/{id}/withdraw/ {"confirm": true} (sent/viewed only, even if expired; the client
is not emailed). Duplicate: POST /api/proposals/{id}/duplicate/ (any status -> a new draft without valid_until,
number, timestamps or the client's answer). Convert: POST /api/proposals/{id}/convert-to-invoice/
{"save_client": false} (accepted only; creates a DRAFT invoice with identical totals, never sent; idempotent —
a second call returns the same invoice; a linked client is used, else a one-time client or, with save_client,
an existing client matched by email or a new one).

Emails (apps/proposals/emails.py; every interpolated value HTML-escaped, subjects single-line): the proposal
to the client; "Proposal accepted" / "Proposal declined" to the freelancer. See EMAILS.md.
Audit + bell: every transition writes a core.AuditLog row regardless of any toggle (proposal_sent/_viewed/
_accepted/_declined/_withdrawn/_converted, ids and counts only); the bell row + email on an answer
(proposal_accepted_notice / proposal_declined_notice) are gated by the existing "Client Messages" toggle.
Edits, regenerate and delete remain draft-only (403 for every other status).

Key API endpoints — built (part 2):
- POST /api/proposals/{id}/send/ + /withdraw/ + /duplicate/ + /convert-to-invoice/
- GET /api/proposals/public/{view_token}/ + POST /api/proposals/public/{view_token}/respond/

Not built: a "resend" action, expiry reminders, promoting the email HTML wrapper to core/. (The React screens
for sending / the public page / withdraw / convert / the timeline are built — Frontend part B below.)

Frontend part A (built 03 November 2026 — DECISIONS.md D1-D7): ROUTED pages inside AppShell, not a
slide-in panel (a proposal is a long document): `/proposals` (list: search, status pills, 20/page like
Invoices; `?proposal=<id>` from notification/email links redirects to the editor), `/proposals/new`
(paste a job post -> Generate with AI, or Start from a blank proposal; the AI call has a 75 s client
timeout and a create call that ends with no answer says the proposal MAY have been created and links to
the list — never a plain "failed, try again"), `/proposals/:id` (draft: client, job post & AI with
regenerate-behind-a-confirm, text, scope sections, pricing with exact half-even totals, terms & validity,
the server-computed score and tips; anything not a draft renders read-only with Duplicate only).
The editor AUTOSAVES (no Save button): `useProposalAutosave` sends only changed fields, withholds invalid
or server-refused ones, never more than one PUT in flight, backs off on network errors, pauses on 429,
and the server's reply never overwrites typed text. The score is displayed exactly as returned (never
computed in JavaScript). Money arithmetic lives in `proposalHelpers.js` (BigInt, half-even, golden-tested
against the backend). (Part A shipped without Send, the public page, withdraw, convert or the timeline — part B below.)

Frontend part B (built 04 November 2026 — DECISIONS.md "Proposals frontend part B", D1-D12):
- Header actions come from ONE table, `availableActions(detail)` in `src/pages/proposalLifecycle.js`, pinned by
  tests to the HTTP status the real endpoints answer per proposal status — the UI never offers an action the
  backend refuses (draft: Send, Preview, Duplicate, Delete; sent/viewed: Copy link, Preview, Duplicate,
  Withdraw, also when expired; accepted: Create invoice / Open invoice, Copy link, Preview, Duplicate;
  declined/withdrawn: Duplicate, Copy link, Preview).
- Send (`SendProposalDialog.jsx`): flush autosave, then `autosave.readiness()` (NOT `flushNow()`, which says
  true even for a field held back as invalid), then a dialog with a pre-flight checklist that mirrors the
  backend's `_send_content_problem` (360 cases generated from the real function,
  `src/test-fixtures/proposals/`), the method (email / just create the link), and a single-flight request with
  a 45 s timeout. A lost answer is NEVER met with "try again": `classifySendFailure` separates definite
  failures (our app answered with an `error` string, including the send view's own 502) from ambiguous ones,
  and an ambiguous one is resolved by CHECKING (`GET /proposals/<id>/` at once and every 4 s for 36 s).
- The client's page (`ProposalPublic.jsx`, route `/proposal/:token`): public, shell-less, fixed light palette
  (DESIGN.md Section 10). View, then a three-step answer (choose, confirm with an optional message counted in
  code points, recorded). Its wording never claims the sender was notified or that anything is legally binding
  (the sender's bell/email depend on their own settings). It uses the bare `publicApi` instance, imports
  neither the auth store nor the shared `api`, and reads no cookie or storage.
- Withdraw (does NOT email the client), Convert to invoice ("save as client" defaults on only when no saved
  client but a name and email), the Activity timeline, the Client link card (says that opening the link signed in is a preview, and signed out or elsewhere counts as a view),
  the client's answer card, and an in-app Preview (`ProposalPreviewModal.jsx`, renders the same
  `ProposalDocument` the public page uses, no side-effecting request). The UI never offers "open the public page":
  the owner is recognised while signed in: `request_is_owner` (`apps/proposals/views_public.py`) tries the access
  cookie, then falls back to a strictly read-only look at the refresh cookie
  (`apps/users/authentication.py: identify_user_from_refresh_cookie`), so the preview survives the 15-minute
  access cookie (DECISIONS.md "Proposals close-out").
- Shared pieces: `ProposalDialog.jsx` (frame), `ProposalHeader.jsx`, `useProposalActions.js`,
  `useFocusTrap.js` (every Proposals dialog traps and restores focus), `useFlashMessage.js` (Duplicate's success
  message was silently lost before), `usePublicPageMeta.js` (noindex + no-referrer while the public page is mounted).
- Endpoints the frontend now uses (all pre-existing, no backend change): POST /api/proposals/{id}/send/ +
  /withdraw/ + /convert-to-invoice/ + /duplicate/, GET /api/proposals/{id}/ (also the send/withdraw verification
  read), GET /api/proposals/public/{view_token}/ and POST .../respond/ (public, via `publicApi`), GET /api/auth/profile/
  (the Preview's business name and logo — read-only).
- Tests: frontend 1037 of 1038 passing (221 new; the 1 failure is the pre-existing `SecuritySection.test.jsx`);
  `src/test-fixtures/proposals/` is tracked on purpose (the `*.test.*` files are gitignored).

Close-out (04 November 2026, DECISIONS.md "Proposals close-out"): owner recognition via the refresh cookie (see above),
the AI evaluation harness (`python manage.py evaluate_proposal_ai`, a dry run without `--yes`; results and method in
`AI_EVALUATION.md`; re-run after any prompt or Groq-model change), the client page's recovered-answer wording and
Back-button focus, `DropdownMenu` keyboard support and focus return, " PKT" labels on freelancer-side timestamps, and
`export_proposal_send_cases` for the send pre-flight fixture. Module 6 is ready to deploy; run DEPLOYMENT.md Section 8's
items 12-16 (and the new 13a/13b) against the real deployment.

---

### Module 7 — Contracts
Status: BUILT, backend (10 November 2026, Prompt 22) and pages (10 November 2026, Prompt 23). No AI, no Pro gating, no new environment variable, no
new service. One migration, `contracts.0001_initial`. Not announced publicly until a Pakistani lawyer has read `CONTRACTS_LAW.md`, the clause
library and the wording (`CONTRACTS_LAW.md`, "Before public launch", which now also lists the sentences on the screens).
App: apps/contracts/ (+ the PDF in apps/invoices/: contract_pdf.py, views_contract_pdf.py, templates/invoices/contracts/)

A freelancer picks one of five templates (Web Development, Design, Consulting, Content Writing, Custom), optionally starting from an
ACCEPTED proposal (title, client, currency, fee, payment terms; the proposal's scope sections fill the first `[[...]]` of the first section).
The contract is a list of numbered sections plus "Key terms" (fee, currency, payment terms, start, end, sign-by) that come from FIELDS, never
from text inside a clause. The templates are data (`apps/contracts/clauses.py`), not HTML, and have no variables; text the freelancer still
has to write is wrapped in `[[double square brackets]]` and sending is refused while any is left. A test pins a fingerprint of the whole
library, so a text change forces a deliberate `CLAUSE_LIBRARY_VERSION` bump. The clause texts are unreviewed starting points.

Lifecycle: `draft -> sent -> viewed -> signed | declined`, and `sent/viewed -> withdrawn`. `expired` is not a status (computed on read from
the sign-by date). Only a draft can be edited or deleted. A signed contract is final.

Sending: the freelancer signs by typing their full name; the server freezes the parties (names only) and computes a SHA-256 fingerprint of
the exact text, assigns `CON-YYYY-NNNN` (per user per year, after the email succeeded, under the User-row lock) and stores the freelancer's
typed name, time, IP and browser. By email goes through `send_client_facing_email` (the freelancer's custom SMTP when set); "link" sends
nothing. A failed email leaves the draft untouched and consumes no number.

Client: a private link (`{FRONTEND_URL}/contract/<token>`, no login, NO PIN: the old "PIN portal auth" wording was removed because it no
longer exists). The client reads it and either signs by typing their name and ticking a box, or declines with an optional reason. Signing
recomputes the fingerprint from the stored row first; a mismatch is a 409 and nothing is signed. Evidence stored with the signature: the
typed name, the time, the IP address (validated, else NULL), the browser string and the fingerprint. A plain view stores only the time of
the first view. The honest limit: anyone who holds the link can sign; nothing here claims the signer's identity was verified.

Public payload: an allowlist (explicit serializers). It shows the frozen parties as NAMES ONLY; no email address of either side, no ids, no
token, no IP, no browser string. The owner opening their own link sees `preview: true` and can neither sign nor decline.

PDF (rendered on demand, never stored): the owner's, any status (`GET /api/contracts/<id>/pdf/`, sharing the 30 per hour report-PDF bucket)
and the client's, once signed (`GET /api/contracts/public/<token>/pdf/`, 20 per hour per IP). It prints names, Pakistan times, the Key terms,
the sections, both typed signatures and the fingerprint; no IP address, no browser string, nothing about legal validity.

Notifications: an audit row for every state change (`contract_created/_deleted/_sent/_viewed/_withdrawn/_signed/_declined`, ids, numbers,
method, hashes and counts, never contract text or a typed name), written regardless of any toggle. The bell row (`contract_signed_notice` /
`contract_declined_notice`) and the "declined" email follow the "Client Messages" toggle. The signed copies (PDF attached) go to the client
and, when the toggle is on, to the freelancer, from the Celery task `apps.contracts.tasks.send_signed_copies`, never inside the client's
request; `signed_copies_sent_at` makes it idempotent. The worker service must be redeployed with the web service.

Key API endpoints (all `Cache-Control: no-store`):
- GET /api/contracts/templates/ (the five templates and the library version)
- GET/POST /api/contracts/ (list with ?status= ?search=; POST creates a draft from `template_key`, optionally `proposal`, `client`, `invoice`)
- GET/PATCH/DELETE /api/contracts/{id}/ (PATCH and DELETE: draft only, 403 otherwise; the detail carries `signature_record` once signed/declined)
- POST /api/contracts/{id}/send/ ({method, confirm, signer_name}) + /withdraw/ + /duplicate/
- GET /api/contracts/{id}/pdf/ (apps.invoices)
- GET /api/contracts/public/{token}/ + POST .../sign/ ({signer_name, agree: true}) + POST .../decline/ ({reason}) + GET .../pdf/ (signed only)

Not built (do not stub): an email code or any identity check beyond the emailed link; reminders for unsigned
contracts; amending or terminating a signed contract; more than one signer per side; a drawn or uploaded signature; AI-written contracts;
contract line items; Pro gating; client-portal integration; Dashboard or Health Score changes; stored PDFs; Urdu; e-stamping.

**The pages (BUILT 10 November 2026, Prompt 23; DECISIONS.md "Contracts: the pages (Prompt 23)", F1-F15).**
- Owner pages inside AppShell: `/contracts` (status pills, search, the amber Expired badge, `?contract=<uuid>` from the bell/email is redirected BEFORE any
  request and a junk value is dropped), `/contracts/new` (five templates as a radiogroup; optional client; `?proposal=<uuid>` from the Proposals page's new
  "Create contract" action), `/contracts/:id` (a draft: autosaving editor with an accordion sections editor, a blanks list, key terms, Preview, the Send dialog;
  anything else: the sent page with the client link, timeline, signature record and contract text). A non-UUID id is a not-found page with no request.
- The Send dialog's checklist is the SERVER's: `GET /api/contracts/<id>/send-check/?method=email|link` runs the same function the real send runs
  (`services.send_checks`; `send_problem` is its first failing sentence), so the two can never disagree. The signer's name is never prefilled. A lost answer is
  settled by READING the contract and recognising the freelancer's own signature, never by sending again.
- The client's page `/contract/:token` is public and shell-less. It imports only `publicApi`; every answer is one request (a ref lock, tested with two
  presses in the same tick); an unknown outcome is settled by reading the contract (signed with the same name = the person's own, anything else = "answered
  differently", still open = "we couldn't record it", the read failing too = locked until reload). `agree` is the boolean `true`. Vercel adds noindex and
  no-referrer headers for `/contract/*` (never `/contracts*`).
- Backend follow-ups: the owner PATCH limit is 600/hour (`UPDATES_PER_HOUR`; autosave sends one about every 1.5 s) while every other mutation stays at 60;
  the PDF's record box prints the signing sentence that is true for the status (both signed / the freelancer signed); EMAILS.md documents the four emails.
- Fixtures: `python manage.py export_contract_fixtures --out frontend/src/test-fixtures/contracts` regenerates them from the real endpoints (DEBUG only).

---

### Module 8 — Subscriptions
Status: [updated as built]
App: apps/subscriptions/

Plans:
- Free: 5 invoices/month, 3 clients, manual payments only,
  no AI features, no CSV import
- Pro ($5/month): unlimited everything, all AI features,
  CSV import, health score, exchange rate alerts

Enforcement: every endpoint that creates invoices, clients, or
payments checks subscription tier before proceeding. Returns 403
with upgrade prompt if free tier limit reached.

Key API endpoints:
- GET /api/subscriptions/status/
- GET /api/subscriptions/plans/
- POST /api/subscriptions/upgrade/

---

### Module 9 — Dashboard
Status: BUILT (04 November 2026); AI Insights card added 06 November 2026 (Prompt 09, below); Financial health widget added
09 November 2026 (Prompt 19: the 12-month score, grade word and best next step, with its own request to GET /api/health/mini/, placed
top right above Needs attention). **Redesigned 26 December 2026 (Prompt DASH-1, frontend only, same data and endpoints, owner's four
reasons: too many cards, boring, chart too big, hard to see what to do next):** eleven surfaces became six (key figures as ONE strip,
Needs your attention as the hero, Financial health, a compact chart, Insights, Recent activity and Upcoming recurring invoices) plus
a closed "Exchange rates" row. **Laid out as two independent stacked columns (Prompt FIX-1, 26 December 2026; a grid of rows left blank
space under the shorter cards):** the key figures across the top, then main (Needs your attention, chart, Recent activity) beside side
(Financial health, Insights, Upcoming recurring invoices); one column at 1199px and below, in the order figures, attention, health,
Insights, chart, upcoming, recent, rates. Needs your attention shows five rows in all and keeps the true counts. The header has
a code-computed headline sentence and three quick actions. See DESIGN.md "Dashboard layout" and DECISIONS.md, 26 December 2026.
**Sign-in, sign-out and logo routes (FIX-1):** a finished onboarding and every sign-in land on `/dashboard`; the logos in AppShell lead
to `/dashboard`; the logo on every `AuthLayout` page leads to `/` (a signed-in person is sent on to `/dashboard`); an EXPLICIT sign-out
(`authStore.logout`, awaited, raises `signingOut`) ends on `/`, saves no `from` and no `redirectTo`, while an EXPIRED session still goes
to `/login` and returns to the page. The client portal and the public invoice, proposal and contract pages are not part of this.
App: apps/dashboard/ — a thin app: `services.py` (one builder per section), `views.py`, `urls.py`; no models, no
migration. (This section used to say "not a separate app"; superseded — the aggregation needs its own URLs and tests, and
putting it in apps/invoices would make Invoices import Proposals and Clients. DECISIONS.md, 04 November 2026.)

Dependency direction: the dashboard sits at the TOP of the tree. It may import models and shared helpers from any app
(`apps.invoices.kpis`, `core.*`); no other app may import `apps.dashboard`; it never imports another app's `views*`
modules. `apps/dashboard/tests/test_import_direction.py` enforces both with the AST.

One aggregate endpoint, `GET /api/dashboard/summary/` (IsAuthenticated, 240 reads/hour/user, `Cache-Control: no-store`).
Each section is built by its own function; an unexpected exception in one is logged and that section becomes
`{"available": false}` while the others still return (status 200). Sections: `kpis`, `income_trend`, `needs_attention`,
`upcoming_recurring`, `recent_activity`, `exchange_rates`. Measured cost: 45 queries per request, identical with 1 and
with 25 rows of every kind (a test pins that they do not grow).

No second copy of any rule: Outstanding and Overdue come from `apps/invoices/kpis.py` — the functions `invoice_summary`
calls. Trap avoided on purpose: the Invoices page's default `period=this_month` scopes Outstanding/Overdue to invoices
ISSUED in that window; the Dashboard's Outstanding is everything outstanding today (no window). Since 15 December 2026
(Prompt PAY-1) "Paid this month", the six-month income chart and the two money Insights facts (`month_vs_previous`,
`client_concentration`) read the income ledger, `apps/payments/ledger.py` (`monthly_received`, `income_rows_with_ids`,
and `rollup.change_pct` for the month-over-month percentage): every payment counts, linked to an invoice or not, so the
card equals the Payments page's "This month". The chart is `monthly_received()` for six months, so its last bar equals
"Paid this month" by construction (a test pins it). The Invoices page's "Collected" and Invoice analytics stay invoice-based
(`kpis.collected_amount`), so "Collected" can be lower than "Paid this month".

Widgets built: time-aware greeting (the one thing that uses the device clock: 05:00-11:59 morning, 12:00-16:59 afternoon,
otherwise evening), a headline sentence computed by code (overdue amount and count; else what is waiting; else "You're all caught up."; a figure with
unconverted amounts quotes the COUNT only) and three quick actions (New invoice, Record payment, New proposal; `?new=1` on /invoices and /payments opens
their add dialog); one key-figures strip with 4 cells (Outstanding, Overdue, Paid this month with an arrow + percent only when there is a previous
month, Active clients); compact 6-month income bar chart (latest month in the accent); Needs your attention (overdue invoices, unread client messages,
proposals awaiting an answer — five rows in all, true counts, "View all" on a group that lost rows, a count badge and an accent edge); Upcoming recurring
invoices (next 7 days, at most 3 rows) and Recent activity (last 14 days, at most 5 rows, built from the domain tables, not core.AuditLog), two cards; Exchange rates (USD/EUR/GBP to PKR, a
DAILY snapshot labelled "Daily rate · updated <date>", never "live"; a closed `<details>` row at the bottom). Times are naive Pakistan time shown as written with a
PKT label; there are no relative times. Signed-in home: `/` and `PublicRoute` send a signed-in person to `/dashboard` (since 12 December 2026 `/` shows a signed-out
visitor the public landing page instead, DESIGN.md Section 15).

Currency convention: the user's `default_currency`. Invoice figures (Outstanding, Overdue) use the invoice's frozen rate into USD
and TODAY's rate out; the ledger figures (Paid this month, the chart, the money Insights facts) convert each payment with the
snapshot saved when it was recorded, so a past bar does not move with today's rate. Anything that cannot be honestly converted is counted in `unconverted_count`, never
guessed and never dropped silently. Known gaps, stated: refunds are not netted from "Paid this month" (a refund has no
per-transaction date), AI insights ON by default with the quality model (see the Insights card below).

**Insights card (06 November 2026, Prompt 09).** Up to three short observations + suggestions. THE RULE: code calculates, the AI
only words it. Code picks up to three facts (priority: `month_vs_previous`, `client_concentration`, `days_to_pay`,
`proposal_acceptance`; each with a minimum-sample rule) and computes every number; the model receives only the fact sentences
(no names, emails, invoice/proposal numbers, titles, user or business name — a privacy test pins it) and writes one observation and
one suggestion per fact; code then checks the text (per-fact number guard incl. spelled numbers, direction check, banned words) and
replaces a rejected fact's text with fixed sentences from the same fact. `source` is `ai`, `mixed` or `template`. Cached in Redis per
user, valid only while the facts' fingerprint (prompt version + currency + every statement) is unchanged: 24 h with any AI text, 15
min template-only. Model: since 15 December 2026 GROQ_MODEL_QUALITY with no fallback (it was GROQ_MODEL_FAST with QUALITY as the rate-limit fallback), 6 calls/user/hour. Kill switches: the global
AI_ENABLED and DASHBOARD_INSIGHTS_AI_ENABLED, either off = no model call, no AiCallLog row. **That per-feature switch is ON by
default since 15 December 2026** (Prompt AI-4B; AI_EVALUATION.md 18b, 18c and 18d: the quality model passed the version-2 evaluation, the fast
model did not; section 14 had left version 1 off). The model is the quality model with NO fallback (`DASHBOARD_INSIGHTS_PRIMARY_MODEL=quality`,
`DASHBOARD_INSIGHTS_MODEL_FALLBACK=False`; a blank or mistyped primary value reads as `quality`). Set `DASHBOARD_INSIGHTS_AI_ENABLED=False` to
switch the model text off and the card shows the fixed sentences, EXCEPT that `get_insights` reads the cache BEFORE the flags, so a result
already cached for a user is still served until it expires (DEPLOYMENT.md 7y gives the clearing command; version 3 should read the flags first). **Version 2 (14 December 2026, Prompt AI-4A):**
prompt version 2, a pure wording guard run last by `check_insight` (statistic, period, cause, name, prediction words), the number checks now on
`core/ai_guards.py`, two settings that choose the model (`DASHBOARD_INSIGHTS_PRIMARY_MODEL`, `DASHBOARD_INSIGHTS_MODEL_FALLBACK`), and a new
evaluation harness (`apps/dashboard/evaluation/`, `evaluate_dashboard_insights --stage pilot|main|reserve --model fast|quality`); the live
command refuses to run if `prompts.py`, `insight_wording.py` or `insights.py` change. Rules and results: AI_EVALUATION.md sections 18, 18a, 18b, 18c;
the switch was turned on afterwards by Prompt AI-4B (18d). Aggregate income figures are sent to
Groq when it is on (privacy policy + Groq terms to check before public launch). The card owns its own request, is always rendered, and
shows "Written by AI from your own figures. Check them against your invoices before acting." only when `source` is `ai` or `mixed`.

Key API endpoints:
- GET /api/dashboard/summary/ (built)
- GET /api/dashboard/insights/ (built, Prompt 09)

Demo data (26 December 2026, Prompt SHOW-1): `python manage.py seed_demo_data --email <account> [--yes] [--reset]` (apps/dashboard/management/commands/, the plan as
data in apps/dashboard/demo_seed/) fills ONE existing account with a seven-month story for the showcase (9 clients, 33 invoices in every status, 5 unlinked ledger payments,
39 expenses, 6 proposals, 3 contracts). It drives the app's own endpoints (APIClient), so every invariant holds. Rails: dry run unless `--yes`; refuses an account with any
row it did not make; marks its rows (client emails at `@demo-clients.example.com`, a `core.AuditLog` registry for expenses and unlinked payments); `--reset` removes only marked
rows; Resend, SMTP, Django mail and `core.ai.call_groq` are patched to RAISE while it runs (so no email, no model request), and the three notification toggles are off for the
run and restored; dates are relative to the run date; timestamps are back-dated by `.update()` and listed; it ends with a self-check from the app's own endpoints and exits
non-zero if the story is not met. DEPLOYMENT.md 7aa has the commands and the AI flag sheet.

Tests: backend `apps/dashboard/tests/` (150: the 54 summary tests plus 96 for insights — every fact's boundaries, the guard, the
parser, orchestration/cache/switches, privacy, the endpoint, both contract tests against the tracked fixtures, the evaluation
command; `InsightTestCase` makes any live model call fail the test); frontend `Dashboard.test.jsx`, `DashboardInsightsCard.test.jsx`,
`dashboardHelpers.test.js`, `App.dashboard.test.jsx`, a Dashboard case in `AppShell.test.jsx`, and the `InvoiceKPIStrip.test.jsx`
stale-response tests.

---

### Module 10 — Help / AI Assistant
Status: BUILT: backend (11 November 2026, Prompt 24; short-query search and `answers_enabled` added in Prompt 25, same day) and the page (13 November 2026, Prompt 26, frontend only,
below). The profile menu's Help item opens it. No model, no migration, no new service. App: apps/help/ (it imports only the standard library, Django, DRF and `core.*`;
no app imports it; AST-tested).

**The idea (it changes the spec's mechanism, not its intent).** The spec said "LanceraOS documentation embedded in the system prompt". Sending the
whole library on every call (about 70,000 characters, roughly 17,000 tokens) is more than twice the free tier's per-minute allowance in ONE request, so
Help instead keeps a library of 48 short HAND-WRITTEN guides, SEARCHES it with plain code, and puts only the two or three best guides (at most 5,000
characters) in the prompt. Code finds the guides; the model only words an answer from them; code checks the words before they are shown. Search and the
guides work with AI switched off: every response of `ask` carries guides (except `off_topic`), and AI off, busy, failing or rejected is HTTP 200
`outcome: "guides_only"` with a reason, never an HTTP error.

**The guides** are Python data (`apps/help/guides/<topic>.py`, 12 topics, built only with `p / steps / note / link`, each of which validates itself at
import). A guide has a slug, title, summary, keywords, typed blocks, related slugs, `ui_labels` (the exact on-screen words it quotes, which must equal the
quoted words in its text), `sources` (the repo files it was written from) and `checked_on`. Rules (`library.problems()`): no digit anywhere in shown
text, no banned phrase (`constants.BANNED_PHRASES`: nothing about legal effect, tax conclusions, plans or prices), no markdown, links only from
`links.LINK_TARGETS`. `python manage.py check_help_library [--no-repo] [--stale]` checks them against the real frontend (labels, routes) and lists guides
whose sources changed after `checked_on`; the structural part is also a Django system check, so a bad guide fails `migrate` in the pre-deploy step.
`LIBRARY_VERSION` (a content hash) invalidates the cache by itself. A change to a screen's wording is not done until its guide is updated (STANDARDS.md).

**The answer path** (`service.answer_question`, the one function the view and the evaluation both call): redact the question (emails, web addresses, digit
runs of seven or more, long tokens; `<`, `>` and backticks removed) -> soft per-minute limit (`slow_down`) -> BM25 search over title/keywords/summary/body (plus, since Prompt 25, the TITLE RULE: when every one of the question's own terms is in a guide's title, exact stems and
no synonyms, its score is multiplied by `1 + TITLE_ALL_TERMS_BONUS x question terms / title terms`, so typing a guide's own subject word puts that guide first) ->
the GATE (the model is called only if the best guide covers at least `MIN_COVERAGE_FOR_AI` of the question's own terms and hit its title or keywords; else
`no_match` and NO model call) -> the switches (`HELP_AI_ENABLED` and the global `AI_ENABLED`) -> a 24-hour Redis cache of answered results (key = hash of the
redacted question + library version + prompt version + both model ids; never the question) -> `core.ai.run_ai_task` (feature `help_assistant`,
`GROQ_MODEL_FAST` first, `GROQ_MODEL_QUALITY` as the rate-limit fallback, reasoning effort low, 1,500 tokens, 25 s) -> the parser (`STATUS: ANSWER |
NOT_COVERED | OFF_TOPIC`) -> the GUARD (`answers.check_answer`: length, markup characters, links/paths/addresses, numbers not in the guides or the question,
banned phrases, "the guides"/"according to"-style leaks, "I have created..." claims) -> typed blocks. The model's sources are intersected with the guides it
was sent; links come only from the guides, never from the model. The model receives nothing but the redacted question (and at most one earlier question,
used only for ranking) and the chosen guides: no profile, no account data. Nothing a person typed and nothing a model wrote is logged, audited or cached
(a canary test asserts it); the two audit events are `help_question` and `help_answer_rated` (ids, counts, booleans, our own vocabularies).

**Short queries and `answers_enabled` (Prompt 25, 11 November 2026).** With written answers OFF, the search box IS the product, and people type one or two words, not sentences. Measured on 47 such queries (a tune set) and 30 more never used to choose a change, the search lacked the commonest words in the app (`invoice` ranked `record-an-expense` second, `sign in` found the contract guides first, `payments` did not find `record-a-payment`, `logout` found nothing). Fixed with ONE new scoring rule (the title rule above, constant `TITLE_ALL_TERMS_BONUS` = 0.7), a few keyword changes (a keyword that is a synonym of another guide's subject word was pulling that guide in), and the removal of one synonym group; the thresholds, the prompt and the guard did not change. Three guide mistakes were fixed (`recurring-invoices` listed five of the six intervals; `not-available-yet` gave advice with no basis; the invoice form's own hint said recurring generation was not built). `GET /api/help/guides/` now carries `answers_enabled` (true only when `HELP_AI_ENABLED` and `AI_ENABLED` are both on), so the Prompt 26 page can show a question box and its "sent to an outside AI service" line only when written answers are really on. Follow-up questions (`previous_question`) are unchanged and the page will not use them. No model request was made. See AI_EVALUATION.md section 15c and DECISIONS.md.

**Prompt 27 (13 November 2026).** The unbuilt Skill Analyzer is gone from the product, so the guide that apologised for it (`not-available-yet`) was deleted: the library is 48 guides (`EXPECTED_GUIDE_COUNT`), `LIBRARY_VERSION` was `cfdeb924d63b` then (it is `a24c8a2a4401` since 26 December 2026, see the HELP-3 paragraph below), and the Google/Facebook wording in the account guides says Google only. Evaluation cases `t04` (tune set) was removed and live case `a10` now asks "How do I download my tax summary?" (expected `the-tax-summary-pdf`); no live run was made, so the next one must be pre-registered afresh. The search placeholder is `Search, e.g. "send an invoice"` and the ask placeholder `Ask a question` (both measured to fit at 360 px), and the topic list's guide links carry a trailing chevron.

**Endpoints** (all `IsAuthenticated`, function views, `Cache-Control: no-store`, errors `{"error": "..."}`): `GET /api/help/guides/`,
`GET /api/help/guides/<slug>/`, `GET /api/help/search/?q=`, `POST /api/help/ask/` (`{question, previous_question?}`; 120 an hour then 429; more than six a
minute is a 200 `slow_down`), `POST /api/help/rate/`. Settings: `HELP_AI_ENABLED` (default decided by the evaluation, see below; the global `AI_ENABLED`
overrides it) and `SUPPORT_EMAIL` (empty by default; the `ask` response includes `support_email` only when the outcome is not `answered` and the value looks
like an address; never invent one).

**Evaluation** (`python manage.py evaluate_help_retrieval` — no model; `python manage.py evaluate_help_assistant` — dry run unless `--yes`): AI_EVALUATION.md
section 15. Outcome: retrieval met its pre-registered rule; the live evaluation passed E1-E6 and E8 but its manual read flagged one answered text, and the one allowed prompt revision did not clear it, so the revision was reverted and **`HELP_AI_ENABLED` defaults to OFF** (Help ships as search plus the guides; the owner decides whether to turn written answers on). 46 live requests in total.

**The guide picker (BUILT 15 December 2026, Prompt HELP-2; evaluated 15 and 20 December; SWITCHED ON 20 December 2026 by the architect's decision, AI_EVALUATION.md 19c; the page 26 December 2026, Prompt HELP-3).**
`apps/help/picker.py` is a second, independent AI path with its own switch, `HELP_PICKER_ENABLED` (default **True** since 19c; an EMPTY value or `False` is off; the global
`AI_ENABLED` overrides it) and `HELP_PICKER_PRIMARY_MODEL` (`fast`, the default; ONLY the fast model was evaluated, so changing it needs a new evaluation). On an explicit Ask the
model reads a one-line index of all 48 guides (`slug | title | summary`) and the redacted question and answers with up to three guide ids, `NONE` or `OFF_TOPIC`. It never
writes a sentence a person reads: code checks every id, drops and counts an invented one, and the app shows the guides' own text; the only sentences it adds are in `copy.py`
(`PICKED`, `PICKER_NOT_COVERED`). The result outcome is `suggested` (guides, `answer: null`), `guides_only` (not covered, or the AI unavailable: the search's guides) or `off_topic`;
`GET /api/help/guides/` carries `picker_enabled`. **STANDING RULE: a change to any guide's slug, title or summary, or adding or removing a guide, changes `INDEX_VERSION`
(pinned by a test to the evaluated `46e9e9ece4de`) and means the picker evaluation must be repeated BEFORE the change ships; a body, a keyword, `ui_labels`, `sources` or
`checked_on` may change freely.** `picker_prompts.py`, `picker.py` and `picker_eval/` are frozen (fingerprint `ac9fc38ab3a3a7d4`; the live command refuses to run if they change).
Groq Zero Data Retention stays a condition of a public launch (DEPLOYMENT.md 7p). `LIBRARY_VERSION` is `a998c9f1a7a8` after the FIX-1 edit of `your-dashboard` (it was `a24c8a2a4401` after the HELP-3 guide edits); the
guides `ai-features-in-lanceraos`, `link-payments-to-invoices`, `record-a-payment-on-an-invoice` and `profit-and-loss` changed (bodies only).

**Known limits (stated, not hidden).** English only (a Roman Urdu or Urdu question mostly lands on "no match"). Search is lexical: a question that shares no
words with any guide misses (mitigated by curated keywords and synonyms). Login required for everything (a public Help for signed-out people needs a
marketing surface that does not exist). No streaming, no stored conversations, no admin screen for the ratings. A model can still say something the guard
cannot detect, which is why every answer shows its guides. On the free tier the whole key serves about four AI questions a minute, shared with Proposals and
the Dashboard. Not built: a public Help, Urdu, feedback text, an admin reader for the ratings.

**The page (BUILT 13 November 2026, Prompt 26, frontend only; DECISIONS.md H23-H31; FIND MODE added 26 December 2026, Prompt HELP-3).** `/help` and `/help/<slug>` are ONE route (`/help/:slug?`) rendering one component, so
Back from a guide returns to the typed text, the search results and (in ask mode) the answer on screen with no new request. **There are three modes, decided by `GET /api/help/guides/`
and failing closed.** **Find mode** (`picker_enabled === true`, the strict boolean; the shipped default): one box that searches as you type (free, never sent to an AI service)
AND an explicit **Ask** button (or Enter) that sends `{ question }` to the picker; the disclosure is always-visible text; the result is a "Suggested guides" card of the guides' own text
(never a written answer) with a source note and a "Were these guides helpful?" rating row, and it REPLACES the live search results until Clear or the next Ask; typing alone never calls
`/help/ask/`. With the picker and written answers both on the page is in find mode. **Ask mode** (`answers_enabled === true`, the picker off) is the old written-answer page, off and
unmaintained. Otherwise (picker off, either flag missing or not the strict boolean, a failed index) it is **search mode** (one box that searches the guides as you type;
nothing typed there is ever sent to `/help/ask/`; no Ask button, no AI disclosure, no rating row). **Ask mode** has an explicit Ask button, the "sent to an outside AI service"
line as visible text, a written answer or the server's notice (every outcome is a normal 200 answer, the page shows `notice` and never `reason` / `ai_reason`), and a rating
row only on a real answer (`POST /help/rate/` with at most three guide slugs). A result area replaces the browse area (Popular guides + Browse by topic) while it has
something to show. Nothing a person types is kept (no URL parameter, no storage, no history entry, no `previous_question`). The ask call has its own 40 s timeout (the
server's AI budget is 25 s, the shared instance times out at 15 s). Link blocks are drawn only when `to` is an in-app path and every one of the 26 link targets is
drift-tested against `App.jsx`, `Settings.jsx`' `VALID_TABS` and the Tax views. The support address shows only on a guides-only result and only when it is a plain
`local@domain.tld`. A guide is drawn only when complete and never under another guide's URL; the page scrolls its own scroll parent (AppShell's inner container) to
the top and moves focus to the heading when the slug changes.

---

## 6. Database Schema
See DATABASE.md — the 6-question framework answered for every table
that exists: 31 tables across eight apps (users 6, admin_panel 1, clients 4,
invoices 9, payments 4, proposals 2, contracts 1 and the four shared core
tables), checked against the installed models on 13 November 2026.

---

## 7. Module Build Status

| Module               | Backend | Frontend | Tests | Status      |
|----------------------|---------|----------|-------|-------------|
| Users / Auth (incl. admin panel) | Built | Built | 123 passing (`python manage.py test`, backend) | Complete |
| Invoices + Clients   | apps/clients/ + apps/invoices/ (models + CRUD/lifecycle endpoints incl. real GET .../pdf/, `finalised_at` + PDF-freeze-at-finalise, design_data schema/CRUD + AI-seed/signature tool, Step 9; payment-amount-exceeds-due validation + client duplicate-email validation, Step 9c; real `/send/` + custom-SMTP-vs-Resend routing + reminder Celery task, Step 10; combined `/finalise-and-send/` action + PDF fetch self-heal chain (re-upload+retry, then live-render fallback) + `Invoice.pdf_public_id` + a one-time backfill command, Step 10b; routing chain promoted to `core.email.send_client_facing_email` + Client Portal Authentication — magic-link entry/request-link/logout/logout-everywhere + `ClientPortalSession`, Step 11; Client Portal invoice content — list/detail/rendered-HTML-view endpoints, Sent->Viewed + InvoiceViewEvent wired to the freelancer-own-session guard for the first time, Preview-as-Client, "View Invoice Online" email link, Step 12; Comments — dual-write (freelancer/portal) + inbound email-reply webhook + real-time WebSocket delivery (dual freelancer/portal auth) + unread-after-1hr batched email, Step 13; Payment Claims — portal submission (saved-client session OR
one-time-client view_token), freelancer list/confirm/reject reusing the exact InvoicePartialPaymentSerializer
+ update_paid_status() path, both notification tiers, plus the Step 13 freelancer-preview-guard gap
closed in portal_invoice_comments, Step 14 — see DECISIONS.md for the confirmed, still-unresolved
Cloudinary account-level ACL restriction Step 10b works around; Client Acknowledgment (idempotent
portal action, Step 15), Recurring Invoice generation (Celery task + root-settings-read model +
calendar-accurate scheduling + 3-strikes failure handling, Step 16), and Escalation notification +
Formal Notice (a real, distinct, manual-only email with its own enforced disable setting, Step 17))
built | Invoices list/detail/lifecycle/timeline (AR aging report removed 16 August 2026 — see DECISIONS.md) + delayed-creation 3-stage wizard with draft-edit mode + search-driven client step (`NewInvoiceWizard.jsx`, Step 9b/9c) + design gallery/canvas editor + AI-seed upload + real Send action (Step 10) + combined Finalise & Send action with honest partial-failure handoff (Step 10b) + Preview-as-Client modal + a real Comments tab in InvoiceDetailPanel.jsx + a real Claims tab in InvoiceDetailPanel.jsx (confirm/reject, Step 14) + the standalone Client Portal frontend (`ClientPortal.jsx` list + per-invoice Messages panel + a "Report a Payment" claim form + acknowledge action, `PortalEnter.jsx` magic-link handoff, `PortalRequestLinkForm.jsx`; the invoice VIEW itself is a real React route as of 18 August 2026 — `InvoiceView.jsx` at `/invoice/:token`, superseding the earlier plain-`<a href>`-to-the-backend approach, see DECISIONS.md) + `CommentThread.jsx`/`useWebSocket.js` (shared between both sides) + an escalation banner/dismiss/Formal-Notice action + an "Edit Series" modal for a recurring root + a Formal Notice enable toggle in Settings > Business + a new `/invoices/analytics` page (Recharts, installed for real this pass) + a "Generate Statement" action + date-range modal in ClientDetailPanel.jsx, Step 12/13/14/15/16/17/18/19 built (Client CRM frontend, signature upload UI not yet); Invoices.jsx status/Overdue filtering is a real, independently-paginated server query again as of the 16 August second verification-pass reversal (only "All" stayed the 11 Aug client-side window until the 17 August List/Table restructure removed the tiered/client-side pagination system entirely — see DECISIONS.md), both list pages collapse their filter pills into a mobile dropdown ≤768px; send banner simplified to a draft/created/reminders-only rule (Step 10b, supersedes the short-lived 3-state version). 17 August 2026: both list pages rebuilt on top of the above — uniform real pagination (`Pagination.jsx`), a real filter-row overflow (`useFilterOverflow.js`), a real WHERE-clause currency filter on both lists, a real KPI period+currency strip (`InvoiceKPIStrip.jsx`) with a Collected-only month-over-month delta, and header actions relocated into AppShell's own header via a new `usePageHeaderActions.js` mechanism (see DECISIONS.md's 17 August entry). Same day, InvoiceDetailPanel redesign: Preview-as-Client removed (View Invoice opens the real portal page directly, freelancer-own-session guard untouched and re-verified), header/tabs/reminders-banner-vs-toggle/action-footer all rebuilt, a new Send Reminder N + Resend Invoice + Change Due Date, a unified Add Payment two-path popup, a real 3-region flex layout so the Comments tab gets its own fixed/scrollable structure, and the invoice list's whole row now opens the panel (`InvoiceTable.jsx`'s Action column removed, bulk delete unified into the existing floating action bar) — see DECISIONS.md's 17 August 2026 (InvoiceDetailPanel redesign) entry. 18 August 2026: the KPI strip's mobile swipe carousel removed for a uniform always-3-columns grid with a compact delta variant below phone width (`InvoiceKPIStrip.jsx`, see DECISIONS.md); `Invoice.portal_view_url` now builds a real frontend URL (`/invoice/:token`, `InvoiceView.jsx`) instead of the backend host, and `GET /api/invoices/<pk>/pdf/` proxies real bytes instead of redirecting to Cloudinary, both verified live against the real dev Cloudinary account's actual ACL restriction — see DECISIONS.md's 18 August 2026 entry. Second pass, same day: closed the gap the first pass's own `<iframe srcDoc>` HTML approach left open — `portal_invoice_view_html` no longer live-renders from current invoice+profile data AT ALL, it serves the ACTUAL FROZEN PDF inline (a real 503 when nothing's frozen yet, never a fallback render); `InvoiceView.jsx` rewritten to fetch as a blob and show it via the browser's native PDF viewer through a same-origin `blob:` URL (Download does the same, `CORS_EXPOSE_HEADERS` added for the real filename) — this is what actually finishes hiding the backend host everywhere client-facing, not just Download's own link. Plus two more real bugs: `portal_invoice_list` now excludes draft/created invoices (a client could previously see every invoice from a freelancer they had portal access to, not just ones actually delivered to them), and `portal_invoice_claims` gained a duplicate-pending-claim rejection plus a fix to the real reason validation error messages (the already-fully-paid case included) were never reaching the client at all — see DECISIONS.md's second 18 August 2026 entry, including an honest, live-tested note on the self-heal chain's own separate, pre-existing, out-of-scope residual drift risk | Backend: 792 passing across `apps.invoices` + `apps.users` combined as of the 13 September 2026
Template Gallery Foundation pass (`python manage.py test apps.invoices apps.users --keepdb`, a
single clean run — see DECISIONS.md's 13 September 2026 entry for that pass's own new
`test_manifest_drift.py`/`test_footer_rule.py`, 17 tests), up from 730 across `apps.invoices` alone
(`python manage.py test`, `--keepdb` — every test module passes individually/in batches; a full
single-process run intermittently hits an unrelated, already-documented native WeasyPrint/GC
segfault on this dev machine, not a real failure, see DECISIONS.md), incl. the 19 August 2026 design_data render path pass's new `test_design_renderer.py` (29 tests — closes audit finding PDF-001, see this module's own 19 August 2026 "design_data render path" entry above and DECISIONS.md), the same-day SEV1 follow-up's new `test_design_assignment.py` (10 tests — real invoice_create/_finalise_invoice/_duplicate_invoice_core design-assignment coverage plus a recurring-generation regression guard, see this module's own "SEV1" entry above), and the 20 August 2026 SEV1 follow-up's new `test_design_color_and_preview.py` (20 tests — all 9 real color combinations, the draft-live-default-fallback, both preview endpoints, see this module's own 20 August 2026 "SEV1" entry above), the first real WebSocket tests in this codebase via `channels.testing.WebsocketCommunicator`, this pass's own KPI-period/currency-filter coverage, the InvoiceDetailPanel redesign's Send Reminder/Resend/Change Due Date/freelancer-preview-guard-regression coverage, the first 18 August pass's real end-to-end Cloudinary-401 proof for both PDF download endpoints, the second 18 August pass's frozen-PDF-vs-live-render/portal-list-scoping/payment-claim-message coverage (incl. a direct before/after profile-edit drift test), the sixth 18 August pass's `PdfReuploadCircuitBreakerTests` (`test_send.py`, incl. a real measured before/after timing test showing a genuine 65-66% speed-up from the new per-invoice breaker), the 19 August 2026 production-audit fix round's new `apps/invoices/tests/test_concurrency.py` (real, genuinely-concurrent-thread regression tests for the audit's INV-003/DB-002/INV-004/INV-001/INV-009 findings), and that same audit's second fix round's new `apps/invoices/tests/test_audit_trail.py` (real AuditLog-row-per-lifecycle-event coverage, INV-002) plus `test_portal.py`'s new `CrossAccountFreelancerPreviewGuardTests`/`PortalWriteEndpointsCSRFEnforcementTests` classes (real two-distinct-account ownership-guard coverage and real CSRF-rejection-vs-legitimate-traffic coverage, PORTAL-001/PORTAL-002) — see below. Frontend: 224 passing (`npm test`, `frontend/`, incl. `Invoices.test.jsx`, `Clients.test.jsx`, `Pagination.test.jsx`, `InvoiceKPIStrip.test.jsx` (rewritten for the no-carousel/compact-delta redesign), `useFilterOverflow.test.jsx`, `NewInvoiceWizard.test.jsx`, `invoiceHelpers.test.js`, `pages/portal/*.test.jsx`, `CommentThread.test.jsx`, `InvoiceAnalytics.test.jsx`, `ErrorBoundary.test.jsx`, `InvoiceTable.test.jsx` rewritten for row-click-vs-checkbox-click, `InvoiceDetailPanel.test.jsx` substantially expanded past its prior narrow tooltip-only suite (now also covering the Duplicate/More-menu footer scoping, fifth 18 August pass, and the 19 August audit fix round's Undo Payment More-menu gate regression tests), `InvoiceView.test.jsx` rewritten for the blob-based rework, `useWebSocket.test.jsx` — this hook's first dedicated test file, fifth 18 August pass) + a production `vite build` check + real Playwright screenshots (375/768/1280/1920 light/dark for the InvoiceDetailPanel redesign; 320/375/480/600/768 for the KPI strip fix; two live runs against the real dev Cloudinary account, one per 18 August pass, for the frontend-domain/Download fix and the frozen-PDF/portal-list/claims fixes) against the running dev servers — the fifth 18 August pass's own mobile 375px sizing was test-covered but NOT screenshot-verified at the time (no live browser/Playwright tool available that session); the sixth 18 August pass corrected this with real Playwright + Chromium screenshots at 375/768/1280/1920, light and dark, against the real running dev servers with a seeded demo account (see DECISIONS.md) | Two 16 August 2026 verification passes, the 17 August 2026 List/Table restructure, the same-day InvoiceDetailPanel redesign, both 18 August 2026 passes (KPI-strip/frontend-domain/Download-proxy, then frozen-PDF/portal-list/payment-claims), a fifth 18 August 2026 pass (WebSocket console-error fix + a third InvoiceDetailPanel bug-hardening round), a sixth 18 August 2026 pass (PDF re-upload circuit breaker + a fourth InvoiceDetailPanel/AppShell bug-hardening round, screenshot-verified), and a 19 August 2026 full production-readiness audit (`LANCERAOS_CLIENTS_INVOICES_PRODUCTION_AUDIT.md`, verdict NOT READY — 3 live-reproduced CRITICAL financial-corruption bugs plus 9 further HIGH findings) with two same-day fix rounds closing 7 of its findings total — round 1: INV-003/DB-002 concurrent-overpayment locking, INV-009/FE-001 Undo-Payment-on-terminal-status guard, INV-004 invoice-numbering race, INV-001 stale-total-on-empty-items (see DECISIONS.md's four 19 August 2026 "audit fix" entries); round 2: INV-002 (8 new AuditLog handlers closing the lifecycle-audit-trail gap), PORTAL-001 (the freelancer-preview guard now checks real ownership, not just "a freelancer session exists somewhere"), PORTAL-002 (CSRF enforcement added to the 3 portal write endpoints that lacked it — see DECISIONS.md's three 19 August 2026 "audit fix, second round" entries) — complete (see DECISIONS.md) — the audit's remaining MEDIUM/LOW findings (CLIENT-001 through CLIENT-009, PORTAL-004 through PORTAL-009, PDF-002 through PDF-004 — PDF-001 closed 19 August 2026, see this module's own "design_data render path" entry above, DB-004, INV-005 through INV-008, FE-003/FE-004, and DB-003's dormant CASCADE-vs-PROTECT landmine — see the audit document's own §25/§26 for the full remaining list), the still-open PERF-001 verification (whether the dev-machine WeasyPrint/Celery segfault reproduces in the real production container), Admin panel screens, and the full-module verification pass (Section 8, steps 20-21), the 19 real dev-database findings this document itself doesn't yet reflect line-by-line for every historical entry above (this row predates the 12 September 2026 Full Reversion in most of its own prose — read the "LanceraOS Template Builder" and "Post-Reversion Polish"/"Template Gallery Foundation" narrative paragraphs above this table as the current source of truth for the design/template system specifically, not this cell's own older wording about "design gallery/canvas editor") remain — the 20-new-template import itself is COMPLETE as of 15 September 2026 (Batch 5, FINAL — see this module's own "20-Template Import, Batches 2-5" entry above and DECISIONS.md's 15 September 2026 entry: 22 real, selectable templates, 11 free + 11 pro, every one with a real gallery preview image) |
| Payments + Expenses  | Reports built, backend (08 Nov 2026, Prompt 16): P&L and Statement of Income as JSON and PDF, `rollup.summarize_range`, one rounding rule; tax figures, comparison and export are not built. Expense ledger built, backend only (08 Nov 2026, Prompt 14): `Expense` model + `payments.0004_expense`, the seven `/api/expenses/` routes, `expense_*` modules, the shared `rollup.py` engine, `check_payment_ledger` expense checks. Receipts, recurring/imported expenses, P&L not built. Import engine built, backend only (08 Nov 2026, Prompt 12): Wise preset + column mapping + duplicate detection + preview/commit/undo + `RateResolver`, migration `payments.0003`. Payments core built (07 Nov 2026): Payment ledger, CRUD, link/unlink to invoices, summary, rates frozen per payment date, backfill of the 20 dev-DB payments, `check_payment_ledger`; `GET /api/payments/currencies/` (08 Nov). Not built: expenses, P&L, certificate, alerts | Payments page built (08 Nov 2026): `/payments` with KPI strip, 12-month chart, by-source card, filterable list, add/edit with duplicate step, side panel, link/unlink; plus "Use a Payment I Already Recorded" in the invoice's Add Payment popup; import SCREENS built (08 Nov 2026, Prompt 13): an Import dialog (file + source, check columns, review every row, import, undo, past imports) opened from the page header / empty state / mobile menu, and "Imported from" + "Transaction ID" in the side panel; Expenses page built (08 Nov 2026, Prompt 15): `/expenses` with KPI strip (each card shows how much is marked deductible), 12-month spending chart, by-category card, filterable list, add / edit / duplicate / delete with the after-saving duplicate step and the fee double-counting warning, no side panel; plus two import-dialog fixes (stale "Past imports", closing mid-undo); report pages built (09 Nov 2026, Prompt 17): `/pnl` (period + currency selects, headline numbers, chart, month table, by-source and by-category cards, notes, PDF) and `/income-certificate` ("Income Statement": options, preview, printed identity, PDF) | backend suite 2043 -> 2178 passing (135 new; `python manage.py test --keepdb`; new tests are in the gitignored `apps/*/tests/`); 08 Nov 2026 (Payments page): backend 2186 passing (8 new, `test_currencies.py`); 08 Nov 2026 (import engine, Prompt 12): backend 2419 passing (233 new, `apps/payments/tests/test_import_*.py`, gitignored), frontend unchanged at 1325 of 1326 passing (160 new in `__tests__/`; the 1 failure is the pre-existing `SecuritySection.test.jsx`) | 08 Nov 2026 (expenses ledger, Prompt 14): backend 2419 -> 2563 passing (144 new, gitignored `apps/*/tests/`; the income-summary golden master is one of them); frontend untouched | 08 Nov 2026 (reports, Prompt 16): backend 2563 -> 2635 passing (new tests in the gitignored `apps/*/tests/`), frontend untouched | 09 Nov 2026 (report pages, Prompt 17): frontend 1640 -> 1816 passing (new tests in gitignored `__tests__/`; the 1 failure is the pre-existing `SecuritySection.test.jsx`), backend untouched (2635 OK) | 08 Nov 2026 (Expenses page, Prompt 15): frontend 1472 -> 1640 passing (168 new in `__tests__/`, gitignored; the 1 failure is the pre-existing `SecuritySection.test.jsx`), backend untouched | In progress |
| FBR Tax              | Built (10 Nov 2026, Prompt 20): `apps.tax` (no model, no migration) — overview, law, slab calculator, summary PDF; Prompt 21 changed one sentence (overview note 3) | Built (10 Nov 2026, Prompt 21): `/tax` (Estimate, Calculator, How this works), the summary PDF download, the Settings > Tax & PSEB text fix | backend `apps.tax` tests (untracked); frontend 1979 -> 2112 tests (133 new, gitignored; the 1 failure is the pre-existing `SecuritySection.test.jsx`) | Built (no AI, no Pro gating; pre-launch accountant review still required) |
| Health Score         | Built (09 Nov 2026, Prompt 18): `apps/health` (no model, no migration) — `GET /api/health/score/` and `/mini/`; five areas, rescaled total, computed tips | Built (09 Nov 2026, Prompt 19): `/health` (window pills, score + grade, radar, "Where to start", five area cards, notes) and the Dashboard "Financial health" widget | backend `apps.health` tests (untracked, see DECISIONS.md); frontend 1816 -> 1979 tests (162 new, gitignored; the 1 failure is the pre-existing `SecuritySection.test.jsx`) | Built (no AI, no history, no Pro gating) |
| Proposals            | Built: part 1 (model, CRUD, code-computed score, AI generation) and part 2 (send by email/link, public no-login page, accept/decline, withdraw, duplicate, idempotent convert to draft invoice, audit + bell/email) | Built: part A (list, create, autosaving draft editor, score/tips) and part B (Send dialog with pre-flight and verify-by-checking, the client's public page `/proposal/:token`, withdraw, convert to invoice, activity timeline, client link, client's answer, in-app Preview) — 04 Nov 2026 | backend 479 passing (`apps.proposals` 299 + `core` 181; untouched by part B); frontend 1037 of 1038 passing (221 new for part B; the 1 failure is the pre-existing `SecuritySection.test.jsx`); 05 December 2026 (rewrite and follow-up suggestions, backend): full backend suite 3592 -> 3734 OK, `apps.proposals` 590 + `core` 225, frontend 2988 of 2988 | Complete; real-deployment smoke tests (DEPLOYMENT.md Section 8, items 12-16) still to run |
| Contracts            | Built (10 Nov 2026, Prompt 22): `apps/contracts` (one table, five templates as data, send with both sides signing by typing a name, public sign/decline page API, SHA-256 fingerprint checked at signing, signed PDF, audit + bell + emails, Celery `send_signed_copies`); Prompt 23 added `GET .../send-check/`, the 600/hour PATCH limit, the per-status PDF signing sentence and the `export_contract_fixtures` command | Built (10 Nov 2026, Prompt 23): `/contracts`, `/contracts/new`, `/contracts/:id` and the public `/contract/:token`; the generic `useDraftAutosave`; "Create contract" on an accepted proposal | backend `apps/contracts/tests/` + `apps/invoices/tests/test_contract_pdf.py` (untracked); frontend 2538 of 2539 (the 1 failure is the pre-existing `SecuritySection.test.jsx`; new tests in gitignored `*.test.*`) | Built (no AI, no Pro gating; a lawyer must read `CONTRACTS_LAW.md` and the wording before public launch) |
| Subscriptions        | -       | -        | -     | Not started |
| Dashboard            | Built: apps/dashboard (no models, no migration) — GET /api/dashboard/summary/ with per-section isolation (the invoice KPI maths extracted to apps/invoices/kpis.py, invoice_summary output byte-identical); AI insights, 06 Nov 2026: `GET /api/dashboard/insights/` (prompts.py, insight_facts.py, insights.py, evaluation.py + `evaluate_dashboard_insights`), the per-feature switch `DASHBOARD_INSIGHTS_AI_ENABLED` is ON by default since 15 Dec 2026 (quality model, no fallback) | Built: `/dashboard` (greeting, 4 KPI cards, 6-month chart, Needs attention, Upcoming recurring, Recent activity, Exchange rates, the Insights card and the Financial health widget, 09 Nov 2026), now the landing page | backend `apps/dashboard/tests/` 150 passing (54 summary + 96 insights); frontend `Dashboard.test.jsx`, `Dashboard.health.test.jsx`, `DashboardInsightsCard.test.jsx`, `DashboardHealthCard.test.jsx`, `dashboardHelpers.test.js`, `App.dashboard.test.jsx`, a Dashboard case in `AppShell.test.jsx` | Built (04 Nov 2026); AI insights card built, model text ON by default since 15 Dec 2026 (06 Nov 2026); Financial health widget built (09 Nov 2026) |
| Help / AI Assistant  | Built (11 Nov 2026, Prompt 24): `apps/help` (no model, no migration) — 48 guides, search with a gate, a guarded AI answer, 5 endpoints, `check_help_library`, the two evaluations; Prompt 25 (11 Nov 2026): short-query search (title rule, keyword and synonym fixes; measured on a tune and a held-out set of one- and two-word queries, AI_EVALUATION.md section 15c) and `answers_enabled` on `GET /api/help/guides/`; Prompt 26 (13 Nov 2026): the `constants` fixture also carries `AI_TOTAL_BUDGET_SECONDS`, `BANNED_PHRASES`, `STYLE_WORDS` | Built (13 Nov 2026, Prompt 26): `/help` and `/help/:slug` (search mode by default, ask mode when `answers_enabled`, guide view, ratings), the profile menu's Help item; no sidebar item | backend 271 passing (`python manage.py test apps.help --keepdb`) in `apps/help/tests/` (untracked, gitignored); frontend 2540 -> 2789 tests (249 new, gitignored; the 1 failure is the pre-existing `SecuritySection.test.jsx`); fixtures in `frontend/src/test-fixtures/help/` (tracked) | Built; written AI answers default OFF (AI_EVALUATION.md section 15); the guide picker is ON by default since 20 December 2026 (19c), so the page ships as search as you type plus an Ask button that suggests guides |

---

## 8. Environment Variables Required

SECRET_KEY=
DEBUG=
ALLOWED_HOSTS=
DB_NAME=
DB_USER=
DB_PASSWORD=
DB_HOST=
DB_PORT=
REDIS_URL=
CELERY_BROKER_URL=
CELERY_RESULT_BACKEND=
CHANNEL_LAYER_URL=
GROQ_API_KEY=
# GROQ_MODEL_FAST/QUALITY/VISION are all optional — each has a live-
# verified default in config/settings.py (currently openai/gpt-oss-20b /
# openai/gpt-oss-120b / qwen/qwen3.8-27b respectively) and only need a
# real entry here to override it. See DECISIONS.md's Phase 0 entry
# (06 September 2026) for why QUALITY/VISION's defaults changed.
GROQ_MODEL_FAST=
GROQ_MODEL_QUALITY=
GROQ_MODEL_VISION=
# Optional AI runtime limits (02 November 2026) — set none unless overriding; never leave one blank
# (an empty AI_ENABLED reads as False). Defaults live in config/settings.py:
# AI_ENABLED=True (kill switch), AI_REQUEST_TIMEOUT_SECONDS=25,
# AI_TOTAL_BUDGET_SECONDS=40 (hard ceiling 60), AI_MAX_RETRY_WAIT_SECONDS=8,
# AI_RATE_LIMIT_PER_HOUR=20 (per user, per feature)
# Proposals' rewrite suggestions and follow-up messages (05 December 2026). Optional booleans; rewrite DEFAULTS False,
# follow-up DEFAULTS True (11 December 2026); the global AI_ENABLED overrides them. Do not switch the rewrite on before
# AI_EVALUATION.md records a pass for it.
# PROPOSAL_REFINE_AI_ENABLED=False, PROPOSAL_FOLLOWUP_AI_ENABLED=True
# The overdue-invoice reminder draft. Optional boolean, DEFAULTS True (13 December 2026); an EMPTY value reads as False.
# INVOICE_REMINDER_DRAFT_AI_ENABLED=True
# The model half of the expense category suggestion. Optional boolean, DEFAULTS True (14 December 2026); an EMPTY value reads as False.
# EXPENSE_CATEGORY_AI_ENABLED=True
RESEND_API_KEY=
DEFAULT_FROM_EMAIL=LanceraOS <noreply@lanceraos.com>
# (RESEND_FROM_EMAIL was listed here earlier but no code ever read it — core/email.py reads
# DEFAULT_FROM_EMAIL. Removed 31 October 2026.)
RESEND_FROM_NAME=LanceraOS
CLOUDINARY_CLOUD_NAME=
CLOUDINARY_API_KEY=
CLOUDINARY_API_SECRET=
GOOGLE_CLIENT_ID=
# VITE_API_URL / VITE_WS_URL / VITE_GOOGLE_CLIENT_ID are FRONTEND build-time
# variables: they live in frontend/.env (see frontend/.env.example; Vercel env vars in production),
# NOT in the backend .env — Vite reads frontend/.env. Production: wss://api.lanceraos.com for WS.
FRONTEND_URL=http://localhost:5173
# Also used to build Invoice.portal_view_url (the invoice VIEW itself,
# InvoiceView.jsx's real /invoice/:token route) as of 18 August 2026 —
# see DECISIONS.md's real-frontend-domain-invoice-view-page entry.
# REMOVED same day: BACKEND_URL (config/settings.py) — its one real
# consumer was that same link, back when it pointed at the raw backend/
# API host instead. Left removed rather than defined-but-unused, per
# this project's own dead-config convention.

### HTTPS hardening (31 October 2026 — only applied when DEBUG=False)
SECURE_HSTS_SECONDS=3600
# Low default on purpose; raise in steps per DEPLOYMENT.md "Raising HSTS". Was hard-coded 1 year.
SECURE_HSTS_INCLUDE_SUBDOMAINS=True
SECURE_HSTS_PRELOAD=False
# Opt-in only: preload is effectively irreversible.

### Cookies (httpOnly JWT + CSRF — see DECISIONS.md)
COOKIE_DOMAIN=
# Local dev: leave blank (host-only cookie). Production: .lanceraos.com
COOKIE_SECURE=False
# Production: True
COOKIE_SAMESITE=Lax
CSRF_TRUSTED_ORIGINS=
# Production: https://lanceraos.com (users visit the root domain directly —
# there is no app.lanceraos.com. The API backend lives on a separate
# subdomain, api.lanceraos.com, which users never visit directly; see the
# domain decision entry in DECISIONS.md.)

### Encryption
# Fernet key — reversible encryption (CNIC/NTN/PSEB, custom SMTP passwords)
ENCRYPTION_KEY=
# HMAC key for blind-indexing CNIC/NTN/PSEB — NEVER reuse ENCRYPTION_KEY
# here. Opposite security properties by design (randomized vs.
# deterministic) and must be rotatable independently.
BLIND_INDEX_KEY=

### Help assistant (Prompt 24)
HELP_AI_ENABLED=
# Written answers in Help. Search and the guides never need it; the global AI_ENABLED overrides it. Shipped default: False (OFF) (AI_EVALUATION.md section 15).
# HELP_PICKER_ENABLED=True
# The Help guide picker (AI_EVALUATION.md 19c). Unset means ON since 20 December 2026; False switches Help back to search only. An EMPTY value reads as False.
# HELP_PICKER_PRIMARY_MODEL=fast is the default and the only evaluated model.
SUPPORT_EMAIL=
# The address Help shows when it cannot answer. EMPTY (the default) shows no contact line; create the mailbox before setting it. Never a placeholder.

### Observability
SENTRY_DSN=

---

## 8b. Three Supporting Documents

Alongside CLAUDE.md, maintain these three files in the project root.
Update them as you build. All three now have real content as of the
Users/Auth module build — see DATABASE.md, STANDARDS.md, DECISIONS.md.
A fourth, DEPLOYMENT.md (31 October 2026), is the owner's step-by-step deploy
runbook — update it whenever an env var, service, health path or provider
setting changes.

### STANDARDS.md
Coding conventions every module chat must follow.
Contains:
- Model naming: singular PascalCase (Invoice not Invoices)
- URL naming: plural kebab-case (/api/invoices/ not /api/invoice/)
- View function naming: verb_noun (create_invoice, get_invoice_list)
- Serializer naming: ModelNameSerializer, ModelNameCreateSerializer
- Test naming: test_[action]_[condition]_[expected_result]
- Every model must have __str__ returning a human-readable string
- Every view must have a docstring explaining what it does
- No print() statements anywhere — use logging.getLogger(__name__)
- File path as the first line of every file
- Dead code/config gets removed on discovery, not preserved for fidelity

### DATABASE.md
Grows as each module is built.
For every table: the 6 questions answered + the schema + reasoning.
This is the authoritative reference for what exists in the database.

### DECISIONS.md
Running log of architectural decisions.
Format for each entry:
  Date: [date]
  Decision: [what was decided]
  Reason: [why]
  Alternatives considered: [what else was evaluated]
  
Example:
  Date: July 2026
  Decision: JWT stored in httpOnly cookies, not localStorage.
  Reason: localStorage is readable by any JS on the page — a single

## 8c. Running This Locally

Four things need to be running simultaneously for the app to actually work end to end — not
just the two (`runserver` + `npm run dev`) that were enough before scheduled background tasks
(account deletion, session/device cleanup) started mattering.

```
redis-server                                    # brew services start redis — leave this always-on
python manage.py runserver                      # Django backend, :8000
npm run dev                                      # Vite frontend, :5173  (run from frontend/)
celery -A config worker -l info --pool=solo      # actually executes scheduled/background tasks
celery -A config beat -l info                    # actually triggers them on schedule
```

**Redis** is cheap, stateless infrastructure — leave it running permanently as a background
service (`brew services start redis`), the same way you'd never think to manually start/stop a
database.

**Celery worker + beat are your own application code, not infrastructure — start them manually
alongside `runserver`, and RESTART them after every backend code change that touches a task, not
just once per session.** Unlike `runserver` (Django's autoreloader watches every file and restarts
the whole process on save), a Celery worker/beat process never reloads Python code on its own — it
keeps running whatever was in memory at startup, silently, indefinitely, until you kill and restart
it. This section's own earlier draft predicted exactly this failure mode ("a silently-running
worker executing stale code because you forgot it was still up is a worse failure mode than 'oh
right, I need to start it'") — and it materialized for real on 20 August 2026 (see DECISIONS.md's
"SEV1 — frozen-PDF colors, second investigation" entry): a worker started the evening of 19 August
kept running, unrestarted, through an entire next-day session of real backend edits
(`pdf_generator.py`, `design_seeds.py`, all 3 templates) — every `render_and_store_invoice_pdf` task
it executed in that window silently used pre-fix code, freezing real invoices with completely plain
PDFs while `runserver`'s own live-preview path (correctly auto-reloaded) showed the fix working
perfectly. The actual invoices were only fixed by killing and restarting the worker, then manually
re-running the freeze task for the affected rows — no code was ever wrong. If a background task's
real-world behavior doesn't match what the code on disk says it should do, check whether the worker
process itself is older than your last edit (`ps aux | grep celery`, compare its start time against
your last save) before assuming the code is broken.

**macOS-specific gotcha, will bite you every time otherwise — use `--pool=solo`:** the default
prefork pool crashes the worker the moment it forks a child process to actually run a task
(`WorkerLostError: signal 11 (SIGSEGV)`). Real, confirmed cause (closing PERF-001 from the
19 August 2026 production audit — see DECISIONS.md for the full investigation): something in
WeasyPrint's native library chain (Cairo/Pango/GObject, loaded via `ctypes`, pulled in by any
task touching invoice PDF generation) is not fork-safe on macOS specifically — forking a process
that has already loaded these libraries corrupts their internal state, and the child segfaults
the instant it tries to use them. `--pool=solo` runs the worker as a single process with no
forking at all, trading task concurrency for stability — for local dev, where you're rarely
running more than one background task at a time anyway, that trade is free.

**Two things this is NOT, confirmed directly rather than assumed:**
- **Not an Objective-C-runtime-specific issue.** The previously-documented
  `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES` workaround was real-world tested (with the default
  prefork pool, both with and without this env var) and did **not** stop the segfault either way —
  ruling out that specific ObjC-runtime mechanism as the actual cause, not just an ineffective
  band-aid over the real one. Dropped from this doc; `--pool=solo` is the one real fix.
- **Not (as far as this session could determine) an import-timing issue.** WeasyPrint used to be
  imported at Django module-load time in `apps/invoices/pdf_generator.py` — transitively pulled in
  by `apps.invoices.tasks` at Celery worker startup, before any fork. That import is now deferred
  into the two functions that actually call it (see DECISIONS.md) as a real, independently-good
  practice regardless — but this was done ON TOP OF `--pool=solo` being the confirmed fix, not
  verified as a fix on its own against the default prefork pool. Don't assume it would let you drop
  `--pool=solo` and go back to prefork without testing that combination for real first.

**Linux / production status (31 October 2026, second pass) — PERF-001 CLOSED for arm64 Linux; x86-64 STILL UNVERIFIED:**
the image (`Dockerfile`, Debian-based `python:3.13-slim`) was built and run for real in a Docker Compose stack
(`deploy/`) on an Apple-silicon Mac's Linux VM (`uname -m` = `aarch64`, Docker 29.9.2). 12 invoices finalised through the
app's own views, then 12 `render_and_store_invoice_pdf` tasks enqueued back to back, 3 bursts per configuration (36 renders
each): `--pool=solo` (the production config), `--pool=prefork --concurrency=2 --max-tasks-per-child=50`, and
`--pool=prefork --concurrency=4` all rendered 36/36 with **zero** `WorkerLostError`/`SIGSEGV`/`signal 11` and zero container
restarts. So the macOS fork-safety segfault does **not** occur on Debian/arm64. **Railway runs x86-64**, which was not
tested — the shipped worker is therefore `--pool=solo` everywhere (compose and `railway/worker.json`); do not switch
Railway to prefork before running DEPLOYMENT.md Appendix A on it. Local macOS dev still requires `--pool=solo`, unchanged.
Evidence and the full test-lab table: DEPLOYMENT.md Appendix A and D.8. **Hosting decision (31 October 2026):** until public
launch the backend runs from `deploy/` on a free always-on AWS EC2 `t4g.small` in **Sydney** (`ap-southeast-2`: the Free plan is locked to that region; Mumbai needs "Upgrade plan", which can bill the card) behind a Cloudflare Tunnel; Railway at public
launch — see DECISIONS.md's 31 October 2026 "Free-VM stack" entry and DEPLOYMENT.md Appendix D.

**Known flaky frontend test:** `pages/__tests__/Help.test.jsx`, "a new answer resets the rating row", failed once in a
full-suite run (13 December 2026) and passed in the next runs of its file and of the whole suite. Re-run before treating it
as a break.

**To manually trigger a scheduled task right now**, without waiting for Beat's schedule (useful
for testing deletion/cleanup behavior): `python manage.py shell`, then
`from apps.users.tasks import anonymize_expired_accounts; anonymize_expired_accounts.delay()`
— this publishes a real task through the real Redis queue to a running worker, not a shortcut
that bypasses the actual pipeline.
  XSS vulnerability becomes an instant account-takeover vector.
  Alternatives considered: v1's Authorization-header + localStorage
  approach (rejected, exactly the anti-pattern being replaced).
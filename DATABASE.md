# DATABASE.md — LanceraOS v2 Schema Reference

**A note on this document's history**: the original `DATABASE.md` was lost — a filename mixup
(the same class of issue that briefly affected `apps/users/models.py`/`apps/users/urls.py`
earlier in this project) meant an older copy of `CLAUDE.md` ended up saved under this filename
instead, both locally and in the uploaded project files, and the real document wasn't recoverable
from anywhere in this conversation. This is a **reconstruction**, built directly from the actual,
current model files (`apps/users/models.py`, `core/models.py`) — accurate to what's really in the
database today, but not a recovery of whatever reasoning or phrasing the original document used.
Treat this as the new authoritative version going forward.

Per `CLAUDE.md`'s Database Design Rules: every table below answers the same 6 questions —
**Mutable? Soft deleted? Audit trail? Indexed? Encrypted? Cascade behavior?** — plus its schema
and the reasoning behind real design choices.

---

## `users` (`User`)

Django's `AbstractUser`, extended. Email-first (`USERNAME_FIELD = 'email'`), UUID primary key
(prevents account enumeration via sequential IDs on a financial application).

**Schema** (fields beyond what `AbstractUser` already provides):
```
id                          UUIDField, primary key
email                        EmailField, unique
is_email_verified            BooleanField, default False
date_of_birth                 DateField, nullable

two_fa_enabled                BooleanField, default False
two_fa_code                    CharField(6), blank
two_fa_code_expiry              DateTimeField, nullable

failed_login_attempts           IntegerField, default 0
account_locked_until              DateTimeField, nullable
last_login_ip                      GenericIPAddressField, nullable  (display-only — see below)
last_login_device                    CharField(300), blank            (display-only — see below)

pending_email                          EmailField, blank
pending_email_expires_at                 DateTimeField, nullable

password_history                          JSONField (list), default []
password_changed_at                         DateTimeField, nullable

is_deleted                                    BooleanField, default False
deleted_at                                      DateTimeField, nullable
deletion_requested_at                             DateTimeField, nullable
deletion_scheduled_at                               DateTimeField, nullable
anonymized_at                                         DateTimeField, nullable

terms_accepted_at                                       DateTimeField, nullable
terms_version                                             CharField(20), blank

can_access_admin_panel                                      BooleanField, default False
is_super_admin                                                BooleanField, default False
is_suspended                                                    BooleanField, default False
suspended_at                                                      DateTimeField, nullable
suspension_reason                                                   TextField, blank
```

1. **Mutable?** Yes — this is a live account record, updated throughout its life (login
   timestamps, 2FA state, lockout counters, etc.).
2. **Soft deleted?** Yes, and specifically **anonymized in place, never hard-deleted**. Future
   modules' financial records (invoices, payments) will hold a `PROTECT` FK to `User`, so the row
   must continue to exist even after the person is long gone — `anonymize()` (below) strips PII
   instead of removing the row.
3. **Audit trail?** Indirectly — individual security-relevant actions (login, password change, 2FA
   toggle, etc.) are logged to `AuditLog` by the views that perform them, not by the model itself.
4. **Indexed?** `email`, `username`, `is_email_verified`, `is_deleted`, `deletion_scheduled_at` —
   the last two specifically because the daily anonymization sweep filters on them.
5. **Encrypted?** No PII on this model itself is encrypted (CNIC/NTN/PSEB live on
   `FreelancerProfile` instead, where the actual tax-identity data is). Passwords use Django's
   standard Argon2 hashing (not "encryption" in the reversible sense).
6. **Cascade behavior?** `Session`, `TrustedDevice`, and `UserSocialAccount` all `CASCADE` from
   `User` — pure auth artifacts with no independent value once the account is gone.
   `FreelancerProfile` is a `OneToOneField` from its own side, also `CASCADE`.

**`last_login_ip`/`last_login_device` — important nuance**: these fields exist and are still
updated on every login, but they are **not** what decides whether a login email fires anymore.
That decision now runs through `TrustedDevice` (see below) — these two fields are legacy/display
metadata only. See `DECISIONS.md` for the bug this distinction was introduced to fix.

**`terms_accepted_at`/`terms_version`**: recorded server-side, not just gated by a frontend
checkbox — a client-side-only requirement isn't a real requirement at all, since a direct API call
bypasses it entirely with no record anything was ever agreed to. Set at registration for
email/password signups; for OAuth signups (who skip the registration wizard entirely and would
otherwise have no acceptance mechanism at all), set during onboarding instead, gated behind the
same checkbox pattern as `needsDob`. `terms_version` records *which* version of the Terms/Privacy
Policy was agreed to (see `apps/users/constants.py`'s `CURRENT_TERMS_VERSION`) — existing users are
never retroactively required to re-accept when the version bumps, but this preserves a real record
of what they actually agreed to at the time, which matters if terms are ever disputed. Since 15 November 2026
it is an ISO date (`2026-12-06` as of 06 December 2026), the single version of the Terms of Service AND the Privacy Policy (the same
string shown on both pages; a test ties them together), bumped whenever a right or a duty in either changes.
`date_of_birth` is used only to check the minimum age, which is **18** (raised from 16 on 15 November 2026;
`MIN_AGE_YEARS` in `apps/users/serializers.py`); existing rows were not touched.

**Key methods**: `is_account_locked()`, `increment_failed_attempts()` (tiered lockout — 5 attempts
→ 15min, 11 → 60min, 16+ → 24h), `is_oauth_only()`, `anonymize()` (strips all PII on both `User`
and its linked `FreelancerProfile`, sets `is_active=False`, deletes all `Session`/`TrustedDevice`/
`UserSocialAccount` rows for the account).

**`can_access_admin_panel` / `is_super_admin` / `is_suspended` / `suspended_at` /
`suspension_reason`** — added for the admin panel (`apps.admin_panel`; see `ADMIN.md`). Exact
reasoning comments from `apps/users/models.py`, verbatim:

```
# ── Admin panel access ─────────────────────────────────────────
# Deliberately separate from Django's own is_staff/is_superuser,
# which stay reserved for the raw Django /admin/ interface. This
# flag gates the real, purpose-built admin panel at
# admin.lanceraos.com — someone could have one without the other.
can_access_admin_panel = models.BooleanField(default=False)

# Only a super-admin may grant/revoke can_access_admin_panel for
# someone else — a regular admin can do everything else (search,
# suspend, view the audit log) but not manage who else has access.
is_super_admin = models.BooleanField(default=False)

# ── Admin-initiated suspension — distinct from is_active (used by
# permanent anonymization) and is_deleted (self-service deletion) ──
is_suspended = models.BooleanField(default=False)
suspended_at = models.DateTimeField(null=True, blank=True)
suspension_reason = models.TextField(blank=True)
```

None of these five fields carry their own database index — `can_access_admin_panel` and
`is_suspended` are checked on the authenticated-user's own row (already fetched by primary key) or
filtered in small admin-search result sets, not queried at table scale the way `is_deleted`/
`deletion_scheduled_at` are by the daily anonymization sweep.

---

## `freelancer_profiles` (`FreelancerProfile`)

One-to-one with `User`. Everything that isn't core authentication state lives here: business
details, tax identity, payment methods, notification preferences, custom SMTP config, onboarding
data.

**Schema** (grouped by purpose):
```
id, user (OneToOne, CASCADE)

# Identity
display_name, phone

# Tax identity — Fernet-encrypted value + separate HMAC blind-index column each
cnic_encrypted, cnic_hash (unique, nullable)
ntn_encrypted, ntn_hash (unique, nullable)
pseb_registered (plain bool — see note below), pseb_encrypted, pseb_hash (unique, nullable)

# Business
logo, logo_public_id, business_name, address_line1/2, city, country,
default_currency, default_payment_terms

# Invoice template preference (Post-Reversion Polish, 12 September 2026)
# — replaces the old per-user InvoiceDesign row-per-template model.
# Read at Invoice creation time (apps.invoices.views.invoice_create) and
# copied onto that invoice's own base_template field, never reassigned
# afterward. A local choices tuple, not imported from apps.invoices
# (apps.invoices already depends on apps.users, never the reverse).
invoice_template (default 'professional' — real choices are a local mirror tuple,
                  guarded by test_manifest_drift.py, of apps.invoices.template_manifest's
                  own TEMPLATES list; 23 real keys as of the 20-Template Import's
                  completion, Batch 5, 15 September 2026 — see that module's own
                  docstring for the full batch-by-batch history rather than
                  enumerating every key here, since this list would otherwise need
                  editing on every future template addition too)

# Invoice PDF signature (Step 7b) — same CharField/Cloudinary-lifecycle
# pattern as logo/logo_public_id above, mirrored exactly (not URLField,
# despite that being the intuitive guess). Storage only; the actual
# upload/background-removal tool is a later step.
signature_url, signature_public_id

# Payment methods
bank_name, bank_account_number, jazzcash_number, easypaisa_number,
payoneer_email, wise_profile_id, wise_access_token, wise_refresh_token
# wise_access_token/wise_refresh_token are OAuth credentials for a future
# Wise API integration (Module 3) — NEVER rendered anywhere client-facing.
# wise_profile_id is the one non-secret Wise field, and (20-Template
# Import, Batch 1, 14 September 2026) the only one payment_block.html
# reads to display "Wise" as a payment method on an invoice — flagged as
# a real, open product question (is a raw profile ID actually what a
# client should be shown to pay via Wise?) in DECISIONS.md, not a
# security concern in itself.

# Onboarding — collected once, then locked (see LOCKED_FIELDS on
# FreelancerProfileSerializer); no longer editable anywhere afterward,
# including Settings > Business, which used to expose them
onboarding_completed, profession, income_source, platform_used

# Preferences
language, timezone, default_send_method

# Custom SMTP (Pro feature)
custom_smtp_enabled, custom_smtp_host, custom_smtp_port, custom_smtp_username,
custom_smtp_password (encrypted), custom_smtp_use_tls, custom_smtp_use_ssl,
custom_smtp_from_name, custom_smtp_verified, custom_smtp_verified_at

# Notification toggles — Security Alerts has NO field here; deliberately
# not exposed, since it can never be disabled
notif_invoice_events, notif_client_messages, notif_payments

# Future-module fields already present
client_onboarding_enabled, client_onboarding_message, income_type

# Formal Notice (apps.invoices Step 17) — a real, user-facing kill
# switch for the feature, per the decisions doc's "every email type
# must be mutable" rule. Default True. Checked both client-side (hides
# the action in InvoiceDetailPanel.jsx) and server-side
# (invoice_send_formal_notice, the real enforced gate).
formal_notice_enabled

# LanceraOS branding toggle (Template Gallery Foundation, 13 September
# 2026) — modeled directly on formal_notice_enabled above. Default True
# (opt-out, not opt-in). The ONLY reader anywhere in the codebase is
# apps.invoices.pdf_generator._is_premium_branding_enabled — no template
# or other render-path function may read this field directly. UI lives
# only on the Template Gallery page (/invoices/templates), not mirrored
# into Settings > Business.
show_lanceraos_branding

last_email_changed_at, created_at, updated_at
```

**Signature-image field** (`signature_url`/`signature_public_id`, Step 7b) closes a gap Step 7
flagged directly (checked against the model, found missing) — see this document's own `invoices`
section and DECISIONS.md (09 August 2026 and the Step 7b entry) for the fields' addition and the
real invoice PDF templates now reading `signature_url` when set. The actual writer (Step 9,
`POST /api/invoices/signature/`, `apps/invoices/signature_tool.py` — classical Pillow luminance-
threshold background removal, deliberately not AI) is real now too; Step 7b only added the storage
fields, this is the tool that fills them.

1. **Mutable?** Yes — this is a live profile record, edited via Settings.
2. **Soft deleted?** N/A — deleted alongside `User` via `anonymize()`, never independently.
3. **Audit trail?** No dedicated audit rows for profile edits themselves — the security-relevant
   subset (email change, deletion, 2FA, SMTP save) each get their own `AuditLog` event from the
   view that handles them.
4. **Indexed?** None beyond the implicit `OneToOne` index on `user` — no field here is currently
   queried across users at scale (this changes once modules that filter by business attributes
   exist).
5. **Encrypted?** Yes — `cnic_encrypted`/`ntn_encrypted`/`pseb_encrypted` (Fernet, reversible,
   decrypted only via the `cnic`/`ntn`/`pseb` properties), `custom_smtp_password` (Fernet). The
   `*_hash` columns are **not** the encrypted value — they're a separate HMAC blind index,
   specifically so uniqueness can be enforced across accounts (Fernet's randomized IV makes
   uniqueness checks on the encrypted value itself impossible) without ever storing plaintext.
6. **Cascade behavior?** `CASCADE` from `User` (one-to-one) — no independent lifecycle.

**`show_lanceraos_branding`, the 6 questions:** (1) Mutable — a plain user preference, flipped
from the Template Gallery page. (2) Soft deleted — N/A, same lifecycle as the rest of this row.
(3) Audit trail — no, a cosmetic preference with no financial/legal significance, same class as
`invoice_template` beside it. (4) Indexed — no, never queried across users. (5) Encrypted — no,
not PII/credentials. (6) Cascade — `CASCADE` from `User`, same as the rest of this table.

**Known, deliberate schema quirk**: `pseb_registered` is a plain boolean, entirely decoupled from
`pseb_hash`/`pseb_encrypted` — a user can self-declare "I am PSEB registered" via a Settings
checkbox without ever having a real, validated PSEB number on file. This was flagged during a
security audit as something to close before the Tax module trusts it for a real SRO 586
eligibility determination — that module should derive PSEB status from `bool(pseb_hash)`, not
this flag alone. Not fixed yet; intentionally left as a forward note.
The Tax module (Prompt 20, 10 November 2026) derives PSEB status from `bool(pseb_hash)` and never reads this flag for a rate; the Health Score still reads the flag.

**Key methods**: `set_cnic()`/`set_ntn()`/`set_pseb()` (validate, check cross-account uniqueness,
encrypt — never assign the encrypted/hash fields directly), `can_change_email()` (90-day
cooldown), `completion_percentage` (property, drives the Profile page's completion bar).

---

## `sessions` (`Session`)

One row per active login (refresh token), capped at 3 concurrent per user.

**Schema**:
```
id, user (FK, CASCADE)
refresh_token_hash          CharField(64), unique  — SHA-256 of the refresh token, never the token itself
previous_refresh_token_hash CharField(64), null, NOT unique, indexed — the hash replaced by the last ordinary rotation (users.0019)
previous_rotated_at         DateTimeField, null    — when that rotation happened: the start of the grace window (users.0019)
device_name                  CharField(300), blank  — normalized UA string, e.g. "Chrome on Windows"
trusted_device                 FK to TrustedDevice, nullable, SET_NULL
ip_address                       GenericIPAddressField, nullable
created_at, last_used_at, expires_at
```

1. **Mutable?** Yes — refreshing rotates `refresh_token_hash`/`last_used_at`/`expires_at` on the
   **same row**, deliberately (otherwise "3 sessions max" would silently mean "3 refreshes since
   login," not 3 actual devices). An ordinary rotation also moves the replaced hash into
   `previous_refresh_token_hash` and stamps `previous_rotated_at`; `POST /api/auth/token/refresh/`
   (and nothing else) accepts that previous hash while `now - previous_rotated_at` is at most
   `REFRESH_GRACE_SECONDS` (30, `config/settings.py`). A repeated use inside the window issues a
   new current hash but never changes the two previous-* columns, so the window does not slide.
   Only ONE previous slot exists: the next ordinary rotation overwrites it.
2. **Soft deleted?** No — hard-deleted on logout, revocation, or expiry. No business/legal
   significance to preserving a dead session row.
3. **Audit trail?** Yes — session creation, revocation (`session_revoked`), and rotation-relevant
   events are logged via `log_event()` from the views that trigger them.
4. **Indexed?** `(user, last_used_at)` (the eviction-of-oldest query), `refresh_token_hash`
   (lookup on every authenticated request), `previous_refresh_token_hash` (looked up by
   `refresh()` when the current hash does not match), `expires_at` (the daily cleanup sweep).
5. **Encrypted?** No — only a SHA-256 hash of the token is stored, never the raw value. No HMAC
   secret needed here (unlike CNIC/NTN/PSEB) since a JWT refresh token already carries its own
   entropy from signing — there's nothing a dictionary attack could exploit the way it could
   against a low-entropy tax ID.
6. **Cascade behavior?** `CASCADE` from `User`. `SET_NULL` from `TrustedDevice` — if the linked
   device record is ever removed, the session itself should still be valid, just without a
   nickname/recognition link.

**`trusted_device` — new field, added for the device-nickname feature**: links a session to the
`TrustedDevice` row (if any) recognized during that login, so a custom nickname persists across
that device's *future* sessions rather than needing to be re-set every time. One known, inherent
consequence: a device's very first-ever session is never retroactively linked, since the matching
`TrustedDevice` row is created moments *after* the `Session` row during login — only the second
login onward produces a renameable session. Not a bug; a consequence of the call order this was
built with. See `DECISIONS.md`.

Concurrency (refresh): `Session.get_for_refresh()` runs inside the view's `transaction.atomic()` and
locks the session row (`select_for_update()`); the lookup, the user/active/`pca` checks and the rotation
are one unit, so simultaneous refreshes with the same cookie serialise on the row (the first rotates,
the rest become grace uses). Added in migration `users.0019_session_refresh_grace_window`, purely
additive and nullable, no backfill. The two new columns hold only a hash and a timestamp; the hash is
never returned by any API or written to any log or audit row.

Concurrency: `create_for_user()` locks the user row (`select_for_update()`) for the duration of
the check-evict-create sequence — without this, concurrent logins could both read the same
under-cap session count and race past the 3-session limit (a real bug that was found and fixed;
see `DECISIONS.md`).

---

## `user_social_accounts` (`UserSocialAccount`)

Links a `User` to a Google identity. (Facebook sign-in was removed in Prompt 27, 13 November 2026: migration `users.0018_remove_facebook_social_accounts` deleted every `facebook` row, none existed in the dev database, and narrowed the choices to Google. A person who had only a Facebook link is now an ordinary account with no password and no social link, so "Forgot password" works for them.)

**Schema**:
```
id, user (FK, CASCADE)
provider          CharField, choices ('google',)
provider_uid      CharField(200)
created_at
```

1. **Mutable?** No — effectively append-only. A link is created once at OAuth signup/first-link
   and never edited.
2. **Soft deleted?** No — hard-deleted alongside the user via `anonymize()`. No independent
   significance once the account is gone.
3. **Audit trail?** Login events via this provider are logged (`login_google`),
   not the linking itself as a separate event.
4. **Indexed?** Implicit unique index on `(provider, provider_uid)` — this is what makes
   "does this Google identity already have an account" a fast, safe lookup.
5. **Encrypted?** No — `provider_uid` is an opaque ID from Google, not a secret.
6. **Cascade behavior?** `CASCADE` from `User`.

---

## `trusted_devices` (`TrustedDevice`)

Recognizes a browser across logins — created/updated on **every** successful login (regular, 2FA,
and OAuth) as of the trusted-device rework, not only when a user explicitly opts into it.

**Schema**:
```
id, user (FK, CASCADE)
token_hash        CharField(64), unique  — SHA-256 of a random token in an httpOnly cookie
device_name       CharField(300), blank  — system-generated label, e.g. "Chrome on Windows"
custom_name       CharField(100), blank  — user-editable nickname, shown instead of device_name when set
skip_2fa          BooleanField, default False  — see note below
ip_address        GenericIPAddressField, nullable
created_at, expires_at, last_used_at
```

1. **Mutable?** Yes — `last_used_at`/`expires_at` extend on every match (a **sliding** 30-day
   window from last use, not fixed from creation), and `custom_name`/`skip_2fa` are user/flow
   editable.
2. **Soft deleted?** No — hard-deleted on expiry (weekly cleanup sweep) or when 2FA is fully
   disabled cancels the *skip_2fa* grant specifically (see below), not the row.
3. **Audit trail?** Indirectly — `new_device_login` (when a device is genuinely new) and
   `trusted_device_added` (when "don't ask again" is checked) are both logged.
4. **Indexed?** `token_hash` — the lookup that happens on every login.
5. **Encrypted?** No — same reasoning as `Session.refresh_token_hash`: a hash of a
   high-entropy random cookie token, no HMAC/dictionary-attack concern.
6. **Cascade behavior?** `CASCADE` from `User`. `SET_NULL` onto `Session.trusted_device` (a
   `Session` outlives a deleted `TrustedDevice`, just loses its nickname link).

**The `skip_2fa` distinction — this is the important design point on this table**: device
*recognition* (does this browser get a "new device" email) is now automatic and universal, for
every login. Whether a recognized device may *also* skip the 2FA prompt entirely remains a
separate, explicit opt-in (the "don't ask again on this device" checkbox at 2FA-verify time).
These used to be the same concept (this table originally existed only to serve 2FA-skipping); they
were deliberately split so that disabling 2FA (`toggle_2fa`'s disable branch) only needs to revoke
`skip_2fa` (`user.trusted_devices.update(skip_2fa=False)`) rather than deleting every recognized
device outright — the earlier behavior, deleting all rows, would have caused a burst of incorrect
"new device" emails for already-known devices the next time each logged back in. See
`DECISIONS.md` for the full history of this table's evolution.

---

## `email_change_requests` (`EmailChangeRequest`)

Backs the two-step (current-inbox confirmation → new-inbox confirmation) email-change flow.

**Schema**:
```
id, user (FK, CASCADE)
new_email                                  EmailField, blank
step1_token, step2_token                   CharField(128) each
step                                       CharField, choices (step1_pending / step1_clicked /
                                             step2_pending / completed / cancelled / expired)
step1_expires_at, step2_expires_at         DateTimeField (step2 nullable until step1 completes)
created_at, completed_at
```

1. **Mutable?** Yes — `step` advances through the flow on the same row.
2. **Soft deleted?** No — no long-term retention value once completed/cancelled/expired; not
   currently cleaned up automatically (worth a cleanup task if these accumulate).
3. **Audit trail?** Yes — `email_change_requested`, `email_change_step1`, `email_change_done`,
   `email_change_cancelled` are all logged.
4. **Indexed?** `(user, step)`, `step1_token`, `step2_token` — all three are lookup paths (the
   two tokens from email links, the combination for "does this user have a pending request").
5. **Encrypted?** No — tokens are compared via `hmac.compare_digest` (constant-time, fixed after a
   security audit found the original `!=` comparisons were a timing side-channel), but the tokens
   themselves aren't secrets requiring encryption at rest the way CNIC/NTN/PSEB are — they're
   single-use, short-lived, and their value is in being unguessable, not undisclosed.
6. **Cascade behavior?** `CASCADE` from `User`.

---

## `admin_sessions` (`AdminSession`, in `apps.admin_panel`)

Backs admin-panel login sessions at `admin.lanceraos.com`. Genuinely independent from
`apps.users.Session`, by design — quoting the model's own docstring verbatim:

```
Genuinely independent from apps.users.Session — an admin login must
never compete for the regular app's 3-concurrent-session cap (logging
into admin.lanceraos.com evicting a legitimate regular-app session
would be a real, undesirable side effect of sharing a model). Same
reasoning that gave TrustedDevice its own table rather than overloading
Session with a second purpose.
```

**Schema**:
```
id                     UUIDField, primary key
user                   FK to User, CASCADE
refresh_token_hash     CharField(64), unique  — SHA-256 of the raw admin refresh token
device_name            CharField(300), blank
ip_address             GenericIPAddressField, nullable
created_at             DateTimeField, auto_now_add
last_used_at           DateTimeField, auto_now_add
expires_at             DateTimeField
```

`MAX_ADMIN_SESSIONS_PER_USER = 2` (tighter than the regular app's 3 — "this is the
highest-privilege surface in the system," per the model's own comment). Default session lifetime
is 1 day (`ADMIN_REFRESH_DAYS` in `token_service.py`), deliberately short relative to the regular
app's 30/90-day sessions — an admin being forced to re-authenticate more often is the accepted
tradeoff for this privilege level.

1. **Mutable?** Yes — `rotate()` updates `refresh_token_hash`/`expires_at`/`last_used_at` on every
   token refresh (same row, not a new one, mirroring `apps.users.Session`); `touch()` bumps
   `last_used_at` alone.
2. **Soft deleted?** No — hard-deleted outright on logout, on admin-access revocation
   (`revoke_admin_access` deletes every `AdminSession` for that user immediately, not just blocking
   their next login), and via `cleanup_expired()`. A pure auth artifact with no retention value once
   it's no longer live, same reasoning as `apps.users.Session`.
3. **Audit trail?** Indirectly — `admin_login_success`, `admin_logout`, `admin_access_revoked`, etc.
   are logged to `AuditLog` by the views that perform them, not by this model itself.
4. **Indexed?** `(user, last_used_at)`, `refresh_token_hash`, `expires_at` — identical pattern to
   `apps.users.Session`.
5. **Encrypted?** No — `refresh_token_hash` is a plain SHA-256 hash of the raw refresh token, same
   reasoning as `Session.refresh_token_hash`: the token's own JWT-signing entropy makes a
   dictionary/HMAC concern moot, unlike CNIC/NTN/PSEB.
6. **Cascade behavior?** `CASCADE` from `User` — pure auth artifact, no independent value once the
   account is gone. (Deliberately not `SET_NULL` — unlike `AuditLog`, there's no reason for an
   admin session to outlive the account it belongs to.)

The `admin_sid` claim embedded on the admin access token (set only at admin-token-minting time,
required — never optional — by `AdminCookieJWTAuthentication`) is what stops a stolen regular-app
access token from being replayed against admin endpoints, or vice versa; see
`apps/admin_panel/authentication.py`'s module docstring for the full token-type-confusion
reasoning.

---

## `audit_log` (`AuditLog`, in `core`)

Shared across every module — not `apps.users`-specific. Immutable, append-only by design: "this
table needs to say what the system believed was true *at the time*, never edited afterward."

**Schema**:
```
id                UUIDField, primary key
user              FK to User, nullable, SET_NULL  — the account the event is ABOUT
actor             FK to User, nullable, SET_NULL  — who PERFORMED the action, only populated
                                                       when different from `user` (admin actions)
client            FK to clients.Client, nullable, SET_NULL  — set INSTEAD of `user` for a
                                                       CLIENT-facing notification (Client Notification
                                                       Bell, Client Portal Redesign Phase 5)
event             CharField(60)  — free-form, not a fixed choices list, deliberately
request_id        CharField(36), nullable
ip_address        GenericIPAddressField, nullable
user_agent        CharField(500), blank
metadata          JSONField, default dict
created_at
```

1. **Mutable?** No — never updated after creation. This is the one hard rule on this table.
2. **Soft deleted?** No deletion at all under normal operation.
3. **Audit trail?** This *is* the audit trail for the whole application.
4. **Indexed?** `(user, created_at)`, `(client, created_at)`, `(event, created_at)`,
   `(ip_address, created_at)`, `request_id` — plus the single-column index Django creates
   automatically on every `ForeignKey` (so `actor` alone is indexed too). See the correction below:
   there is **no** composite `(actor, created_at)` index, despite the pattern used for
   `user`/`client`/`event`/`ip_address`.
5. **Encrypted?** No — `metadata` should never contain raw secrets; sensitive request fields are
   redacted before logging (`core.observability.redact_sensitive_fields`).
6. **Cascade behavior?** `SET_NULL` on `user`, `actor`, and `client` — the log entry survives even
   if the account/client it describes (or the admin who performed the action) is later deleted.

**`client` (added Client Portal Redesign, Phase 5 — the Client Notification Bell):** a row has
exactly one of `user`/`client` set, never both — this table has no concept of an event belonging to
both a freelancer and a client at once. A string FK reference (`'clients.Client'`, not a direct
`from apps.clients.models import Client` at the top of `core/models.py`) deliberately keeps `core/`
itself free of any import from an app — the same "core is app-agnostic" discipline `core/events.py`
already documents for itself. `core.observability.log_event()` gained a matching `client=` kwarg;
every real writer of a client-scoped row is one of the new `@on(...)` handlers in
`apps/invoices/notifications.py` (see that file's own "Client Notification Bell" section) — never
`apps.clients` itself, since apps.clients cannot import the Invoice-related models those handlers
need. Read back exclusively by `apps/clients/views_portal_notifications.py`, a parallel,
portal-session-authenticated REST surface — the freelancer's own `core/notifications.py` always
filters on `user=request.user`, so a `client`-scoped row (`user_id=NULL`) can never match it,
regardless of any overlap in event-name spelling (there is none: every client-scoped event uses a
new, distinct `client_*`-prefixed string). Verified directly with a dedicated additive-migration
test (`core/tests/test_models.py`) proving an existing user-scoped query's result set is unchanged
before and after a client-scoped row is created, and vice versa.

**`actor` — correction: this document previously claimed this field was added during the
notification-bell work. That was wrong.** It was designed then (in `ADMIN_PANEL_DESIGN.md`, as a
proposal) but never actually implemented — the field genuinely didn't exist in the database until
the first real admin capability (user search/session management) was built, when a Claude Code
session correctly caught that an earlier instruction assumed it already existed, checked the real
model and migration history, found it didn't, and added it properly at that point instead of
applying a diff that would have silently broken every `log_event()` call in the application.
Every self-service call site leaves this `null`, since the actor and the subject are already the
same person captured in `user`. Only admin-initiated actions on someone else's account populate
it. **Resolved** (this document previously flagged this as unconfirmed): checked directly against
`core/migrations/0004_auditlog_actor.py` and `core/models.py`'s current `Meta.indexes` — the
migration is a bare `AddField`, no `AddIndex`/`index_together` operation, and `Meta.indexes` then listed
only `user`, `event`, `ip_address`, and `request_id` (today it lists those plus `client`, see item 4 above;
the `actor` column still has no composite index). The composite `(actor, created_at)` index was
never created; only the bare `actor` column exists, indexed solely via Django's automatic
single-column FK index. Filtering the admin audit-log viewer by actor (`views_audit.py`) or by
`admin_only=true` therefore does not benefit from a `created_at`-ordered composite index the way
the other three filters do — worth adding one if that view's actor-filtered query ever shows up as
slow at real data volume.

**`event` is deliberately free-form, not an enum**: a fixed choices list here would mean editing
`core/models.py` for every future module's events, or every module reinventing its own event log —
exactly the duplication this table exists to avoid. Each app documents its own event-name
constants near its own `log_event()` call sites instead.

---

## `api_request_logs` (`ApiRequestLog`, in `core`)

One row per HTTP request, written by `core.middleware`. A developer debugging tool, distinct from
`AuditLog` — deliberately kept out of the notification/admin-facing UI.

**Schema**:
```
id, request_id (unique)
user               FK, nullable, SET_NULL
method, path, status_code
ip_address, user_agent
request_body       JSONField, nullable  — only for a FAILED request (status >= 400) and never for a view marked
                                         @no_request_body_log; redacted, then shortened (<= 4,000 characters);
                                         NULL after REQUEST_BODY_RETENTION_DAYS (30) and when the user is anonymized
response_body      JSONField, nullable  — only populated when status_code >= 500, shortened the same way
duration_ms
created_at
```

1. **Mutable?** No — append-only, one row per request.
2. **Soft deleted?** No. The ROWS are not cleaned up (that retention is a separate decision); the two body columns are set
   to NULL after 30 days by `core.tasks.scrub_old_request_bodies` and by `User.anonymize()` (06 December 2026).
3. **Audit trail?** This is the *technical* trail (what happened at the HTTP level), distinct from
   `AuditLog`'s *security-event* trail.
4. **Indexed?** `(user, created_at)`, `(status_code, created_at)`, `created_at`.
5. **Encrypted?** No — but request bodies are redacted for sensitive fields before storage; full
   response bodies are only ever captured on 5xx errors specifically (logging every response body
   at scale is mostly noise and mostly PII).
6. **Cascade behavior?** `SET_NULL` on `user`.

---

## `ai_call_logs` (`AiCallLog`, in `core`)

One row per `core.ai.run_ai_task()` call — successful or not, including calls that never reached Groq (kill
switch, plan gate, per-user limit). Written only by `core/ai.py`, and never allowed to raise into the caller.
Exists so a dead model id, a rate-limit problem or a runaway feature shows up in data (not found by luck), and as
measured evidence for the project report. **It stores sizes, never content**: no prompt text, no model output, no
job descriptions, no client data (users' business data). Added 02 November 2026 (migration `core.0006_aicalllog`).

**Schema**:
```
id
user               FK, nullable, SET_NULL  — null for system calls (e.g. the model check)
feature            CharField(60)   — snake_case id, e.g. proposal_generate
model              CharField(100)  — the model id requested
ok                 BooleanField
failure_reason     CharField(30), blank when ok — one of core.ai.AI_FAILURE_REASONS
latency_ms, attempts (HTTP attempts; 0 if Groq was never called), http_status (nullable)
finish_reason      CharField(20), blank
prompt_tokens, completion_tokens, total_tokens   nullable — from Groq's `usage`
input_chars, output_chars                        sizes only
request_id         CharField(36), blank — ties the call to the HTTP request that caused it
created_at
```

1. **Mutable?** No — append-only, written once after the call finishes.
2. **Soft deleted?** No — operational telemetry with no financial or legal significance. **No retention policy
   yet** (same as `api_request_logs`); rows are small, add a cleanup task before volume matters.
3. **Audit trail?** This table *is* the trail for AI calls. It is not also written to `AuditLog` (an AI call is
   not a state change).
4. **Indexed?** `(feature, created_at)`, `(user, created_at)`, `created_at`.
5. **Encrypted?** No — nothing sensitive is stored, by rule: do not add a column that holds prompt or reply text.
6. **Cascade behavior?** `SET_NULL` on `user` — deleting or anonymizing an account must not erase usage
   statistics, and the row holds no content.

"Fallback rate" in the project evaluation is the share of calls with `ok = False` for features that degrade; the
table does not record whether a caller actually used a fallback.

---

## `proposals` (`Proposal`, in `apps.proposals`)

A freelancer's proposal to a client, usually started from a pasted job post. Added 02 November 2026 (migration
`proposals.0001_initial`; part 2's columns in `proposals.0002_proposal_part2_fields`). Field names and money arithmetic
deliberately mirror `invoices` so the conversion to an invoice is a lossless copy; `Proposal.recalculate_totals()` is
pinned to `Invoice.recalculate_totals()` by a drift test.

**Schema**:
```
id
user               FK, CASCADE (same as invoices.user), related_name='proposals'
client             FK to clients.Client, nullable, SET_NULL — OPTIONAL: a proposal often exists before the client does
client_name, client_email, client_company   blank allowed; snapshotted from `client` on create / when it changes
title (200), tone (professional|friendly|technical)
job_description, my_experience, body        TextField, plain text
ai_tips            JSONField list of strings; ai_generated_at (nullable), ai_model — how the CURRENT body was produced
currency (3), scope_sections (JSON: [{title, text}]), payment_terms
tax_rate, discount_amount, subtotal, tax_amount, total   same Decimal types as invoices
valid_until        DateField, nullable
status             draft|sent|viewed|accepted|declined|withdrawn. Expiry is NEVER stored: Proposal.is_expired is
                   computed on read (sent/viewed and valid_until < today)
view_token         CharField(32), unique, indexed, generated in save(); never a key in any owner serializer — the
                   owner's detail carries it only inside `public_url` (None for a draft)
-- added in 0002 (part 2), all nullable/blank so existing draft rows migrate with no data step --
proposal_number    CharField(30), nullable; PRO-YYYY-NNNN, assigned at send under the User-row lock;
                   UNIQUE (user, proposal_number) — NULLs are distinct in PostgreSQL, so drafts do not collide
sent_via           CharField(10) email|link, blank until sent
sent_at, viewed_at, responded_at, withdrawn_at   DateTimeField, nullable; viewed_at = the FIRST client view only
response_message   TextField, blank; the client's optional note, plain text, at most 1000 characters (serializer)
response_ip        GenericIPAddressField, nullable; validated IP only (anything else is stored as NULL)
response_user_agent CharField(500), blank
converted_invoice  FK to invoices.Invoice, nullable, SET_NULL, related_name='source_proposals'
created_at, updated_at
```

`response_ip` and `response_user_agent` hold the CLIENT's data (evidence of who accepted/declined). They are written
only when the client answers — never on a plain view — and are never returned by any API. (`core.ApiRequestLog` records
every request's IP generically; that is a separate table.)

1. **Mutable?** Content only while `draft` (enforced server-side, 403). After that only the lifecycle fields change
   (status, the timestamps, the client's answer, `converted_invoice`, and `client` when a conversion saves the client).
2. **Soft deleted?** No. Only drafts can be hard-deleted; a sent/answered proposal is a record (it is withdrawn, never deleted).
3. **Audit trail?** Yes, every transition, in `core.AuditLog`: `proposal_created` (+ `duplicated_from`), `proposal_deleted`,
   `proposal_ai_generated`, `proposal_sent`, `proposal_viewed`, `proposal_accepted`, `proposal_declined` (these two with the
   client's IP and user agent as the row's request metadata), `proposal_withdrawn`, `proposal_converted` — ids, numbers,
   method and counts only, never any text. Always written, whatever the notification toggles. The bell rows are separate:
   `proposal_accepted_notice` / `proposal_declined_notice`, written only when `notif_client_messages` is on.
4. **Indexed?** `(user, status)`, `(user, created_at)`, unique indexed `view_token`, unique `(user, proposal_number)`, and the
   implicit index on `converted_invoice`.
5. **Encrypted?** No — business text and prices; no credentials. (Contact details are stored in the clear, as on invoices.)
6. **Cascade behavior?** `user` CASCADE (accounts are anonymised, never hard-deleted, so it does not fire in practice);
   `client` SET_NULL (the snapshot keeps the proposal readable); `converted_invoice` SET_NULL (deleting the draft invoice
   leaves the accepted proposal intact and lets it be converted again).

**Migration `proposals.0002_proposal_part2_fields`** (02 November 2026): ten `ADD COLUMN`s (all NULL or with a blank default),
one `UNIQUE (user_id, proposal_number)` constraint, one FK index. Run forward and backward on PostgreSQL with draft rows
present: rows preserved both ways, new columns NULL/blank after the forward step.

---

## `proposal_items` (`ProposalItem`, in `apps.proposals`)

A priced line on a proposal; a field-for-field copy of `invoice_items` (`description` 300, `quantity` 8,2, `unit_price`
10,2, `total` 12,2 computed on save, `sort_order`). Prompt 02 called the order column `position`; it is `sort_order` so
part 2's conversion copies it unchanged.

1. **Mutable?** Yes while the parent is a draft; the view replaces the whole list on update (like invoices).
2. **Soft deleted?** No — a removed line has no record value.
3. **Audit trail?** None per row; covered by the parent's events.
4. **Indexed?** Implicit FK index only; always read for one proposal ordered by `sort_order`.
5. **Encrypted?** No.
6. **Cascade behavior?** `proposal` CASCADE.

---

## `notification_reads` (`NotificationRead`, in `core`)

Per-user, per-notification UI state (read/dismissed) for the notification bell — deliberately kept
off `AuditLog` itself, which must stay immutable.

**Schema**:
```
id, user (FK, CASCADE, now nullable — see below)
client            FK to clients.Client, nullable, CASCADE  — the client-side counterpart to `user`
audit_log         FK to AuditLog, CASCADE
read_at           DateTimeField, auto_now_add
dismissed_at      DateTimeField, nullable
```
`unique_together = [['user', 'audit_log'], ['client', 'audit_log']]` — one row per user (or per
client) per notification.

1. **Mutable?** Yes — `dismissed_at` is set after creation, on dismiss.
2. **Soft deleted?** N/A — this table itself *is* the soft-delete mechanism for notifications: a
   dismissed notification is hidden from the bell (`list_notifications` filters it out) while its
   underlying `AuditLog` row stays completely untouched. Verified directly, not just designed this
   way: dismissing a notification removes it from the API response while a direct database query
   confirms the `AuditLog` row is still present, unchanged.
3. **Audit trail?** N/A — this table exists specifically *because* the real audit trail
   (`AuditLog`) must never carry mutable UI state like read/dismissed.
4. **Indexed?** Implicit via both `unique_together` constraints (each also serves as the lookup
   index for "has this user/client seen this notification").
5. **Encrypted?** No — carries no sensitive data of its own.
6. **Cascade behavior?** `CASCADE` from `User`, `Client`, and `AuditLog` — if any of them is gone,
   the read-state record has no meaning either.

**`client` + `user` now nullable (added Client Portal Redesign, Phase 5 — the Client Notification
Bell):** mirrors `AuditLog.client`'s own user/client split immediately above — a row has exactly one
of the two set, never both. `user` was a required FK before this pass; loosening it to nullable is
purely additive (every pre-existing row already had `user` set, so nothing already in the database
is affected) and was the one schema change genuinely required to let a client-scoped row exist in
this table at all. `apps/clients/views_portal_notifications.py`'s mark-read/mark-all-read/dismiss
endpoints are the only real writers of a `client`-scoped row, mirroring `core/notifications.py`'s
own three equivalents exactly, just keyed by `client=` instead of `user=`.

---

## `exchange_rate_snapshots` (`ExchangeRateSnapshot`, in `apps.payments`)

One row per day, capturing the full USD-anchored rate table from `open.er-api.com` — the minimal
foundational slice of Module 3 (Payments + Expenses + P&L) built ahead of that module's real scope,
specifically so Module 2 (Invoices/Clients) has a real currency-conversion anchor to build against.
See `INVOICES_CLIENTS_TECHNICAL_SPEC.md` Section 4.

**Schema**:
```
id             UUIDField, primary key
date           DateField, unique, db_index=True
rates_to_usd   JSONField — value of 1 unit of that currency in USD, e.g.
                {"PKR": 0.0036, "EUR": 1.08, "GBP": 1.27, "USD": 1.0}
source         CharField — 'open.er-api.com'
fetched_at     DateTimeField
```

1. **Mutable?** No — append-only, one row per date. The daily `fetch_exchange_rates` Celery task
   checks for an existing row for today's date before creating a new one; it never updates an
   existing row in place.
2. **Soft deleted?** No — reference data with no deletion path at all.
3. **Audit trail?** N/A — fetched by a scheduled task, not a user action, so there's no actor for
   `core.AuditLog` to attribute it to.
4. **Indexed?** `date` — both the daily-fetch idempotency check and every "most recent snapshot"
   lookup filter on this field.
5. **Encrypted?** No — exchange rates aren't sensitive data.
6. **Cascade behavior?** N/A as of this table's creation — nothing FKs to it yet. The spec's planned
   `Invoice.exchange_rate_snapshot` FK (Module 2) will use `SET_NULL`, since an invoice must survive
   a snapshot row being pruned long after the fact.

**Anchor-currency design, not v1's PKR-hardcoded approach**: `rates_to_usd[X]` is the value of one
unit of currency X in USD, so any currency pair converts by routing through USD (via
`core.money.Money.convert()`) rather than needing a direct rate for every pair, and adding a new
currency later is a data change (the next day's fetch just includes it) — never a migration. The
daily fetch task (`apps.payments.tasks.fetch_exchange_rates`, Celery Beat at 8:00 AM PKT) captures
the API's full rate table, not just PKR/EUR/GBP, at no extra API cost.

**Inversion direction — the one thing worth double-checking here**: `open.er-api.com` returns
USD→X rates (1 USD = `api_rate` units of X). This table stores the opposite direction (1 unit of X
= `rates_to_usd[X]` USD), so the fetch task inverts every rate (`1 / api_rate`) before storing.
Getting this backwards would silently corrupt every downstream conversion — verified with a manual
sanity check before shipping (PKR at `api_rate≈278.5` inverts to `≈0.0036` USD/PKR; EUR at
`api_rate≈0.92` inverts to `≈1.09` USD/EUR — both the right order of magnitude) and covered by
`apps/payments/tests.py`.

---

## `payments` (`Payment`, in `apps.payments`)

The income ledger (Payments core, 07 November 2026): **every amount of money received is exactly one row here.** An invoice does not
own money, it allocates part or all of a payment to itself through `invoice_partial_payments.payment`. A payment may exist with no
invoice (a freelancer paid through Payoneer or Wise with nothing invoiced), and one payment may be split across several invoices.

**Schema**:
```
id                      UUIDField, primary key
user                    FK -> User, PROTECT, related_name 'payments'
amount                  Decimal(12,2), CHECK amount > 0
currency                CharField(3), no choices= (validated against the latest snapshot, like everywhere)
payment_date            DateField (PKT date; not in the future, not before 2010-01-01 — enforced in the serializer)
source                  CharField(20), 7 choices (payoneer, wise, jazzcash, easypaisa, bank, cash, other) — apps/payments/constants.py
counterparty            CharField(200), blank — plain text
notes                   CharField(300), blank — plain text
origin                  CharField(10): manual | invoice | import
rate_to_usd             Decimal(18,10), null — value of 1 unit of `currency` in USD on (about) payment_date; USD always exactly 1
rate_basis              CharField(10): exact (same-day snapshot) | nearby (within 7 days) | estimated (nearest, older/farther) | none
exchange_rate_snapshot  FK -> ExchangeRateSnapshot, SET_NULL, null, related_name '+'
created_at / updated_at
db_table 'payments'; ordering -payment_date, -created_at; index payments_user_date_idx (user, -payment_date)
```

1. **Mutable?** Limited. A payment with any allocation can change only `counterparty` and `notes`; a free one can change everything
   (the rate is recomputed when currency or date change). Checked in `services.update_payment` under `select_for_update()`.
2. **Soft deleted?** No — hard delete plus a full-snapshot `AuditLog` row (`payment_deleted`: amount, currency, date, source, origin).
   A soft-deleted row would silently block re-importing the same transaction later and every reader would need `deleted_at IS NULL`.
   Same precedent as `InvoicePartialPayment` undo. A payment recorded on an invoice is removed only by that invoice's Undo payment.
3. **Audit trail?** Yes: `payment_created` (manual only — invoice-recorded payments are covered by the invoice events), `payment_updated`
   (changed field names; old/new for amount, currency, date, source; never the free text), `payment_deleted`, `payment_linked`,
   `payment_unlinked`.
4. **Indexed?** `(user, -payment_date)` — every list, summary and report filters on both.
5. **Encrypted?** No — amounts and dates are not credentials; counterparty and notes are short plain text the owner typed.
6. **Cascade behavior?** `user` PROTECT (a financial record: account deletion anonymizes the user, never removes the row);
   `exchange_rate_snapshot` SET_NULL (a pruned snapshot must not take a payment with it; readers fall back to the current snapshot).
   Allocations point here with PROTECT.

**The historical-rate rule.** A payment stores the rate of the snapshot NEAREST its own `payment_date` (tie goes to the earlier one; a
nearer snapshot lacking the currency is skipped for the other side). Reports convert with that SAME snapshot for both legs, so a past
month's total does not change when today's rate changes (`apps.payments.ledger`). Honest limit: snapshots exist only from the day the
daily fetch started, so older payments are `estimated`, and the summary API reports how many (`estimated_count`).

**Not in the ledger:** refunds. An invoice refund has no date of its own (the known "refunds aren't netted out" gap), so the ledger is
gross receipts; a refund ledger is future work.

---

## `clients` (`Client`, in `apps.clients`)

The Client CRM, built ahead of `apps.invoices` (which doesn't exist yet — see
`INVOICES_CLIENTS_TECHNICAL_SPEC.md` Section 3). No FK to Invoice exists here at all; the future
`Invoice.client` FK will point at this table with `SET_NULL`.

**Schema**:
```
id                          UUIDField, primary key
user                        FK → User, CASCADE
name / email / company / address / phone / country
default_currency            CharField(3), no choices= — see note below
default_payment_terms       PositiveIntegerField, default=30
notes                       TextField, blank — a single freeform field on the client card itself,
                              distinct from the structured ClientNote model below
is_active                   BooleanField, default=True — archive flag
is_flagged / flag_reason / flag_type / flagged_at   — manual flagging only
auto_flagged                BooleanField, default=False — reserved, no logic fires yet
portal_token                CharField(32), unique, db_index=True — persistent magic-link credential
initial_portal_link_sent_at DateTimeField, null=True — one-shot marker, Client Portal Redesign Phase 1
                              (see its own entry below)
tags                        ManyToManyField(ClientTag, blank=True)
created_at / updated_at
```

1. **Mutable?** Yes — a live CRM record, edited from the client detail page.
2. **Soft deleted?** No — archived via `is_active`, not deleted. Deletion is a separate, explicit,
   invoice-preserving-by-default action (matching v1's `keep_invoices` choice) that belongs to a
   later prompt once `apps.invoices` exists to actually offer that choice.
3. **Audit trail?** Via `core.events` (`ClientCreated`/`ClientArchived`/`ClientFlagged`), not a
   bespoke log — no handlers are subscribed yet (see `core/events.py`'s own docstring); a no-op
   `emit()` today is correct, not a bug. Turning these into real `core.AuditLog` rows happens when
   this module's notification/audit-log integration is built.
4. **Indexed?** `(user, is_active)`, `(user, email)`, `portal_token` (implicit via `unique=True`).
5. **Encrypted?** No — no CNIC/NTN-class data lives on this model.
6. **Cascade behavior?** `CASCADE` from `User` (a deleted/anonymized user's clients have no
   independent meaning). The future `Invoice.client` FK will be `SET_NULL` in the other direction.

**`default_currency` has no `choices=`, deliberately** — the same fix already applied to
`ExchangeRateSnapshot`. Validated at write time in `apps.clients.serializers.validate_currency_code`
against the most recent `ExchangeRateSnapshot.rates_to_usd` keys (plus `'USD'`, always valid even
before a single snapshot exists), so adding a currency later is a data change, never a migration.

**`portal_token`** is generated in `Client.save()` (via `secrets.token_urlsafe(16)`, uniqueness
checked in a loop against real collisions) only when blank — an explicitly-supplied value is never
overwritten. This is the actual magic-link credential for the future client portal ("view all
invoices with this freelancer"), not a session token — it's persistent and non-expiring by design.

**`payment_stats` (property, not a column)** — `Client.compute_payment_stats()` (zero-argument form:
the `payment_stats` property) calls `apps.clients.scoring.compute_reliability_stats()` over the client's
invoices (the `invoices` reverse accessor apps.invoices defines; read from the prefetch cache when
the caller used `prefetch_related('invoices')`). Every money figure is denominated in the client's own
`default_currency`, converted with `core.money.convert_amount`. Returns `currency`, `total_invoiced`/
`total_paid`/`invoice_count` (drafts, cancelled, refunded excluded — corrected 02 October 2026; they used
to be raw cross-currency sums that included drafts), `outstanding`, `overdue_amount`, `overdue_count`,
`unconverted_count`, `reliability_score` and `reliability_breakdown`. **No schema change** — the
2 October 2026 Clients-list alignment work added no model field, index or migration (the
`filter=with_overdue`/`sort=total_invoiced|overdue` annotations run against the existing `invoices`
table; an index was not added — see DECISIONS.md for the measurement and the proposal). See
`DECISIONS.md` for the reliability-score formula and the metric-definitions table.

**`flag_type` choices** — `payment_risk`/`communication`/`other`. Reconstructed for v2; v1's
original flag-type choice set wasn't available in this session (see `DECISIONS.md`). Kept
deliberately small; extend via migration if a real business need for finer-grained categories
emerges.

**`initial_portal_link_sent_at`** — added Client Portal Redesign, Phase 1 (`DECISIONS.md`, 22
September 2026). Set once, the first time a saved client's invoice is actually sent THROUGH
LANCERAOS ITSELF (`apps.invoices.views._send_invoice_now`, the one function shared by the real
`/send/` action, the combined finalise-and-send action, and recurring auto-send — see that
function's own `_maybe_send_initial_portal_link_email` for the real call site). Never set for a
one-time client (`invoice.client_id` is `None` — no `Client` row exists to persist this against).
Applying the table's own 6-question framework to this one field specifically, since it's genuinely
different in shape from every other field on this model:
1. **Mutable?** Written exactly once, from `None` to a real timestamp — never cleared, never
   updated again after that (an at-most-once guarantee, not a "retry until success" one — see
   `DECISIONS.md` for why this deliberately does NOT mirror
   `apps.invoices.models.Invoice.formal_notice_sent_at`'s own success-gated precedent).
2. **Soft deleted?** N/A — not a row, a single nullable column.
3. **Audit trail?** No `core.AuditLog` entry and no notification-bell entry — see `EMAILS.md`'s own
   row for this email, which has neither either (matching that document's own honest "None
   currently" precedent for `send_account_deleted_email`, not a gap unique to this field).
4. **Indexed?** No — never queried by its own value (no "find all clients who have/haven't received
   this yet" screen exists), only ever read/written per-client inside one request.
5. **Encrypted?** No — a plain timestamp, no PII/credential content.
6. **Cascade behavior?** N/A — lives on `Client` itself, inherits that row's own `CASCADE` from
   `User`.

---

## `client_notes` (`ClientNote`, in `apps.clients`)

Structured, authored notes — distinct from `Client.notes` (the single freeform field on the client
card itself above). Private, never client-visible.

**Schema**: `id`, `client` (FK, `CASCADE`), `author` (FK → `User`, `CASCADE`), `content`,
`created_at`, `updated_at`.

1. **Mutable?** Yes — `content`/`updated_at` change on edit.
2. **Soft deleted?** No — a real, immediate hard delete; no business/legal significance to
   preserving a dead private note.
3. **Audit trail?** No dedicated `AuditLog` rows — low-stakes freelancer-private scratch notes, not
   the class of action `CLAUDE.md`'s audit rules target.
4. **Indexed?** `(client, created_at)` — the note list is always scoped to one client, by recency.
5. **Encrypted?** No.
6. **Cascade behavior?** `CASCADE` from both `Client` and `User` — a note has no meaning independent
   of the client it's about or the freelancer who wrote it.

---

## `client_tags` (`ClientTag`, in `apps.clients`)

Minimal, user-scoped label. Named as owned by `apps/clients/` in the decisions doc but never fully
designed there; this is the real implementation.

**Schema**: `id`, `user` (FK, `CASCADE`), `name` (CharField(40)), `color` (CharField(7), validated
as a hex value via `RegexValidator`). `unique_together = [('user', 'name')]`.

1. **Mutable?** Yes — name/color editable by their owner.
2. **Soft deleted?** No — a tag with no clients attached has no residual meaning; hard delete is
   correct.
3. **Audit trail?** No — a cosmetic organizational label, not a security- or finance-relevant action.
4. **Indexed?** Implicit via the `unique_together(user, name)` constraint — also serves as the
   lookup index for "does this user already have a tag with this name" (enforced at both the
   serializer layer, for a clean 400, and the database layer — verified directly with a real
   `IntegrityError` test, not just assumed from the serializer check).
5. **Encrypted?** No.
6. **Cascade behavior?** `CASCADE` from `User`. Removing a tag detaches it from every `Client`
   automatically via the M2M table — no separate cleanup needed.

---

## `client_portal_sessions` (`ClientPortalSession`, in `apps.clients`)

Step 11 — Client Portal Authentication. Structurally mirrors `apps.users.models.TrustedDevice`,
scoped to `(client, device)` instead of `(user, device)`: a client's browser session on the portal,
distinct from `Client.portal_token` itself (the persistent, non-expiring magic-link credential —
already existed since Step 3 — that *mints* these sessions via `issue_or_renew_session`, never a
session in its own right).

**Schema**:
```
id, client (FK, CASCADE)
token_hash        CharField(64), indexed  — SHA-256 of a random token in an httpOnly cookie, never stored raw
device_name       CharField(300), blank  — system-generated label, e.g. "Chrome on macOS"
ip_address        GenericIPAddressField, nullable
user_agent        CharField(500), blank  — raw User-Agent header, display-only
created_at, last_used_at, expires_at
revoked_at        DateTimeField, nullable  — set by logout/logout-everywhere; row kept for history
```

1. **Mutable?** Yes — `last_used_at`/`expires_at` extend on every authenticated portal request (a
   **sliding** 60-day window from last use, not fixed from creation — the same mechanic
   `TrustedDevice` already uses at 30 days), `revoked_at` set once on logout.
2. **Soft deleted?** N/A — `revoked_at` IS the soft-delete; a revoked row is kept (a future portal
   "sessions" list, mirroring Settings > Sessions) rather than deleted.
3. **Audit trail?** Not wired to `core.AuditLog` this step — no admin- or security-relevant surface
   reads client-portal session history yet. Revisit if/when the portal grows its own session-
   management UI.
4. **Indexed?** `token_hash` (the hot lookup path, every authenticated portal request), `(client,
   revoked_at)` (a client's own session list / logout-everywhere).
5. **Encrypted?** No — `token_hash` is a one-way SHA-256 hash, identical treatment to
   `Session.refresh_token_hash` / `TrustedDevice.token_hash` — nothing here needs to be reversible.
6. **Cascade behavior?** `CASCADE` from `Client` — a session has no meaning independent of the
   client it authenticates.

**Session lifecycle** (`apps/clients/portal.py`): `issue_or_renew_session(client, request, response)`
extends an existing session for the SAME client if the request's cookie already resolves to one
(no redundant duplicate row for the same browser re-visiting the same magic link), otherwise mints a
brand-new session and sets its cookie. `resolve_session_from_request(request)` is the read-path
equivalent used to authenticate an ongoing portal request — verifies the cookie against a real,
non-revoked, non-expired row, refreshes `last_used_at`/`expires_at` on success (the sliding-window
mechanic), returns the `Client`. `revoke_session`/`revoke_all_sessions_for_client` back
logout/logout-everywhere.

**The freelancer-own-session guard** (`portal.is_freelancer_previewing_portal`) is a standalone,
tested function built this step but **not yet wired to any real call site** — it detects whether the
SAME browser carries both a valid `apps.users` session (the freelancer's own login) and a valid
portal session at once (the freelancer previewing their own client's portal without logging out
first), but its real consumers — skipping the invoice Sent→Viewed transition, skipping
`InvoiceViewEvent` logging, labeling a comment/claim as "you, previewing" — all need real
Invoice/InvoiceViewEvent/InvoiceComment data apps.clients deliberately doesn't reach into. Wiring
happens in Steps 12-14. See `DECISIONS.md`.

---

## `invoices` (`Invoice`, in `apps.invoices`)

The Invoice Core, per `INVOICES_CLIENTS_TECHNICAL_SPEC.md` Section 5 — ported from
`v1-reference/apps/invoices/models.py` where v1 already had a correct, working implementation
(invoice numbering, `recalculate_totals()`, the core shape of `update_paid_status()`), adjusted for
the anchor-currency design and the no-stored-`overdue` fix. Step 4 built the models only; Step 5
added the CRUD + lifecycle endpoint surface (create/edit/finalise/mark-sent/mark-paid/payments/
undo/cancel/refund/bad-debt/duplicate/toggle-reminders/pause-resume-recurring/timeline/summary/
aging-report/exchange-rate/presets). Step 7b built the real `GET .../pdf/` render pipeline
(`apps/invoices/pdf_generator.py`) and wired it into `mark-sent`'s one-time store. Real `/send/`
(needs `send_email()`, Step 10) remains deliberately unbuilt, not stubbed.

**Schema** (grouped by purpose): `id` (UUID PK), `user` (FK, `CASCADE`), `client` (FK →
`clients.Client`, `SET_NULL`, nullable), `invoice_number` (see uniqueness note below), `status`
(9 choices — see below), `sent_via_platform`, `base_template` (plain `CharField`, choices
`professional`/`minimal`/`modern`, nullable — **Post-Reversion Polish, 12 September 2026**:
replaces the old `design` FK to `InvoiceDesign`, which is itself now removed — see this table's
own former `invoice_designs` entry, now marked TABLE REMOVED, and DECISIONS.md's second 12
September 2026 entry. Assigned at CREATE time from `FreelancerProfile.invoice_template`
(`apps.invoices.views.invoice_create`), never reassigned afterward — the same frozen-at-creation
guarantee the old FK gave, just without a row to point at. `_finalise_invoice` backfills it for
any pre-existing draft that predates the field. A still-`draft` invoice with `base_template=NULL`
that predates a preference being set will still show the user's CURRENT preference in its own LIVE
preview (`pdf_generator._effective_base_template`'s read-time fallback, draft-status only, never
persisted here) without this column ever actually changing. Query this column directly to know
what's frozen; query a draft's live render to know what it currently PREVIEWS as — the two can
legitimately differ for an un-finalised draft. **Template Gallery Foundation, 13 September 2026**:
`choices` are now generated directly from `apps.invoices.template_manifest.TEMPLATES` (same app,
direct import — no dependency-direction concern the way `FreelancerProfile.INVOICE_TEMPLATE_CHOICES`
has) rather than a third hand-written copy of the 3-entry list; includes every manifest key
regardless of `selectable`, since a retired template must remain a valid, renderable value for any
invoice already frozen onto it. Real dev-database check before this pass: all 113 real invoices
have `base_template=NULL` — every one predates `invoice_create`'s own assignment code and none has
been finalised since, so all render via `DEFAULT_TEMPLATE` fallback (`professional`) today; not a
bug, just a fact worth knowing before assuming this column reflects real usage. **20-Template
Import, Batch 1, 14 September 2026**: real `choices` now number 7, not 3 —
`professional`/`minimal`/`modern` (unchanged keys; `professional`/`modern`'s gallery LABELS changed
to "Ledger"/"Nova", label-only, see DECISIONS.md) plus 4 new tier-prefixed keys, `free_essential`/
`free_clean`/`free_classic`/`free_simple`. All still generated directly from the manifest — no
schema change, a real choices-only migration (`0017_alter_invoice_base_template`)). **20-Template
Import, Batches 2-5 (14-15 September 2026, COMPLETE)**: each subsequent batch added its own real
choices-only migration in the same pattern (no schema change, ever — only the generated `choices`
tuple grows) — `0018`/`0019` (Batch 2/3's own free-tier keys), `0020` (Batch 4's 7 pro-tier keys),
`0021` (Batch 5's final 3 pro-tier keys, FINAL). Real, final count: **23 total choices, 22
selectable** (legacy `minimal` retired, `selectable: False`, but still a valid choice value here —
see this table's own note above on why a retired template must stay renderable). A real dev-
database check as of Batch 1 found all 113 real invoices with `base_template=NULL`; not re-checked
against the live dev database in every later batch, since nothing about this column's own
assignment logic (`invoice_create`/`_finalise_invoice`) changed after Batch 1 — only the set of
values it can legally hold grew.
`view_token` (unique, indexed), `client_name`/`client_email`/`client_company`/
`client_address`/`client_phone` (immutable snapshot at creation), `currency` (CharField(3), no
`choices=`), `subtotal`/`tax_rate`/`tax_amount`/`discount_amount`/`total`/`amount_paid`/`refunded_amount` (Decimal(12,2), default 0 — set once by Refund,
never accumulated),
`rate_to_usd_at_issue` (Decimal(10,6), nullable — **invariant: a non-draft USD invoice always stores 1**,
enforced by `Invoice.save()` and backfilled by migration `0022_backfill_usd_rates`; non-USD and draft rows may
legitimately be NULL), `exchange_rate_snapshot` (FK →
`payments.ExchangeRateSnapshot`, `SET_NULL`, nullable), `pdf_url`/`pdf_generated_at`/`pdf_public_id` (CharField(200), blank — the Cloudinary public id kept beside the URL so a
re-upload overwrites the same asset),
`issue_date`/`due_date`/`paid_date`/`sent_at`, `notes`/`terms`, `reminders_enabled`/
`reminder_count`/`last_reminder_sent_at`, `late_fee_enabled`/`late_fee_rate`, `is_recurring`/
`recurring_interval_days`/`recurring_auto_send`/`recurring_paused`, `parent_invoice` (self FK,
`SET_NULL`), `next_recurring_date`, `recurring_failure_count` (new, Step 16 —
`0010_invoice_formal_notice_sent_at_and_more.py`; consecutive failed generation attempts, reset to 0
on success, triggers an auto-pause at 3), `escalation_required`/`escalation_dismissed`,
`is_one_time_client`, `pre_payment_status`, `client_acknowledged`/`client_acknowledged_at`,
`formal_notice_sent_at` (new, Step 17 — same migration; one-shot timestamp, same pattern as
`finalised_at`/`sent_at`, never blocks a deliberate second send), `created_at`/`updated_at`.

**`rendered_design_snapshot` — REMOVED, 12 September 2026 (Post-Reversion Polish)**: this JSONField
existed to protect a finalized invoice's render from a LATER edit to its design's free-canvas
content (`design_data`/`color_variant`) — content that no longer exists anywhere in this codebase.
Confirmed unused by any code path (never populated, never read) before removal in the same
migration that dropped `InvoiceDesign` (`apps.invoices.0016_remove_invoice_design_model`). See
DECISIONS.md's second 12 September 2026 entry.

**`status` choices** (exactly 9, no `overdue`): `draft`, `created`, `sent`, `viewed`,
`partially_paid`, `paid`, `cancelled`, `refunded`, `bad_debt`. `days_overdue` stays a pure
read-time `@property` layered on top — never a stored value.

1. **Mutable?** Yes — the most actively-updated table in this module.
2. **Soft deleted?** No — `cancelled`/`refunded`/`bad_debt` are real terminal statuses, not
   soft-delete. Hard delete only permitted pre-Sent, enforced at the view layer (a later step).
3. **Audit trail?** Every status transition and payment action emits an event via `core.events`
   (handler wiring is a later step — see `core/events.py`'s own docstring).
4. **Indexed?** `(user, status)`, `(user, due_date)`, `(status, due_date)`, `next_recurring_date`,
   `view_token` (implicit via `unique=True`), `(user, invoice_number)` (implicit via
   `unique_together` — see the bug note below).
5. **Encrypted?** No.
6. **Cascade behavior?** `CASCADE` from `User`; `SET_NULL` from `Client`, `InvoiceDesign`, and
   `ExchangeRateSnapshot`; self-referential `parent_invoice` is `SET_NULL`.

**A real bug found while writing this step's own tests, not carried forward from v1 on faith**: v1's
`invoice_number` was a bare `unique=True` CharField — globally unique across every user, even though
`generate_invoice_number()` only ever checks for collisions within one user's own invoices. Two
different users' first invoice of the same year both compute the identical string
`INV-2026-0001`; in v1's schema, whichever one saved first would succeed and every other user
creating their year's first invoice would hit a real `IntegrityError`. Caught here by writing the
"two different users" numbering test the spec asked for and watching it fail against a real
Postgres unique constraint — not by inspection. Fixed by moving the constraint to
`Meta.unique_together = [('user', 'invoice_number')]`, matching what "sequential per user per year"
actually means: the same number string is expected to recur across different users.

**Fields intentionally NOT ported from v1**: `template` (superseded by `design`), `show_pkr_to_client`
/ `include_payment_methods` (not in the spec's field table — plausibly absorbed into
`InvoiceDesign.design_data` now), `pkr_at_issue`/`pkr_at_payment`/`rate_at_issue`/`rate_at_payment`/
`exchange_rate_gain_loss` (the whole PKR-specific payment-time-rate concept, replaced by
`rate_to_usd_at_issue` + `exchange_rate_snapshot`), `autosaved_at`/`is_autosave` (not in the spec's
field table).

**`currency` has no `choices=`**, same reasoning as `Client.default_currency` — validated in
`InvoiceSerializer`/`InvoicePresetSerializer`/`InvoicePartialPaymentSerializer` (Step 5) by directly
reusing `apps.clients.serializers.validate_currency_code`, exactly as Step 4's model comment pointed
whoever built this step to do.

**`invoice_number` is nullable (`null=True, blank=True`), added in Step 5, not Step 4**: a draft
invoice has no real invoice number at all until `invoice_finalise()` assigns one — confirmed by the
spec's own `invoice_duplicate` behavior, which explicitly resets `invoice_number` on the new draft
copy it creates. Multiple drafts for the same user therefore all have `invoice_number=None`
simultaneously; Postgres's unique index treats every `NULL` as distinct from every other `NULL`
(standard SQL semantics, not merely assumed — this project verifies against its actual Postgres
rather than trusting general knowledge), so this doesn't collide with the `(user, invoice_number)`
constraint above.

**A second real bug found while writing Step 5's tests, inherited from v1 and carried into Step 4
unnoticed**: `issue_date` was `models.DateField(default=timezone.now)` — `timezone.now()` returns a
`datetime`, not a `date`. A freshly-created, not-yet-refreshed `Invoice` held a full datetime in a
`DateField` Python attribute; Postgres silently truncated it on write, so every Step 4 test that
round-tripped through the database (`refresh_from_db()`) never noticed. DRF's `DateField` serializer
is strict about datetime-vs-date and raised loudly (`AssertionError: Expected a 'date', but got a
'datetime'`) the first time Step 5 serialized a just-created instance directly, without a DB round
trip in between. Fixed with a real function (`_today()`, returning `timezone.now().date()`) as the
default instead of the bare `timezone.now` callable.

**`update_paid_status()`** — ported from v1 with the spec's core fix: `_RESTORABLE_STATUSES` no
longer includes `'overdue'` (v1's did), so a payment-undo round trip can never restore a stale
`'overdue'` value into `status`. Every "never flip a terminal status" guard (paid/partially_paid/
undo-restore branches) also now excludes `'refunded'` — a status v1 never had at all, so its guards
never needed to name it; extending the same protection to it is this step's own necessary addition,
not a v1 behavior change. `_capture_payment_rate()` and its PKR fields are dropped entirely — no
rate is stored at payment time, per the anchor-currency design.

**Step 7 additions — three `@property` methods, no schema change, no migration**: `currency_symbol`,
`payment_page_url`, and `client_currency_conversion`, added to back the three PDF templates
(`apps/invoices/templates/invoices/*.html`). See DECISIONS.md (09 August 2026) for the full
conversion-line design. Two real gaps surfaced while wiring these — **both closed in Step 7b**:
- `capture_issue_rate()` used to never attach `exchange_rate_snapshot` for a USD invoice (USD is the
  anchor, needs no rate for its own currency), so `client_currency_conversion` could never produce a
  line for a USD invoice even when the client's currency differed. Fixed by attaching the day's
  snapshot regardless of currency — `rates_to_usd['USD']` is always explicitly `1.0`, so USD invoices
  now source other currencies' rates from the same snapshot every other currency already used.
- There was no signature-image URL field anywhere. Fixed by `FreelancerProfile.signature_url` /
  `signature_public_id` (see this document's own `freelancer_profiles` section above) — same
  `CharField`/Cloudinary-lifecycle pattern as `logo`/`logo_public_id`, mirrored exactly rather than
  the initially-guessed `URLField`.

---

## `invoice_items` (`InvoiceItem`, in `apps.invoices`)

Ported directly from v1 — no changes.

**Schema**: `id`, `invoice` (FK, `CASCADE`), `description`, `quantity`, `unit_price`, `total`
(computed on `save()`), `sort_order`.

1. **Mutable?** Yes — edited while an invoice is a draft. 2. **Soft deleted?** No — hard delete.
3. **Audit trail?** No dedicated rows — covered by the parent `Invoice`'s own transition events.
4. **Indexed?** None beyond the implicit FK index. 5. **Encrypted?** No.
6. **Cascade behavior?** `CASCADE` from `Invoice`.

---

## `invoice_partial_payments` (`InvoicePartialPayment`, in `apps.invoices`)

**Schema**: `id`, `invoice` (FK, `CASCADE`), `amount`, `currency`, `rate_to_usd` (Decimal(10,6),
nullable — anchor-currency replacement for v1's `amount_pkr`/`exchange_rate`), `source` (7
choices, unchanged from v1), `payment_date`, `notes`, `recorded_at`.

**`rate_to_usd` is now actually populated (Step 18) — a real, found gap fixed, not a schema
change.** This field's own `help_text` always claimed "captured at record time," but no call site
anywhere (`invoice_add_payment`, `invoice_mark_paid`, `invoice_claim_confirm`) ever set it —
confirmed directly by grep before writing Step 18's own analytics/statement work, which needed real
per-payment conversion to be possible at all. Fixed via a new `apps.invoices.views._lookup_rate_to_usd`
helper (mirrors `Invoice.capture_issue_rate()`'s own snapshot-selection logic — today's
`ExchangeRateSnapshot`, falling back to the most recent), called at all three sites. Every payment
recorded before this fix had `rate_to_usd=NULL`. **Update, 02 October 2026 (Part A2):** the USD ones
are now backfilled to exactly 1 (USD→USD is 1 by definition, so this is lossless — migration
`0022_backfill_usd_rates`, idempotent, USD-only), and **the invariant is "every USD payment stores rate 1"**,
enforced at the model by `InvoicePartialPayment.save()` (which fills a missing USD rate with 1 and never
touches any other currency). Non-USD payments recorded before the original fix stay NULL — no honest
historical rate exists for them (1 in the dev DB), and `core.money.convert_amount` reports them as
unconverted rather than guessing. The same migration and guard cover `invoices.rate_to_usd_at_issue` for
non-draft USD invoices (29 rows in the dev DB, created through the ORM by seed scripts that bypassed
`_finalise_invoice`; see DECISIONS.md).

1. **Mutable?** No — append-only; record/undo creates or deletes a row, never edits in place.
2. **Soft deleted?** No — deletion IS the undo mechanism (see `Invoice.update_paid_status()`'s
   `pre_payment_status` restore path). 3. **Audit trail?** Record/undo emits events at the view
   layer (a later step); this table is itself the detailed record. 4. **Indexed?** None beyond the
   implicit FK index. 5. **Encrypted?** No. 6. **Cascade behavior?** `CASCADE` from `Invoice`.

**The `payment` FK is now real (Payments core, 07 November 2026)** — migration `invoices/0023_invoicepartialpayment_payment`, then
`0024_backfill_payments`. `payment` -> `payments.Payment`, **nullable, `PROTECT`, related_name `invoice_allocations`** (the original
spec said `SET_NULL`; rejected, because a deleted payment must never silently orphan an allocation). A row of this table is now an
**allocation** of a ledger payment. It is nullable ONLY for the moment inside `save()` before the ledger row exists and for legacy rows
until the backfill; `python manage.py check_payment_ledger` proves nothing stays null. The guarantee lives in
`InvoicePartialPayment.save()`: a NEW allocation saved with no `payment` automatically gets a ledger `Payment` (origin `invoice`) in
the same transaction, and `rate_to_usd` is filled from that payment — the rate of the payment DATE's nearest snapshot, no longer
"today's" (a rate passed explicitly by the caller is kept; only a missing one is filled). The column keeps 6 decimals (the ledger keeps
10), so the allocation's rate is the ledger's rounded to 6. `SOURCE_CHOICES` is now the shared `PAYMENT_SOURCE_CHOICES`
(`apps/payments/constants.py`; no migration). Cascade is otherwise unchanged. The backfill created one `Payment` per legacy allocation
(20 in the dev database), copying the existing frozen rate and never inventing one.

---

## `invoice_reminders` (`InvoiceReminder`, in `apps.invoices`)

Ported directly from v1 — no changes.

**Schema**: `id`, `invoice` (FK, `CASCADE`), `reminder_number`, `template_used` (4 choices),
`sent_at`, `delivered`, `days_overdue_at_send`. `unique_together = [('invoice', 'reminder_number')]`.

1. **Mutable?** No — append-only, one row per reminder actually sent. 2. **Soft deleted?** No.
3. **Audit trail?** The row itself is the record. 4. **Indexed?** Implicit via `unique_together`.
5. **Encrypted?** No. 6. **Cascade behavior?** `CASCADE` from `Invoice`.

---

## `invoice_view_events` (`InvoiceViewEvent`, in `apps.invoices`)

Ported directly from v1 — no changes.

**Schema**: `id`, `invoice` (FK, `CASCADE`), `viewed_at`, `ip_address`, `user_agent`, `source`
(4 choices).

1. **Mutable?** No — append-only. 2. **Soft deleted?** No. 3. **Audit trail?** The row itself is
   the record. 4. **Indexed?** None beyond the implicit FK index yet — worth revisiting if public
   invoice-page view volume ever demands it. 5. **Encrypted?** No.
6. **Cascade behavior?** `CASCADE` from `Invoice`.

Every write here must run through the freelancer-own-session guard (decisions doc Section 4) so a
freelancer viewing their own sent invoice never counts as a client view — that guard lives at the
view layer (a later step), not on this model.

---

## `invoice_comments` (`InvoiceComment`, in `apps.invoices`)

New — no v1 equivalent (v1 has no messaging at all, confirmed in an earlier session). The unified
two-way message thread (portal + email-reply + in-app) per the spec — fully built Step 13:
`GET/POST /api/invoices/<pk>/comments/` (freelancer), `GET/POST /api/invoices/portal/<pk>/comments/`
(client), `POST /api/invoices/email/incoming/` (the inbound email-reply webhook), and real-time
delivery via `apps/invoices/consumers.py`'s `ClientThreadConsumer`.

**Schema**: `id`, `invoice` (FK, `CASCADE`), `author_type` (`freelancer`/`client`), `author_user`
(FK → `User`, `SET_NULL`, nullable — set when `author_type='freelancer'`), `client_name`/
`client_email` (snapshot, blank — set when `author_type='client'`), `source` (`portal`/
`email_reply`/`app`), `body_text`, `body_html` (blank, only for `email_reply`), `attachment_url`,
`created_at`, `read_by_freelancer_at`/`read_by_client_at`, `unread_reminder_sent_at` (Step 13,
new). **No `updated_at`** — deliberately different from `ClientNote` (which IS mutable): comments
are immutable, never edited or deleted, per the decisions doc — confirmed with a real test
(`test_no_edit_or_delete_endpoint_exists`) that PUT/DELETE/PATCH all 405 on both comment endpoints.

**`unread_reminder_sent_at`** (Step 13 migration `0008_invoicecomment_unread_reminder_sent_at`) is
the "already notified" marker `apps/invoices/tasks.py`'s `notify_unread_comments` Celery Beat task
(every 15 minutes) needs: without it, a comment still unread on the next run would generate a
second batched email, then a third, violating the "no further reminders" rule. Set once, the
moment a comment is included in a batched unread-after-1hr email — never cleared, never
re-checked, matching `read_by_*_at`'s own append-only spirit on an otherwise fully immutable row.

1. **Mutable?** No, append-only, except the two `read_by_*_at` timestamps and
   `unread_reminder_sent_at`. 2. **Soft deleted?**
   No — permanent record by design. 3. **Audit trail?** The row itself is the record; posting also
   emits `CommentPosted` — now with a real registered handler (Step 13,
   `apps/invoices/notifications.py`'s `_record_comment_posted`) writing the immediate in-app bell
   notification for a client-authored comment, gated by the recipient's own `notif_client_messages`
   toggle. 4. **Indexed?** `(invoice, created_at)`.
5. **Encrypted?** No. 6. **Cascade behavior?** `CASCADE` from `Invoice`; `SET_NULL` from `User` (a
   comment survives its author's account being anonymized — verified directly with a test using a
   commenter distinct from the invoice's own owner, since deleting the invoice's owner would
   CASCADE the invoice itself first).

---

## `payment_claims` (`PaymentClaim`, in `apps.invoices`)

Ported directly from v1, plus one new field Step 14 adds: `review_note` (v1 had no equivalent —
confirm/reject was a bare status flip with nowhere to record why a claim was rejected). Kept as a
separate, structured flow per the decisions doc, not merged into `InvoiceComment`.

**Schema**: `id`, `invoice` (FK, `CASCADE`), `client_email`, `client_name`, `amount_claimed`,
`currency`, `payment_source` (7 choices), `payment_date`, `client_note`, `status` (`pending`/
`confirmed`/`rejected`), `submitted_at`, `reviewed_at`, `review_note` (new, Step 14 —
`0009_paymentclaim_review_note.py`; blank; freelancer's note on confirm/reject, required by the
view layer on reject, optional on confirm).

1. **Mutable?** Yes — `status`/`reviewed_at`/`review_note` change once, on confirm/reject.
   2. **Soft deleted?** No. 3. **Audit trail?** Confirm/reject emits real events now
   (`PaymentClaimSubmitted`/`PaymentClaimConfirmed`, `core/events.py`) — this row is itself the
   detailed record. 4. **Indexed?** None beyond the implicit FK index yet. 5. **Encrypted?** No.
   6. **Cascade behavior?** `CASCADE` from `Invoice`.

**Submission (Step 14)**: `POST /api/invoices/portal/<pk>/claims/` (`apps/invoices/views_portal.py`'s
`portal_invoice_claims`) — portal-session-authenticated for a saved client (`resolve_session_from_request`,
scoped to that client's own invoices), OR reachable for a one-time client's invoice
(`client_id` null, `is_one_time_client=True`) by supplying that exact invoice's own `view_token` in
the request body — there's no `ClientPortalSession` possible for a one-time client at all (Step 12's
"no portal, no session" rule), so the token itself is the credential, matching the trust model
`portal_invoice_view_html` already uses for the same invoice. Gated by
`is_freelancer_previewing_portal` (a real 403, never a silently-misattributed claim) and a
5/hour rate limit keyed by client (or invoice, for the one-time path) — tighter than comments'
15/hour, since a claim is a deliberate one-shot action, not a conversation.

**Confirm/reject (Step 14)**: `POST /api/invoices/<pk>/claims/<claim_id>/confirm/` creates a real
`InvoicePartialPayment` via the exact same `InvoicePartialPaymentSerializer` + `update_paid_status()`
path `invoice_add_payment`/`invoice_mark_paid` already use — not a second, parallel payment-recording
implementation — so a stale claim whose amount no longer fits the invoice's current outstanding
balance is rejected with the same real validation error those endpoints already produce.
`POST .../reject/` has zero financial effect and requires a real `review_note` (the freelancer's
reason). Both require `confirm: true`, matching every other endpoint in this app that touches
`amount_paid`.

---

## `invoice_designs` (`InvoiceDesign`, in `apps.invoices`) — TABLE REMOVED

**REMOVED entirely as of 12 September 2026 (Post-Reversion Polish, same day as the Full Reversion
below), superseding every schema/column claim in this section**: this table no longer exists.
A same-day follow-up to the Full Reversion found that once `InvoiceDesign` held nothing but
`name`/`base_template`/`is_default`, every row for the same `base_template` was functionally
identical — clicking "Use this template" was duplicating rows with no unique information (real,
confirmed: multiple "Professional (copy)" rows per user in the reversion's own Part 1 audit).
Dropped entirely (migration `apps.invoices.0016_remove_invoice_design_model`) and replaced by a
single `FreelancerProfile.invoice_template` preference field (see that table's own entry above)
plus a plain frozen `Invoice.base_template` field (see that table's own entry below) — no
per-user table of design rows at all anymore. `Invoice.rendered_design_snapshot` was removed in
the same migration — its entire purpose (protecting a finalized invoice from a later edit to a
design's free-canvas content) no longer applies to anything. See DECISIONS.md's second 12
September 2026 entry and `archive/free-canvas-editor-2026/INTEGRATION_HISTORY.md` for the full
reasoning and before/after. Everything below this notice describes the table as it existed
historically — first simplified by the Full Reversion (12 September 2026, first entry), then
removed outright by this same-day follow-up — kept as a real record, not a current schema
reference.

---

New — no v1-of-LanceraOS equivalent (the original PDF generation was reportlab code, not
user-editable data). The visual PDF/portal template system, now on its second, production
`design_data` schema — see "Two schema generations" below for the full history and how the
older shape is still supported. Referred to elsewhere in this repo as "decisions doc Section
9/10" — **that literal numbered section doesn't exist anywhere in this repo** (checked
`INVOICES_CLIENTS_TECHNICAL_SPEC.md`, `DECISIONS.md`, `INVOICES_MODULE_KICKOFF.md`, `DESIGN.md`
directly; none contain a "Section 9" or "Section 10" heading).

**Schema**: `id`, `user` (FK, `CASCADE`), `name`, `base_template` (`professional`/`minimal`/
`modern`), `source` (`builtin`/`custom`/`ai_seeded` — model default `builtin`, overridden to
`custom` at the serializer layer for regular user-authored creates; see DECISIONS.md), `color_variant`
(blank, builtin-path only), `design_data` (JSONField), `is_default`, `created_at`/`updated_at`.

1. **Mutable?** Yes — edited via the design editor (Step 8b). 2. **Soft deleted?** No — hard
   delete; `Invoice.design` is `SET_NULL`, so a deleted design never breaks an invoice that already
   rendered against it (the frozen `pdf_url` survives regardless). 3. **Audit trail?** No dedicated
   events — a design edit isn't a security/finance-relevant action. 4. **Indexed?** None beyond the
   implicit FK index yet. 5. **Encrypted?** No. 6. **Cascade behavior?** `CASCADE` from `User`.

**`is_default` enforcement** (one per user) is ported structurally from v1's
`InvoiceTemplate.save()` — same pattern, applied to this new model, verified directly with a test
creating two defaults for the same user and confirming the first is unset.

**`is_default` was write-only from Step 8 until 19 August 2026** — a real, correctly-enforced
field that nothing, anywhere, ever read back. `apps.invoices.views.invoice_create` now looks it
up and assigns the matching design to a new invoice's own `design` FK (with `_finalise_invoice`
backfilling it for any pre-existing draft that predates this fix) — see DECISIONS.md's "SEV1 —
the design-to-invoice assignment gap" entry for the full, live-browser-verified investigation.

**`source='ai_seeded'` is real as of Step 9** (`apps/invoices/ai_design.py`,
`POST /api/invoices/designs/ai-seed/`) — previously just a model-level choice with nothing writing
it. `color_variant` gets `'ai_extracted'` on this path specifically (a literal string, not one of
the frontend gallery's 3 curated per-template keys — this path extracts real colors from a real
uploaded reference image rather than picking from a fixed swatch list). No new column: the
classify-and-adjust pipeline produces a `design_data` payload from one of the same 3 seeds,
re-validated before the row is ever saved. This paragraph describes Step 9's own original,
pre-cutover mechanism (accurate at the time it was written, back when there was only one schema
generation to adjust/validate against) — see DECISIONS.md's Step 9 entry for the full
classify-vs-generate reasoning and the overlap-safety argument behind how `design_data` gets
adjusted. It is NOT accurate for which seed/validator this path actually uses today: a 29 August
2026 audit found the pipeline had never been updated for the production cutover below and was
still adjusting `design_seeds.py`'s retired legacy seed, validated by
`legacy_design_schema.validate_design_data_schema` — every real AI-seeded design was silently
saved in the retired legacy shape. Fixed the same day: this path now adjusts
`design_templates.py`'s real production `BUILTIN_DESIGNS` and validates with
`design_schema.validate_design_data_schema_by_version` (confirmed directly to be the same function
`InvoiceDesignSerializer.validate_design_data` calls for every real save) — see DECISIONS.md's
29 August 2026 entry for the full before/after.

### Two schema generations — production cutover (29 August 2026)

`design_data` has held two structurally different shapes over this table's history. Both are
still valid contents for the same JSONField; which one a given row holds is detected at read time
by `design_schema.get_schema_version()` — an explicit top-level `"schema_version": 2` key means
the current production shape, and its total absence (every row created before this cutover) means
the original, now-retired shape. There is no third state and no partial/in-between shape.

**The production shape (schema_version 2, `apps/invoices/design_schema.py`)** — live and the only
shape any save path produces from this cutover onward:

```
{
  "schema_version": 2,
  "page": { "size": "A4", "width_mm": ..., "height_mm": ..., "margin_*_mm": ..., "sidebar": <bool>, "footer": <object, optional — see "Phase 1 schema additions" below> },
  "header": {
    "elements": [
      {
        "kind": "semantic" | "generic",
        "type": "logo" | "business_info" | "client_info" | "dates" | "text" | "image" | "rectangle" | "divider" | "container" | "ellipse",
        "x": <mm>, "y": <mm>, "width": <mm > 0>, "height": <mm > 0>,
        "style": { ...free-form... }, "overrides": { ...free-form, structurally required... },
        "binding": <one of SUPPORTED_BINDINGS, optional, generic "text" only>,
        "layout_mode": "pinned" | "flow" (optional, default "pinned"),
        "rotation": <degrees, optional, default 0, "pinned" elements only>,
        "crop": <{x,y,width,height} fractions 0-1, optional, generic "image" only>,
        "locked": <bool, optional>, "hidden": <bool, optional>
      },
      ...
    ]
  },
  "flow": {
    "elements": [
      { "kind": "structural", "type": "table", "x": ..., "y": ..., "width": ..., "height": ..., "style": {...}, "overrides": {} },
      { "kind": "semantic" | "generic", "type": "totals" | "notes" | "signature" | "payment_info" | "qr_code" | "online_payment_link" | ..., "x": ..., "y": ..., ... },
      ...
    ]
  }
}
```

Every element in either list — `header` or `flow`, the mandatory `table` included — carries the
identical real `x`/`y`/`width`/`height` shape and is independently draggable/resizable; `header`
vs `flow` is purely organizational (roughly "identity fields" vs "body fields"), not a
positioning-behavior difference. This replaces the original shape's structural guarantee (giving
the table/totals/etc. no independent coordinates at all, only spacing) with a **validated overlap
check** (`design_schema.validate_design_data_schema_v2`) applied uniformly to every element,
`header` and `flow` alike — real free-form positioning, including moving the mandatory table
itself, is possible as a direct consequence.

Validation rules enforced at save time (`InvoiceDesignSerializer.validate_design_data` ->
`validate_design_data_schema_by_version`, dispatching on `get_schema_version`): `schema_version`
must be exactly `2`; every element needs all of `kind`/`type`/`x`/`y`/`width`/`height`/`style`/
`overrides`; `width`/`height` must be numbers `> 0`; exactly one `kind:"structural", type:"table"`
element must exist across `header`+`flow` combined (the line-items table, non-deletable at the
schema level); at least one `type:"totals"` element must exist; every pairwise element overlap
(within `header`, within `flow`, and across the two) is rejected by index and type. `overrides` is
a real, additive style-cascade layer on top of `style` (theme -> template defaults -> `style` ->
`overrides`), structurally required but typically empty. `layout_mode:"flow"` (optional, default
`"pinned"`) opts an element into real content-driven growth at render time instead of a fixed box
that silently overflows.

**The original shape (no `schema_version` key, `apps/invoices/legacy_design_schema.py`)** —
RETIRED, produced by no code path anymore, kept only so a pre-existing row that still holds it
remains readable/renderable/deletable: a `zone_1` (absolutely-positioned header elements) /
`zone_2` (the table plus a spacing-relative flow of `totals`/`notes`/`signature`/`payment_info`,
no independent coordinates) split. Full historical shape and validation rules are preserved in
that module's own docstring, not repeated here.

**Migrating a legacy row to the production shape** (`apps/invoices/design_migration.py`'s
`migrate_v1_to_v2`, a pure, deterministic function — never edits the database itself): happens two
ways. (1) On-demand, in memory, the moment a user opens a legacy-shaped design in the editor
(`views_design_editor.design_canvas_document`) — persisted only if they explicitly save; never
forces a migration a user didn't ask for. (2) As a one-time, explicit, dry-run-by-default bulk
pass: `python manage.py migrate_invoice_designs_to_production_schema [--apply]`. A row the mapper
can't safely convert (see `_clamp_width`'s own documented edge case — an element already at or past
its clamp boundary — for the one known, deliberately-unfixed case) is left completely untouched in
its original shape; nothing is ever partially migrated or silently corrupted.

**Seed data**: `apps/invoices/design_templates.py`'s `BUILTIN_DESIGNS` (production shape) is what
`design_duplicate` (`apps/invoices/views.py`) and the editor's "start blank" mode
(`get_blank_design_data`) actually use to create every new InvoiceDesign row today — both produce
schema_version 2 from the moment of creation. `apps/invoices/design_seeds.py`'s own
`BUILTIN_DESIGNS` (the retired shape, validated by `legacy_design_schema.py`) is kept only as the
documented historical source `migrate_v1_to_v2` maps FROM, and as the golden-reference input the
render-fidelity tests (`test_design_templates_golden.py`) compare against.

These are Python dicts, not database rows — `InvoiceDesign.user` is a required FK with no
`null=True`, so there's no "ownerless" row a builtin design could live as ahead of a real user
picking one.

### Render path — one canonical renderer per schema generation

`pdf_generator.render_html_for_design` (the one real dispatcher every PDF/portal/preview-as-client
call goes through) branches only on which schema a design's `design_data` actually holds — never on
`InvoiceDesign.source` or any other proxy: schema_version 2 always renders through
`design_renderer.py` (the canonical production renderer); a legacy-shaped design renders through
`legacy_design_renderer.py` if it has genuinely been customized, or one of the 3 static Django
templates (`professional.html`/`minimal.html`/`modern.html`) otherwise. There is no third,
disconnected rendering implementation anywhere — the canvas editor (`design_canvas.py`) reuses the
exact same geometry/CSS-resolution functions `design_renderer.py` itself calls, and the gallery's
preview cards (`design_preview.py`) render through this identical dispatcher, not an approximation.

`color_variant` is real and wired on both render paths (`design_seeds.COLOR_VARIANTS`/
`design_templates.COLOR_VARIANTS` + `resolve_design_colors`, surfaced as
`design_primary_color`/`design_secondary_color` template variables) — see DECISIONS.md's 20 August
2026 and 29 August 2026 entries for the fix history and the production cutover respectively.

### Phase 1 schema additions (rotation / ellipse / page.footer / crop, 07 September 2026)

Four additive extensions to the production (schema_version 2) shape above, added ahead of the
standalone template-builder editor replacing `DesignEditor.jsx` (GrapesJS) — the canonical
renderer, validation, versioning, gallery, and invoice-assignment pipeline are all unchanged;
these are pure schema/renderer additions. Every existing row (v2 or legacy) is unaffected: none of
the four new keys are ever written by anything that predates this phase, so absence means "exactly
today's behavior" in all four cases.

- **`rotation`** (optional float, degrees, any element in `header` or `flow`; absent means `0`).
  Rendered as a real `transform:rotate(Ndeg)` (`design_renderer.prepare_element`). Restricted to
  `layout_mode: "pinned"` elements (the default) — rejected at validation with a clear message on
  a `layout_mode: "flow"` element, since a flow element's real footprint is content-driven and
  unknown at design time. `design_schema._validate_overlap` and `_validate_page_bounds` both now
  compare each element's REAL rotated footprint (`design_schema.rotated_bounding_box` — a direct
  Python port of the editor's own `utils/geometry.js` `rotatedBoundingBox`), not its raw
  unrotated box, so a rotated element that visibly overlaps a neighbor (or pokes off the page) is
  caught even when its own unrotated x/y/width/height looks safe, and — symmetrically — a rotated
  element whose unrotated box looks like it collides with a neighbor but whose real footprint
  (e.g. a long thin box rotated close to 90°) doesn't, is correctly NOT flagged. Byte-identical to
  the pre-Phase-1 behavior for every element with rotation absent or `0`.
- **`ellipse`** — a 6th `GENERIC_TYPES` entry. Renders through the exact same fill/border
  resolution `rectangle`/`container` already use (`design_renderer.attach_generic_content`), plus
  one forced `border-radius:50%` (never user-configurable — an "ellipse" that isn't elliptical
  would just be a confusingly-named rectangle). A real, live-rendered bug was found and fixed
  while adding this: the outer element wrapper (`.v2-el`) was ALSO painting a plain, always-sharp-
  cornered `background-color` from the same `style.background_color` key the shape's own fill
  resolves from — invisible for a rectangle (both boxes identical), but it silently hid an
  ellipse's own rounding behind an opaque rectangle in the same color underneath it. Fixed by
  excluding `rectangle`/`container`/`ellipse` (`design_renderer.SHAPE_TYPES_WITH_OWN_FILL`) from
  the generic per-element wrapper background-color — those 3 types manage their own fill
  authoritatively via `shape_css`.
- **`page.footer`** (optional object; absent means no footer at all, exactly today's behavior) —
  a config object, not a positioned canvas element: it has no x/y/width/height of its own, and
  turns on the SAME fixed 3-slot footer content the 3 static templates already show (business
  name + owner email left; a real, genuinely multi-page-only "Page X of N" counter center;
  "Generated by" + the LanceraOS wordmark right), never a per-slot rebindable layout. `style`
  (all optional, defaulted by the renderer — `design_renderer.FOOTER_STYLE_DEFAULTS`) covers
  `text_color`/`background_color`/`divider_color`/`font_family`/`font_size_pt`/`font_weight` and a
  forward-compatible `show_wordmark` flag (combined at render time with the one real, existing
  `_is_premium_branding_enabled` hook — `pdf_generator.py` — not a second, parallel premium
  concept). Rendered as real WeasyPrint `@page` margin boxes (`@bottom-left`/`@bottom-center`/
  `@bottom-right`), the identical real, working mechanism `professional.html`/`minimal.html`/
  `modern.html` already use — reserving a real, additional `@page` bottom margin
  (`design_renderer.FOOTER_MARGIN_BOX_HEIGHT_MM`, 16mm, matching those templates' own value)
  ONLY when a footer is configured. Because WeasyPrint has no `@page :first:last` ("exactly one
  page") CSS selector, whether to even show the counter can only be decided from a REAL rendered
  page count — `design_renderer.render_design_pdf_bytes` now carries the identical MANDATORY SAFE
  ORDER `pdf_generator.render_invoice_pdf`'s own docstring already established for the static
  templates' identical problem: render once assuming multi-page, read the real page count off
  WeasyPrint's own `Document.pages`, and only when that count is exactly 1, re-render once more
  with the counter omitted. `pdf_generator.render_invoice_pdf`'s own v2 branch now calls this
  same function instead of a bare single-shot render, so real invoice PDFs get this for free; a
  v2 design with no footer configured skips the whole mechanism (single render, unchanged
  performance).
- **`crop`** (optional object on a generic `image` element only: `{x, y, width, height}`, each a
  fraction 0-1 of the SOURCE image's own dimensions; absent means the full, uncropped image).
  Non-destructive by construction — the original asset (`style.src`) is never re-encoded or
  replaced; the crop rectangle is stored as data alongside the element's own geometry, so
  re-cropping never compounds quality loss. Rendered via the standard CSS crop-without-re-
  encoding technique (a sized `overflow:hidden` wrapper around a `position:absolute`,
  percentage-scaled-and-shifted `<img>` — `design_renderer.attach_generic_content`'s
  `crop_css`) — confirmed directly against a real WeasyPrint render, not assumed, that this
  technique renders correctly (a 2x2-quadrant test image cropped to exactly one quadrant, scaled
  to fill its box, with zero distortion of the crop itself).

Full verification (real WeasyPrint renders, real page-count assertions across single- and
multi-page documents, real visual PNG inspection) is in DECISIONS.md's own Phase 1 entry —
`apps/invoices/tests/test_design_phase1_extensions.py` is the permanent pinned coverage.

### Phase 3a schema additions (editor capability parity, 07 September 2026)

Five more additive extensions to the production (schema_version 2) shape, closing gaps found
while adapting the standalone `invoice-editor/` project onto this schema (a real capability the
editor already has that production's schema/renderer would otherwise silently drop on export).
Every addition here is optional/opt-in; every pre-existing row (v2 or legacy) renders
byte-identical, since none of the new keys are ever written by anything that predates this phase.

- **`design_data.theme`** (optional top-level object, sibling of `page`/`header`/`flow`; absent
  means no theme — every existing design): `{ "heading_font_family": <string>, "heading_font_weight":
  <number>, "body_font_family": <string>, "body_font_weight": <number> }`, all 4 keys independently
  optional. The font analog of the existing `theme_primary`/`theme_secondary` color-sentinel
  pattern (`design_renderer.resolve_theme_color`): an element's `style.font`/`style.font_weight`
  may carry the literal sentinel string `"theme_heading_font"` or `"theme_body_font"` instead of a
  real font name/weight, resolved against this object at render time
  (`design_renderer.resolve_theme_font_family`/`resolve_theme_font_weight`). Lives INSIDE
  `design_data` itself (unlike color, which is resolved from the OUTSIDE-design_data
  `base_template`/`color_variant` model fields via `COLOR_VARIANTS`) because there is no per-design
  "font_variant" concept on the model to reuse — see `design_schema._validate_theme`'s own
  docstring for the full reasoning. A literal (non-sentinel) `style.font`/`style.font_weight` value
  is untouched by this resolution — zero-risk for every existing element.
- **`generic:rectangle`/`generic:container` corner radius** — `style.border_radius_mm` (the same
  field name/mm-unit convention `logo` already established), now also honored by `rectangle`/
  `container` (`design_renderer.attach_generic_content`'s `SHAPE_TYPES_WITH_OWN_FILL` branch).
  Declared before `ellipse`'s own forced `border-radius:50%` in the same CSS string, so an
  ellipse's required round shape always wins over a stray `border_radius_mm` value via CSS's
  last-declaration-wins rule — never fights with it.
- **`structural:table` styling** — 3 new, independent `style` keys on the mandatory table element:
  - `column_alignments`: an optional list of `"left"`/`"center"`/`"right"` strings, one intended
    per visible column in final (narrowed/reordered) display order. **Column-count mismatch
    policy**: the i-th visible column reads `column_alignments[i % len(column_alignments)]` —
    a shorter list simply repeats from its own start (2 entries applied to 4 columns reuses
    entries 0,1,0,1); a longer list's extra trailing entries are silently unused. Absent (every
    existing design) means every column's `align` resolves to `None`, which emits no inline
    override at all — the pre-existing `.v2-num-col` CSS-class-driven default (right-aligned
    numeric columns, left-aligned description) is completely unaffected. See
    `design_renderer.resolve_table_columns`'s own docstring for the 2 rejected alternatives.
  - `zebra_enabled` (bool) + `zebra_color` (string, default `#f5f3ee`, theme-sentinel-aware via
    `resolve_theme_color`): alternating-row shading, applied per-cell via `{% cycle %}` in
    `_table_row.html`, alternating between `""` and the resolved color starting with `""` on the
    first row. Absent/false means every cycle value is `""` — no background anywhere, byte-
    identical to before this field.
  - `cell_padding_mm` (number): overrides both head and body cell padding (previously a fixed,
    un-overridable value baked into `_page_styles.html`'s class rules) via a real inline
    `padding:{n}mm` appended by `thead_cell_css`/`row_cell_css` — inline style on the cell itself
    always wins over the shared class rule. Absent emits nothing; the class's own default padding
    is unaffected.
- **`generic:image` border + corner radius** — the same `border_color`/`border_width_mm`/
  `border_radius_mm` field names `rectangle`/`logo` already use, computed once into
  `image_frame_css` (`design_renderer.attach_generic_content`) and applied to whichever element
  actually needs the visible frame: the `overflow:hidden` crop wrapper when `crop` is present (so
  the radius genuinely clips the visible box, not the oversized, mostly-offscreen inner `<img>`),
  or directly on the `<img>` itself when uncropped.
- **2 new bindings** (`design_schema.SUPPORTED_BINDINGS`, `design_renderer.BINDING_RESOLVERS`):
  `invoice.client_currency_conversion` (formats `Invoice.client_currency_conversion`'s real dict
  into the exact `"≈ {symbol}{converted_total} at rate {rate}"` text every one of the 3 static
  templates + `legacy_design_renderer.py` already renders verbatim; resolves to `''` — never a raw
  dict, never a crash — for every one of that property's own documented None-cases, so the bound
  element correctly collapses via the existing blank-bound-text rule) and `invoice.tax_rate`
  (the plain `Invoice.tax_rate` field, the direct sibling of the already-bindable
  `invoice.tax_amount`/`invoice.discount_amount`; formatted to match the existing
  `floatformat:"-2"` percentage display — `"10%"`, not `"10.00%"` — and resolves to `''` when
  `tax_rate` is `None`, the real sentinel `design_preview.py`'s own sample invoice uses).
  `business.city`/`business.country`/`business.phone`/`client.phone` were checked directly and
  confirmed to already exist in `SUPPORTED_BINDINGS` (Phase 4B) — no change needed for those 4.

A known, deliberately unfixed gap found while adding font theming: `views_design_editor.
design_canvas_element` (the StylePanel's own single-element live-repaint endpoint) builds its
`context` from `base_template`/`color_variant` alone — it has no `design_data` parameter at all —
so a `style.font` set to a theme sentinel resolves to `None` there even when the live document's
own `design_data.theme` has real values (a live repaint would flash unstyled until the next full
document reload, which DOES thread theme through via `design_canvas.build_canvas_document`).
Fixing this needs a real, separate widening of that endpoint's own request contract — flagged in
`design_canvas.render_canvas_element_content`'s own docstring rather than silently patched around.

Full verification (real WeasyPrint renders per addition, zero regression across every pre-existing
builtin/golden test) is in DECISIONS.md's own 07 September 2026 "Phase 3a" entry —
`apps/invoices/tests/test_design_phase3a_extensions.py` is the permanent pinned coverage.

---

## `invoice_design_versions` (`InvoiceDesignVersion`, in `apps.invoices`)

**REMOVED as of 12 September 2026 (Full Reversion — back to 3 static templates only)**: this
table no longer exists — dropped by migration `0013_reversion_drop_design_editor_schema`, along
with the `design_data`/`source`/`color_variant` columns on `InvoiceDesign` this table's own
history depended on. See DECISIONS.md's 12 September 2026 entry and
`archive/free-canvas-editor-2026/INTEGRATION_HISTORY.md`. The rest of this section describes it
as it existed historically.

---

Purely additive version history for `InvoiceDesign.design_data` — every real save creates a new,
immutable snapshot (`InvoiceDesign._create_version_if_content_changed`, skipped when the saved
content is byte-identical to the latest existing version). `GET .../designs/<pk>/versions/` lists
them (lightweight, no `design_data`); `POST .../versions/<id>/restore/` copies that version's
`design_data` back onto the live design and saves — which itself creates a brand-new version for
the restored content, so "undo the rollback" is just restoring the version immediately before it.
History only ever grows; there is no destructive rollback.

1. **Mutable?** No — write-once, append-only; a version snapshot is never edited after creation.
2. **Soft deleted?** No — hard delete only, and only ever as a `CASCADE` from its parent
   `InvoiceDesign` being deleted.
3. **Audit trail?** No dedicated `AuditLog` event — consistent with `InvoiceDesign` itself, whose
   own docstring already treats a design edit as not security/finance-relevant.
4. **Indexed?** `(design, version_number)` together — "list this design's versions in order" and
   "find version N" are the only two access patterns needed.
5. **Encrypted?** No — same content class as `InvoiceDesign.design_data`, which isn't encrypted
   either.
6. **Cascade behavior?** `CASCADE` from `InvoiceDesign` — a version snapshot has no independent
   meaning once its parent design is gone (unlike `Invoice.rendered_design_snapshot`, a COPY living
   on the `Invoice` itself specifically so it survives independently of the design's own lifecycle
   — this table is deliberately not that; it's per-design history, not per-invoice provenance).

**Schema**: `id` (UUID PK), `design` (FK -> `InvoiceDesign`, `CASCADE`, `related_name='versions'`),
`version_number` (positive int, unique together with `design`), `design_data` (JSONField, a full
immutable snapshot), `created_at`.

---

## `invoice_presets` / `invoice_preset_items` (`InvoicePreset` / `InvoicePresetItem`, in `apps.invoices`)

Renamed from v1's `InvoiceTemplate`/`InvoiceTemplateItem` per the spec's explicit naming decision
(avoids colliding with `InvoiceDesign` — flagged and approved two rounds ago, not reverted here).
"Quick-create defaults" — unrelated to visual design.

**`InvoicePreset` schema**: `id`, `user` (FK, `CASCADE`), `name`, `description`, `include_client`,
`client` (FK → `clients.Client`, `SET_NULL`, nullable), `client_name`/`client_email`/
`client_company` (snapshot), `currency` (no `choices=`), `tax_rate`, `discount_amount`,
`payment_terms`, `notes`/`terms`, `late_fee_enabled`/`late_fee_rate`, `is_default`,
`created_at`/`updated_at`. Per the spec's explicit field list for this model, v1's `template`/
`show_pkr_to_client`/`include_payment_methods` are dropped — same reasoning as `Invoice`'s own
dropped fields.

**`InvoicePresetItem` schema**: `id`, `preset` (FK, `CASCADE`), `description`, `quantity`,
`unit_price`, `sort_order`. Direct port of `InvoiceTemplateItem`, renamed FK target only.

1. **Mutable?** Yes. 2. **Soft deleted?** No — hard delete; no downstream financial record
   references a preset. 3. **Audit trail?** No — a personal productivity shortcut, not a
   security/finance action. 4. **Indexed?** None beyond the implicit FK indexes. 5. **Encrypted?**
   No. 6. **Cascade behavior?** `CASCADE` from `User`/`InvoicePreset`; `SET_NULL` from `Client`.

`is_default` enforcement (one per user) uses the identical pattern as `InvoiceDesign.save()` above.

---

## `payments` — import additions (Prompt 12, 08 November 2026) and `payment_import_batches` (`PaymentImportBatch`, in `apps.payments`)

Migration `payments.0003_payment_import_engine` (additive: a defaulted `varchar` column, a nullable FK column, a new table, two indexes and one partial unique index; no existing row is rewritten, so it cannot fail on production data).

**`payments` gains two columns and one constraint.**
- `external_id` `varchar(100)`, `blank`, default `''` — the provider's own transaction id (Wise "TransferWise ID"). Always `''` unless `origin='import'` (checked by `check_payment_ledger`). Free text, not credentials: not encrypted.
- `import_batch` FK -> `payment_import_batches`, **nullable, `PROTECT`**, related_name `payments` — null for manual and invoice-origin payments. PROTECT: a batch that still has payments cannot be deleted by accident.
- `UniqueConstraint(user, source, external_id)` where `external_id <> ''` (name `payments_unique_external_id`, a partial unique index): the same provider transaction cannot enter one person's ledger twice, per source. Rows with no id are exempt.
- `PaymentWriteSerializer` is unchanged: a manual create or edit can never set either column. `PaymentSerializer` exposes `external_id` and `imported_from` (`null` or `{id, file_name, imported_at}`), read through `select_related('import_batch')`.

**`payment_import_batches`** — one row per confirmed import: `id` UUID, `user` FK PROTECT, `source` (the payment source choices), `file_name` (basename only, control characters stripped, <= 255), `file_sha256`, `header_signature` (SHA-256 of the lower-cased header names, indexed), `mapping` JSON (column NAMES and options only, never a row value), `rows_total`, `imported`, `skipped_duplicate`, `skipped_not_income`, `skipped_invalid`, `skipped_unselected` (always sum to `rows_total`), `undone_at` (null), `created_at`. Index `(user, -created_at)`.
1. Mutable? Only `undone_at`, once. Counts and mapping are history.
2. Soft deleted? Never deleted; an undone batch keeps its row (its payments are hard-deleted).
3. Audit? `payment_import_committed` and `payment_import_undone` (counts, source and batch id only; no file name, names or amounts).
4. Indexed? `(user, -created_at)`; `header_signature` for "same headers as last time".
5. Encrypted? No: the owner's own file name and header names; never a row value.
6. Cascade? `user` PROTECT (financial history; accounts are anonymised, never removed). Payments point here with PROTECT.

## `expenses` (`Expense`, in `apps.payments`)

The money-out ledger (Prompt 14, 08 November 2026), a deliberate mirror of `payments`: **every amount spent is exactly one row here**, with a
category, a date, an optional vendor and description, and a deductible flag. Migration `payments.0004_expense` (a new table, one index, one
CHECK constraint; nothing existing is touched, so it cannot fail on production data). Receipts (an image or PDF per expense) are NOT in the
schema: they are a deliberate, costed deferral (DECISIONS.md E6) and will arrive as an additive migration.

**Schema**:
```
id                      UUIDField, primary key
user                    FK -> User, PROTECT, related_name 'expenses'
amount                  Decimal(12,2), CHECK amount > 0 (expenses_amount_positive)
currency                CharField(3), no choices= (validated against the latest snapshot, like everywhere)
expense_date            DateField (PKT date; not in the future, not before 2010-01-01 — enforced in the serializer)
category                CharField(20), 12 choices — apps/payments/constants.py EXPENSE_CATEGORY_CHOICES (software, equipment, internet,
                        utilities, office, fees, marketing, education, professional, travel, contractors, other)
vendor                  CharField(200), blank — plain text
description             CharField(300), blank — plain text
is_deductible           Boolean, default True — the owner's claim that this can reduce taxable income; the Tax module decides what it means
rate_to_usd             Decimal(18,10), null — value of 1 unit of `currency` in USD on (about) expense_date; USD always exactly 1
rate_basis              CharField(10): exact | nearby | estimated | none (same values and meaning as payments)
exchange_rate_snapshot  FK -> ExchangeRateSnapshot, SET_NULL, null, related_name '+'
created_at / updated_at
db_table 'expenses'; ordering -expense_date, -created_at; index expenses_user_date_idx (user, -expense_date)
```

1. **Mutable?** Yes, every field. An expense has no allocations, so nothing else depends on its values. The rate is recomputed when
   `currency` or `expense_date` change (and only then), in `expense_services.update_expense` under `select_for_update()`.
2. **Soft deleted?** No — hard delete plus a full-snapshot `AuditLog` row (`expense_deleted`: amount, currency, date, category,
   deductible flag). A deleted expense has no business consequence beyond the report it was part of (same reasoning as `payments`).
3. **Audit trail?** Yes: `expense_created`, `expense_updated` (changed field names; old/new for amount, currency, date, category and the
   deductible flag; never the vendor or description text), `expense_deleted`. Written after the transaction commits.
4. **Indexed?** `(user, -expense_date)` — every list, summary and report filters and orders on both.
5. **Encrypted?** No — amounts and dates are not credentials; vendor and description are short plain text the owner typed.
6. **Cascade behavior?** `user` PROTECT (a financial record: account deletion anonymizes the user, never removes the row);
   `exchange_rate_snapshot` SET_NULL (a pruned snapshot must not take an expense with it; readers fall back to the current snapshot).

**The historical-rate rule** is the income ledger's: the rate of the snapshot NEAREST `expense_date` is frozen on the row, and reports
convert with that SAME snapshot for both legs (`apps.payments.rollup`), so a past month's total does not change when today's rate changes.

**Not in the ledger:** negative expenses (a vendor refund — future work, like invoice refunds), recurring generation, receipts, and any
imported expense. Income tax is not a category: income tax paid is not a business cost (the Tax module tracks tax paid separately).

---

## `contracts` (`Contract`, in `apps.contracts`)

The signed-document table (Prompt 22, 10 November 2026). One row per contract. Migration `contracts.0001_initial` (a new table, five indexes
and one unique constraint; nothing existing is touched, so it cannot fail on production data). A contract is a draft until it is sent; from
then on its text is frozen and fingerprinted (DECISIONS.md, 10 November 2026, "Contracts: the backend").

**Schema**:
```
id                       UUIDField, primary key
user                     FK -> User, CASCADE, related_name 'contracts'
client                   FK -> Client, SET_NULL, null (optional; the client_* snapshot below keeps the contract readable)
client_name / client_email / client_company   CharField(200) / EmailField / CharField(200), blank — snapshot, plain text
proposal                 FK -> proposals.Proposal, SET_NULL, null — a plain reference to the accepted proposal it started from
invoice                  FK -> invoices.Invoice, SET_NULL, null — a plain reference; changes nothing on the invoice
title                    CharField(200)
template_key             CharField(20): web_development | design | consulting | content_writing | custom
template_version         CharField(20), blank — the clause library version the sections started from
sections                 JSONField list of {id, title, text} — plain text, at most 30 sections
currency                 CharField(3), no choices= (validated in the serializer, like everywhere)
fee_amount               Decimal(12,2), default 0
payment_terms            TextField, blank
start_date / end_date / valid_until   DateField, null (valid_until is the sign-by date)
status                   CharField(10): draft | sent | viewed | signed | declined | withdrawn (`expired` is computed on read, never stored)
view_token               CharField(32), unique, indexed — the credential in the client's link
contract_number          CharField(30), null — CON-YYYY-NNNN, assigned at send; unique per (user, contract_number)
sent_via                 CharField(10): email | link, blank until sent
sent_at                  DateTimeField, null
parties                  JSONField — frozen at send: {freelancer: {name, business_name, city, country}, client: {name, company}}, names only
content_hash             CharField(64), blank — SHA-256 of the canonical form of the frozen text, parties, fee, terms and dates
owner_signed_name / owner_signed_at / owner_signed_ip / owner_signed_user_agent   the freelancer's typed signature, set at send
viewed_at                DateTimeField, null — the FIRST client view only
responded_at / withdrawn_at   DateTimeField, null
signed_name              CharField(120), blank — the client's typed signature
response_message         TextField, blank — the client's optional reason for declining
response_ip / response_user_agent   GenericIPAddressField null / CharField(500) — evidence, set only when the client signs or declines
signed_hash              CharField(64), blank — the fingerprint at the moment of signing (equals content_hash)
signed_copies_sent_at    DateTimeField, null — makes the Celery task send_signed_copies idempotent
created_at / updated_at
db_table 'contracts'; ordering -created_at; indexes (user, status), (user, created_at); unique (user, contract_number)
```

1. **Mutable?** Content only while `draft`. After sending only lifecycle fields change (status, timestamps, the signatures, `signed_copies_sent_at`);
   every edit and delete endpoint refuses anything but a draft (403), and signing re-checks the fingerprint. A signed contract is final.
2. **Soft deleted?** No. Only drafts are hard-deleted (a draft has no record-keeping value). A sent or answered contract is withdrawn, never deleted.
3. **Audit trail?** Yes, every transition, written by `apps/contracts/notifications.py` regardless of any toggle: `contract_created`, `_deleted`,
   `_sent`, `_viewed`, `_withdrawn`, `_signed`, `_declined` (ids, numbers, method, hashes and counts; never contract text, a typed name, the client's
   reason or an email address). `contract_signed_notice` and `contract_declined_notice` are the toggle-gated bell rows.
4. **Indexed?** `(user, status)`, `(user, created_at)`, the unique indexed `view_token`, unique `(user, contract_number)` and the implicit FK indexes.
5. **Encrypted?** No: business text and prices, no credentials. `response_ip`, `response_user_agent`, `owner_signed_ip` and `owner_signed_user_agent`
   are evidence stored only when a person signs, declines or sends, returned only to the owner (`signature_record`), never in a public payload.
6. **Cascade behavior?** `user` CASCADE (accounts are anonymised, never hard-deleted, so it does not fire in practice); `client`, `proposal` and
   `invoice` SET_NULL, so the snapshot fields and the frozen `parties` keep the contract readable if a linked record is removed.

---

## apps.help (Prompt 24, 11 November 2026)

**`apps.help` has no tables and no migration.** Its guide library is Python data (`apps/help/guides/`), its answer cache lives in Redis (24 hours, keyed by a hash,
holding the answer and guide slugs only, never the question), and the two things it records go to existing tables: one `core.AuditLog` row per question
(`help_question`: ids, counts, booleans and words from our own vocabularies) and per rating (`help_answer_rated`), and one `core.AiCallLog` row per model call
(sizes only). Neither event is a bell notification. See DECISIONS.md "Help / AI Assistant: the backend (Prompt 24)".

---

## Not yet in the database

**31 tables across eight apps** are documented above and all of them exist: `apps.users` 6 (`users`, `freelancer_profiles`,
`sessions`, `user_social_accounts`, `trusted_devices`, `email_change_requests`), `apps.admin_panel` 1 (`admin_sessions`),
`apps.clients` 4 (`clients`, `client_notes`, `client_tags`, `client_portal_sessions`), `apps.invoices` 9 (`invoices`,
`invoice_items`, `invoice_partial_payments`, `invoice_reminders`, `invoice_view_events`, `invoice_comments`, `payment_claims`,
`invoice_presets`, `invoice_preset_items`; `invoice_designs` and `invoice_design_versions` were removed), `apps.payments` 4
(`exchange_rate_snapshots`, `payments`, `payment_import_batches`, `expenses`), `apps.proposals` 2 (`proposals`, `proposal_items`),
`apps.contracts` 1 (`contracts`) and the four shared `core` tables (`audit_log`, `api_request_logs`, `ai_call_logs`,
`notification_reads`). (The count was checked against the installed models on 13 November 2026.)

No table exists, on purpose or not yet, for: Subscriptions (the app has no models), exchange-rate alerts, expense receipts, recurring
or imported expenses, a refund ledger, and stored tax figures. `apps.tax`, `apps.health`, `apps.dashboard` and `apps.help` compute
everything on request and have no model or migration.

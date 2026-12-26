# apps/dashboard/demo_seed/guards.py
"""
The two rails that make the seed command safe to run anywhere: for as long as it runs, an outgoing email or a model
request is not "skipped", it RAISES, so an accidental call is loud instead of silent.

What is patched (and why exactly these):
  core.email._send_via_resend       the ONE function that talks to Resend; send_email, send_email_detailed and
                                    send_client_facing_email all reach it through this module's globals.
  core.email._get_custom_smtp_connection   the custom-SMTP path of send_client_facing_email.
  django.core.mail.message.EmailMessage.send   a net under the above: nothing may send through Django's mail either.
  core.ai.call_groq                 the ONE function that reaches Groq; run_ai_task calls it through core.ai's globals.
  apps.contracts.views_public.send_signed_copies   the one Celery task that emails (the signed copies). It is replaced
                                    by a recorder: the task would run in the WORKER, which this process cannot patch.
The PDF render task (apps.invoices.tasks.render_and_store_invoice_pdf) is NOT patched: it is queued for the worker on
purpose, because that is what finalising does.

DemoSeedForbidden derives from BaseException so that no `except Exception` in the app can swallow it.
"""
from contextlib import ExitStack, contextmanager
from types import SimpleNamespace
from unittest import mock


class DemoSeedForbidden(BaseException):
    """A call that the seed command must never make (an email or a model request)."""


PATCHED_FUNCTIONS = (
    'core.email._send_via_resend',
    'core.email._get_custom_smtp_connection',
    'django.core.mail.message.EmailMessage.send',
    'core.ai.call_groq',
    'apps.contracts.views_public.send_signed_copies',
)


def _forbid(what):
    def refuse(*args, **kwargs):
        raise DemoSeedForbidden(f'seed_demo_data must not make this call: {what}')
    return refuse


@contextmanager
def no_email_no_model():
    """Yield a record of the work that was deliberately not queued: {'skipped_tasks': [contract ids]}."""
    record = {'skipped_tasks': []}
    stub = SimpleNamespace(delay=lambda contract_id, *a, **k: record['skipped_tasks'].append(str(contract_id)))
    with ExitStack() as stack:
        stack.enter_context(mock.patch('core.email._send_via_resend', side_effect=_forbid('an email through Resend')))
        stack.enter_context(mock.patch('core.email._get_custom_smtp_connection', side_effect=_forbid('an email through SMTP')))
        stack.enter_context(mock.patch('django.core.mail.message.EmailMessage.send', side_effect=_forbid('an email through Django mail')))
        stack.enter_context(mock.patch('core.ai.call_groq', side_effect=_forbid('a model request')))
        stack.enter_context(mock.patch('apps.contracts.views_public.send_signed_copies', stub))
        yield record

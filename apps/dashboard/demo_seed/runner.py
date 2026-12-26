# apps/dashboard/demo_seed/runner.py
"""
Makes the plan real, THROUGH THE APPLICATION'S OWN ENDPOINTS (DRF APIClient -> real URL routing -> the real views), the
way deploy/test-seed.py does, so every rule the app enforces (numbering, totals, rate snapshots, ledger rows, audit
rows, queued PDF renders) holds for the seeded data too. Nothing here writes a business row directly.

The one exception, and only after a row exists: BACK-DATING. A queryset `.update()` of timestamp fields the API cannot set
(created_at is auto_now_add; sent_at, viewed_at, responded_at, finalised_at and recorded_at are stamped with "now" by the
views). `Seeder.backdated` lists every field touched this way, and the command prints it.
"""
import logging
from collections import Counter
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.apps import apps as django_apps
from django.conf import settings
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.clients.models import Client
from apps.invoices.models import Invoice, InvoicePartialPayment
from apps.payments.models import Expense, Payment
from apps.proposals.models import Proposal

from . import registry
from .plan import CLIENT_BY_KEY, DEFAULT_TEMPLATE, TEMPLATE_BY_CLIENT

logger = logging.getLogger(__name__)

PUBLIC_IPS = {'proposal': '203.0.113.21', 'contract': '203.0.113.34'}   # documentation addresses (RFC 5737)


class SeedError(Exception):
    """An endpoint refused something the plan needs (the message carries the status and the body)."""


def contract_model():
    """
    The Contract model, by registry lookup rather than an import: apps.contracts is a leaf that nothing but config and the two
    PDF modules may import (apps/contracts/tests/test_direction.py). The seed command only reads and deletes the rows it made
    there; every write still goes through the contracts endpoints.
    """
    return django_apps.get_model('contracts', 'Contract')


def fill_first_blank(text, replacement):
    """Replaces the first [[...]] of `text` with `replacement` (two plain searches, like apps.contracts.services.find_blank:
    a pattern here was quadratic on a run of "[" and the repo's regex sweep rejects it)."""
    start = text.find('[[')
    if start == -1:
        return text
    end = text.find(']]', start + 2)
    if end == -1:
        return text
    return text[:start] + replacement + text[end + 2:]


def host():
    """A Host header the server will accept: the first concrete ALLOWED_HOSTS entry, a made-up subdomain of a `.domain.tld` entry,
    else localhost (DEBUG, or ALLOWED_HOSTS = ['*'])."""
    for entry in settings.ALLOWED_HOSTS:
        if entry and entry != '*' and not entry.startswith('.'):
            return entry
    for entry in settings.ALLOWED_HOSTS:
        if entry.startswith('.') and len(entry) > 1:
            return 'api' + entry
    return 'localhost'


def at(day, hour, minute=0):
    return datetime.combine(day, time(hour, minute))


def limit_keys(user, public_ips):
    """Every rate-limit counter this run can touch, so a re-run inside the same hour is not refused (a limit protects the
    web; this is an operator command that would otherwise lock itself out after a --reset)."""
    pk = user.pk
    keys = [f'ratelimit_invoices_{a}_{pk}' for a in ('create', 'finalise', 'mark_sent', 'mark_paid', 'add_payment', 'cancel')]
    keys += [f'ratelimit_clients_{a}_{pk}' for a in ('create',)]
    keys += [f'ratelimit_proposals_{a}_{pk}' for a in ('create', 'send', 'convert', 'update', 'withdraw')]
    keys += [f'ratelimit_contracts_{a}_{pk}' for a in ('create', 'send', 'update', 'withdraw')]
    keys += [f'payments:create:{pk}', f'expenses:create:{pk}']
    for ip in public_ips:
        keys += [f'ratelimit_proposals_public_{k}_{ip}' for k in ('get', 'respond')]
        keys += [f'ratelimit_contracts_public_{k}_{ip}' for k in ('get', 'sign', 'decline')]
    return keys


class Seeder:
    def __init__(self, user, plan, log=None):
        self.user = user
        self.plan = plan
        self.today = plan.today
        self.log = log or (lambda message: None)
        self.api = APIClient()
        self.api.force_authenticate(user=user)
        self.api.defaults['HTTP_HOST'] = host()
        self.api.defaults['HTTP_X_FORWARDED_PROTO'] = 'https'
        self.client_ids = {}         # plan key -> Client pk
        self.proposal_ids = {}       # plan key -> Proposal pk
        self.converted_invoices = {}  # proposal key -> invoice id (a draft made by the convert endpoint)
        self.invoice_ids = {}        # plan key -> Invoice pk
        self.backdated = Counter()   # 'Model.field' -> rows touched
        self.made = Counter()
        self.current_template = DEFAULT_TEMPLATE

    # ── plumbing ──────────────────────────────────────────────────

    def clear_limits(self):
        cache.delete_many(limit_keys(self.user, PUBLIC_IPS.values()))

    def call(self, method, url, data=None, expect=(200, 201), client=None):
        api = client or self.api
        response = getattr(api, method)(url, data, format='json') if data is not None else getattr(api, method)(url, format='json')
        if response.status_code not in expect:
            body = getattr(response, 'data', None)
            raise SeedError(f'{method.upper()} {url} answered {response.status_code}: {body}')
        return response.data if hasattr(response, 'data') else None

    def public_client(self, kind):
        api = APIClient()                       # no cookies and no authentication: a stranger holding the link
        api.defaults['HTTP_HOST'] = host()
        api.defaults['HTTP_X_FORWARDED_PROTO'] = 'https'
        api.defaults['REMOTE_ADDR'] = PUBLIC_IPS[kind]
        return api

    def backdate(self, model, pk, **fields):
        """The only direct write: timestamp fields, after the row exists. `model` is the class, fields are name=value."""
        model.objects.filter(pk=pk).update(**fields)
        for name in fields:
            self.backdated[f'{model.__name__}.{name}'] += 1

    # ── the run ───────────────────────────────────────────────────

    def run(self):
        self.clear_limits()
        original = self.call('get', '/api/auth/settings/notifications/')
        # A client answering a proposal or signing a contract emails the FREELANCER (to the account's own address) unless
        # that notification category is off. No email may leave this command, so the three toggles are off for the run
        # and restored afterwards, whatever happens in between.
        self.call('put', '/api/auth/settings/notifications/', {key: False for key in original})
        try:
            self.profile()
            self.clients()
            self.proposals()
            self.invoices()
            self.ledger_payments()
            self.expenses()
            self.contracts()
        finally:
            self.call('put', '/api/auth/settings/notifications/', dict(original))
        return self.made

    def profile(self):
        self.call('put', '/api/auth/profile/', self.plan.profile)
        self.log('profile set')

    def clients(self):
        for spec in self.plan.clients:
            body = {
                'name': spec.name, 'email': spec.email, 'company': spec.company, 'address': spec.address,
                'phone': spec.phone, 'country': spec.country, 'default_currency': spec.currency,
                'default_payment_terms': spec.terms,
            }
            data = self.call('post', '/api/clients/', body)
            self.client_ids[spec.key] = data['id']
            age = spec.age_days if spec.age_days > 31 else min(spec.age_days, self.today.day - 1)
            self.backdate(Client, data['id'], created_at=at(self.today - timedelta(days=age), 10, 15))
            self.made['clients'] += 1
        self.log(f"{len(self.client_ids)} clients")

    # ── proposals ─────────────────────────────────────────────────

    def proposals(self):
        order = sorted(self.plan.proposals, key=lambda p: (-p.sent_days_ago, p.key))
        for spec in order:
            client = CLIENT_BY_KEY[spec.client]
            body = {
                'client': self.client_ids[spec.client], 'title': spec.title, 'body': spec.body, 'currency': client.currency,
                'scope_sections': [{'title': t, 'text': x} for t, x in spec.scope],
                'items': [{'description': d, 'quantity': str(q), 'unit_price': str(p), 'sort_order': i}
                          for i, (d, q, p) in enumerate(spec.items, start=1)],
                'payment_terms': spec.payment_terms, 'tax_rate': str(spec.tax_rate),
                'valid_until': (self.today + timedelta(days=spec.valid_days)).isoformat(),
            }
            created = self.call('post', '/api/proposals/', body)
            pid = created['id']
            self.proposal_ids[spec.key] = pid
            self.made['proposals'] += 1
            sent_at = viewed_at = responded_at = None
            if spec.outcome != 'draft':
                self.call('post', f'/api/proposals/{pid}/send/', {'method': 'link', 'confirm': True})
                token = Proposal.objects.get(pk=pid).view_token
                sent_at = at(self.today - timedelta(days=spec.sent_days_ago), 9, 40)
                if spec.outcome in ('viewed', 'accepted', 'declined'):
                    self.call('get', f'/api/proposals/public/{token}/', client=self.public_client('proposal'))
                    viewed_at = at(self.today - timedelta(days=spec.viewed_days_ago), 14, 5)
                if spec.outcome in ('accepted', 'declined'):
                    decision = 'accept' if spec.outcome == 'accepted' else 'decline'
                    message = spec.accept_message if decision == 'accept' else spec.decline_message
                    self.call('post', f'/api/proposals/public/{token}/respond/', {'decision': decision, 'message': message},
                              client=self.public_client('proposal'))
                    responded_at = at(self.today - timedelta(days=spec.answered_days_ago), 16, 20)
                if spec.outcome == 'accepted':
                    result = self.call('post', f'/api/proposals/{pid}/convert-to-invoice/', {'save_client': False})
                    self.converted_invoices[spec.key] = result['invoice_id']
            changes = {'created_at': at(self.today - timedelta(days=max(spec.sent_days_ago + 2, 1)), 11, 30)}
            if sent_at:
                changes['sent_at'] = sent_at
            if viewed_at:
                changes['viewed_at'] = viewed_at
            if responded_at:
                changes['responded_at'] = responded_at
            self.backdate(Proposal, pid, **changes)
        self.log(f"{len(self.proposal_ids)} proposals")

    # ── invoices ──────────────────────────────────────────────────

    def use_template(self, key):
        if key != self.current_template:
            self.call('put', '/api/auth/profile/', {'invoice_template': key})
            self.current_template = key

    def invoices(self):
        for spec in self.plan.invoices:
            self.clear_limits()
            client = CLIENT_BY_KEY[spec.client]
            if not spec.from_proposal:        # a converted invoice already took the template of the day it was converted
                self.use_template(TEMPLATE_BY_CLIENT[spec.client])
            body = {
                'client': self.client_ids[spec.client], 'client_name': client.name, 'client_email': client.email,
                'client_company': client.company, 'client_address': client.address, 'client_phone': client.phone,
                'currency': client.currency, 'issue_date': spec.issue.isoformat(), 'due_date': spec.due.isoformat(),
                'notes': spec.notes, 'reminders_enabled': False,
            }
            items = [{'description': d, 'quantity': str(q), 'unit_price': str(p)} for d, q, p in spec.items]
            if spec.from_proposal:
                invoice_id = self.converted_invoices[spec.from_proposal]
                self.call('put', f'/api/invoices/{invoice_id}/', body)   # the dates; the items came from the proposal
            else:
                if spec.recurring:
                    body.update({'is_recurring': True, 'recurring_interval_days': 30, 'recurring_auto_send': False})
                invoice_id = self.call('post', '/api/invoices/', {**body, 'items': items})['id']
            self.invoice_ids[spec.key] = invoice_id
            self.made['invoices'] += 1
            if spec.outcome == 'draft':
                self.backdate(Invoice, invoice_id, created_at=at(spec.issue, 9, 5))
                continue

            # Finalise and mark sent without any email: the manual "I sent it myself" action.
            self.call('post', f'/api/invoices/{invoice_id}/mark-sent/', {'confirm': True, 'send_reminders': False})
            invoice_changes = {
                'created_at': at(spec.issue, 9, 5), 'finalised_at': at(spec.issue, 9, 20), 'sent_at': at(spec.issue, 9, 35),
            }
            if spec.outcome == 'paid':
                pay = spec.payments[0]
                self.call('post', f'/api/invoices/{invoice_id}/mark-paid/',
                          {'source': pay.source, 'payment_date': pay.on.isoformat(), 'notes': ''})
            elif spec.outcome == 'partial':
                for pay in spec.payments:
                    self.call('post', f'/api/invoices/{invoice_id}/payments/', {
                        'amount': str(pay.amount), 'currency': client.currency, 'source': pay.source,
                        'payment_date': pay.on.isoformat(), 'notes': '',
                    })
            elif spec.outcome == 'cancelled':
                self.call('post', f'/api/invoices/{invoice_id}/cancel/', {})
            self.backdate(Invoice, invoice_id, **invoice_changes)
            for allocation in InvoicePartialPayment.objects.filter(invoice_id=invoice_id).select_related('payment'):
                stamp = at(allocation.payment_date, 11, 10)
                self.backdate(InvoicePartialPayment, allocation.pk, recorded_at=stamp)
                self.backdate(Payment, allocation.payment_id, created_at=stamp)
        self.use_template(DEFAULT_TEMPLATE)
        self.log(f"{len(self.invoice_ids)} invoices")

    # ── ledger payments no invoice owns ───────────────────────────

    def ledger_payments(self):
        for spec in self.plan.ledger_payments:
            data = self.call('post', '/api/payments/', {
                'amount': str(spec.amount), 'currency': spec.currency, 'payment_date': spec.on.isoformat(),
                'source': spec.source, 'counterparty': spec.counterparty, 'notes': spec.notes,
            })
            payment_id = data['payment']['id']
            registry.register(self.user, 'payment', payment_id)
            self.backdate(Payment, payment_id, created_at=at(spec.on, 12, 0))
            self.made['ledger payments'] += 1
        self.log(f"{len(self.plan.ledger_payments)} ledger payments")

    # ── expenses ──────────────────────────────────────────────────

    def expenses(self):
        for spec in self.plan.expenses:
            data = self.call('post', '/api/expenses/', {
                'amount': str(spec.amount), 'currency': spec.currency, 'expense_date': spec.on.isoformat(),
                'category': spec.category, 'vendor': spec.vendor, 'description': spec.description,
                'is_deductible': spec.deductible,
            })
            expense_id = data['expense']['id']
            registry.register(self.user, 'expense', expense_id)
            self.backdate(Expense, expense_id, created_at=at(spec.on, 18, 0))
            self.made['expenses'] += 1
        self.log(f"{len(self.plan.expenses)} expenses")

    # ── contracts ─────────────────────────────────────────────────

    def contracts(self):
        Contract = contract_model()
        signer = self.plan.profile['display_name']
        for spec in self.plan.contracts:
            client = CLIENT_BY_KEY[spec.client]
            created = self.call('post', '/api/contracts/', {
                'template_key': spec.template, 'title': spec.title, 'client': self.client_ids[spec.client],
            })
            cid = created['id']
            self.made['contracts'] += 1
            sections = []
            for section in created['sections']:
                text = section['text']
                if section['id'] in spec.blanks:
                    text = fill_first_blank(text, spec.blanks[section['id']])
                sections.append({'id': section['id'], 'title': section['title'], 'text': text})
            patch = {
                'currency': spec.currency, 'fee_amount': str(spec.fee), 'payment_terms': spec.payment_terms,
                'start_date': (self.today + timedelta(days=spec.start_ahead)).isoformat(),
                'end_date': (self.today + timedelta(days=spec.end_ahead)).isoformat(),
                'valid_until': (self.today + timedelta(days=spec.sign_by_ahead)).isoformat(),
            }
            if spec.outcome != 'draft' or spec.blanks:
                patch['sections'] = sections
            self.call('patch', f'/api/contracts/{cid}/', patch)
            changes = {'created_at': at(self.today - timedelta(days=max(spec.sent_days_ago + 2, 3)), 10, 0)}
            if spec.outcome in ('sent', 'signed'):
                self.call('post', f'/api/contracts/{cid}/send/', {'method': 'link', 'confirm': True, 'signer_name': signer})
                token = Contract.objects.get(pk=cid).view_token
                changes.update(sent_at=at(self.today - timedelta(days=spec.sent_days_ago), 9, 50),
                               owner_signed_at=at(self.today - timedelta(days=spec.sent_days_ago), 9, 50))
                if spec.outcome == 'signed':
                    self.call('get', f'/api/contracts/public/{token}/', client=self.public_client('contract'))
                    self.call('post', f'/api/contracts/public/{token}/sign/',
                              {'signer_name': spec.client_signer or client.name, 'agree': True},
                              client=self.public_client('contract'))
                    changes.update(viewed_at=at(self.today - timedelta(days=spec.viewed_days_ago), 13, 15),
                                   responded_at=at(self.today - timedelta(days=spec.signed_days_ago), 15, 45))
            self.backdate(Contract, cid, **changes)
        self.log(f"{len(self.plan.contracts)} contracts")


BACKDATE_REASONS = {
    'Client.created_at': 'auto_now_add: the API always stamps "now"',
    'Invoice.created_at': 'auto_now_add: the API always stamps "now"',
    'Invoice.finalised_at': 'stamped "now" by mark-sent; the invoice was finalised on its issue date',
    'Invoice.sent_at': 'stamped "now" by mark-sent; the invoice was sent on its issue date',
    'InvoicePartialPayment.recorded_at': 'stamped "now" when a payment is recorded; it was recorded on its payment date',
    'Payment.created_at': 'auto_now_add: the API always stamps "now"',
    'Expense.created_at': 'auto_now_add: the API always stamps "now"',
    'Proposal.created_at': 'auto_now_add: the API always stamps "now"',
    'Proposal.sent_at': 'stamped "now" by send; it was sent days ago',
    'Proposal.viewed_at': 'stamped "now" by the first public view',
    'Proposal.responded_at': 'stamped "now" by the answer',
    'Contract.created_at': 'auto_now_add: the API always stamps "now"',
    'Contract.sent_at': 'stamped "now" by send',
    'Contract.owner_signed_at': 'stamped "now" by send (the freelancer signs by sending)',
    'Contract.viewed_at': 'stamped "now" by the first public view',
    'Contract.responded_at': 'stamped "now" by the client signing',
}


# ══════════════════════════════════════════════════════════════════
# Reading what is there (rail 3) and removing what the command made (--reset)
# ══════════════════════════════════════════════════════════════════

def _marked_client_ids(user):
    return [c.pk for c in Client.objects.filter(user=user) if registry.is_marked_client_email(c.email)]


def unmarked_data(user):
    Contract = contract_model()
    """{kind: count} of rows this user has that the command did NOT make. Empty means the account is clean or seeded only."""
    marked = _marked_client_ids(user)
    payment_ids = registry.registered_ids(user, 'payment')
    expense_ids = registry.registered_ids(user, 'expense')
    found = Counter()
    found['clients'] = Client.objects.filter(user=user).exclude(pk__in=marked).count()
    found['invoices'] = Invoice.objects.filter(user=user).exclude(client_id__in=marked).count()
    owned_by_marked = Payment.objects.filter(user=user, invoice_allocations__invoice__client_id__in=marked).values_list('pk', flat=True)
    owned = {str(pk) for pk in owned_by_marked}
    found['payments'] = sum(1 for pk in Payment.objects.filter(user=user).values_list('pk', flat=True)
                            if str(pk) not in payment_ids and str(pk) not in owned)
    found['expenses'] = sum(1 for pk in Expense.objects.filter(user=user).values_list('pk', flat=True) if str(pk) not in expense_ids)
    found['proposals'] = Proposal.objects.filter(user=user).exclude(client_id__in=marked).count()
    found['contracts'] = Contract.objects.filter(user=user).exclude(client_id__in=marked).count()
    return {kind: n for kind, n in found.items() if n}


def seeded_counts(user):
    Contract = contract_model()
    marked = _marked_client_ids(user)
    return {
        'clients': len(marked),
        'invoices': Invoice.objects.filter(user=user, client_id__in=marked).count(),
        'ledger payments': len(registry.registered_ids(user, 'payment')),
        'expenses': len(registry.registered_ids(user, 'expense')),
        'proposals': Proposal.objects.filter(user=user, client_id__in=marked).count(),
        'contracts': Contract.objects.filter(user=user, client_id__in=marked).count(),
    }


def reset(user):
    """Deletes ONLY marked rows (and what hangs off marked clients), then the registry itself. Returns what was removed."""
    from core.models import AuditLog

    Contract = contract_model()
    marked = _marked_client_ids(user)
    removed = Counter()
    windows = registry.run_windows(user)
    payment_ids = registry.registered_ids(user, 'payment')
    expense_ids = registry.registered_ids(user, 'expense')

    removed['contracts'] = Contract.objects.filter(user=user, client_id__in=marked).delete()[0]
    removed['proposals'] = Proposal.objects.filter(user=user, client_id__in=marked).delete()[0]
    invoices = Invoice.objects.filter(user=user, client_id__in=marked)
    payment_pks = set(Payment.objects.filter(user=user, invoice_allocations__invoice__in=invoices).values_list('pk', flat=True))
    InvoicePartialPayment.objects.filter(invoice__in=invoices).delete()          # allocations first: Payment is PROTECTed
    removed['invoices'] = invoices.count()
    invoices.delete()
    payment_pks |= {pk for pk in Payment.objects.filter(user=user).values_list('pk', flat=True) if str(pk) in payment_ids}
    removed['payments'] = Payment.objects.filter(pk__in=payment_pks).delete()[0]
    removed['expenses'] = Expense.objects.filter(user=user, pk__in=[pk for pk in expense_ids]).delete()[0]
    removed['clients'] = Client.objects.filter(user=user, pk__in=marked).delete()[0]

    # The audit trail of the seeding itself: the registry, and the rows the seeded actions wrote during a run window.
    audit = AuditLog.objects.filter(user=user, event__in=(registry.ROW_EVENT,))
    removed['registry rows'] = audit.delete()[0]
    for started, finished in windows:
        removed['audit rows'] += AuditLog.objects.filter(
            user=user, created_at__gte=started - timedelta(seconds=1), created_at__lte=finished + timedelta(seconds=1),
        ).exclude(event=registry.RUN_EVENT).delete()[0]
    AuditLog.objects.filter(user=user, event=registry.RUN_EVENT).delete()
    return removed

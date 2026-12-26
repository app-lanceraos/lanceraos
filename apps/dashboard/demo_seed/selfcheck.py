# apps/dashboard/demo_seed/selfcheck.py
"""
The self-check: after seeding, read the figures back from the application's OWN endpoints and services (never the model)
and test the story against them. `run_selfcheck` returns (figures, problems): `figures` is what the command prints,
`problems` is empty only when the story is met (the command exits non-zero otherwise).
"""
from datetime import timedelta
from decimal import Decimal

from rest_framework.test import APIClient

from apps.clients.models import Client
from apps.dashboard import insight_facts, services
from apps.invoices.models import Invoice
from apps.proposals.models import Proposal

from . import runner


def _api(user):
    api = APIClient()
    api.force_authenticate(user=user)
    api.defaults['HTTP_HOST'] = runner.host()
    api.defaults['HTTP_X_FORWARDED_PROTO'] = 'https'
    return api


def _get(api, url):
    response = api.get(url, format='json')
    if response.status_code != 200:
        raise runner.SeedError(f'GET {url} answered {response.status_code}: {response.data}')
    return response.data


def run_selfcheck(user, today):
    api = _api(user)
    problems = []
    marked = runner._marked_client_ids(user)
    figures = {'counts': runner.seeded_counts(user)}

    # ── the app's own dashboard, payments, health and tax numbers ──
    summary = _get(api, '/api/dashboard/summary/')
    kpis = summary['kpis']
    trend = summary['income_trend']['months']
    figures['dashboard'] = {
        'currency': user.profile.default_currency,
        'outstanding': kpis['outstanding']['total'], 'outstanding_count': kpis['outstanding']['count'],
        'overdue': kpis['overdue']['total'], 'overdue_count': kpis['overdue']['count'],
        'paid_this_month': kpis['paid_this_month']['total'],
        'previous_month': kpis['paid_this_month']['previous_month_total'],
        'month_over_month_pct': kpis['paid_this_month']['pct_change'],
        'active_clients': kpis['active_clients']['count'],
        'income_by_month': [(m['month'], m['collected']) for m in trend],
    }
    payments_summary = _get(api, '/api/payments/summary/')
    figures['payments_summary'] = payments_summary
    health = _get(api, '/api/health/score/?months=12')
    figures['health'] = {'score': health['score'], 'grade': health['grade_label'], 'partial': health['partial']}
    tax = _get(api, '/api/tax/overview/')
    figures['tax'] = {
        'tax_year': tax['tax_year'], 'rate_percent': tax['rate']['percent'], 'export_total_pkr': tax['export']['total'],
        'export_payments': tax['export']['count'], 'estimated_tax_taken': tax['export']['expected_deduction'],
        'unconverted': tax['unconverted_count'],
    }
    facts = insight_facts.compute_facts(services.build_context(user))
    figures['insight_facts'] = [fact.key for fact in facts]

    # ── the story ──
    collected = [Decimal(m['collected']) for m in trend]
    if len(collected) >= 3:
        last_full, before_that, this_month = collected[-2], collected[-3], collected[-1]
        if before_that <= 0 or last_full < before_that * Decimal('1.15'):
            problems.append(f'income did not grow: last month {last_full} is not clearly above the month before {before_that}')
        if this_month <= 0:
            problems.append('this month has no income yet (it should be partly done)')
        if not all(collected[i] < collected[i + 1] for i in range(len(collected) - 3)):
            problems.append(f'income is not rising month on month: {collected}')

    invoices = Invoice.objects.filter(user=user, client_id__in=marked)
    by_status = {status: invoices.filter(status=status).count() for status in
                 ('paid', 'partially_paid', 'sent', 'draft', 'cancelled')}
    overdue = [i for i in invoices if i.days_overdue > 0]
    figures['invoice_statuses'] = {**by_status, 'overdue (a past due date)': len(overdue)}
    if len(overdue) != 3:
        problems.append(f'expected 3 overdue invoices, found {len(overdue)}')
    if sorted(i.days_overdue for i in overdue) != [5, 14, 40]:
        problems.append(f'overdue invoices should be 5, 14 and 40 days late, found {sorted(i.days_overdue for i in overdue)}')
    if by_status['partially_paid'] != 2:
        problems.append(f"expected 2 partially paid invoices, found {by_status['partially_paid']}")
    if by_status['draft'] != 1 or by_status['cancelled'] != 1:
        problems.append('expected exactly one draft and one cancelled invoice')
    if by_status['paid'] < 15:
        problems.append(f"expected most invoices to be paid, found {by_status['paid']}")
    sent_not_due = [i for i in invoices.filter(status__in=('sent', 'viewed')) if i.days_overdue == 0]
    if len(sent_not_due) != 3:
        problems.append(f'expected 3 sent invoices not yet due, found {len(sent_not_due)}')
    if invoices.filter(is_recurring=True, parent_invoice__isnull=True, recurring_paused=False).count() != 1:
        problems.append('expected exactly one active recurring invoice')
    else:
        root = invoices.get(is_recurring=True, parent_invoice__isnull=True)
        if root.next_recurring_date is None or not (today <= root.next_recurring_date <= today + timedelta(days=7)):
            problems.append(f'the recurring invoice should be due within 7 days, next date is {root.next_recurring_date}')
    templates_used = set(invoices.values_list('base_template', flat=True))
    figures['invoice_templates_in_use'] = sorted(t for t in templates_used if t)
    currencies = set(invoices.values_list('currency', flat=True))
    if len(currencies) < 2:
        problems.append('expected invoices in at least two currencies')

    proposals = {p.status: 0 for p in Proposal.objects.filter(user=user, client_id__in=marked)}
    for p in Proposal.objects.filter(user=user, client_id__in=marked):
        proposals[p.status] += 1
    figures['proposal_statuses'] = proposals
    if not (proposals.get('accepted') and proposals.get('declined') and proposals.get('draft') and proposals.get('viewed')):
        problems.append(f'proposal statuses are not the planned mix: {proposals}')
    if Proposal.objects.filter(user=user, client_id__in=marked, converted_invoice__isnull=False).count() != 1:
        problems.append('expected exactly one proposal converted to an invoice')
    if Proposal.objects.filter(user=user, status__in=('sent', 'viewed')).count() < 2:
        problems.append('expected proposals waiting for an answer')
    if Proposal.objects.filter(user=user, ai_generated_at__isnull=False).exists():
        problems.append('a seeded proposal claims to be AI-written')

    Contract = runner.contract_model()
    contracts = {c.status: 0 for c in Contract.objects.filter(user=user, client_id__in=marked)}
    for c in Contract.objects.filter(user=user, client_id__in=marked):
        contracts[c.status] += 1
    figures['contract_statuses'] = contracts
    if sorted(contracts) != ['draft', 'sent', 'signed']:
        problems.append(f'contract statuses are not the planned mix: {contracts}')

    if len(figures['counts']) and figures['counts']['clients'] != 9:
        problems.append(f"expected 9 clients, found {figures['counts']['clients']}")
    if not any(f == 'client_concentration' for f in figures['insight_facts']):
        problems.append(f"no client-concentration insight fact is offered (facts offered: {figures['insight_facts']})")
    if 'month_vs_previous' not in figures['insight_facts']:
        problems.append('no month-against-month insight fact is offered')
    if tax['rate']['percent'] is None or str(tax['rate']['percent']).rstrip('0').rstrip('.') != '0.25':
        problems.append(f"the Tax page should show the PSEB rate 0.25, shows {tax['rate']['percent']}")
    if tax['export']['count'] < 5:
        problems.append('the Tax page has too little export income for a real estimate')
    if health['score'] is None:
        problems.append('the Health score is empty')
    if Client.objects.filter(user=user, pk__in=marked, is_active=True).count() != 9:
        problems.append('expected 9 active clients')
    return figures, problems

# apps/dashboard/demo_seed/plan.py
"""
The showcase story as DATA, and nothing else: no database, no network, no clock. `build_plan(today)` returns every
client, invoice, payment, expense, proposal and contract the command will create, with every date worked out from
`today`, so the same story is told on any run date (shifted) and the tests can read it without touching a database.

The story: a Pakistan-based freelance full-stack developer whose business has grown over seven months. Nine clients
(five in Pakistan billed in PKR, three abroad in USD, one in the UK in GBP), about thirty invoices, a handful of ledger
payments that were never invoiced, about thirty-five expenses across all twelve categories, six proposals and three
contracts. Every name below is invented. Every client email ends in the one reserved domain.

Dates: invoices that are paid are placed on the CALENDAR (`k` months back, a day of the month), so "last month is
clearly above the month before" is true whatever the run date; invoices whose point is their status (overdue by 5, 14
and 40 days, sent and not yet due, a draft) are placed in days relative to today. Nothing is ever in the future except
due dates and valid-until dates.
"""
import random
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from dateutil.relativedelta import relativedelta

EMAIL_DOMAIN = 'demo-clients.example.com'
RANDOM_SEED = 20261231
MONTHS_OF_HISTORY = 7            # k = 6 .. 0 (six full months and the current one)

# Nominal USD value of one unit, only for the plan's OWN sanity numbers (the tests); the app converts with its snapshots.
NOMINAL_TO_USD = {'USD': Decimal('1'), 'GBP': Decimal('1.27'), 'PKR': Decimal('0.0036')}


# ══════════════════════════════════════════════════════════════════
# Date helpers
# ══════════════════════════════════════════════════════════════════

def month_start(today, k):
    """First day of the month `k` calendar months before today's month."""
    return today.replace(day=1) - relativedelta(months=k)


def calendar_day(today, k, day):
    """Day `day` of the month `k` months back (clamped to that month's length), never later than today."""
    first = month_start(today, k)
    d = first + timedelta(days=min(day, monthrange(first.year, first.month)[1]) - 1)
    return min(d, today)


def ago(today, days):
    return today - timedelta(days=days)


def money(value):
    return Decimal(str(value)).quantize(Decimal('0.01'))


# ══════════════════════════════════════════════════════════════════
# Spec records
# ══════════════════════════════════════════════════════════════════

@dataclass
class ClientSpec:
    key: str
    name: str
    company: str
    currency: str
    country: str
    address: str
    phone: str
    terms: int
    age_days: int            # how long ago the client "was added" (back-dated created_at)

    @property
    def email(self):
        return f"{self.name.lower().replace(' ', '.')}@{EMAIL_DOMAIN}"


@dataclass
class PaymentOnInvoice:
    on: date
    amount: Decimal
    source: str


@dataclass
class InvoiceSpec:
    key: str
    client: str
    issue: date
    due: date
    items: list              # [(description, quantity, unit_price)]
    outcome: str             # paid | partial | sent | overdue | draft | cancelled
    payments: list = field(default_factory=list)   # [PaymentOnInvoice]; one full payment for 'paid'
    notes: str = ''
    recurring: bool = False
    from_proposal: str = ''  # a proposal key: the invoice is created by converting that accepted proposal

    @property
    def currency_total(self):
        return sum((money(q) * money(p) for _d, q, p in self.items), Decimal('0'))


@dataclass
class LedgerPaymentSpec:
    key: str
    on: date
    amount: Decimal
    currency: str
    source: str
    counterparty: str
    notes: str


@dataclass
class ExpenseSpec:
    on: date
    amount: Decimal
    currency: str
    category: str
    vendor: str
    description: str
    deductible: bool = True


@dataclass
class ProposalSpec:
    key: str
    client: str
    title: str
    body: str
    scope: list              # [(title, text)]
    items: list              # [(description, quantity, unit_price)]
    payment_terms: str
    outcome: str             # accepted | declined | awaiting | sent | viewed | draft
    sent_days_ago: int = 0
    viewed_days_ago: int = 0
    answered_days_ago: int = 0
    decline_message: str = ''
    accept_message: str = ''
    valid_days: int = 21     # valid until today + this many days (a proposal cannot be sent already expired)
    tax_rate: Decimal = Decimal('0')


@dataclass
class ContractSpec:
    key: str
    client: str
    template: str
    title: str
    outcome: str             # signed | sent | draft
    fee: Decimal
    currency: str
    payment_terms: str
    start_ahead: int         # start date = today + this (may be negative)
    end_ahead: int
    blanks: dict = field(default_factory=dict)   # section id -> text that replaces its first [[...]]
    sent_days_ago: int = 0
    viewed_days_ago: int = 0
    signed_days_ago: int = 0
    client_signer: str = ''
    sign_by_ahead: int = 14


@dataclass
class Plan:
    today: date
    profile: dict
    clients: list
    invoices: list
    ledger_payments: list
    expenses: list
    proposals: list
    contracts: list

    def counts(self):
        return {
            'clients': len(self.clients),
            'invoices': len(self.invoices),
            'ledger payments (not linked to an invoice)': len(self.ledger_payments),
            'expenses': len(self.expenses),
            'proposals': len(self.proposals),
            'contracts': len(self.contracts),
        }


# ══════════════════════════════════════════════════════════════════
# The profile (the issuer printed on every invoice) and the clients
# ══════════════════════════════════════════════════════════════════

PROFILE = {
    'display_name': 'Bilal Hashmi',
    'business_name': 'Hashmi Web Studio',
    'phone': '0300-5550142',
    'address_line1': 'Office 14, Gulberg Business Square',
    'address_line2': 'Main Boulevard',
    'city': 'Lahore',
    'country': 'Pakistan',
    'default_currency': 'PKR',
    'default_payment_terms': 30,
    'invoice_template': 'professional',
    'bank_name': 'Karakoram Commercial Bank',
    'bank_account_number': 'PK00 KCBL 0000 1234 5678 9012',
    'jazzcash_number': '0300-5550142',
    'payoneer_email': 'billing@hashmiwebstudio.example.com',
    'pseb_registered': True,
    # Invented identifiers: valid in shape only, so the Tax page shows the PSEB-registered rate.
    'ntn_input': '7654321',
    'pseb_input': '31415926',
}

CLIENTS = [
    ClientSpec('ALD', 'Daniel Whitcombe', 'Alderbrook Analytics', 'USD', 'United States',
               '410 Ferndale Avenue, Portland, OR 97205', '+1 503 555 0188', 30, 215),
    ClientSpec('TID', 'Priya Raman', 'Tideway Health Tech', 'USD', 'United States',
               '88 Harbor Street, Boston, MA 02110', '+1 617 555 0127', 21, 150),
    ClientSpec('BRH', 'Mateo Arriaga', 'Brightharbor Commerce', 'USD', 'United States',
               '2200 Mesa Drive, Austin, TX 78701', '+1 512 555 0163', 30, 70),
    ClientSpec('KFS', 'Eleanor Voss', 'Kestrel & Finch Studio', 'GBP', 'United Kingdom',
               '14 Millers Row, Bristol BS1 4TQ', '+44 117 555 0142', 30, 110),
    ClientSpec('ZRK', 'Hina Qureshi', 'Zarkoon Textiles (Pvt) Ltd', 'PKR', 'Pakistan',
               'Plot 31, Small Industrial Estate, Faisalabad', '0321-5550118', 30, 205),
    ClientSpec('PEH', 'Omar Bukhari', 'Pehchaan Foods', 'PKR', 'Pakistan',
               '17-B, Sunset Boulevard, DHA Phase 2, Karachi', '0333-5550174', 30, 180),
    ClientSpec('NUQ', 'Sana Malik', 'Nuqta Learning', 'PKR', 'Pakistan',
               'Floor 3, Blue Area Plaza, Islamabad', '0345-5550191', 30, 140),
    ClientSpec('BRF', 'Faizan Rehmani', 'Baraf Logistics', 'PKR', 'Pakistan',
               'Warehouse 6, Sundar Industrial Estate, Lahore', '0300-5550133', 15, 120),
    ClientSpec('SEH', 'Rukhsar Tanoli', 'Sehra Home Goods', 'PKR', 'Pakistan',
               'Shop 9, Liberty Market, Lahore', '0312-5550166', 15, 8),
]
CLIENT_BY_KEY = {c.key: c for c in CLIENTS}

# The invoice template each client's invoices use (one profile preference is switched per invoice, the way a person
# changes their default in the Template Gallery). Eight different templates across nine clients.
TEMPLATE_BY_CLIENT = {
    'ALD': 'pro_executive', 'ZRK': 'free_clean', 'TID': 'modern', 'BRH': 'professional', 'KFS': 'pro_studio',
    'PEH': 'free_modern', 'NUQ': 'free_essential', 'BRF': 'free_classic', 'SEH': 'free_simple',
}
DEFAULT_TEMPLATE = 'professional'

HOURS = 'hours'


def _paid(key, client, today, k, day, terms, paid_after, items, source, notes=''):
    issue = calendar_day(today, k, day)
    pay_on = min(issue + timedelta(days=paid_after), today)
    spec = InvoiceSpec(key, client, issue, issue + timedelta(days=terms), items, 'paid', notes=notes)
    spec.payments = [PaymentOnInvoice(pay_on, spec.currency_total, source)]
    return spec


def _invoices(today):
    inv = []

    # ── Alderbrook Analytics (USD): a monthly retainer, always paid before the due date, the biggest client ──
    ald = [
        (6, [('Backend API development', 14, 40), ('Code review and testing', 6, 40)]),
        (5, [('Dashboard data pipeline sprint', 15, 60), ('Reporting module', 10, 60)]),
        (4, [('Dashboard front-end sprint', 22, 60), ('API performance tuning', 16, 60)]),
        (3, [('Role-based access and audit trail', 28, 60), ('Integration testing', 16, 60)]),
        (2, [('Export and scheduling features', 40, 60), ('Bug fixes and support', 26, 60)]),
        (1, [('Customer segmentation module', 46, 60), ('Support and maintenance', 28, 60)]),
    ]
    for k, items in ald:
        inv.append(_paid(f'ALD{k}', 'ALD', today, k, 4, 30, 18, items, 'payoneer'))
    issue = ago(today, 12)
    inv.append(InvoiceSpec('ALD0', 'ALD', issue, issue + timedelta(days=30),
                           [('Monthly retainer: API work and support', 72, 60)], 'sent'))

    # ── Zarkoon Textiles (PKR): pays on time ──
    for k, day, items in [
        (6, 8, [('Product catalogue pages', 14, 3500), ('Mobile layout fixes', 10, 3500)]),
        (5, 10, [('Order tracking widget', 20, 3500), ('Copy and image updates', 8, 3500)]),
        (4, 6, [('Wholesale portal: login and price lists', 24, 3500)]),
        (2, 9, [('Checkout flow improvements', 22, 3500), ('Payment page testing', 6, 3500)]),
        (1, 7, [('Seasonal landing page', 16, 3500)]),
    ]:
        inv.append(_paid(f'ZRK{k}', 'ZRK', today, k, day, 30, 12, items, 'bank'))
    # The one recurring invoice: monthly, active, and its next date is within seven days.
    issue = today + timedelta(days=4) - relativedelta(months=1)
    root = InvoiceSpec('ZRKR', 'ZRK', issue, issue + timedelta(days=15),
                       [('Monthly website care plan', 1, 60000)], 'paid', recurring=True,
                       notes='Monthly care plan: hosting checks, updates and small changes.')
    root.payments = [PaymentOnInvoice(issue + timedelta(days=8), root.currency_total, 'bank')]
    inv.append(root)

    # ── Pehchaan Foods (PKR) ──
    inv.append(_paid('PEH4', 'PEH', today, 4, 15, 30, 20, [('Online ordering menu build', 20, 4000)], 'bank'))
    inv.append(_paid('PEH3', 'PEH', today, 3, 3, 30, 15,
                     [('Delivery zones and pricing logic', 16, 4000), ('Admin order screen', 8, 4000)], 'bank'))
    issue = ago(today, 20)
    peh_partial = InvoiceSpec('PEH0', 'PEH', issue, issue + timedelta(days=30),
                              [('Loyalty points feature', 30, 4000)], 'partial')
    peh_partial.payments = [PaymentOnInvoice(issue + timedelta(days=5), Decimal('60000.00'), 'bank')]
    inv.append(peh_partial)

    # ── Nuqta Learning (PKR) ──
    inv.append(_paid('NUQ2', 'NUQ', today, 2, 14, 30, 25,
                     [('Student dashboard screens', 18, 3000), ('Progress charts', 8, 3000)], 'bank'))
    issue = ago(today, 35)
    inv.append(InvoiceSpec('NUQ0', 'NUQ', issue, issue + timedelta(days=30),
                           [('Course certificate export', 22, 3000)], 'overdue'))         # 5 days overdue
    issue = ago(today, 55)
    inv.append(InvoiceSpec('NUQX', 'NUQ', issue, issue + timedelta(days=30),
                           [('Quiz module prototype', 20, 3000)], 'cancelled',
                           notes='The client postponed the quiz module, so this invoice was cancelled.'))

    # ── Baraf Logistics (PKR): chronically late ──
    inv.append(_paid('BRF3', 'BRF', today, 3, 6, 15, 40, [('Dispatch board prototype', 18, 3800)], 'bank'))
    issue = ago(today, 55)
    inv.append(InvoiceSpec('BRF1', 'BRF', issue, issue + timedelta(days=15),
                           [('Driver app: job assignment screens', 32, 3800)], 'overdue'))  # 40 days overdue
    issue = ago(today, 29)
    inv.append(InvoiceSpec('BRF0', 'BRF', issue, issue + timedelta(days=15),
                           [('Route report exports', 20, 3800)], 'overdue'))                # 14 days overdue

    # ── Sehra Home Goods (PKR): the new client this month ──
    issue = ago(today, 6)
    inv.append(InvoiceSpec('SEH0', 'SEH', issue, issue + timedelta(days=15),
                           [('Storefront setup and theme', 24, 3500)], 'sent'))

    # ── Tideway Health Tech (USD) ──
    inv.append(_paid('TID2', 'TID', today, 2, 12, 21, 15, [('Patient intake form builder', 12, 55)], 'wise'))
    inv.append(_paid('TID1', 'TID', today, 1, 11, 21, 17, [('Appointment reminder service', 16, 55)], 'wise'))
    issue = ago(today, 24)
    tid_new = InvoiceSpec('TIDP', 'TID', issue, issue + timedelta(days=21),
                          [('Insurance eligibility check screen', 40, 55)], 'paid')
    tid_new.payments = [PaymentOnInvoice(issue + timedelta(days=13), tid_new.currency_total, 'wise')]
    inv.append(tid_new)
    issue = ago(today, 9)
    inv.append(InvoiceSpec('TID0', 'TID', issue, issue + timedelta(days=21),
                           [('Clinician scheduling view', 14, 55)], 'sent'))
    issue = today
    inv.append(InvoiceSpec('TIDD', 'TID', issue, issue + timedelta(days=21),
                           [('Reporting export (draft quote)', 10, 55)], 'draft'))

    # ── Kestrel & Finch Studio (GBP) ──
    inv.append(_paid('KFS3', 'KFS', today, 2, 14, 30, 14, [('Brochure site build', 12, 38)], 'wise'))
    inv.append(_paid('KFS1', 'KFS', today, 1, 16, 30, 12,
                     [('Booking calendar integration', 14, 38), ('Gallery and CMS setup', 6, 38)], 'wise'))
    issue = ago(today, 25)
    kfs_partial = InvoiceSpec('KFS0', 'KFS', issue, issue + timedelta(days=30),
                              [('Portfolio site, phase 2', 28, 38)], 'partial')
    kfs_partial.payments = [PaymentOnInvoice(issue + timedelta(days=14), Decimal('500.00'), 'wise')]
    inv.append(kfs_partial)

    # ── Brightharbor Commerce (USD) ──
    inv.append(_paid('BRH1', 'BRH', today, 1, 22, 30, 6,
                     [('Cart abandonment email integration', 10, 45)], 'payoneer'))
    issue = ago(today, 14)
    brh = InvoiceSpec('BRHP', 'BRH', issue, issue + timedelta(days=14),
                      [('Catalogue and product pages', 24, 45), ('Checkout and payment integration', 20, 45)],
                      'paid', from_proposal='storefront')
    brh.payments = [PaymentOnInvoice(issue + timedelta(days=9), brh.currency_total, 'payoneer')]
    inv.append(brh)

    inv.sort(key=lambda s: (s.issue, s.key))
    return inv


def _ledger_payments(today):
    return [
        LedgerPaymentSpec('L1', ago(today, 100), Decimal('640.00'), 'USD', 'payoneer',
                          'Quillmark Games', 'Payoneer transfer for a one-off game UI job.'),
        LedgerPaymentSpec('L2', ago(today, 61), Decimal('45000.00'), 'PKR', 'jazzcash',
                          'Ghazala Naveed', 'Web tutoring package, paid on JazzCash.'),
        LedgerPaymentSpec('L3', ago(today, 44), Decimal('300.00'), 'GBP', 'wise',
                          'Ostrava Pixel Works', 'Landing page for a small studio, paid in pounds.'),
        LedgerPaymentSpec('L4', ago(today, 27), Decimal('410.00'), 'USD', 'wise',
                          'Mehrab Ventures', 'Bug-fix day rate, no invoice raised.'),
        LedgerPaymentSpec('L5', ago(today, 9), Decimal('60000.00'), 'PKR', 'bank',
                          'Lahori Kitchen Ltd', 'Menu page update, bank transfer.'),
    ]


# ══════════════════════════════════════════════════════════════════
# Expenses: about thirty-five, all twelve categories, seven months
# ══════════════════════════════════════════════════════════════════

def _expenses(today):
    rng = random.Random(RANDOM_SEED)
    out = []

    def add(k, day, amount, currency, category, vendor, description, deductible=True):
        out.append(ExpenseSpec(calendar_day(today, k, day), money(amount), currency, category, vendor, description, deductible))

    def jitter(base, spread):
        return Decimal(base) + Decimal(rng.randint(-spread, spread))

    for k in range(6, -1, -1):
        add(k, 3, jitter(4200, 150), 'PKR', 'internet', 'Zaytoon Broadband', 'Monthly fibre internet')
        add(k, 5, jitter(18, 2), 'USD', 'software', 'CloudNimbus Hosting', 'Servers and domains for client sites')
    for k in (5, 3, 1):
        add(k, 14, jitter(21500, 1800), 'PKR', 'utilities', 'Lumen Power Supply', 'Electricity bill for the home office')
    for k in (6, 4, 2, 0):
        add(k, 8, jitter(24000, 500), 'PKR', 'office', 'Hub & Desk Coworking', 'Hot-desk pass for client meeting days')
    for k in (5, 3, 1):
        add(k, 20, jitter(2900, 400), 'PKR', 'fees', 'ClearRoute Payment Fees', 'Fees charged on incoming transfers')
    add(4, 11, 15500, 'PKR', 'marketing', 'Nukta Ads', 'Local search ads for the portfolio site')
    add(1, 12, 22000, 'PKR', 'marketing', 'Nukta Ads', 'Ads for the care-plan offer')
    add(5, 17, 12900, 'PKR', 'education', 'Pathmakers Academy', 'Advanced testing course')
    add(2, 22, 8500, 'PKR', 'education', 'Pathmakers Academy', 'Cloud security workshop', deductible=False)
    add(3, 25, 18000, 'PKR', 'professional', 'Qadri & Associates', 'Accountant: yearly filing support')
    add(0, 2, 12000, 'PKR', 'professional', 'Registry Renewal Desk', 'Yearly registration renewal fee')
    add(2, 6, 36000, 'PKR', 'travel', 'Rahguzar Travel', 'Train and taxi for an on-site client workshop')
    add(4, 18, 45000, 'PKR', 'contractors', 'Rafay Imran (designer)', 'Logo and icon set for a client project')
    add(1, 9, 60000, 'PKR', 'contractors', 'Rafay Imran (designer)', 'Landing page visuals for a client project')
    add(5, 9, 245000, 'PKR', 'equipment', 'Techbazaar Laptops', 'Laptop for development work')
    add(6, 24, 59, 'USD', 'software', 'PixelForge Licences', 'Annual design tool licence')
    # One vendor used four times with the category "other": the category suggestion has a history to read.
    for k, day, amount in ((5, 28, 2400), (3, 28, 2650), (1, 27, 2300), (0, 1, 2800)):
        add(k, day, amount, 'PKR', 'other', 'Mehfil Tea & Pantry', 'Office pantry supplies')
    out.sort(key=lambda e: e.on)
    return out


# ══════════════════════════════════════════════════════════════════
# Proposals and contracts (hand-style text, never AI text)
# ══════════════════════════════════════════════════════════════════

def _proposals():
    return [
        ProposalSpec(
            'storefront', 'BRH', 'Storefront rebuild: catalogue and checkout',
            'Thank you for the call last week. Below is my plan for rebuilding your storefront so that browsing a product '
            'and paying for it takes fewer steps. I will work in two blocks, show you the result after each one, and fix '
            'what you flag before moving on.\n\nI have built similar catalogues for two other online shops this year, so '
            'the structure is familiar. If anything in the scope below is not what you had in mind, tell me and I will '
            'adjust it before we start.',
            [('Catalogue and product pages', 'Product list, filters, product detail pages and image handling.'),
             ('Checkout and payment', 'A shorter checkout, order confirmation emails and the payment integration.')],
            [('Catalogue and product pages', 24, 45), ('Checkout and payment integration', 20, 45)],
            'Payable within 14 days of the invoice.', 'accepted',
            sent_days_ago=26, viewed_days_ago=25, answered_days_ago=24,
            accept_message='Looks good. Please start next week.'),
        ProposalSpec(
            'intake', 'TID', 'Patient intake portal, phase 2',
            'Here is the proposal for the second phase of the patient intake portal: appointment history and a clinician '
            'notes view. I would start after the current sprint is closed.',
            [('Appointment history', 'A page listing past and upcoming appointments for each patient.'),
             ('Clinician notes view', 'A read-only notes screen for clinicians.')],
            [('Appointment history', 16, 55), ('Clinician notes view', 12, 55)],
            'Half on acceptance, half on delivery.', 'declined',
            sent_days_ago=18, viewed_days_ago=17, answered_days_ago=15,
            decline_message='Thank you. We have to hold this to next quarter because of budget.'),
        ProposalSpec(
            'certificates', 'NUQ', 'Certificates and reporting for course completions',
            'This proposal covers automatic certificates for completed courses and a monthly report for your team. I '
            'would reuse the export work already in place, which keeps the cost down.',
            [('Certificates', 'A PDF certificate generated when a learner finishes a course.'),
             ('Monthly report', 'A summary of completions by course, emailed to your team once a month.')],
            [('Certificates', 18, 3000), ('Monthly report', 10, 3000)],
            'Payable within 30 days of the invoice.', 'awaiting', sent_days_ago=4),
        ProposalSpec(
            'marketplace', 'SEH', 'Marketplace listing integration',
            'Following the storefront launch, this proposal connects your product list to the two marketplaces you '
            'mentioned, so stock and prices are entered once.',
            [('Marketplace connection', 'Product, price and stock sync for two marketplaces.')],
            [('Marketplace connection', 20, 3500), ('Testing and handover', 6, 3500)],
            'Half on acceptance, half on delivery.', 'sent', sent_days_ago=1),
        ProposalSpec(
            'bookings', 'KFS', 'Online bookings and deposits',
            'You asked whether guests could book and pay a deposit on the site. This proposal adds that, built on the '
            'calendar we set up earlier this year.',
            [('Booking form', 'Date picker, party size and a confirmation page.'),
             ('Deposits', 'Card deposits at the time of booking, with a clear refund note.')],
            [('Booking form', 12, 38), ('Deposits', 10, 38)],
            'Payable within 30 days of the invoice.', 'viewed', sent_days_ago=3, viewed_days_ago=2),
        ProposalSpec(
            'kitchen', 'PEH', 'Kitchen display screen',
            'A draft outline for a kitchen display screen that shows new orders as they arrive.',
            [('Kitchen screen', 'A full-screen order list with a "ready" button.')],
            [('Kitchen screen', 18, 4000)],
            'To be agreed.', 'draft'),
    ]


def _contracts():
    return [
        ContractSpec(
            'ald_msa', 'ALD', 'web_development', 'Web development agreement: analytics platform', 'signed',
            Decimal('2500.00'), 'USD', 'Invoiced monthly, payable within 30 days.', -30, 150,
            blanks={'scope': 'Ongoing development of the analytics platform: new reports, integrations and maintenance, '
                             'built with Python and React.',
                    'deliverables': 'Working code merged into the Client\'s repository each month, with a short written '
                                    'summary of what changed.',
                    'revisions': '2'},
            sent_days_ago=31, viewed_days_ago=30, signed_days_ago=29, client_signer='Daniel Whitcombe'),
        ContractSpec(
            'kfs_support', 'KFS', 'consulting', 'Website support and advice', 'sent',
            Decimal('600.00'), 'GBP', 'Invoiced at the start of each month, payable within 30 days.', 7, 190,
            blanks={'scope': 'Monthly support for the studio website, including small changes and advice on hosting.',
                    'deliverables': 'Up to eight hours each month, with a short note of the work done.'},
            sent_days_ago=6),
        ContractSpec(
            'seh_draft', 'SEH', 'custom', 'Storefront maintenance agreement', 'draft',
            Decimal('0'), 'PKR', '', 14, 200),
    ]


def build_plan(today):
    """The whole story for `today` (a date). Pure and deterministic."""
    plan = Plan(
        today=today, profile=dict(PROFILE), clients=list(CLIENTS), invoices=_invoices(today),
        ledger_payments=_ledger_payments(today), expenses=_expenses(today),
        proposals=_proposals(), contracts=_contracts(),
    )
    validate_plan(plan)
    return plan


def validate_plan(plan):
    """Refuse a plan that could not be made through the real endpoints (a payment before its invoice, a future payment)."""
    today = plan.today
    for spec in plan.invoices:
        for pay in spec.payments:
            if pay.on < spec.issue or pay.on > today:
                raise ValueError(f'{spec.key}: payment date {pay.on} is outside {spec.issue}..{today}')
        if spec.due < spec.issue:
            raise ValueError(f'{spec.key}: due before issue')
        if spec.outcome == 'partial':
            if sum((p.amount for p in spec.payments), Decimal('0')) >= spec.currency_total:
                raise ValueError(f'{spec.key}: a partial invoice must not be fully paid')
        if spec.outcome == 'overdue' and spec.due >= today:
            raise ValueError(f'{spec.key}: an overdue invoice must be past due')
        if spec.outcome == 'sent' and spec.due < today:
            raise ValueError(f'{spec.key}: a sent-and-not-due invoice must not be past due')
    for ledger in plan.ledger_payments:
        if ledger.on > today:
            raise ValueError(f'{ledger.key}: in the future')
    for expense in plan.expenses:
        if expense.on > today:
            raise ValueError('an expense is in the future')


# ══════════════════════════════════════════════════════════════════
# Numbers the plan implies (for tests only: the app converts with its own snapshots)
# ══════════════════════════════════════════════════════════════════

def nominal_usd(amount, currency):
    return Decimal(amount) * NOMINAL_TO_USD[currency]


def income_events(plan):
    """[(date, client key or None, nominal USD)] for every payment the plan records."""
    events = []
    for spec in plan.invoices:
        currency = CLIENT_BY_KEY[spec.client].currency
        for pay in spec.payments:
            events.append((pay.on, spec.client, nominal_usd(pay.amount, currency)))
    for ledger in plan.ledger_payments:
        events.append((ledger.on, None, nominal_usd(ledger.amount, ledger.currency)))
    return events


def monthly_income_usd(plan):
    """{k months back: nominal USD received that calendar month}, k = 6 .. 0."""
    totals = {k: Decimal('0') for k in range(MONTHS_OF_HISTORY)}
    for on, _client, usd in income_events(plan):
        k = (plan.today.year - on.year) * 12 + plan.today.month - on.month
        if 0 <= k < MONTHS_OF_HISTORY:
            totals[k] += usd
    return totals

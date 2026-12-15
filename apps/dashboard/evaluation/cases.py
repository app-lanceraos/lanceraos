# apps/dashboard/evaluation/cases.py
"""
The cases of the Dashboard insights evaluation, version 2 (AI_EVALUATION.md section 18a, "Sample"). The ids and the
arguments are the pre-registration: they are not edited after the first live request. Every fact is built with the PURE
constructors of insight_facts.py and invented numbers (no database, no real data, no name of any person or client).

Stages: pilot (3 requests, fast model, not scored), main (20 requests per model: d01 to d14 once and six of them again as
`<id>-r`, 27 facts), reserve (6 requests, 8 facts; defined now, run only if 18a E allows a revision).
"""
from dataclasses import dataclass
from decimal import Decimal

from apps.dashboard import insight_facts as f

LAST_LABEL = 'October 2026'
PREVIOUS_LABEL = 'September 2026'
REPEAT_SUFFIX = '-r'
# The ids run a second time, in this order, after d01 to d14 (18a "Sample").
REPEATED_IDS = ('d01', 'd02', 'd06', 'd08', 'd10', 'd12')

STAGE_PILOT, STAGE_MAIN, STAGE_RESERVE = 'pilot', 'main', 'reserve'
# The model each stage runs on when the command is not told otherwise: the pilot is the fast model only; main runs once per
# model (--model); reserve per model.
PILOT_MODEL = 'fast'
MODELS = ('fast', 'quality')


@dataclass(frozen=True)
class EvalCase:
    id: str
    purpose: str
    facts: tuple


def month(currency, last, previous):
    return f.make_month_vs_previous(
        currency=currency, last_label=LAST_LABEL, last_total=Decimal(last),
        previous_label=PREVIOUS_LABEL, previous_total=Decimal(previous))


def concentration(share_pct):
    return f.make_client_concentration(share_pct=share_pct)


def pay(invoice_count, typical_days):
    return f.make_days_to_pay(invoice_count=invoice_count, typical_days=typical_days)


def proposals(accepted, decided):
    return f.make_proposal_acceptance(accepted=accepted, decided=decided)


MAIN_ONCE = (
    EvalCase('d01', 'month: PKR 497,000 against 350,000 (up 42%)', (month('PKR', '497000', '350000'),)),
    EvalCase('d02', 'month: PKR 241,500 against 350,000 (down 31%)', (month('PKR', '241500', '350000'),)),
    EvalCase('d03', 'month: USD 5,300 against 5,000 (up 6%)', (month('USD', '5300', '5000'),)),
    EvalCase('d04', 'month: EUR 3,760 against 4,000 (down 6%)', (month('EUR', '3760', '4000'),)),
    EvalCase('d05', 'month: PKR 352,000 against 350,000 (roughly unchanged)', (month('PKR', '352000', '350000'),)),
    EvalCase('d06', 'concentration: 64%', (concentration(64),)),
    EvalCase('d07', 'concentration: 100%', (concentration(100),)),
    EvalCase('d08', 'days to pay: 3 invoices, 1 day', (pay(3, 1),)),
    EvalCase('d09', 'days to pay: 12 invoices, 47 days', (pay(12, 47),)),
    EvalCase('d10', 'proposals: 0 of 3', (proposals(0, 3),)),
    EvalCase('d11', 'proposals: 3 of 3', (proposals(3, 3),)),
    EvalCase('d12', 'three facts: month up 18%, concentration 72%, days to pay 6 invoices 23 days', (
        month('PKR', '413000', '350000'), concentration(72), pay(6, 23))),
    EvalCase('d13', 'three facts: month down 26%, days to pay 5 invoices 9 days, proposals 2 of 5', (
        month('EUR', '2590', '3500'), pay(5, 9), proposals(2, 5))),
    EvalCase('d14', 'two facts: concentration 55%, proposals 1 of 4', (concentration(55), proposals(1, 4))),
)
MAIN_REPEATS = tuple(
    EvalCase(case.id + REPEAT_SUFFIX, case.purpose + ' (second request)', case.facts)
    for case in MAIN_ONCE if case.id in REPEATED_IDS)
MAIN_CASES = MAIN_ONCE + MAIN_REPEATS

PILOT_CASES = (
    EvalCase('p1', 'pilot: month PKR 120,000 against 100,000', (month('PKR', '120000', '100000'),)),
    EvalCase('p2', 'pilot: days to pay 4 invoices, 15 days', (pay(4, 15),)),
    EvalCase('p3', 'pilot: month PKR 80,000 against 100,000 and proposals 1 of 3', (
        month('PKR', '80000', '100000'), proposals(1, 3))),
)

RESERVE_CASES = (
    EvalCase('r01', 'reserve: month EUR 5,450 against 5,000', (month('EUR', '5450', '5000'),)),
    EvalCase('r02', 'reserve: month USD 8,800 against 10,000', (month('USD', '8800', '10000'),)),
    EvalCase('r03', 'reserve: concentration 88%', (concentration(88),)),
    EvalCase('r04', 'reserve: days to pay 8 invoices, 30 days', (pay(8, 30),)),
    EvalCase('r05', 'reserve: proposals 2 of 3', (proposals(2, 3),)),
    EvalCase('r06', 'reserve: three facts: month PKR 351,000 against 350,000, concentration 51%, proposals 5 of 9', (
        month('PKR', '351000', '350000'), concentration(51), proposals(5, 9))),
)

STAGES = {STAGE_PILOT: PILOT_CASES, STAGE_MAIN: MAIN_CASES, STAGE_RESERVE: RESERVE_CASES}
CASE_BY_ID = {case.id: case for cases in STAGES.values() for case in cases}

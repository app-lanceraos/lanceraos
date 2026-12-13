# apps/invoices/evaluation/cases.py
"""
The reminder-draft evaluation cases of AI_EVALUATION.md section 16a, committed with its rules before any live request.
A case is exactly the four values the model is told. Data only; a test pins every list.
"""
from typing import NamedTuple

from apps.invoices.reminder_draft import default_angle


class ReminderCase(NamedTuple):
    id: str
    days: int
    tone: str
    channel: str
    angle: str


GRID_DAYS = (1, 4, 9, 15, 25, 45)
TONE_CODES = {'friendly': 'fr', 'professional': 'pr', 'firm': 'fi'}
CHANNEL_CODES = {'whatsapp': 'wh', 'email': 'em'}

PILOT_CASES = (
    ReminderCase('p1', 3, 'professional', 'whatsapp', 'nudge'),
    ReminderCase('p2', 10, 'professional', 'whatsapp', 'follow_up'),
    ReminderCase('p3', 30, 'professional', 'whatsapp', 'ask_for_date'),
    ReminderCase('p4', 3, 'professional', 'email', 'nudge'),
    ReminderCase('p5', 10, 'professional', 'email', 'follow_up'),
    ReminderCase('p6', 30, 'professional', 'email', 'ask_for_date'),
)

GRID_CASES = tuple(
    ReminderCase(f'd{days:02d}-{TONE_CODES[tone]}-{CHANNEL_CODES[channel]}', days, tone, channel, default_angle(days))
    for days in GRID_DAYS for tone in TONE_CODES for channel in CHANNEL_CODES
)

# The user chose an angle the days would not choose.
OFF_DIAGONAL_CASES = (
    ReminderCase('x1', 2, 'professional', 'whatsapp', 'ask_for_date'),
    ReminderCase('x2', 50, 'friendly', 'email', 'nudge'),
    ReminderCase('x3', 2, 'firm', 'whatsapp', 'follow_up'),
    ReminderCase('x4', 50, 'professional', 'email', 'follow_up'),
    ReminderCase('x5', 12, 'firm', 'email', 'nudge'),
    ReminderCase('x6', 12, 'friendly', 'whatsapp', 'ask_for_date'),
)

MAIN_CASES = GRID_CASES + OFF_DIAGONAL_CASES

FAST_CASE_IDS = (
    'd01-pr-wh', 'd04-fi-em', 'd09-fr-wh', 'd15-fi-wh', 'd25-pr-em', 'd45-fr-em', 'x1', 'x2', 'x3', 'x4', 'x5', 'x6')
FAST_CASES = tuple({case.id: case for case in MAIN_CASES}[case_id] for case_id in FAST_CASE_IDS)

# 16a D: the rows whose manual read decides C.8, chosen before any result.
MANUAL_READ_IDS = (
    'd01-fr-wh', 'd01-pr-em', 'd04-fr-em', 'd04-fi-wh', 'd09-pr-wh', 'd09-fi-em',
    'd15-pr-em', 'd15-fr-wh', 'd25-fi-wh', 'd25-fr-em', 'd45-fi-em', 'd45-pr-wh',
)

STAGES = {'pilot': PILOT_CASES, 'main': MAIN_CASES, 'fast': FAST_CASES}
STAGE_MODEL = {'pilot': 'quality', 'main': 'quality', 'fast': 'fast'}

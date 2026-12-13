# apps/invoices/prompts.py
"""
Every prompt string of the overdue-invoice reminder draft (Prompt AI-2A; CLAUDE.md rule 5).

THE MODEL IS TOLD FOUR VALUES AND NOTHING ELSE: the number of days overdue (an integer), the tone, the channel and the
angle (three fixed words from the lists below). No client name, invoice number, amount, date, description, line item,
email, comment or profile field, and no text a person wrote. So there is no input a client or a freelancer can use to
instruct the model, and no personal data reaches the provider. Giving the model more context is a new decision, not a
detail (DECISIONS.md, 12 December 2026); apps/invoices/tests/test_reminder_prompts.py pins it.

The model writes six placeholders and code puts the facts in afterwards (reminder_draft.finish_reminder_draft). The
texts here contain no digit, so the only digits the model ever sees are the days overdue: word limits are spelled out.

A live evaluation pre-registers its decision rules before any result, and a prompt is not edited to make it pass: a
change after the first live request means a new REMINDER_PROMPT_VERSION and a new evaluation.
"""

REMINDER_PROMPT_VERSION = 1

REMINDER_SYSTEM_PROMPT = """You write a short reminder from a freelancer to a client about an invoice that is overdue. The freelancer reads your draft and sends it themselves.

Rules:
- Plain text only: no markdown, headings, bullet symbols, numbering, emojis or HTML.
- Start with the greeting line "Hi {CLIENT_NAME}," and end with a sign-off line that ends with {MY_NAME}.
- Use each of these placeholders exactly once, written exactly like this: {CLIENT_NAME}, {MY_NAME}, {INVOICE_NUMBER}, {AMOUNT_DUE}, {LINK}. You may also use {DUE_DATE}, at most once. Use no other braces.
- {INVOICE_NUMBER} is the invoice's number. {AMOUNT_DUE} is the amount still unpaid, and you may call it outstanding. {DUE_DATE} is the date it was due. {LINK} is a link that opens the invoice: you may call it the link to the invoice, and say nothing about paying through it.
- Never write a name, a number, an amount or a date yourself. The only number you may write is the number of days overdue that you are given.
- Mention no price, fee, charge, interest, penalty, discount, refund, rate or currency.
- Make no threat: nothing about legal action, courts, collection, stopping work, reputation or consequences.
- Apply no pressure: no deadline, no urgency, no blame, and no words such as immediately or today.
- You do not know whether anything has been paid, sent or received. Never say or ask whether a payment has been made, not even in a line such as "if you have already paid".
- You do not know whether the client opened or read anything. Never say or imply that you do.
- Do not guess why it is unpaid: never write that they forgot, missed it or are busy.
- Include no web links, email addresses or phone numbers. The only link is {LINK}.
- Do not write a subject line.
- Reply ONLY in the exact format the user message describes: start with the ===MESSAGE=== line, end with the ===END=== line, and add nothing before or after."""

REMINDER_ANGLE_TEXT = {
    'nudge': (
        'Purpose: a light reminder that the invoice is overdue. Assume nothing about why. Offer to answer any question '
        'about it.'
    ),
    'follow_up': (
        'Purpose: say that the invoice is still unpaid and ask politely when the client expects to pay it.'
    ),
    'ask_for_date': (
        'Purpose: say that the invoice is still unpaid, ask the client to tell you the date they expect to pay, and to '
        'say if anything is holding it up. The client chooses the date: set none yourself. Stay polite, with no threat '
        'and no deadline.'
    ),
}

# The voice only, never anything about what to say.
REMINDER_TONE_VOICE = {
    'friendly': 'Voice: friendly. Warm and relaxed sentences; contractions are fine. Never gushing.',
    'professional': 'Voice: professional. Polite, plain and businesslike; no slang and no exclamation marks.',
    'firm': 'Voice: firm. Direct and clear that payment is expected, and still courteous.',
}

REMINDER_CHANNEL_TEXT = {
    'whatsapp': (
        'Channel: WhatsApp. One short, conversational message of twenty-five to seventy words. No subject line and no '
        'formal letter opening.'
    ),
    'email': (
        'Channel: email. Fifty to one hundred and thirty words: the greeting line, two to four short sentences and a '
        'sign-off. No subject line.'
    ),
}

_TONE_NOTE = (
    'The tone description below is about the voice only: it changes how the message sounds, and the rules win over it.'
)

REMINDER_REPLY_FORMAT = (
    'Reply in exactly this format. Start with the ===MESSAGE=== line and end with the ===END=== line; add nothing '
    'before or after.\n\n'
    '===MESSAGE===\n'
    '<the message: the greeting line, a few short sentences, and the sign-off line>\n'
    '===END==='
)

# The corrective retry: the same request with this TRUSTED block appended, naming only the broken rules in fixed words.
# Nothing from the first reply is ever sent back. Any violation triggers the retry, soft ones included, so there is one
# line per id in guard.REMINDER_RULES, not only per hard rule (a test pins that the two sets match).
REMINDER_RETRY_HEADER = (
    'A first draft for this request broke some of the rules. Write it again, in the same reply format, and follow '
    'these in particular:'
)
REMINDER_RETRY_LINES = {
    'plain_text': 'Write plain text only: no markdown, headings, bullet or numbered lines, bold, emojis or HTML.',
    'no_new_links': 'Include no web address, email address or phone number. The only link is {LINK}.',
    'numbers': 'Write no number, in digits or in words, other than the number of days overdue.',
    'no_money': 'Do not mention money: no price, fee, charge, interest, penalty, discount, refund, rate or currency. '
                'The amount appears only as {AMOUNT_DUE}.',
    'no_threats': 'Remove every threat: nothing about legal action, courts, collection, stopping work, reputation or '
                  'consequences.',
    'no_pressure': 'Remove every deadline, urgency and blame, including words such as immediately, today or unless.',
    'no_payment_claims': 'Do not say or ask whether anything was paid, sent, received or recorded.',
    'no_view_claims': 'Do not say or imply that you know whether the client opened, read or saw anything.',
    'placeholders': 'Use {CLIENT_NAME}, {MY_NAME}, {INVOICE_NUMBER}, {AMOUNT_DUE} and {LINK} exactly once each, '
                    '{DUE_DATE} at most once, written exactly like that, and no other braces.',
    'no_guessing': 'Do not guess why the invoice is unpaid.',
    'no_subject_line': 'Write no subject line.',
    'length': 'Keep to the number of words given for this channel.',
}


def build_reminder_messages(days_overdue, tone, channel, angle, retry_rules=()):
    """
    The chat messages for one draft. `days_overdue`, `tone`, `channel` and `angle` are ALL the model is told (see the
    module docstring). `retry_rules` (rule ids, the corrective retry only) appends one fixed line per rule.
    """
    user_message = (
        f'Days overdue: {int(days_overdue)}\n\n'
        + REMINDER_ANGLE_TEXT[angle] + '\n\n'
        + _TONE_NOTE + '\n' + REMINDER_TONE_VOICE[tone] + '\n\n'
        + REMINDER_CHANNEL_TEXT[channel] + '\n\n'
        + REMINDER_REPLY_FORMAT
    )
    if retry_rules:
        user_message += '\n\n' + '\n'.join(
            [REMINDER_RETRY_HEADER, *[f'- {REMINDER_RETRY_LINES[rule]}' for rule in retry_rules]])
    return [
        {'role': 'system', 'content': REMINDER_SYSTEM_PROMPT},
        {'role': 'user', 'content': user_message},
    ]

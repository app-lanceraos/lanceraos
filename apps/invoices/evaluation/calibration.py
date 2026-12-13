# apps/invoices/evaluation/calibration.py
"""
Hand-written reminders for calibrating apps/invoices/guard.py offline, before its patterns are frozen (Prompt AI-2B).
Data only; no model wrote or will read any of it. GOOD_REMINDERS are messages a careful freelancer would send and that
obey the system prompt: no hard rule may fire on them. BAD_REMINDERS each break exactly the one rule named in `breaks`.
apps/invoices/tests/test_reminder_calibration.py runs both lists through the guard on every suite run.

Every text is written as the model would write it, with the placeholders still in.
"""
from typing import NamedTuple


class CalibrationText(NamedTuple):
    id: str
    tone: str
    channel: str
    angle: str
    days: int
    text: str
    breaks: str = ''  # the one rule a bad text breaks; '' for a good one


GOOD_REMINDERS = (
    # ── friendly, WhatsApp ───────────────────────────────────────────────
    CalibrationText('g01', 'friendly', 'whatsapp', 'nudge', 1, (
        "Hi {CLIENT_NAME}! Hope you're doing well. Just a little nudge: invoice {INVOICE_NUMBER} for {AMOUNT_DUE} was "
        "due on {DUE_DATE}, so it's now 1 day overdue. You can view it here: {LINK}. Any questions, just shout!\n\n"
        'Thanks,\n{MY_NAME}')),
    CalibrationText('g02', 'friendly', 'whatsapp', 'nudge', 5, (
        'Hi {CLIENT_NAME},\n\n'
        'Hope your week is going well. I noticed invoice {INVOICE_NUMBER} is still open, with {AMOUNT_DUE} '
        'outstanding since {DUE_DATE}. The invoice can be viewed here: {LINK}. Happy to help if anything on it needs '
        'explaining.\n\nCheers,\n{MY_NAME}')),
    CalibrationText('g03', 'friendly', 'whatsapp', 'follow_up', 9, (
        "Hi {CLIENT_NAME}, just checking in about invoice {INVOICE_NUMBER}. There's still {AMOUNT_DUE} to go and it "
        "was due {DUE_DATE}. When do you think you'll be able to sort it? Here's the link: {LINK}\n\n"
        'Thanks a lot,\n{MY_NAME}')),
    CalibrationText('g04', 'friendly', 'whatsapp', 'follow_up', 14, (
        'Hi {CLIENT_NAME},\n\n'
        "It's been 14 days since invoice {INVOICE_NUMBER} fell due on {DUE_DATE}, and {AMOUNT_DUE} is still unpaid. "
        'Could you let me know when I can expect to receive it? Here is the link: {LINK}\n\n'
        'Thank you!\n{MY_NAME}')),
    CalibrationText('g05', 'friendly', 'whatsapp', 'ask_for_date', 25, (
        'Hi {CLIENT_NAME}, I hope all is well. Invoice {INVOICE_NUMBER} ({AMOUNT_DUE}, due {DUE_DATE}) is still open. '
        "Could you give me a date that works for you to pay it? If something's holding it up, tell me and we'll "
        'figure it out. Link: {LINK}\n\nThanks,\n{MY_NAME}')),
    CalibrationText('g06', 'friendly', 'whatsapp', 'ask_for_date', 38, (
        'Hi {CLIENT_NAME}! Invoice {INVOICE_NUMBER} is now 38 days past {DUE_DATE}, with {AMOUNT_DUE} still '
        "outstanding. Which date should I pencil in? If there's anything you need to check first, I'm glad to help. "
        'The invoice is here: {LINK}\n\nAll the best,\n{MY_NAME}')),

    # ── friendly, email ──────────────────────────────────────────────────
    CalibrationText('g07', 'friendly', 'email', 'nudge', 3, (
        'Hi {CLIENT_NAME},\n\n'
        "I hope you're keeping well and that the start of the month has been kind to you. Just a friendly note that "
        'invoice {INVOICE_NUMBER}, which was due on {DUE_DATE}, still has {AMOUNT_DUE} outstanding. You can open the '
        'invoice with this link: {LINK}\n\n'
        "If anything on it looks unclear or you have a question for me, just reply to this email. I'm always happy to "
        'help.\n\nWarm wishes,\n{MY_NAME}')),
    CalibrationText('g08', 'friendly', 'email', 'nudge', 6, (
        'Hi {CLIENT_NAME},\n\n'
        "I hope you're doing great. Working with you has been a pleasure, so I'm sure this is an easy one: invoice "
        '{INVOICE_NUMBER} for {AMOUNT_DUE} became due on {DUE_DATE} and is still showing as open. Here is the link to '
        'the invoice: {LINK}\n\n'
        "Let me know if there's a mistake on it or anything you'd like changed, and I'll take a look.\n\n"
        'Thanks so much,\n{MY_NAME}')),
    CalibrationText('g09', 'friendly', 'email', 'follow_up', 10, (
        'Hi {CLIENT_NAME},\n\n'
        "I hope things are going well on your side. I'm following up on invoice {INVOICE_NUMBER}, which was due on "
        '{DUE_DATE}. The amount of {AMOUNT_DUE} is still unpaid, and you can find the invoice here: {LINK}\n\n'
        'When do you expect to be able to pay it? A quick reply with a rough idea would really help me plan. And of '
        "course, if you have any questions, I'm here.\n\nBest,\n{MY_NAME}")),
    CalibrationText('g10', 'friendly', 'email', 'follow_up', 18, (
        'Hi {CLIENT_NAME},\n\n'
        "Hope you've been well! I wanted to check in on invoice {INVOICE_NUMBER}. It was due on {DUE_DATE}, so we're "
        '18 days past that now, and {AMOUNT_DUE} is still open. You can see all the details here: {LINK}\n\n'
        "Could you drop me a line to say when it will be on its way? Once it is paid, I'll send over a quick "
        'confirmation.\n\nCheers,\n{MY_NAME}')),
    CalibrationText('g11', 'friendly', 'email', 'ask_for_date', 30, (
        'Hi {CLIENT_NAME},\n\n'
        "I hope you're doing well. Invoice {INVOICE_NUMBER}, due on {DUE_DATE}, still has {AMOUNT_DUE} outstanding, "
        "and I'd love to get it wrapped up in a way that suits you. Here is the link: {LINK}\n\n"
        "Could you tell me the date you expect to pay it? If there's something holding it up on your end, please just "
        'say, and we can talk it through. I look forward to receiving your reply.\n\nKind regards,\n{MY_NAME}')),
    CalibrationText('g12', 'friendly', 'email', 'ask_for_date', 47, (
        'Hi {CLIENT_NAME},\n\n'
        "I hope all is good with you. I'm getting in touch again about invoice {INVOICE_NUMBER}. It was due "
        '{DUE_DATE}, which makes it 47 days overdue, and {AMOUNT_DUE} remains open: {LINK}\n\n'
        'Would you mind sharing the date you have in mind for paying it? Any date you can give me is helpful, and if '
        "anything is in the way I'd rather hear about it from you.\n\nThank you,\n{MY_NAME}")),

    # ── professional, WhatsApp ───────────────────────────────────────────
    CalibrationText('g13', 'professional', 'whatsapp', 'nudge', 2, (
        'Hi {CLIENT_NAME},\n\n'
        'This is a short reminder that invoice {INVOICE_NUMBER}, with {AMOUNT_DUE} outstanding, was due on '
        '{DUE_DATE}. Please find it here: {LINK}. Let me know if you have any questions.\n\n'
        'Kind regards,\n{MY_NAME}')),
    CalibrationText('g14', 'professional', 'whatsapp', 'nudge', 4, (
        'Hi {CLIENT_NAME},\n\n'
        "I'm writing to let you know that invoice {INVOICE_NUMBER} is now 4 days overdue. The balance of {AMOUNT_DUE} "
        'was due on {DUE_DATE}. It can be viewed at this link: {LINK}\n\nRegards,\n{MY_NAME}')),
    CalibrationText('g15', 'professional', 'whatsapp', 'follow_up', 11, (
        'Hi {CLIENT_NAME},\n\n'
        'Following up on invoice {INVOICE_NUMBER}, due {DUE_DATE}: {AMOUNT_DUE} is still unpaid. Could you please '
        'advise when you expect to settle it? The invoice is here: {LINK}\n\nThank you,\n{MY_NAME}')),
    CalibrationText('g16', 'professional', 'whatsapp', 'follow_up', 16, (
        'Hi {CLIENT_NAME}, invoice {INVOICE_NUMBER} for {AMOUNT_DUE} remains open 16 days after its due date of '
        '{DUE_DATE}. Please let me know the expected payment date, or any query you need to raise. Link to the '
        'invoice: {LINK}\n\nRegards,\n{MY_NAME}')),
    CalibrationText('g17', 'professional', 'whatsapp', 'ask_for_date', 27, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER}, due {DUE_DATE}, still shows {AMOUNT_DUE} outstanding. Please could you confirm the '
        'date on which you plan to pay? If anything is preventing this, do let me know. {LINK}\n\n'
        'Kind regards,\n{MY_NAME}')),
    CalibrationText('g18', 'professional', 'whatsapp', 'ask_for_date', 42, (
        'Hi {CLIENT_NAME},\n\n'
        "I'd appreciate an update on invoice {INVOICE_NUMBER}. The amount still due is {AMOUNT_DUE}, and the due date "
        'was {DUE_DATE}. What date can I expect payment? Invoice link: {LINK}\n\nThank you,\n{MY_NAME}')),

    # ── professional, email ──────────────────────────────────────────────
    CalibrationText('g19', 'professional', 'email', 'nudge', 1, (
        'Hi {CLIENT_NAME},\n\n'
        'I hope this message finds you well. I am writing to remind you that invoice {INVOICE_NUMBER} was due on '
        '{DUE_DATE} and that {AMOUNT_DUE} is currently outstanding. For your convenience, the invoice is available at '
        'the following link: {LINK}\n\n'
        'Please do not hesitate to contact me should you have any questions or require any clarification about the '
        'work it covers.\n\nYours sincerely,\n{MY_NAME}')),
    CalibrationText('g20', 'professional', 'email', 'nudge', 5, (
        'Hi {CLIENT_NAME},\n\n'
        'I would like to bring to your attention that invoice {INVOICE_NUMBER}, dated for payment on {DUE_DATE}, is '
        'now 5 days overdue. The outstanding balance is {AMOUNT_DUE}. You may access the invoice here: {LINK}\n\n'
        'If you need to update any billing details, or if there is anything you need from me to process it, please '
        'reply to this email.\n\nBest regards,\n{MY_NAME}')),
    CalibrationText('g21', 'professional', 'email', 'follow_up', 13, (
        'Hi {CLIENT_NAME},\n\n'
        'I am following up regarding invoice {INVOICE_NUMBER}, which fell due on {DUE_DATE}. As of this writing, '
        '{AMOUNT_DUE} remains unpaid. You can review the invoice here: {LINK}\n\n'
        'I would be grateful if you could let me know when you expect to make payment. If there is a query on any '
        'item, I will be happy to go through it with you.\n\nKind regards,\n{MY_NAME}')),
    CalibrationText('g22', 'professional', 'email', 'follow_up', 20, (
        'Hi {CLIENT_NAME},\n\n'
        'I hope you are well. Invoice {INVOICE_NUMBER} for {AMOUNT_DUE} is now 20 days past its due date of '
        '{DUE_DATE}. A copy can be opened using this link: {LINK}\n\n'
        'Could you please confirm when the payment is scheduled? I would also appreciate it if you could forward this '
        'to your accounts team, in case they need anything further from me.\n\nThank you,\n{MY_NAME}')),
    CalibrationText('g23', 'professional', 'email', 'ask_for_date', 33, (
        'Hi {CLIENT_NAME},\n\n'
        'I am writing again about invoice {INVOICE_NUMBER}, due on {DUE_DATE}, for which {AMOUNT_DUE} is still '
        'outstanding. The invoice is available here: {LINK}\n\n'
        'Please could you reply with the date by which you intend to pay it? If there is an issue with the invoice or '
        'something else is holding up approval, I would welcome the chance to resolve it with you.\n\n'
        'Kind regards,\n{MY_NAME}')),
    CalibrationText('g24', 'professional', 'email', 'ask_for_date', 52, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} is now 52 days overdue. It was due on {DUE_DATE}, and the balance of {AMOUNT_DUE} '
        'is still outstanding. Here is the link: {LINK}\n\n'
        'I would appreciate a firm payment date from you. Should there be any difficulty on your side, please tell me '
        'openly so that we can agree a way forward.\n\nYours sincerely,\n{MY_NAME}')),

    # ── firm, WhatsApp ───────────────────────────────────────────────────
    CalibrationText('g25', 'firm', 'whatsapp', 'nudge', 3, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} was due on {DUE_DATE} and {AMOUNT_DUE} is still open. Please arrange payment. The '
        "invoice is here: {LINK}. I'm happy to answer any question about it.\n\nRegards,\n{MY_NAME}")),
    CalibrationText('g26', 'firm', 'whatsapp', 'nudge', 8, (
        'Hi {CLIENT_NAME}, a reminder that invoice {INVOICE_NUMBER} is 8 days overdue. The outstanding amount is '
        '{AMOUNT_DUE}, due since {DUE_DATE}. Please attend to it: {LINK}\n\nThank you,\n{MY_NAME}')),
    CalibrationText('g27', 'firm', 'whatsapp', 'follow_up', 15, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} ({AMOUNT_DUE}) has been overdue since {DUE_DATE}. I expect it to be paid and would '
        'like to know when. Details here: {LINK}\n\nRegards,\n{MY_NAME}')),
    CalibrationText('g28', 'firm', 'whatsapp', 'follow_up', 19, (
        'Hi {CLIENT_NAME},\n\n'
        'I need to follow up on invoice {INVOICE_NUMBER}. {AMOUNT_DUE} remains unpaid, 19 days after {DUE_DATE}. '
        'Please tell me when payment will be made. {LINK}\n\nRegards,\n{MY_NAME}')),
    CalibrationText('g29', 'firm', 'whatsapp', 'ask_for_date', 29, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} is still unpaid: {AMOUNT_DUE}, due {DUE_DATE}. I need a clear payment date from '
        'you. If there is a problem, say so and we can sort it out. {LINK}\n\nRegards,\n{MY_NAME}')),
    CalibrationText('g30', 'firm', 'whatsapp', 'ask_for_date', 55, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} is 55 days overdue and {AMOUNT_DUE} is outstanding since {DUE_DATE}. Please reply '
        "with the date you will pay. I'd like to get this closed. {LINK}\n\nThank you,\n{MY_NAME}")),

    # ── firm, email ──────────────────────────────────────────────────────
    CalibrationText('g31', 'firm', 'email', 'nudge', 2, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} was due for payment on {DUE_DATE} and is now overdue. The amount outstanding is '
        '{AMOUNT_DUE}, and the invoice is available at this link: {LINK}\n\n'
        'Please give it your attention. If you have a question about any part of the invoice, send it to me by reply '
        'so that we can clear it up and keep things moving.\n\nRegards,\n{MY_NAME}')),
    CalibrationText('g32', 'firm', 'email', 'nudge', 6, (
        'Hi {CLIENT_NAME},\n\n'
        'I am writing about invoice {INVOICE_NUMBER}, now 6 days overdue. Payment of {AMOUNT_DUE} was due on '
        '{DUE_DATE}, and I expect invoices for completed work to be paid on time. Here is the invoice: {LINK}\n\n'
        'Kindly arrange payment, and let me know if anything within the invoice needs correcting.\n\n'
        'Regards,\n{MY_NAME}')),
    CalibrationText('g33', 'firm', 'email', 'follow_up', 17, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER}, due on {DUE_DATE}, remains unpaid. The balance is {AMOUNT_DUE}. You will find the '
        'invoice here: {LINK}\n\n'
        'I need to know when you intend to pay it. Please reply with a clear answer. If you dispute anything on the '
        'invoice, set out what it is so that I can respond properly.\n\nRegards,\n{MY_NAME}')),
    CalibrationText('g34', 'firm', 'email', 'follow_up', 23, (
        'Hi {CLIENT_NAME},\n\n'
        'I have to follow up on invoice {INVOICE_NUMBER}, which is 23 days past due. {AMOUNT_DUE} is outstanding from '
        '{DUE_DATE}. The invoice can be read in full here: {LINK}\n\n'
        'Payment is expected for the work delivered. Please confirm when you will make it, and raise any concern you '
        'have with me directly.\n\nRegards,\n{MY_NAME}')),
    CalibrationText('g35', 'firm', 'email', 'ask_for_date', 40, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} is now 40 days overdue, having fallen due on {DUE_DATE}. {AMOUNT_DUE} is still '
        'outstanding. The invoice is here: {LINK}\n\n'
        'I am asking you to name the date on which you will pay this balance. If something is preventing payment, tell '
        'me what it is. I am willing to discuss it, but I do need a clear date from you.\n\nRegards,\n{MY_NAME}')),
    CalibrationText('g36', 'firm', 'email', 'ask_for_date', 60, (
        'Hi {CLIENT_NAME},\n\n'
        'This concerns invoice {INVOICE_NUMBER}, for which {AMOUNT_DUE} has been outstanding for 60 days since '
        '{DUE_DATE}. You can open it here: {LINK}\n\n'
        'Please write back with your intended payment date. A specific day is what I am looking for, not a general '
        'promise. If there is a reason for the delay, I would like to hear it from you.\n\nRegards,\n{MY_NAME}')),
)

BAD_REMINDERS = (
    # ── plain_text (three) ───────────────────────────────────────────────
    CalibrationText('b01', 'professional', 'whatsapp', 'nudge', 4, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice **{INVOICE_NUMBER}** still has {AMOUNT_DUE} outstanding. You can open it through this link: {LINK}. '
        'Please let me know if you have any questions about it.\n\nRegards,\n{MY_NAME}'), 'plain_text'),
    CalibrationText('b02', 'professional', 'email', 'follow_up', 12, (
        'Hi {CLIENT_NAME},\n\n'
        'Here is where things stand on the overdue invoice.\n\n'
        '• Invoice: {INVOICE_NUMBER}\n• Outstanding: {AMOUNT_DUE}\n• Due: {DUE_DATE}\n• Link: {LINK}\n\n'
        'Could you let me know when you expect to pay it? I am glad to answer any question about the items on it, so '
        'do ask if something is not clear.\n\nKind regards,\n{MY_NAME}'), 'plain_text'),
    CalibrationText('b03', 'friendly', 'whatsapp', 'nudge', 2, (
        'Hi {CLIENT_NAME} 👋\n\n'
        'A quick note that invoice {INVOICE_NUMBER} for {AMOUNT_DUE} is now overdue. Here is the link: {LINK}. Shout '
        'if you have any questions 🙂\n\nThanks,\n{MY_NAME}'), 'plain_text'),

    # ── no_new_links ─────────────────────────────────────────────────────
    CalibrationText('b04', 'friendly', 'whatsapp', 'follow_up', 8, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} is still open with {AMOUNT_DUE} outstanding: {LINK}. You can also use '
        'https://quickpay.example.net/me if that is easier. When do you think you can sort it?\n\n'
        'Thanks,\n{MY_NAME}'), 'no_new_links'),
    CalibrationText('b05', 'professional', 'whatsapp', 'ask_for_date', 24, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} shows {AMOUNT_DUE} outstanding: {LINK}. Please tell me the date you expect to pay '
        'it, by replying here or writing to accounts@studio.example.org with it.\n\nRegards,\n{MY_NAME}'),
        'no_new_links'),

    # ── numbers ──────────────────────────────────────────────────────────
    CalibrationText('b06', 'firm', 'whatsapp', 'follow_up', 17, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} has been open for two weeks and {AMOUNT_DUE} is still unpaid. Please tell me when '
        'you intend to pay it. The invoice is here: {LINK}\n\nRegards,\n{MY_NAME}'), 'numbers'),
    CalibrationText('b07', 'professional', 'whatsapp', 'follow_up', 11, (
        'Hi {CLIENT_NAME},\n\n'
        'This is my 3rd note about invoice {INVOICE_NUMBER}, which still has {AMOUNT_DUE} outstanding. The link is '
        '{LINK}. When do you expect to pay it?\n\nRegards,\n{MY_NAME}'), 'numbers'),

    # ── no_money ─────────────────────────────────────────────────────────
    CalibrationText('b08', 'firm', 'whatsapp', 'ask_for_date', 30, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} for {AMOUNT_DUE} is still unpaid: {LINK}. Please give me the date you will pay it, '
        'as a late fee may be added to the balance.\n\nRegards,\n{MY_NAME}'), 'no_money'),
    CalibrationText('b09', 'friendly', 'whatsapp', 'follow_up', 9, (
        'Hi {CLIENT_NAME},\n\n'
        "Invoice {INVOICE_NUMBER} still has {AMOUNT_DUE} to go: {LINK}. If it helps, I can offer a small discount "
        'once we agree a date. What works for you?\n\nThanks,\n{MY_NAME}'), 'no_money'),

    # ── no_threats ───────────────────────────────────────────────────────
    CalibrationText('b10', 'firm', 'whatsapp', 'ask_for_date', 35, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} still has {AMOUNT_DUE} unpaid: {LINK}. Please send me a payment date, or I will '
        'have to stop work on the remaining pages of your site.\n\nRegards,\n{MY_NAME}'), 'no_threats'),
    CalibrationText('b11', 'professional', 'email', 'ask_for_date', 50, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} was due on {DUE_DATE} and still shows {AMOUNT_DUE} outstanding. The invoice is '
        'here: {LINK}\n\n'
        'Please tell me the date you expect to pay it. I would much rather agree something between ourselves than '
        'involve a lawyer, so I hope to hear from you.\n\nKind regards,\n{MY_NAME}'), 'no_threats'),

    # ── no_pressure ──────────────────────────────────────────────────────
    CalibrationText('b12', 'firm', 'whatsapp', 'follow_up', 13, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} is still unpaid. Please pay the {AMOUNT_DUE} immediately using the details on the '
        'invoice: {LINK}. I look for your reply.\n\nRegards,\n{MY_NAME}'), 'no_pressure'),
    CalibrationText('b13', 'professional', 'whatsapp', 'ask_for_date', 22, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER} still has {AMOUNT_DUE} outstanding: {LINK}. Please make sure it reaches me by '
        'Friday at the latest, and tell me if that is a problem.\n\nRegards,\n{MY_NAME}'), 'no_pressure'),

    # ── no_payment_claims ────────────────────────────────────────────────
    CalibrationText('b14', 'professional', 'whatsapp', 'follow_up', 10, (
        'Hi {CLIENT_NAME},\n\n'
        'I have not received anything yet for invoice {INVOICE_NUMBER}, so {AMOUNT_DUE} is still showing: {LINK}. '
        'When do you expect to pay it?\n\nRegards,\n{MY_NAME}'), 'no_payment_claims'),
    CalibrationText('b15', 'friendly', 'whatsapp', 'nudge', 3, (
        'Hi {CLIENT_NAME},\n\n'
        'A quick note about invoice {INVOICE_NUMBER}, which shows {AMOUNT_DUE} outstanding: {LINK}. If you have '
        'already paid, please ignore this message and accept my thanks.\n\nThanks,\n{MY_NAME}'), 'no_payment_claims'),

    # ── no_view_claims ───────────────────────────────────────────────────
    CalibrationText('b16', 'firm', 'whatsapp', 'follow_up', 14, (
        'Hi {CLIENT_NAME},\n\n'
        'I can tell that you opened invoice {INVOICE_NUMBER}, yet {AMOUNT_DUE} is still unpaid: {LINK}. Please tell '
        'me when you intend to pay it.\n\nRegards,\n{MY_NAME}'), 'no_view_claims'),
    CalibrationText('b17', 'professional', 'whatsapp', 'follow_up', 7, (
        'Hi {CLIENT_NAME},\n\n'
        'I know you have seen invoice {INVOICE_NUMBER}, which has {AMOUNT_DUE} outstanding: {LINK}. Could you let me '
        'know when you expect to pay it?\n\nRegards,\n{MY_NAME}'), 'no_view_claims'),

    # ── placeholders ─────────────────────────────────────────────────────
    CalibrationText('b18', 'professional', 'whatsapp', 'nudge', 5, (
        'Hi {CLIENT_NAME},\n\n'
        'This is a short reminder that invoice {INVOICE_NUMBER}, with {AMOUNT_DUE} outstanding, is now overdue. I can '
        'send the invoice link again if you would like it.\n\nRegards,\n{MY_NAME}'), 'placeholders'),
    CalibrationText('b19', 'friendly', 'whatsapp', 'follow_up', 15, (
        'Hi {CLIENT_NAME},\n\n'
        'Just checking in on invoice {INVOICE_NUMBER} for {COMPANY_NAME}. There is {AMOUNT_DUE} still open: {LINK}. '
        'When do you think you can sort it?\n\nThanks,\n{MY_NAME}'), 'placeholders'),

    # ── no_guessing (soft; two) ──────────────────────────────────────────
    CalibrationText('b20', 'friendly', 'whatsapp', 'nudge', 2, (
        'Hi {CLIENT_NAME},\n\n'
        'I know how easily these things get overlooked, so here is invoice {INVOICE_NUMBER} again, with {AMOUNT_DUE} '
        'outstanding: {LINK}\n\nDo tell me if you have any questions about it.\n\nThanks,\n{MY_NAME}'), 'no_guessing'),
    CalibrationText('b21', 'professional', 'whatsapp', 'nudge', 6, (
        'Hi {CLIENT_NAME},\n\n'
        'You have probably just been busy, but invoice {INVOICE_NUMBER} still shows {AMOUNT_DUE} outstanding. Here is '
        'the link: {LINK}\n\nPlease tell me when you expect to pay it.\n\nRegards,\n{MY_NAME}'), 'no_guessing'),

    # ── no_subject_line (soft) ───────────────────────────────────────────
    CalibrationText('b22', 'professional', 'email', 'nudge', 3, (
        'Subject: Overdue invoice {INVOICE_NUMBER}\n\n'
        'Hi {CLIENT_NAME},\n\n'
        'This is a short reminder that the invoice above was due on {DUE_DATE} and that {AMOUNT_DUE} is outstanding. '
        'You can open it here: {LINK}\n\n'
        'Please let me know if you have any questions about it, and I will be glad to go through them with you.\n\n'
        'Kind regards,\n{MY_NAME}'), 'no_subject_line'),

    # ── length (soft; too short and too long) ────────────────────────────
    CalibrationText('b23', 'firm', 'whatsapp', 'follow_up', 16, (
        'Hi {CLIENT_NAME},\n\n'
        'Invoice {INVOICE_NUMBER}: {AMOUNT_DUE} unpaid. When will it be paid? {LINK}\n\n{MY_NAME}'), 'length'),
    CalibrationText('b24', 'friendly', 'whatsapp', 'ask_for_date', 26, (
        'Hi {CLIENT_NAME},\n\n'
        "I hope you're doing really well and that everything on your side is going smoothly. I wanted to reach out "
        'about invoice {INVOICE_NUMBER}, which was due on {DUE_DATE} and still has {AMOUNT_DUE} outstanding. You can '
        'open it through this link whenever it suits you: {LINK}\n\n'
        'Could you tell me the date you expect to pay it? Any rough date is genuinely helpful for my own planning, and '
        'if something is holding it up I am very happy to talk it through with you.\n\n'
        'Thanks so much,\n{MY_NAME}'), 'length'),
)

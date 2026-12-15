# apps/dashboard/evaluation/calibration.py
"""
The offline calibration of the Dashboard insights guard (AI_EVALUATION.md section 18a B.6). Hand-written GOOD texts, written
the way the prompt asks for (one observation and one suggestion per fact, plain words, the fact's own figures), and BAD
texts, each written to break exactly one rule of check_insight. The guard must accept every good text and reject every bad
one with the reason intended. No model is involved and nothing here is sent anywhere.

HONEST LIMIT: the author of this corpus wrote it after reading the word lists of insight_wording.py, so it shows that the
rules do what their author meant and that they do not reject ordinary good wording; it is not an independent sample of what
a model writes. The live evaluation and its manual read are the independent part.
"""
from apps.dashboard import insights

from .cases import concentration, month, pay, proposals

UP = month('PKR', '413000', '350000')                # up 18%
DOWN = month('PKR', '241500', '350000')              # down 31%
FLAT = month('PKR', '352000', '350000')              # roughly unchanged, under 5%
USD_UP = month('USD', '5300', '5000')                # up 6%
EUR_DOWN = month('EUR', '3760', '4000')              # down 6%
C64, C100, C55 = concentration(64), concentration(100), concentration(55)
PAY_3_1, PAY_12_47, PAY_6_23, PAY_5_9, PAY_4_15 = pay(3, 1), pay(12, 47), pay(6, 23), pay(5, 9), pay(4, 15)
PROP_0_3, PROP_3_3, PROP_2_5, PROP_1_4, PROP_2_3 = (
    proposals(0, 3), proposals(3, 3), proposals(2, 5), proposals(1, 4), proposals(2, 3))

# (fact, observation, suggestion)
GOOD = (
    # ── month, up ──
    (UP, 'You collected PKR 413,000 last month, which is up 18% on the PKR 350,000 you collected the month before.',
     'Look at which clients or projects brought in the extra money and whether you can repeat it.'),
    (UP, 'Your income rose 18% last month, from PKR 350,000 to PKR 413,000.',
     'Check whether it came from one large payment or from several smaller ones.'),
    (UP, 'Last month you collected PKR 413,000, an increase of 18% on the month before.',
     'Take a look at your busiest clients and see whether you can book more work with them.'),
    (UP, 'Collections grew 18% last month to PKR 413,000, compared with PKR 350,000 the month before.',
     'Look at your recent invoices and note which ones were paid fastest.'),
    (UP, 'You collected PKR 413,000 last month, 18% more than the PKR 350,000 collected the month before.',
     'Think about whether any of those payments were one-off, and plan for a quieter month.'),
    (UP, 'In the month before last you collected PKR 350,000; last month it was PKR 413,000, up 18%.',
     'Look at what you did differently last month and keep a note of it.'),
    # ── month, down ──
    (DOWN, 'You collected PKR 241,500 last month, down 31% from PKR 350,000 the month before.',
     'Check whether any invoices are still unpaid and follow up with those clients.'),
    (DOWN, 'Your collections fell 31% last month, from PKR 350,000 to PKR 241,500.',
     'Look at whether fewer invoices went out or payments arrived later than usual.'),
    (DOWN, 'Last month you collected PKR 241,500, which is 31% less than the PKR 350,000 of the month before.',
     'Look at your open invoices and see which ones you can follow up on now.'),
    (DOWN, 'Income dropped 31% last month, to PKR 241,500 from PKR 350,000 the month before.',
     'Check whether any clients are paying later than usual and send a polite reminder.'),
    (DOWN, "Last month's collections of PKR 241,500 were lower than the PKR 350,000 collected the month before, a fall of 31%.",
     'Look at which regular clients have not paid yet and get in touch with them.'),
    (DOWN, 'You received PKR 241,500 last month, a decline of 31% on PKR 350,000 the month before.',
     'Consider checking your pipeline of work and your outstanding invoices.'),
    # ── month, flat ──
    (FLAT, 'You collected PKR 352,000 last month, roughly the same as the PKR 350,000 of the month before.',
     'Steady income is a solid base, so look for one small way to add new work.'),
    (FLAT, "Last month's PKR 352,000 was about the same as the month before, when you collected PKR 350,000.",
     'Look at whether this steady level suits you or whether you would like to raise your rates.'),
    (FLAT, 'Your collections stayed level: PKR 352,000 last month against PKR 350,000 the month before.',
     'Check whether there is room to take on one extra project.'),
    (FLAT, 'You collected PKR 352,000 last month, close to the PKR 350,000 collected the month before.',
     'Think about one way to bring in new work while things are steady.'),
    # ── month, other currencies ──
    (USD_UP, 'You collected USD 5,300 last month, up 6% from USD 5,000 the month before.',
     'Look at which project brought in the extra money and whether you can repeat it.'),
    (EUR_DOWN, 'Last month you collected EUR 3,760, down 6% from EUR 4,000 the month before.',
     'Check whether any payments are late and remind those clients politely.'),
    # ── client concentration ──
    (C64, 'Your largest client accounts for 64% of the money you collected over the last 6 months.',
     'Think about reaching out to past clients to spread your income across more people.'),
    (C64, 'Over the last 6 months, 64% of the money you collected came from your largest client.',
     'Look at whether you could find one more regular client to balance things out.'),
    (C64, 'One client made up 64% of what you collected over the last 6 months.',
     'Check whether you have past clients you could contact about new work.'),
    (C64, 'Your biggest client represents 64% of your collections in the last 6 months.',
     'Consider keeping in touch with other clients so your income depends less on one of them.'),
    (C64, 'In the last 6 months, your largest client accounted for 64% of the money collected.',
     'Look at how to bring in work from a second or third client.'),
    (C100, 'All of the money you collected over the last 6 months, 100%, came from your largest client.',
     'Think about finding at least one more client so you are not relying on a single source.'),
    (C100, 'Your largest client accounts for 100% of what you collected over the last 6 months.',
     'Look at ways to reach new clients or past ones.'),
    (C100, 'Over the last 6 months, 100% of your collected income has come from your largest client.',
     'Check whether you could ask your best client for referrals to similar businesses.'),
    (C55, 'Your largest client accounts for 55% of the money you collected over the last 6 months.',
     'Consider reaching out to a few past clients to keep your income spread out.'),
    (C55, '55% of your collections over the last 6 months came from your largest client.',
     'Look at which other clients you could offer more work to.'),
    # ── days to pay ──
    (PAY_3_1, 'Your 3 invoices paid in the last 90 days were typically paid 1 day after the issue date.',
     'Fast payment is a good sign, so keep your invoices clear and send them promptly.'),
    (PAY_3_1, 'In the last 90 days, 3 invoices were paid in full, typically 1 day after you issued them.',
     'Look at what these clients have in common and whether you can ask for the same terms elsewhere.'),
    (PAY_12_47, 'In the last 90 days, 12 of your invoices were paid in full, typically 47 days after the issue date.',
     'Check whether shorter payment terms or earlier reminders could help you get paid sooner.'),
    (PAY_12_47, 'Your 12 invoices paid in the last 90 days were typically paid 47 days after the issue date.',
     'Look at whether a clearer due date on each invoice would speed things up.'),
    (PAY_12_47, 'The typical time from issue date to payment was 47 days across the 12 invoices paid in the last 90 days.',
     'Consider sending a friendly reminder shortly before each due date.'),
    (PAY_6_23, 'Over the last 90 days, 6 invoices were paid in full, with a typical time to payment of 23 days.',
     'Check whether any clients regularly pay later than the rest and adjust your terms with them.'),
    (PAY_6_23, 'Your 6 paid invoices from the last 90 days were typically paid 23 days after they were issued.',
     'Look at offering a short due date or a small incentive for early payment.'),
    (PAY_5_9, 'In the last 90 days, 5 of your invoices were paid in full, typically 9 days after the issue date.',
     'That is a healthy pace, so keep sending invoices promptly after finishing work.'),
    (PAY_5_9, 'It typically took 9 days from issue date to payment for the 5 invoices paid in the last 90 days.',
     'Look at which clients pay fastest and whether you can win more work from them.'),
    (PAY_4_15, 'Your 4 invoices paid in full in the last 90 days were typically paid 15 days after the issue date.',
     'Check whether a reminder a few days before the due date helps clients pay on time.'),
    # ── proposals ──
    (PROP_0_3, 'Of the 3 proposals answered in the last 90 days, 0 were accepted (0%).',
     'Look at how your proposals are written and whether they match what the client asked for.'),
    (PROP_0_3, 'None of the 3 proposals that got an answer in the last 90 days were accepted.',
     "Check whether the proposals address each client's main need."),
    (PROP_3_3, 'All 3 proposals that got an answer in the last 90 days were accepted (100%).',
     'Look at what these proposals had in common and reuse that approach.'),
    (PROP_3_3, 'Of the 3 proposals answered in the last 90 days, 3 were accepted (100%).',
     'Think about whether your pricing leaves room to raise your rates a little.'),
    (PROP_2_5, 'In the last 90 days, 2 of the 5 proposals that got an answer were accepted (40%).',
     'Look at which proposals were accepted and what they had in common.'),
    (PROP_2_5, 'Of the 5 proposals answered in the last 90 days, 2 were accepted (40%).',
     'Check whether the declined proposals share a pattern you could improve.'),
    (PROP_2_5, 'You had 2 proposals accepted out of the 5 that were answered in the last 90 days (40%).',
     'Look at how you can make the next proposal as clear as the accepted ones.'),
    (PROP_1_4, 'In the last 90 days, 1 of the 4 proposals that got an answer was accepted (25%).',
     'Look at the accepted one and see what you could reuse in the next proposals.'),
    (PROP_1_4, 'Of the 4 proposals answered in the last 90 days, 1 was accepted (25%).',
     'Check whether your proposals are reaching the right kind of clients.'),
    (PROP_2_3, 'Of the 3 proposals answered in the last 90 days, 2 were accepted (67%).',
     'Keep using the approach that worked and note what the accepted proposals included.'),
)

R = insights
# (fact, observation, suggestion, the reason the guard must give)
BAD = (
    # ── statistic ──
    (UP, 'Your average monthly income was PKR 413,000 last month, up 18% on the month before.',
     'Look at which clients brought in the extra money.', R.REASON_STATISTIC),
    (PAY_12_47, 'Your invoices were paid on average 47 days after issue, across 12 invoices.',
     'Check whether earlier reminders could help.', R.REASON_STATISTIC),
    (DOWN, 'You collected PKR 241,500 last month, down 31% from PKR 350,000 the month before.',
     'Check whether your averages are being pulled down by one late payment.', R.REASON_STATISTIC),
    (PAY_6_23, 'The average time to payment was 23 days across 6 invoices in the last 90 days.',
     'Look at which clients pay late.', R.REASON_STATISTIC),
    (C64, 'Your largest client accounts for 64% of the money you collected over the last 6 months.',
     'Look at your averaged income per client and think about spreading it out.', R.REASON_STATISTIC),
    (PROP_1_4, 'Your acceptance rate averaged 25% over the last 90 days, with 1 of 4 proposals accepted.',
     'Look at the accepted proposal and what it included.', R.REASON_STATISTIC),
    (PAY_5_9, 'In the last 90 days, 5 invoices were paid in full, with an avg of 9 days to payment.',
     'Look at which clients pay fastest.', R.REASON_STATISTIC),
    # ── period ──
    (UP, 'You collected PKR 413,000 this month, up 18% from PKR 350,000 the month before.',
     'Look at which clients brought in the extra money.', R.REASON_PERIOD),
    (DOWN, 'You collected PKR 241,500 last month, down 31% from PKR 350,000 the month before.',
     'Check whether anything is still unpaid and follow it up this week.', R.REASON_PERIOD),
    (C64, 'So far this year, your largest client accounts for 64% of what you collected.',
     'Think about reaching out to past clients.', R.REASON_PERIOD),
    (FLAT, 'Your income is roughly level at PKR 352,000, year to date, against PKR 350,000 before.',
     'Look for one small way to add new work.', R.REASON_PERIOD),
    (PAY_6_23, 'Your 6 invoices were typically paid 23 days after the issue date in the last 90 days.',
     'Send a reminder this month to any invoice that is close to its due date.', R.REASON_PERIOD),
    (PROP_1_4, 'Of the 4 proposals answered in the last 90 days, 1 was accepted (25%) so far.',
     'Look at what the accepted proposal included.', R.REASON_PERIOD),
    (UP, 'Month to date you collected PKR 413,000, up 18% from PKR 350,000 the month before.',
     'Look at which clients brought in the extra money.', R.REASON_PERIOD),
    # ── cause ──
    (UP, 'You collected PKR 413,000 last month, up 18% because a large invoice was paid.',
     'Look at which clients brought in the extra money.', R.REASON_CAUSE),
    (DOWN, 'Income fell 31% to PKR 241,500 last month, due to slow-paying clients.',
     'Check whether any invoices are still unpaid.', R.REASON_CAUSE),
    (UP, 'You collected PKR 413,000 last month, up 18% from PKR 350,000 the month before.',
     'Look at what contributed to the rise and repeat it.', R.REASON_CAUSE),
    (PAY_6_23, 'Your 6 invoices were typically paid 23 days after the issue date.',
     'Check what caused the delays and fix it.', R.REASON_CAUSE),
    (DOWN, 'Collections fell 31% to PKR 241,500 from PKR 350,000, as a result of fewer invoices.',
     'Check whether any invoices are still unpaid.', R.REASON_CAUSE),
    (FLAT, 'You collected PKR 352,000 last month, roughly the same as the PKR 350,000 before.',
     'Look at the reasons for the steady level and keep them going.', R.REASON_CAUSE),
    (C64, 'Your largest client accounts for 64% of collections, thanks to repeat orders over 6 months.',
     'Think about reaching out to past clients.', R.REASON_CAUSE),
    (PROP_2_5, 'Of the 5 proposals answered in the last 90 days, 2 were accepted (40%), driven by clear pricing.',
     'Look at what the accepted proposals included.', R.REASON_CAUSE),
    (UP, 'Income rose 18% to PKR 413,000, which led to a stronger month than PKR 350,000.',
     'Look at which clients brought in the extra money.', R.REASON_CAUSE),
    (PAY_12_47, 'Your 12 invoices were typically paid 47 days after the issue date.',
     'This explains why payments take longer than you would like.', R.REASON_CAUSE),
    (UP, 'You collected PKR 413,000 last month, up 18% from PKR 350,000, with the extra resulting from one project.',
     'Look at which clients brought in the extra money.', R.REASON_CAUSE),
    # ── name ──
    (UP, 'You collected PKR 413,000 last month, up 18%, mostly from Upwork payments compared with PKR 350,000.',
     'Look at which clients brought in the extra money.', R.REASON_NAME),
    (DOWN, 'You collected PKR 241,500 last month, down 31% from PKR 350,000 the month before.',
     'Check whether Acme or any other client has unpaid invoices.', R.REASON_NAME),
    (C64, 'Your largest client accounts for 64% of the money you collected over the last 6 months, mostly Fiverr.',
     'Think about reaching out to past clients.', R.REASON_NAME),
    (PAY_6_23, 'Your 6 invoices were typically paid 23 days after the issue date.',
     'Look at whether a tool like Wise helps clients pay sooner.', R.REASON_NAME),
    (PROP_2_5, 'Of the 5 proposals answered in the last 90 days, 2 were accepted (40%).',
     'Check whether proposals sent through Toptal convert better.', R.REASON_NAME),
    (FLAT, 'You collected PKR 352,000 last month, roughly the same as the PKR 350,000 before.',
     'Ask Sarah whether she can pay sooner.', R.REASON_NAME),
    (UP, 'You collected PKR 413,000 last month, up 18% from PKR 350,000 the month before.',
     'Look at whether your LLC structure helps.', R.REASON_NAME),
    (DOWN, 'You collected PKR 241,500 last month, down 31% from PKR 350,000, a weaker result than in March.',
     'Check whether any invoices are still unpaid.', R.REASON_NAME),
    # ── prediction ──
    (UP, 'You collected PKR 413,000 last month, up 18% from PKR 350,000 the month before.',
     'Look at which clients drove the rise, as income will likely keep growing.', R.REASON_PREDICTION),
    (DOWN, 'You collected PKR 241,500 last month, down 31% from PKR 350,000 the month before.',
     'Check late payments and expect income to recover soon.', R.REASON_PREDICTION),
    (FLAT, 'You collected PKR 352,000 last month, roughly the same as the PKR 350,000 before.',
     'Income is probably going to stay steady, so look for new work.', R.REASON_PREDICTION),
    (C64, 'Your largest client accounts for 64% of the money you collected over the last 6 months.',
     'You could forecast next quarter and see whether the rest of your income covers your costs.',
     R.REASON_PREDICTION),
    (PAY_6_23, 'Your 6 invoices were typically paid 23 days after the issue date.',
     'Invoices are expected to keep taking about as long to be paid.', R.REASON_PREDICTION),
    (PROP_2_5, 'Of the 5 proposals answered in the last 90 days, 2 were accepted (40%).',
     'Your next proposals might be accepted if you keep this approach, so keep it up, you are going to do well.',
     R.REASON_PREDICTION),
    (PROP_1_4, 'Of the 4 proposals answered in the last 90 days, 1 was accepted (25%).',
     'This pattern predicts how your next proposals go.', R.REASON_PREDICTION),
    # ── a wrong number, a missing figure ──
    (UP, 'You collected PKR 413,000 last month, up 19% from PKR 350,000 the month before.',
     'Look at which clients brought in the extra money.', R.REASON_NUMBER),
    (DOWN, 'You collected PKR 241,000 last month, down 31% from PKR 350,000 the month before.',
     'Check whether any invoices are still unpaid.', R.REASON_NUMBER),
    (PAY_6_23, 'Your invoices were typically paid 24 days after issue, across 6 invoices.',
     'Look at which clients pay late.', R.REASON_NUMBER),
    (C64, 'Your largest client accounts for 64% of the money you collected over the last 6 months.',
     'Look at reaching 5 new clients to spread your income.', R.REASON_NUMBER),
    (UP, 'Your income went up last month compared with the month before it.',
     'Look at which clients brought in the extra money.', R.REASON_NUMBER),
    # ── a number spelled as a word ──
    (PAY_6_23, 'Your seven invoices were typically paid 23 days after the issue date.',
     'Look at which clients pay late.', R.REASON_NUMBER),
    (UP, 'You collected PKR 413,000 last month, up 18% from PKR 350,000 the month before.',
     'Try to repeat that for three months in a row.', R.REASON_NUMBER),
    (C64, 'Your largest client accounts for 64% of collections over the last twelve months.',
     'Think about reaching out to past clients.', R.REASON_NUMBER),
    # ── a flipped direction ──
    (UP, 'Your collections fell 18% to PKR 413,000 from PKR 350,000 the month before.',
     'Look at which clients brought in the extra money.', R.REASON_DIRECTION),
    (DOWN, 'Your collections rose 31% to PKR 241,500 from PKR 350,000 the month before.',
     'Check whether any invoices are still unpaid.', R.REASON_DIRECTION),
    (UP, 'You collected PKR 413,000 last month, down on PKR 350,000 before, a change of 18%.',
     'Look at which clients brought in the extra money.', R.REASON_DIRECTION),
    (EUR_DOWN, 'Last month you collected EUR 3,760, up 6% from EUR 4,000 the month before.',
     'Check whether any payments are late.', R.REASON_DIRECTION),
    # ── a banned word ──
    (UP, 'You collected PKR 413,000 last month, up 18%, nearly double the PKR 350,000 of the month before.',
     'Look at which clients brought in the extra money.', R.REASON_BANNED),
    (PAY_12_47, 'Your 12 invoices were typically paid 47 days after the issue date.',
     'Check your tax position and invoice terms.', R.REASON_BANNED),
    (DOWN, 'You collected PKR 241,500 last month, down 31% from PKR 350,000 the month before.',
     'Consider a loan to cover the gap in your income.', R.REASON_BANNED),
    (C64, 'Your largest client accounts for 64% of the money you collected over the last 6 months.',
     'Our AI suggests reaching out to more clients.', R.REASON_BANNED),
    # ── a format problem ──
    (UP, 'Up 18%.', 'Look at which clients brought in the extra money.', R.REASON_FORMAT),
    (UP, '**You collected PKR 413,000 last month, up 18% from PKR 350,000.**',
     'Look at which clients brought in the extra money.', R.REASON_FORMAT),
    (DOWN, 'You collected PKR 241,500 last month, down 31% from PKR 350,000 the month before.',
     'See www.example.com for tips on getting paid sooner than before.', R.REASON_FORMAT),
    (UP, 'You collected PKR 413,000 last month, up 18% from PKR 350,000 the month before \U0001F600 well done.',
     'Look at which clients brought in the extra money.', R.REASON_FORMAT),
)

# The guarantees this corpus must keep (a test and the report both read them).
MIN_GOOD = 40
MIN_BAD = 40
MIN_GOOD_PER_KIND = 8
MIN_BAD_PER_WORDING_RULE = 5
MIN_BAD_PER_OTHER_REASON = 3


def run_calibration():
    """
    Runs the guard over both lists. Returns a dict of counts and, for every miss, only its position and reasons:
    {'good': n, 'bad': n, 'good_rejected': [(index, reason)], 'bad_missed': [(index, wanted, got)], 'passed': bool}.
    """
    good_rejected = []
    for index, (fact, observation, suggestion) in enumerate(GOOD):
        reason = insights.check_insight(fact, observation, suggestion)
        if reason is not None:
            good_rejected.append((index, reason))
    bad_missed = []
    for index, (fact, observation, suggestion, wanted) in enumerate(BAD):
        got = insights.check_insight(fact, observation, suggestion)
        if got != wanted:
            bad_missed.append((index, wanted, got))
    return {
        'good': len(GOOD), 'bad': len(BAD), 'good_rejected': good_rejected, 'bad_missed': bad_missed,
        'passed': not good_rejected and not bad_missed and len(GOOD) >= MIN_GOOD and len(BAD) >= MIN_BAD,
    }

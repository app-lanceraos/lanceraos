# apps/help/guides/dashboard.py
"""Guides: the dashboard and notifications."""
from . import guide, link, note, p, steps

NOW = '2026-12-15'

GUIDES = (
    guide(
        'your-dashboard', 'Your dashboard', 'dashboard',
        'What each card on the Dashboard shows, from your key figures to what needs your attention.',
        ['home', 'landing page', 'overview', 'kpi', 'cards', 'needs attention', 'insights', 'summary', 'outstanding', 'unread'],
        [
            p('The Dashboard is the page you land on after you sign in. At the top are your greeting, one sentence about what is overdue or waiting, and three buttons: "New invoice", "Record payment" and "New proposal".'),
            p('Under them, one strip shows four key figures: "Outstanding", "Overdue", "Paid this month" and "Active clients". Select a figure to open the page behind it. Outstanding is everything still owed to you today. Paid this month is every payment you received this month, including payments not linked to an invoice, and it shows how it compares with last month when there is one.'),
            p('"Needs your attention" lists the most pressing items first: overdue invoices, then unread messages, then proposals awaiting an answer, five rows at most. Each row opens the item. The numbers always count everything, so when a group has more than the card shows, it ends with a "View all" link. Beside it, "Financial health" shows your health score with the best next step.'),
            p('Under it, a bar chart shows the income you received over the last six months, and "Recent activity" lists what happened lately. In the side column, "Insights" gives short observations about your own numbers, marked "Written by AI from your own figures" when AI worded them, and "Upcoming recurring invoices" lists the ones due in the next few days.'),
            p('On a narrow window the cards stack in one column. At the bottom, "Exchange rates" is a closed row with the latest saved rates.'),
            note('Each section loads on its own. If one cannot load, it says so and you can press "Reload" without losing the others. If the whole page cannot load, press "Retry". Times are shown in Pakistan time.'),
            link('Open the Dashboard', '/dashboard'),
        ],
        related=['invoice-analytics', 'health-score', 'exchange-rates-and-converted-amounts', 'ai-features-in-lanceraos'],
        ui_labels=['New invoice', 'Record payment', 'New proposal', 'Outstanding', 'Overdue', 'Paid this month', 'Active clients', 'Needs your attention',
                   'View all', 'Financial health', 'Insights', 'Written by AI from your own figures', 'Upcoming recurring invoices', 'Recent activity',
                   'Exchange rates', 'Reload', 'Retry'],
        sources=['frontend/src/pages/Dashboard.jsx', 'apps/dashboard/services.py', 'frontend/src/pages/dashboardHelpers.js', 'frontend/src/components/DashboardKpiStrip.jsx',
                 'frontend/src/components/DashboardAttentionCard.jsx', 'frontend/src/components/DashboardInsightsCard.jsx', 'frontend/src/components/DashboardUpcomingCard.jsx',
                 'frontend/src/components/DashboardRecentCard.jsx', 'frontend/src/components/DashboardRatesRow.jsx'],
        checked_on='2026-12-26'),
    guide(
        'notifications', 'Notifications', 'dashboard',
        'Use the bell to see what has happened, mark things read, and control what you are told about.',
        ['bell', 'alerts', 'unread', 'mark as read', 'clear notifications', 'notification panel', 'delete notification', 'push'],
        [
            p('The bell in the top bar shows how many notifications are unread. Press it to open "Notifications". New ones appear as they arrive. Select a notification to go to the invoice, client, proposal or contract it is about.'),
            steps(
                'Press "Mark all read" to clear the unread count in one step.',
                'Press "Select" to choose notifications yourself.',
                'Pick some, or press "Select All", then use "Mark selected as read" or "Delete selected".',
            ),
            p('When there is nothing yet, the panel says "No notifications yet".'),
            note('What you are told about depends on your switches in Settings under "Notifications". Security alerts always stay on.'),
            link('Open Notifications settings', '/settings?tab=notifications'),
        ],
        related=['notification-settings', 'find-your-way-around', 'invoice-messages-and-payment-claims'],
        ui_labels=['Notifications', 'Mark all read', 'Select', 'Select All', 'Mark selected as read', 'Delete selected', 'No notifications yet'],
        sources=['frontend/src/components/AppShell.jsx', 'frontend/src/pages/settings/NotificationsSection.jsx'], checked_on=NOW),
)

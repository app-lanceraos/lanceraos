// src/components/InvoiceReminderDraft.jsx
//
// The reminder-message card of one invoice in InvoiceDetailPanel: it owns the request (useReminderDraft) so that the
// message, and the person's changes to it, live as long as this component is mounted. The panel keeps it mounted while
// another tab is open (hidden), and gives it `key={invoiceId}` so another invoice starts clean.
import ReminderDraftCard from '@/components/ReminderDraftCard'
import useReminderDraft from '@/hooks/useReminderDraft'

/**
 * @param {object} props
 * @param {object} props.invoice - the invoice detail the panel holds
 * @param {(message: string) => void} props.onStale - the invoice changed elsewhere: reload it
 */
export default function InvoiceReminderDraft({ invoice, onStale }) {
  const reminder = useReminderDraft({ invoiceId: invoice.id, onStale })
  return (
    <ReminderDraftCard
      enabled={invoice.ai_actions?.reminder_draft === true} invoice={invoice} reminder={reminder}
    />
  )
}

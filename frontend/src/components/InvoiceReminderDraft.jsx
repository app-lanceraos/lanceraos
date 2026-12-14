// src/components/InvoiceReminderDraft.jsx
//
// The reminder-message card of one invoice in InvoiceDetailPanel: it owns the request (useReminderDraft) so that the
// message, and the person's changes to it, live as long as this component is mounted. The panel keeps it mounted while
// another tab is open (hidden), and gives it `key={invoiceId}` so another invoice starts clean.
//
// When the invoice stops being one to remind about (paid, cancelled, written off, not overdue any more) the message is
// dropped, not only hidden: undoing the payment later must not bring the old text back.
import { useEffect } from 'react'

import ReminderDraftCard from '@/components/ReminderDraftCard'
import useReminderDraft from '@/hooks/useReminderDraft'

/**
 * @param {object} props
 * @param {object} props.invoice - the invoice detail the panel holds
 * @param {(message: string) => void} props.onStale - the invoice changed elsewhere: reload it
 */
export default function InvoiceReminderDraft({ invoice, onStale }) {
  const reminder = useReminderDraft({ invoiceId: invoice.id, onStale })
  const enabled = invoice.ai_actions?.reminder_draft === true
  const { dismiss } = reminder
  // dismiss() also aborts a request that is still running.
  useEffect(() => {
    if (!enabled) dismiss()
  }, [enabled, dismiss])
  return <ReminderDraftCard enabled={enabled} invoice={invoice} reminder={reminder} />
}

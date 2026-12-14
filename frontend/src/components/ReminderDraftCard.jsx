// src/components/ReminderDraftCard.jsx
//
// "Write a reminder message", in the panel of an invoice that is overdue and not paid: three choices, one button, and the
// message it gets back, which the person reads, changes and copies into wherever they talk to the client. It is copy-only:
// LanceraOS sends nothing from here and stores nothing (POST /invoices/<id>/reminder-draft-ai/, through useReminderDraft).
//
// Nothing here is shown unless the server said the feature applies to this invoice (`enabled`, from the detail's
// `ai_actions.reminder_draft`). The subject and the facts in the message are put in by the server, the warnings are the
// server's (apps/invoices/guard.py), and the message itself is handled by AiMessageCard.
import { useId, useState } from 'react'

import AiMessageCard, { smallText } from '@/components/AiMessageCard'
import FormSelect from '@/components/FormSelect'
import { REMINDER_ANGLE_OPTIONS, REMINDER_CHANNEL_OPTIONS, REMINDER_TONE_OPTIONS } from '@/pages/invoiceHelpers'

const INTRO = 'A short reminder about this overdue invoice for you to read, change and send yourself. LanceraOS sends nothing from here.'
// True of apps/invoices/prompts.py, whose four inputs are these. Change it only with that file.
const PRIVACY = 'The AI is told only how many days this invoice is overdue and the tone, channel and kind of message you choose. It is not given your name, the client\'s name, the invoice number, any amount or date, or anything you wrote. LanceraOS fills those in after the message is written.'
const ANGLE_HINT = 'Light reminder is the gentlest and Ask for a date the most direct.'
const UNPAID_NOTE = 'The message says this invoice is still unpaid. Check that no payment has reached you that is not recorded in LanceraOS yet.'
// No note names an amount: a figure here could be rounded differently from the one in the message.
const PART_PAID_NOTE = 'Part of this invoice has been paid. The amount in the message is what is still unpaid, not the invoice total.'
const REMINDERS_ON_NOTE = 'Reminders are on for this invoice, so your client may also get LanceraOS\'s next automatic email reminder. Turn reminders off with the Reminders switch at the bottom of this panel if you only want this message to go out.'
// apps/invoices/tasks.py has this many reminder levels and sends each once.
const REMINDER_LEVELS = 4
const STALE_NOTICE = 'This invoice has changed since the message was written (the unpaid amount or the due date is different now), so the message may be wrong. Write another before you send it.'

const labelOf = (options, value) => options.find((o) => o.value && o.value === value)?.label ?? null

// What was written, from what the SERVER says it wrote: it resolves "Suggested for now" itself.
function writtenAs(result) {
  const angle = labelOf(REMINDER_ANGLE_OPTIONS, result.angle)
  const tone = labelOf(REMINDER_TONE_OPTIONS, result.tone)
  const channel = labelOf(REMINDER_CHANNEL_OPTIONS, result.channel)
  const days = result.daysOverdue
  if (!angle || !tone || !channel || !Number.isFinite(days)) return null
  return `Written as: ${angle} · ${tone} · ${channel}, for an invoice ${days} ${days === 1 ? 'day' : 'days'} overdue.`
}

// The message states what was unpaid, and may state the due date, as they were when it was asked for.
function isOutOfDate(result, invoice) {
  return Number(result.basedOn.unpaid) !== Number(invoice.outstanding_amount)
    || result.basedOn.dueDate !== invoice.due_date
}

// What the automatic reminder task needs (sent through LanceraOS, switched on) and a level it has not used yet.
function canStillBeReminded(invoice) {
  return invoice.reminders_enabled === true && invoice.sent_via_platform === true
    && (Number(invoice.reminder_count) || 0) < REMINDER_LEVELS
}

// What only the freelancer can check before sending: the facts the message rests on, as this panel knows them now.
function InvoiceNotes({ invoice }) {
  const headingId = useId()
  const partPaid = Number(invoice.amount_paid) > 0
  return (
    <div role="group" aria-labelledby={headingId} style={{ marginTop: 10 }}>
      <p id={headingId} className="fos-label" style={{ margin: '0 0 4px' }}>About this invoice</p>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        <p style={smallText}>{UNPAID_NOTE}</p>
        {partPaid && <p style={smallText}>{PART_PAID_NOTE}</p>}
        {canStillBeReminded(invoice) && <p style={smallText}>{REMINDERS_ON_NOTE}</p>}
      </div>
    </div>
  )
}

/**
 * @param {object} props
 * @param {boolean} props.enabled - `invoice.ai_actions.reminder_draft === true`; anything else renders nothing at all
 * @param {object} props.invoice - the panel's invoice (for the notes under the message and whether it is out of date)
 * @param {object} props.reminder - the value of useReminderDraft
 */
export default function ReminderDraftCard({ enabled, invoice, reminder }) {
  const { phase, result } = reminder
  const [tone, setTone] = useState('professional')
  const [channel, setChannel] = useState('whatsapp')
  const [angle, setAngle] = useState('')
  const running = phase === 'busy'

  return (
    <AiMessageCard
      enabled={enabled}
      title="Write a reminder message"
      ai={reminder}
      onAsk={() => reminder.request({
        tone, channel, angle, basedOn: { unpaid: invoice.outstanding_amount, dueDate: invoice.due_date },
      })}
      askLabel="Write a reminder"
      resultHeading="Your reminder message"
      resultLine={result ? writtenAs(result) : null}
      showSubject={result?.channel === 'email'}
      notes={<InvoiceNotes invoice={invoice} />}
      staleNotice={result && isOutOfDate(result, invoice) ? STALE_NOTICE : ''}
    >
      <div>
        <p style={{ ...smallText, fontSize: '0.84rem', color: 'var(--text-primary)' }}>{INTRO}</p>
        <p style={{ ...smallText, marginTop: 4 }}>{PRIVACY}</p>
      </div>

      <div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12 }}>
          <FormSelect label="Tone" value={tone} options={REMINDER_TONE_OPTIONS} disabled={running} onChange={(e) => setTone(e.target.value)} />
          <FormSelect label="Channel" value={channel} options={REMINDER_CHANNEL_OPTIONS} disabled={running} onChange={(e) => setChannel(e.target.value)} />
          <FormSelect label="Kind of message" value={angle} options={REMINDER_ANGLE_OPTIONS} disabled={running} onChange={(e) => setAngle(e.target.value)} />
        </div>
        <p className="fos-hint" style={{ margin: '6px 0 0' }}>{ANGLE_HINT}</p>
      </div>
    </AiMessageCard>
  )
}

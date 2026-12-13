// src/components/ProposalFollowUpCard.jsx
//
// "Follow up with your client", on a proposal that was sent and has not been answered: two choices, one button, and the
// message it gets back, which the person reads, changes and copies into wherever they talk to the client. LanceraOS
// sends nothing from here and stores nothing (POST /proposals/<id>/follow-up-ai/, through useFollowUpMessage).
//
// Nothing here is shown unless the server said the feature applies to this proposal (`enabled`, from the detail's
// `ai_actions.follow_up`). The subject is built by the server, the warnings are the server's
// (apps/proposals/polish_guard.py), and the message itself is handled by AiMessageCard.
import { useState } from 'react'

import AiMessageCard, { smallText } from '@/components/AiMessageCard'
import FormSelect from '@/components/FormSelect'
import { FOLLOW_UP_ANGLES, TONE_OPTIONS } from '@/pages/proposalHelpers'

const INTRO = 'A short message about this proposal for you to read, change and send yourself.'
const PRIVACY = "The AI is given only the proposal's title, how many days ago you sent it, and the tone and kind of message you choose. If the title contains a name or an amount, the AI sees that too. It is not given the client's name, the proposal text or the amounts inside the proposal."
const daysText = (n) => `Written for a proposal sent ${n} ${n === 1 ? 'day' : 'days'} ago.`

/**
 * @param {object} props
 * @param {boolean} props.enabled - `detail.ai_actions.follow_up === true`; anything else renders nothing at all
 * @param {string} props.defaultTone - the proposal's own tone
 * @param {object} props.followUp - the value of useFollowUpMessage
 */
export default function ProposalFollowUpCard({ enabled, defaultTone, followUp }) {
  const { phase, result } = followUp
  const [tone, setTone] = useState(() => (TONE_OPTIONS.some((o) => o.value === defaultTone) ? defaultTone : TONE_OPTIONS[0].value))
  const [angle, setAngle] = useState('')
  const running = phase === 'busy'

  return (
    <AiMessageCard
      enabled={enabled}
      title="Follow up with your client"
      ai={followUp}
      onAsk={() => followUp.request({ tone, angle })}
      askLabel="Write a follow-up"
      resultHeading="Your follow-up message"
      resultLine={Number.isFinite(result?.daysSinceSent) ? daysText(result.daysSinceSent) : null}
      showSubject
    >
      <div>
        <p style={{ ...smallText, fontSize: '0.84rem', color: 'var(--text-primary)' }}>{INTRO}</p>
        <p style={{ ...smallText, marginTop: 4 }}>{PRIVACY}</p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12 }}>
        <FormSelect label="Tone" value={tone} options={TONE_OPTIONS} disabled={running} onChange={(e) => setTone(e.target.value)} />
        <FormSelect label="Kind of message" value={angle} options={FOLLOW_UP_ANGLES} disabled={running} onChange={(e) => setAngle(e.target.value)} />
      </div>
    </AiMessageCard>
  )
}

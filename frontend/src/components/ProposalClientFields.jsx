// src/components/ProposalClientFields.jsx
//
// The proposal's client: a live search over the user's saved clients (the same
// GET /clients/?search= endpoint and pick-fills-everything behaviour as the
// invoice form's ClientSearchField), or plain typed details for someone not
// in the CRM yet — a freelancer often pastes a job post before the client
// exists. The server snapshots a picked client's name / email / company into
// the proposal, so these three fields are always the real, editable values.
//
// Two shapes, one component, shared by the create page and the editor:
//   full      — name (doubles as the search box), email, company. Editing the
//               name or email DETACHES the saved client (`client: null`): the
//               proposal is now customised for this one send, not a mutation of
//               the CRM record. Company edits keep the link (the server keeps
//               inline edits when the same client is sent again).
//   pickOnly  — the create page. The AI endpoint accepts a saved-client id and
//               nothing else about the client, so typed-but-unsaved details
//               would be silently dropped; this mode therefore only lets you
//               pick (or clear) a saved client and says where to add the rest.
//
// `value`/`onChange` use the form's own field names; onChange receives a patch.
import { useState } from 'react'
import { X } from 'lucide-react'

import useClientPicker from '@/hooks/useClientPicker'
import ClientPickerList from './ClientPickerList'
import { ProposalTextField } from './ProposalFields'

export default function ProposalClientFields({
  value, onChange, errors = {}, disabled = false, pickOnly = false,
  emailFieldId = 'proposal-field-client-email', emailHint = 'Needed to send the proposal by email',
}) {
  const [query, setQuery] = useState('')
  const nameText = pickOnly ? query : value.client_name
  const picker = useClientPicker({ text: nameText, onPick: pick })

  function handleNameChange(text) {
    if (pickOnly) setQuery(text)
    else onChange({ client_name: text, client: null })
    picker.typed(text)
  }

  function pick(client) {
    setQuery('')
    onChange({ client: client.id, client_name: client.name || '', client_email: client.email || '', client_company: client.company || '' })
  }

  function clearPicked() {
    onChange({ client: null, client_name: '', client_email: '', client_company: '' })
  }

  if (pickOnly) {
    if (value.client) {
      return (
        <div>
          <p className="fos-label">Client</p>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10, padding: '10px 12px', background: 'var(--bg-surface-2)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)' }}>
            <span style={{ minWidth: 0 }}>
              <span style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{value.client_name}</span>
              {value.client_email && <span style={{ display: 'block', fontSize: '0.72rem', color: 'var(--text-tertiary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{value.client_email}</span>}
            </span>
            <button type="button" className="fos-btn fos-btn-ghost" style={{ padding: 6 }} onClick={clearPicked} disabled={disabled} aria-label="Remove client" data-tooltip="Remove client">
              <X size={15} />
            </button>
          </div>
          {errors.client && <p className="fos-error" role="alert">{errors.client}</p>}
        </div>
      )
    }
    return (
      <div ref={picker.rootRef} style={{ position: 'relative' }}>
        <ProposalTextField
          label="Client (optional)" value={query} onChange={handleNameChange} disabled={disabled}
          inputProps={picker.inputProps} onFocus={picker.onFocus}
          placeholder="Search your saved clients" autoComplete="off"
          error={errors.client}
          hint="Not in your clients yet? Add their details on the next screen."
        />
        <ClientPickerList picker={picker} />
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 12 }}>
        <div ref={picker.rootRef} style={{ position: 'relative' }}>
          <ProposalTextField
            label="Client name" value={value.client_name} onChange={handleNameChange} disabled={disabled}
            inputProps={picker.inputProps} onFocus={picker.onFocus}
            autoComplete="off" error={errors.client_name || errors.client}
            hint={value.client ? 'Linked to a saved client — editing the name or email detaches it' : 'Type to search your saved clients'}
          />
          <ClientPickerList picker={picker} />
        </div>
        <ProposalTextField
          id={emailFieldId} label="Client email" type="email" value={value.client_email} disabled={disabled} error={errors.client_email}
          onChange={(text) => onChange({ client_email: text, client: null })}
          hint={emailHint}
        />
      </div>
      <ProposalTextField
        label="Company" value={value.client_company} disabled={disabled} error={errors.client_company}
        onChange={(text) => onChange({ client_company: text })}
      />
    </div>
  )
}

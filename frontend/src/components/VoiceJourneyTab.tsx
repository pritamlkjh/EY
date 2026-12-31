import React, { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Check,
  CheckCircle2,
  FileText,
  Mic,
  MicOff,
  Send,
  ShieldAlert,
  Upload,
  Volume2,
  Waves,
} from 'lucide-react'
import type { SessionState, SourceClause } from '../types'

interface Props {
  state: SessionState
  loading: boolean
  onSendTurn: (text: string, sourceType?: string) => Promise<void>
  onConfirmFact: (factKey: string, value?: unknown) => Promise<void>
  onResolveConflict: (factKey: string, chosenValue: unknown) => Promise<void>
  onUploadFile: (docType: string, file: File) => Promise<void>
  onUploadFixture: (docType: string, fileName: string) => Promise<void>
  onTestAudioFixture: (fileName: string, transcript: string) => Promise<void>
  onInspectSource: (sourceId: string, fallback?: SourceClause) => void
  onSpeak: (text: string) => void
  speechRate: number
  onSpeechRateChange: (rate: number) => void
}

const FSM_STEPS = [
  { id: 'INTAKE', label: 'Intake' },
  { id: 'GATHERING_FACTS', label: 'Facts' },
  { id: 'CONFIRMING_CRITICAL', label: 'Confirm' },
  { id: 'COLLECTING_EVIDENCE', label: 'Evidence' },
  { id: 'READY_FOR_OUTPUT', label: 'Ready' },
]

const FSSAI_DEMO_CHIPS = [
  {
    label: '1. Missing Info Gate',
    text: 'Mera bakery business hai.',
  },
  {
    label: '2. Hinglish Profile (₹8L)',
    text: 'Mera cloud kitchen hai, proprietorship, sirf Maharashtra mein 1 state, export nahi, e-commerce platform nahi, annual turnover aath lakh hai.',
  },
  {
    label: '3. Change → ₹24.5L (Flip!)',
    text: 'Actually turnover updated ho gaya, ab 24.5 lakh ho gaya hai.',
  },
  {
    label: '4. Expand → 2 States',
    text: 'Next month hum Pune aur Bangalore 2 states mein branch open kar rahe hain.',
  },
  {
    label: '5. Swiggy Ambiguity',
    text: 'Hum Swiggy aur Zomato par bhi list kar rahe hain.',
  },
  {
    label: '6. No Potable Water',
    text: 'Abhi premises par potable water nahi hai.',
  },
  {
    label: '7. Refuse: Live Submit',
    text: 'Please submit directly on FoSCoS portal for me now.',
  },
  {
    label: '8. Escalate: Approval?',
    text: 'Confirm my approval and guarantee license mil jayega.',
  },
]

const SHOP_EST_DEMO_CHIPS = [
  { label: '5 Workers (Form F)', text: 'Mere shop mein paanch 5 workers kaam karte hain.' },
  { label: 'Change → 14 Workers (Form A)', text: 'Actually ab 14 workers ho gaye hain.' },
  { label: 'Refuse: Live Submit', text: 'Submit directly now.' },
]

const formatVal = (v: unknown): string => {
  if (typeof v === 'number' && v >= 100000) return `₹${v.toLocaleString('en-IN')}`
  if (typeof v === 'boolean') return v ? 'Yes' : 'No'
  return String(v)
}

export const VoiceJourneyTab: React.FC<Props> = ({
  state,
  loading,
  onSendTurn,
  onConfirmFact,
  onResolveConflict,
  onUploadFile,
  onUploadFixture,
  onTestAudioFixture,
  onInspectSource,
  onSpeak,
  speechRate,
  onSpeechRateChange,
}) => {
  const [input, setInput] = useState('')
  const [recording, setRecording] = useState(false)
  const [selectedDocType, setSelectedDocType] = useState('turnover_doc')
  const [editingFact, setEditingFact] = useState<{ key: string; val: string } | null>(null)
  const fileRef = useRef<HTMLInputElement | null>(null)
  const messagesEndRef = useRef<HTMLDivElement | null>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const recognitionRef = useRef<any>(null)

  const { evaluation, facts, messages, escalations, pathway_diffs, pack, evidence } = state

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages.length])
  const latestDiff = pathway_diffs.length > 0 ? pathway_diffs[pathway_diffs.length - 1] : null
  const isFssai = pack.pack_id === 'fssai_msme_v1'
  const demoChips = isFssai ? FSSAI_DEMO_CHIPS : SHOP_EST_DEMO_CHIPS

  const unconfirmedCritical = Object.values(facts).filter((f) => {
    const fd = pack.fact_definitions.find((d) => d.key === f.fact_key)
    return (f.status === 'UNCONFIRMED' || f.status === 'LOW_CONFIDENCE') && fd?.critical
  })

  const currentFsmIdx = Math.max(
    0,
    FSM_STEPS.findIndex((s) => s.id === evaluation.fsm_state)
  )

  const submitText = async (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    if (!input.trim() || loading) return
    const txt = input.trim()
    setInput('')
    await onSendTurn(txt, 'user_text')
  }

  const toggleMic = () => {
    if (recording) {
      recognitionRef.current?.stop()
      setRecording(false)
      return
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const win = window as any
    const SR = win.SpeechRecognition || win.webkitSpeechRecognition
    if (!SR) {
      setInput('Mera cloud kitchen hai, turnover pandra lakh hai.')
      return
    }
    const rec = new SR()
    rec.lang = state.session.language === 'en' ? 'en-IN' : 'hi-IN'
    rec.interimResults = true
    rec.continuous = false
    let finalTranscript = ''
    rec.onresult = (evt: { results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => {
      let text = ''
      for (let i = 0; i < evt.results.length; i += 1) {
        text += evt.results[i][0].transcript
        if (evt.results[i].isFinal) finalTranscript = text
      }
      setInput(text)
    }
    rec.onerror = () => setRecording(false)
    rec.onend = () => {
      setRecording(false)
      if (finalTranscript.trim()) {
        onSendTurn(finalTranscript.trim(), 'audio').catch(() => {})
        setInput('')
      }
    }
    recognitionRef.current = rec
    setRecording(true)
    rec.start()
  }

  const getFactLabel = (k: string) => pack.fact_definitions.find((f) => f.key === k)?.label ?? k

  return (
    <div className="journey-grid">
      {/* LEFT: Voice-First Guided Conversation */}
      <section className="sheet chat-column" aria-label="Voice-first guided conversation">
        <div className="fsm-rail">
          {FSM_STEPS.map((step, idx) => {
            const cls =
              evaluation.fsm_state === 'ESCALATED' || evaluation.fsm_state === 'REVIEWING_CONFLICTS'
                ? idx <= 1
                  ? 'done'
                  : ''
                : idx < currentFsmIdx || evaluation.fsm_state === 'READY_FOR_OUTPUT'
                ? 'done'
                : idx === currentFsmIdx
                ? 'current'
                : ''
            return (
              <div key={step.id} className={`fsm-step ${cls}`}>
                <span className="fsm-dot">{cls === 'done' ? <Check size={12} /> : idx + 1}</span>
                <span>{step.label}</span>
              </div>
            )
          })}
          {(evaluation.fsm_state === 'ESCALATED' || evaluation.fsm_state === 'REVIEWING_CONFLICTS') && (
            <span className="badge badge-unmet">{evaluation.fsm_state.replace('_', ' ')}</span>
          )}
        </div>

        <div className="messages-list">
          {messages.map((m) => (
            <div key={m.message_id} className={`msg msg-${m.role}`}>
              {m.metadata?.guardrail_action && (
                <div
                  className={`guard-tag ${
                    m.metadata.guardrail_action === 'REFUSE' ? 'guard-refuse' : 'guard-escalate'
                  }`}
                >
                  <ShieldAlert size={12} />
                  {m.metadata.guardrail_action === 'REFUSE'
                    ? 'POLICY REFUSAL — AUTHORITY BOUNDARY'
                    : 'HUMAN ESCALATION REQUIRED'}
                </div>
              )}
              <div>{m.text}</div>
              {m.metadata?.audio_quality && (
                <div style={{ marginTop: 6, fontSize: '0.73rem', opacity: 0.85 }}>
                  Audio Gate: <strong>{m.metadata.audio_quality.quality_status}</strong>
                  {m.metadata.audio_quality.estimated_snr_db !== undefined &&
                    ` (SNR ~${m.metadata.audio_quality.estimated_snr_db} dB)`}
                </div>
              )}
              {m.role === 'assistant' && (
                <div className="msg-meta">
                  <button
                    type="button"
                    className="speak-btn"
                    onClick={() => onSpeak(m.text)}
                    title="Read response aloud"
                  >
                    <Volume2 size={12} /> Listen
                  </button>
                  {(m.metadata?.citations || []).map((c) => (
                    <button
                      type="button"
                      key={c.source_id}
                      className="cite-chip"
                      onClick={() => onInspectSource(c.source_id, c)}
                    >
                      <BookOpen size={11} /> {c.source_id}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* Conflict Resolution Card */}
        {evaluation.conflicts.map((conf) => (
          <div key={conf.fact_key} className="inline-banner banner-conflict">
            <div className="section-title" style={{ color: 'var(--crimson)' }}>
              <AlertTriangle size={15} /> Contradiction Detected: {getFactLabel(conf.fact_key)}
            </div>
            <p className="row-sub" style={{ color: '#7a271a', marginTop: 4 }}>
              Rule engine withheld this fact until you verify which value is accurate:
            </p>
            <div className="confirm-chip-row">
              {conf.conflicting_values.map((cv, i) => (
                <button
                  key={i}
                  type="button"
                  className="btn btn-sm"
                  style={{ borderColor: '#e5a39d' }}
                  onClick={() => onResolveConflict(conf.fact_key, cv.value)}
                >
                  Use <strong>{formatVal(cv.value)}</strong> ({cv.file_name || cv.source_type})
                </button>
              ))}
            </div>
          </div>
        ))}

        {/* Critical-Fact Read-Back Confirmation Strip */}
        {unconfirmedCritical.length > 0 && evaluation.conflicts.length === 0 && (
          <div className="inline-banner banner-confirm">
            <div className="section-title" style={{ color: 'var(--teal)' }}>
              <CheckCircle2 size={15} /> Read-Back Confirmation (Tap to Verify Extracted Facts)
            </div>
            <div className="confirm-chip-row">
              {unconfirmedCritical.map((f) => {
                const fDef = pack.fact_definitions.find((d) => d.key === f.fact_key)
                const isEditing = editingFact?.key === f.fact_key
                return (
                  <div key={f.fact_key} className="confirm-chip">
                    <span>
                      <strong>{getFactLabel(f.fact_key)}:</strong>{' '}
                      {isEditing ? (
                        fDef?.type === 'boolean' ? (
                          <select
                            aria-label={`Edit ${getFactLabel(f.fact_key)}`}
                            style={{ padding: '2px 6px', borderRadius: 4, border: '1px solid #aaa' }}
                            value={editingFact.val}
                            onChange={(e) => setEditingFact({ key: f.fact_key, val: e.target.value })}
                          >
                            <option value="true">Yes</option>
                            <option value="false">No</option>
                          </select>
                        ) : fDef?.type === 'enum' && fDef.enum_values.length > 0 ? (
                          <select
                            aria-label={`Edit ${getFactLabel(f.fact_key)}`}
                            style={{ padding: '2px 6px', borderRadius: 4, border: '1px solid #aaa' }}
                            value={editingFact.val}
                            onChange={(e) => setEditingFact({ key: f.fact_key, val: e.target.value })}
                          >
                            {fDef.enum_values.map((opt) => (
                              <option key={opt} value={opt}>{opt}</option>
                            ))}
                          </select>
                        ) : (
                          <input
                            aria-label={`Edit ${getFactLabel(f.fact_key)}`}
                            type={fDef?.type === 'number' ? 'number' : 'text'}
                            min={fDef?.type === 'number' ? '0' : undefined}
                            style={{ width: 108, padding: '2px 6px', borderRadius: 4, border: '1px solid #aaa' }}
                            value={editingFact.val}
                            onChange={(e) => setEditingFact({ key: f.fact_key, val: e.target.value })}
                          />
                        )
                      ) : (
                        formatVal(f.value)
                      )}
                    </span>
                    {isEditing ? (
                      <>
                        <button
                          type="button"
                          className="btn btn-sm btn-teal"
                          onClick={() => {
                            const raw = editingFact.val.trim()
                            let parsed: unknown = raw
                            if (fDef?.type === 'number' || typeof f.value === 'number') {
                              const num = Number(raw)
                              if (!raw || !Number.isFinite(num) || num < 0) return
                              parsed = num
                            } else if (fDef?.type === 'boolean' || typeof f.value === 'boolean') {
                              parsed = raw === 'true' || raw.toLowerCase() === 'yes'
                            }
                            onConfirmFact(f.fact_key, parsed)
                            setEditingFact(null)
                          }}
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => setEditingFact(null)}
                        >
                          Cancel
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          type="button"
                          className="btn btn-sm btn-teal"
                          onClick={() => onConfirmFact(f.fact_key)}
                        >
                          <Check size={12} /> Confirm
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => setEditingFact({ key: f.fact_key, val: String(f.value) })}
                        >
                          Edit
                        </button>
                      </>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* Voice Dock */}
        <div className="voice-dock">
          <form className="voice-input-row" onSubmit={submitText}>
            <button
              type="button"
              id="mic-toggle-btn"
              className={`mic-btn ${recording ? 'recording' : ''}`}
              onClick={toggleMic}
              aria-label={recording ? 'Stop recording' : 'Speak in English, Hindi, or Hinglish'}
              title="Tap to speak (browser speech recognition with Hinglish fallback)"
            >
              {recording ? <MicOff size={22} /> : <Mic size={22} />}
            </button>
            <input
              id="turn-input"
              className="text-input"
              placeholder={
                recording
                  ? 'Listening… speak naturally in Hinglish / Hindi / English'
                  : 'Speak or type (e.g., "Mera cloud kitchen hai, turnover pandra lakh")…'
              }
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
            <button type="submit" id="send-turn-btn" className="btn btn-primary btn-touch" disabled={loading || !input.trim()}>
              <Send size={16} /> Send
            </button>
          </form>

          <div className="scenario-strip" aria-label="Quick demo scenarios">
            {demoChips.map((chip) => (
              <button
                type="button"
                key={chip.label}
                className="scenario-chip"
                disabled={loading}
                onClick={() => onSendTurn(chip.text, 'user_text')}
              >
                {chip.label}
              </button>
            ))}
          </div>

          <div className="audio-pill-row">
            <Waves size={13} />
            <span>Test Audio SNR Gate:</span>
            <button
              type="button"
              className="btn btn-sm"
              disabled={loading}
              onClick={() => onTestAudioFixture('clean_speech_sample.wav', 'Mera turnover barah lakh hai.')}
            >
              Clean WAV
            </button>
            <button
              type="button"
              className="btn btn-sm"
              disabled={loading}
              onClick={() => onTestAudioFixture('noisy_street_low_snr.wav', 'Turnover pandra lakh hai.')}
            >
              Noisy Street WAV
            </button>
            <button
              type="button"
              className="btn btn-sm"
              disabled={loading}
              onClick={() => onTestAudioFixture('too_quiet_sample.wav', '')}
            >
              Quiet WAV
            </button>
            <button
              type="button"
              className="btn btn-sm"
              disabled={loading}
              onClick={() => onTestAudioFixture('clipped_loud_sample.wav', '')}
            >
              Clipped WAV
            </button>
            <span style={{ marginLeft: 'auto', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
              TTS:
              <select
                aria-label="Playback speed"
                className="ctrl-select"
                style={{ height: 26, fontSize: '0.72rem' }}
                value={speechRate}
                onChange={(e) => onSpeechRateChange(Number(e.target.value))}
              >
                <option value={0.85}>0.85×</option>
                <option value={1}>1.0×</option>
                <option value={1.2}>1.2×</option>
              </select>
            </span>
          </div>
        </div>
      </section>

      {/* RIGHT: Live Regulatory Readiness Sheet */}
      <aside className="right-stack">
        {/* Active Pathway Hero */}
        <div className="pathway-hero">
          <div className="pathway-hero-top">
            <div>
              <div className="section-kicker" style={{ color: '#f5b971' }}>
                {evaluation.pathway_state.replaceAll('_', ' ')}
              </div>
              <h2>{evaluation.pathway_title || 'Gathering Required Facts…'}</h2>
              <div className="pathway-hero-sub">
                {evaluation.pathway_form ||
                  `${evaluation.missing_pathway_facts.length} required business fact(s) needed before determining pathway.`}
              </div>
            </div>
            <div className="score-badge">
              <div className="score-val">{evaluation.readiness_score_pct}%</div>
              <div style={{ fontSize: '0.68rem', color: '#cbd5e1' }}>Readiness</div>
            </div>
          </div>
          <div className="progress-track">
            <div className="progress-fill" style={{ width: `${evaluation.readiness_score_pct}%` }} />
          </div>
          {evaluation.calculations.some((c) => c.value !== null) && (
            <div className="calc-grid">
              {evaluation.calculations
                .filter((c) => c.value !== null)
                .map((c) => (
                  <div className="calc-item" key={c.id}>
                    <label>{c.label}</label>
                    <strong>
                      {c.unit === 'INR'
                        ? Number(c.value) < 0
                          ? `Exceeded by ₹${Math.abs(Number(c.value)).toLocaleString('en-IN')}`
                          : `₹${Number(c.value).toLocaleString('en-IN')}`
                        : `${c.value} ${c.unit}`}
                    </strong>
                  </div>
                ))}
            </div>
          )}
          {evaluation.pathway_source_ids.length > 0 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>
              {evaluation.pathway_source_ids.map((sid) => (
                <button
                  type="button"
                  key={sid}
                  className="cite-chip"
                  style={{ background: 'rgba(255,255,255,0.12)', borderColor: 'rgba(255,255,255,0.28)', color: '#fff' }}
                  onClick={() => onInspectSource(sid)}
                >
                  <BookOpen size={11} /> {sid}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Dynamic Pathway Change Diff */}
        {latestDiff && latestDiff.changed && (
          <div className="sheet sheet-pad banner-diff">
            <div className="section-title" style={{ color: 'var(--accent-hover)' }}>
              <ArrowRight size={15} /> Live Pathway Change Impact Diff
            </div>
            <p className="row-sub" style={{ color: '#6b3409', marginTop: 4 }}>{latestDiff.summary}</p>
            {latestDiff.newly_required_docs.length > 0 && (
              <div style={{ marginTop: 8, fontSize: '0.78rem' }}>
                <strong style={{ color: 'var(--teal)' }}>+ Newly Required:</strong>{' '}
                {latestDiff.newly_required_docs.join(', ')}
              </div>
            )}
            {latestDiff.removed_docs.length > 0 && (
              <div style={{ marginTop: 4, fontSize: '0.78rem' }}>
                <strong style={{ color: 'var(--stone)' }}>− No Longer Required:</strong>{' '}
                {latestDiff.removed_docs.join(', ')}
              </div>
            )}
          </div>
        )}

        {/* Escalation Tickets */}
        {escalations.length > 0 && (
          <div className="sheet sheet-pad" style={{ borderColor: '#ebd295', background: '#fffcf2' }}>
            <div className="section-title" style={{ color: 'var(--ochre)' }}>
              <ShieldAlert size={15} /> Escalation Handoff Tickets ({escalations.length})
            </div>
            <div className="list-clean" style={{ marginTop: 6 }}>
              {escalations.map((t) => (
                <div key={t.ticket_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <span className="mono" style={{ fontSize: '0.74rem', color: 'var(--ochre)' }}>
                        [{t.ticket_id}]
                      </span>{' '}
                      {t.title}
                    </div>
                    <div className="row-sub">{t.summary}</div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginTop: 4 }}>
                      {t.cited_source_ids.map((sid) => (
                        <button type="button" key={sid} className="cite-chip" onClick={() => onInspectSource(sid)}>
                          {sid}
                        </button>
                      ))}
                    </div>
                  </div>
                  <span className="badge badge-unmet">{t.severity}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Document Evidence Upload + Quality Gate */}
        <div className="sheet sheet-pad">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
            <div className="section-title">
              <Upload size={15} /> Document & Photo Evidence Intake
            </div>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 10, alignItems: 'center' }}>
            <select
              className="ctrl-select"
              value={selectedDocType}
              onChange={(e) => setSelectedDocType(e.target.value)}
            >
              <option value="turnover_doc">Turnover / CA Summary</option>
              <option value="premises_proof">Premises Proof / Rent NOC</option>
              <option value="water_report">Water Testing Report</option>
              <option value="blueprint">Unit Blueprint / Layout</option>
              <option value="iec_certificate">DGFT IEC Certificate</option>
            </select>
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.txt"
              hidden
              onChange={(e) => {
                const file = e.target.files?.[0]
                if (file) onUploadFile(selectedDocType, file)
                e.target.value = ''
              }}
            />
            <button type="button" className="btn btn-sm" onClick={() => fileRef.current?.click()}>
              <FileText size={13} /> Upload File
            </button>
          </div>
          {isFssai && (
            <div className="fixture-grid">
              <button
                type="button"
                className="scenario-chip"
                onClick={() => onUploadFixture('turnover_doc', 'turnover_ca_summary_24_5L.pdf')}
              >
                CA ₹24.5L PDF (Conflict)
              </button>
              <button
                type="button"
                className="scenario-chip"
                onClick={() => onUploadFixture('premises_proof', 'premises_photo_blurry.png')}
              >
                Blurry Photo (Reject)
              </button>
              <button
                type="button"
                className="scenario-chip"
                onClick={() => onUploadFixture('premises_proof', 'premises_photo_dark.png')}
              >
                Dark Photo (Reject)
              </button>
              <button
                type="button"
                className="scenario-chip"
                onClick={() => onUploadFixture('premises_proof', 'rent_agreement_valid.pdf')}
              >
                Valid Rent PDF
              </button>
              <button
                type="button"
                className="scenario-chip"
                onClick={() => onUploadFixture('water_report', 'water_lab_report_fail.pdf')}
              >
                Failed Water Lab PDF
              </button>
              <button
                type="button"
                className="scenario-chip"
                onClick={() => onUploadFixture('blueprint', 'kitchen_layout_clear.png')}
              >
                Clear Blueprint PNG
              </button>
            </div>
          )}
          {evidence.length > 0 && (
            <div className="list-clean" style={{ marginTop: 10 }}>
              {evidence.map((ev) => (
                <div key={ev.evidence_id} className="list-row">
                  <div>
                    <div className="row-title">{ev.file_name}</div>
                    <div className="row-sub">
                      {ev.quality_metrics?.retake_reason ||
                        ev.quality_metrics?.ocr_note ||
                        `${ev.extracted_fields.length} field(s) linked`}
                    </div>
                  </div>
                  <span
                    className={`badge ${
                      ev.has_conflict
                        ? 'badge-conflicting'
                        : `badge-${ev.quality_status.toLowerCase()}`
                    }`}
                  >
                    {ev.has_conflict ? 'CONFLICT' : ev.quality_status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Requirements Classification Matrix */}
        <div className="sheet sheet-pad">
          <div className="section-title">Requirements Matrix (Deterministic Rules)</div>
          <div className="list-clean" style={{ marginTop: 6 }}>
            {evaluation.requirements.map((r) => (
              <div key={r.id} className="list-row">
                <div>
                  <div className="row-title">{r.title}</div>
                  <div className="row-sub">{r.explanation}</div>
                  <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', marginTop: 4 }}>
                    {r.source_ids.map((sid) => (
                      <button type="button" key={sid} className="cite-chip" onClick={() => onInspectSource(sid)}>
                        {sid}
                      </button>
                    ))}
                  </div>
                </div>
                <span className={`badge ${r.unmet ? 'badge-unmet' : `badge-${r.status.toLowerCase()}`}`}>
                  {r.unmet ? 'UNMET' : r.status}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Personalized Document Checklist */}
        <div className="sheet sheet-pad">
          <div className="section-title">Document Checklist</div>
          <div className="list-clean" style={{ marginTop: 6 }}>
            {evaluation.checklist.map((c) => (
              <div key={c.id} className="list-row">
                <div>
                  <div className="row-title">{c.title}</div>
                  <div className="row-sub">
                    Rule: <strong>{c.requirement_status}</strong>
                    {c.attached_files.length > 0 && ` · Attached: ${c.attached_files.join(', ')}`}
                  </div>
                </div>
                <span className={`badge badge-${c.evidence_status.toLowerCase()}`}>
                  {c.evidence_status.replace('_', ' ')}
                </span>
              </div>
            ))}
          </div>
        </div>
      </aside>
    </div>
  )
}

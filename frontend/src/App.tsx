import { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  BarChart2,
  BookOpen,
  FileCheck2,
  History,
  Mic,
  RefreshCw,
  X,
} from 'lucide-react'
import { api } from './api'
import { AuditTab } from './components/AuditTab'
import { DecisionPackTab } from './components/DecisionPackTab'
import { EvalEconomicsTab } from './components/EvalEconomicsTab'
import { VoiceJourneyTab } from './components/VoiceJourneyTab'
import type { EvalReport, PackSummary, SessionState, SourceClause } from './types'

type TabId = 'journey' | 'pack' | 'audit' | 'eval'

export function App() {
  const [packs, setPacks] = useState<PackSummary[]>([])
  const [activePackId, setActivePackId] = useState('fssai_msme_v1')
  const [language, setLanguage] = useState('hi-en')
  const [state, setState] = useState<SessionState | null>(null)
  const [evalReport, setEvalReport] = useState<EvalReport | null>(null)
  const [tab, setTab] = useState<TabId>('journey')
  const [loading, setLoading] = useState(false)
  const [drawerClause, setDrawerClause] = useState<SourceClause | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [speechRate, setSpeechRate] = useState(1)
  const toastTimerRef = useRef<number | null>(null)

  const notify = (msg: string) => {
    setToast(msg)
    if (toastTimerRef.current !== null) window.clearTimeout(toastTimerRef.current)
    toastTimerRef.current = window.setTimeout(() => {
      setToast(null)
      toastTimerRef.current = null
    }, 3400)
  }

  const startNewSession = async (packId = activePackId, lang = language) => {
    setLoading(true)
    try {
      const s = await api.createSession(packId, lang)
      setState(s)
      setActivePackId(packId)
      setLanguage(lang)
    } catch (e) {
      notify(`Failed to start session: ${String(e)}`)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    api.listPacks().then(setPacks).catch(() => {})
    api.getLatestEval().then(setEvalReport).catch(() => {})
    startNewSession('fssai_msme_v1', 'hi-en')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleSendTurn = async (text: string, sourceType = 'user_text') => {
    if (!state) return
    setLoading(true)
    try {
      const next = await api.sendTurn(state.session.session_id, text, language, sourceType)
      setState(next)
      if (next.pathway_diffs.length > state.pathway_diffs.length) {
        notify('Pathway changed! Review the Change Impact Diff panel.')
      }
    } catch (e) {
      notify(`Error: ${String(e)}`)
    } finally {
      setLoading(false)
    }
  }

  const handleConfirmFact = async (factKey: string, value?: unknown) => {
    if (!state) return
    setLoading(true)
    try {
      const next = await api.updateFact(state.session.session_id, factKey, value, true)
      setState(next)
      notify(`Confirmed ${factKey}`)
    } finally {
      setLoading(false)
    }
  }

  const handleResolveConflict = async (factKey: string, chosenValue: unknown) => {
    if (!state) return
    setLoading(true)
    try {
      const next = await api.resolveConflict(state.session.session_id, factKey, chosenValue)
      setState(next)
      notify('Conflict resolved — pathway recomputed!')
    } finally {
      setLoading(false)
    }
  }

  const handleUploadFile = async (docType: string, file: File) => {
    if (!state) return
    setLoading(true)
    try {
      const next = await api.uploadEvidence(state.session.session_id, docType, file)
      setState(next)
      const q = next.last_upload?.quality_status || 'DONE'
      notify(`Document check: ${q}${next.last_upload?.has_conflict ? ' — CONFLICT DETECTED' : ''}`)
    } catch (e) {
      notify(`Upload error: ${String(e)}`)
    } finally {
      setLoading(false)
    }
  }

  const handleUploadFixture = async (docType: string, fileName: string) => {
    if (!state) return
    setLoading(true)
    try {
      const next = await api.uploadFixture(state.session.session_id, docType, fileName)
      setState(next)
      const q = next.last_upload?.quality_status || 'DONE'
      notify(`Fixture ${fileName} → ${q}${next.last_upload?.has_conflict ? ' (CONFLICT)' : ''}`)
    } catch (e) {
      notify(`Fixture error: ${String(e)}`)
    } finally {
      setLoading(false)
    }
  }

  const handleTestAudioFixture = async (fileName: string, transcript: string) => {
    if (!state) return
    setLoading(true)
    try {
      const res = await api.sendVoiceFixture(state.session.session_id, fileName, transcript, language)
      setState(res.state)
      notify(`Audio Gate (${fileName}): ${res.asr.audio_quality.quality_status}`)
    } catch (e) {
      notify(`Audio test error: ${String(e)}`)
    } finally {
      setLoading(false)
    }
  }

  const inspectSource = (sourceId: string, fallback?: SourceClause) => {
    const clause = state?.pack.clauses[sourceId] || fallback || null
    setDrawerClause(clause)
  }

  const speakText = (text: string) => {
    if (!('speechSynthesis' in window)) {
      notify('Text-to-speech not supported in this browser.')
      return
    }
    window.speechSynthesis.cancel()
    const utter = new SpeechSynthesisUtterance(text)
    utter.lang = language === 'en' ? 'en-IN' : 'hi-IN'
    utter.rate = speechRate
    window.speechSynthesis.speak(utter)
  }

  return (
    <div>
      {/* Persistent Authority Boundary Strip */}
      <div className="boundary-strip" role="alert">
        <AlertTriangle size={14} />
        <span>
          {state?.pack.status_banner ||
            'SIMULATION & NAVIGATION ONLY — Not connected to any live government portal, not legal advice, not an official approval.'}
        </span>
      </div>

      {/* App Header */}
      <header className="app-header">
        <div className="header-inner">
          <div className="brand">
            <div className="brand-mark" aria-hidden="true">
              <Mic size={20} />
            </div>
            <div>
              <h1>VoiceSetu MSME Navigator</h1>
              <div className="brand-sub">EY Techathon 7.0 · Challenge III · Pack-Driven & Deterministic</div>
            </div>
          </div>

          <div className="header-controls">
            <select
              aria-label="Regulatory Pack"
              className="ctrl-select"
              value={activePackId}
              onChange={(e) => startNewSession(e.target.value, language)}
            >
              {packs.map((p) => (
                <option key={p.pack_id} value={p.pack_id}>
                  {p.pack_id} ({p.pathway_count} pathways)
                </option>
              ))}
            </select>

            <select
              aria-label="Language"
              className="ctrl-select"
              value={language}
              onChange={async (e) => {
                const nextLang = e.target.value
                setLanguage(nextLang)
                if (state) {
                  try {
                    const updated = await api.updateLanguage(state.session.session_id, nextLang)
                    setState(updated)
                  } catch (err) {
                    notify(`Language sync failed: ${String(err)}`)
                  }
                }
              }}
            >
              <option value="hi-en">Hinglish (HI+EN)</option>
              <option value="hi">हिन्दी (Hindi)</option>
              <option value="en">English (IN)</option>
            </select>

            <span className="provider-tag" title="Transparent active provider mode">
              {state?.provider_status.speech === 'sarvam_saaras_bulbul' ? 'SARVAM_LIVE' : 'LOCAL_ENGINE'}
            </span>

            <button
              type="button"
              id="new-session-btn"
              className="btn btn-sm"
              onClick={() => startNewSession(activePackId, language)}
            >
              <RefreshCw size={13} /> Reset
            </button>
          </div>
        </div>

        <nav className="tab-bar" aria-label="Workspace views">
          <button
            type="button"
            className={`tab-btn ${tab === 'journey' ? 'active' : ''}`}
            onClick={() => setTab('journey')}
          >
            <Mic size={15} /> Voice Journey
          </button>
          <button
            type="button"
            className={`tab-btn ${tab === 'pack' ? 'active' : ''}`}
            onClick={() => setTab('pack')}
          >
            <FileCheck2 size={15} /> Decision Pack
          </button>
          <button
            type="button"
            className={`tab-btn ${tab === 'audit' ? 'active' : ''}`}
            onClick={() => setTab('audit')}
          >
            <History size={15} /> Audit & Trace
            {state && <span className="tab-count">{state.events.length}</span>}
          </button>
          <button
            type="button"
            className={`tab-btn ${tab === 'eval' ? 'active' : ''}`}
            onClick={() => setTab('eval')}
          >
            <BarChart2 size={15} /> Eval & Economics
          </button>
        </nav>
      </header>

      <main className="shell">
        {!state ? (
          <div className="sheet sheet-pad" style={{ textAlign: 'center', padding: 48 }}>
            Initializing pack-driven rule engine…
          </div>
        ) : (
          <>
            {tab === 'journey' && (
              <VoiceJourneyTab
                state={state}
                language={language}
                loading={loading}
                onSendTurn={handleSendTurn}
                onConfirmFact={handleConfirmFact}
                onResolveConflict={handleResolveConflict}
                onUploadFile={handleUploadFile}
                onUploadFixture={handleUploadFixture}
                onTestAudioFixture={handleTestAudioFixture}
                onInspectSource={inspectSource}
                onSpeak={speakText}
                speechRate={speechRate}
                onSpeechRateChange={setSpeechRate}
              />
            )}
            {tab === 'pack' && <DecisionPackTab state={state} />}
            {tab === 'audit' && <AuditTab state={state} onInspectSource={inspectSource} />}
            {tab === 'eval' && <EvalEconomicsTab state={state} evalReport={evalReport} />}
          </>
        )}
      </main>

      {/* Official Source Citation Drawer */}
      {drawerClause && (
        <div className="drawer-backdrop" onClick={() => setDrawerClause(null)} role="dialog" aria-modal="true">
          <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 }}>
              <div>
                <div className="section-kicker" style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                  <BookOpen size={12} /> Verified Approved Pack Clause
                </div>
                <h3 style={{ fontSize: '1.1rem', fontWeight: 800, marginTop: 4 }}>{drawerClause.title}</h3>
              </div>
              <button type="button" className="btn btn-sm" onClick={() => setDrawerClause(null)}>
                <X size={15} />
              </button>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              <span className="provider-tag">{drawerClause.source_id}</span>
              <span className="provider-tag">SHA: {drawerClause.content_hash}</span>
            </div>
            <div className="row-sub">
              <strong>Source Document:</strong> {drawerClause.doc_title}
            </div>
            <div className="quote-box">{drawerClause.verbatim_text}</div>
            <div className="row-sub">
              Every requirement and explanation in VoiceSetu is deterministically checked against the active pack&apos;s approved clause IDs.
            </div>
          </div>
        </div>
      )}

      {toast && <div className="status-toast" role="status">{toast}</div>}
    </div>
  )
}

export default App

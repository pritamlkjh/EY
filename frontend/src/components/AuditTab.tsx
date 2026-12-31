import React, { useState } from 'react'
import { BookOpen, Download, Search } from 'lucide-react'
import { api } from '../api'
import type { SessionState, SourceClause } from '../types'

interface Props {
  state: SessionState
  onInspectSource: (sourceId: string, fallback?: SourceClause) => void
}

export const AuditTab: React.FC<Props> = ({ state, onInspectSource }) => {
  const [query, setQuery] = useState('')
  const [hits, setHits] = useState<SourceClause[] | null>(null)
  const [searchErr, setSearchErr] = useState<string | null>(null)

  const runSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim()) return
    setSearchErr(null)
    try {
      const res = await api.searchSources(state.session.session_id, query.trim())
      setHits(res)
    } catch (err) {
      setSearchErr(`Source search failed: ${String(err)}`)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Pack-Scoped Source Search */}
      <div className="sheet sheet-pad">
        <div className="sheet-header-row">
          <div className="section-title">
            <Search size={15} /> Pack-Scoped Official Source Retriever (BM25)
          </div>
          <a
            className="btn btn-sm"
            href={`/api/sessions/${state.session.session_id}/audit.jsonl`}
            target="_blank"
            rel="noreferrer"
          >
            <Download size={13} /> Export Audit JSONL (PII-Masked)
          </a>
        </div>
        <form onSubmit={runSearch} style={{ display: 'flex', gap: 8, marginTop: 10 }}>
          <input
            className="text-input"
            style={{ minHeight: 40 }}
            placeholder="Search approved pack clauses (e.g., 'water testing report', 'export IEC', 'Swiggy aggregator')…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="submit" className="btn btn-primary">Search</button>
        </form>
        {searchErr && <div className="error-inline" style={{ marginTop: 10 }}>{searchErr}</div>}
        {hits && (
          <div className="list-clean" style={{ marginTop: 10 }}>
            {hits.length === 0 ? (
              <div className="row-sub">No approved clauses matched that query.</div>
            ) : (
              hits.map((h) => (
                <div key={h.source_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <button type="button" className="cite-chip" onClick={() => onInspectSource(h.source_id, h)}>
                        <BookOpen size={11} /> {h.source_id}
                      </button>{' '}
                      {h.title}
                    </div>
                    <div className="row-sub">{h.verbatim_text.slice(0, 220)}…</div>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>

      <div className="two-col-even">
        {/* Rule Trace */}
        <div className="sheet sheet-pad">
          <div className="section-title" style={{ marginBottom: 8 }}>Deterministic Rule Evaluation Trace</div>
          <div style={{ overflowX: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Stage</th>
                  <th>Rule ID</th>
                  <th>Outcome</th>
                </tr>
              </thead>
              <tbody>
                {state.evaluation.rule_trace.map((rt, i) => (
                  <tr key={i}>
                    <td className="mono" style={{ fontSize: '0.75rem' }}>{String(rt.stage)}</td>
                    <td className="mono" style={{ fontSize: '0.75rem' }}>{String(rt.rule_id)}</td>
                    <td>
                      {(() => {
                        const raw = rt.status ? String(rt.status) : String(rt.result)
                        const low = raw.toLowerCase()
                        const cls = rt.unmet
                          ? 'badge-unmet'
                          : raw === 'APPLICABLE' || low === 'true'
                          ? 'badge-applicable'
                          : raw === 'INAPPLICABLE' || low === 'false' || low === 'null'
                          ? 'badge-inapplicable'
                          : 'badge-pending'
                        return (
                          <span className={`badge ${cls}`}>
                            {rt.status ? `${String(rt.status)}${rt.unmet ? ' (UNMET)' : ''}` : raw}
                          </span>
                        )
                      })()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Immutable Event Log */}
        <div className="sheet sheet-pad">
          <div className="section-title" style={{ marginBottom: 8 }}>
            Immutable Event-Sourced Log ({state.events.length} events)
          </div>
          <div style={{ maxHeight: 420, overflowY: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Turn</th>
                  <th>Event</th>
                  <th>Summary</th>
                </tr>
              </thead>
              <tbody>
                {[...state.events].reverse().map((ev) => (
                  <tr key={ev.event_id}>
                    <td className="mono" style={{ fontSize: '0.75rem' }}>#{ev.turn_id}</td>
                    <td className="mono" style={{ fontSize: '0.72rem', fontWeight: 600 }}>{ev.event_type}</td>
                    <td className="mono" style={{ fontSize: '0.7rem', color: 'var(--ink-muted)', wordBreak: 'break-word' }}>
                      {JSON.stringify(ev.payload).slice(0, 120)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}

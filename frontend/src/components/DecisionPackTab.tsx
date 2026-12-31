import React, { useEffect, useState } from 'react'
import { Download, FileCode2, FileDown, ShieldCheck } from 'lucide-react'
import { api } from '../api'
import type { SessionState } from '../types'

interface Props {
  state: SessionState
}

export const DecisionPackTab: React.FC<Props> = ({ state }) => {
  const [artifact, setArtifact] = useState<Record<string, unknown> | null>(null)
  const [loadErr, setLoadErr] = useState<string | null>(null)
  const sid = state.session.session_id

  useEffect(() => {
    setLoadErr(null)
    api
      .getArtifactJson(sid)
      .then(setArtifact)
      .catch((err) => {
        setArtifact(null)
        setLoadErr(`Could not load decision pack preview: ${String(err)}`)
      })
  }, [sid, state.events.length])

  const mockPkg = (artifact?.draft_mock_package || {}) as {
    draft_type?: string
    portal_target_reference?: string
    open_blockers?: string[]
    fields?: Record<string, { label: string; value: unknown; verification_status: string; evidence_count: number }>
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="sheet sheet-pad" style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
        <div>
          <div className="section-kicker">Decision-Ready Deliverable</div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 800, marginTop: 2 }}>
            Regulatory-Readiness Decision Pack & Mock Submission
          </h2>
          <p className="row-sub">
            SHA-256 hash-signed JSON + XML-safe watermarked PDF. Contains only verified facts — missing slots stay{' '}
            <code className="mono">[PENDING VERIFICATION]</code>.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <a className="btn btn-primary" href={`/api/sessions/${sid}/artifact.pdf`} target="_blank" rel="noreferrer">
            <FileDown size={16} /> Download PDF Pack
          </a>
          <a className="btn" href={`/api/sessions/${sid}/artifact.json`} target="_blank" rel="noreferrer">
            <Download size={16} /> Signed JSON
          </a>
          <a className="btn" href={`/api/sessions/${sid}/audit.jsonl`} target="_blank" rel="noreferrer">
            <Download size={16} /> Audit JSONL
          </a>
        </div>
      </div>
      {loadErr && <div className="error-inline">{loadErr}</div>}

      {artifact && (
        <>
          <div className="metrics-row">
            <div className="metric-card">
              <label>Determined Pathway</label>
              <div className="metric-num" style={{ fontSize: '1.1rem' }}>
                {state.evaluation.pathway_title || 'Pending'}
              </div>
              <div className="metric-note">{state.evaluation.pathway_state}</div>
            </div>
            <div className="metric-card">
              <label>Draft Type</label>
              <div className="metric-num" style={{ fontSize: '1.0rem' }}>
                {(mockPkg.draft_type || 'DRAFT').replaceAll('_', ' ')}
              </div>
              <div className="metric-note">{mockPkg.portal_target_reference}</div>
            </div>
            <div className="metric-card">
              <label>Audit Events Logged</label>
              <div className="metric-num">{state.events.length}</div>
              <div className="metric-note">Append-only immutable log</div>
            </div>
            <div className="metric-card">
              <label>SHA-256 Integrity Hash</label>
              <div className="mono" style={{ fontSize: '0.78rem', fontWeight: 600, marginTop: 8, wordBreak: 'break-all' }}>
                {String(artifact.sha256_integrity_hash || '').slice(0, 28)}…
              </div>
              <div className="metric-note" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                <ShieldCheck size={12} /> Tamper-evident snapshot
              </div>
            </div>
          </div>

          <div className="sheet sheet-pad">
            <div className="section-title" style={{ marginBottom: 10 }}>
              <FileCode2 size={15} /> Pre-Filled Draft Mock Government Submission (Zero Fabricated Values)
            </div>
            <div style={{ overflowX: 'auto' }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Form Field</th>
                    <th>Draft Value</th>
                    <th>Verification Status</th>
                    <th>Evidence Links</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(mockPkg.fields || {}).map(([k, f]) => (
                    <tr key={k}>
                      <td><strong>{f.label}</strong></td>
                      <td className="mono" style={{ fontSize: '0.8rem' }}>
                        {typeof f.value === 'number' && f.value >= 100000
                          ? `₹${f.value.toLocaleString('en-IN')}`
                          : String(f.value)}
                      </td>
                      <td>
                        <span className={`badge badge-${f.verification_status === 'CONFIRMED' ? 'ready' : f.verification_status === 'CONFLICTING' ? 'conflicting' : 'pending'}`}>
                          {f.verification_status}
                        </span>
                      </td>
                      <td className="mono">{f.evidence_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

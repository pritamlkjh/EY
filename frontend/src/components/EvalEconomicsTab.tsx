import React from 'react'
import { AlertCircle, BarChart3, IndianRupee } from 'lucide-react'
import type { EvalReport, SessionState } from '../types'

interface Props {
  state: SessionState
  evalReport: EvalReport | null
}

export const EvalEconomicsTab: React.FC<Props> = ({ state, evalReport }) => {
  const { telemetry } = state
  const ue = telemetry.unit_economics

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Live Session Telemetry */}
      <div className="metrics-row">
        <div className="metric-card">
          <label>Session Latency (p50 / p95)</label>
          <div className="metric-num">
            {telemetry.p50_ms}ms <span style={{ fontSize: '0.9rem', color: 'var(--ink-muted)' }}>/ {telemetry.p95_ms}ms</span>
          </div>
          <div className="metric-note">{telemetry.turns} measured turn(s)</div>
        </div>
        <div className="metric-card">
          <label>Projected Hybrid Cost / Journey</label>
          <div className="metric-num">₹{ue.hybrid_per_journey.total_inr}</div>
          <div className="metric-note">{ue.savings_vs_baseline_pct}% cheaper than all-LLM baseline</div>
        </div>
        {evalReport?.available && (
          <>
            <div className="metric-card">
              <label>Eval Pass Rate ({evalReport.total_scenarios} Scenarios)</label>
              <div className="metric-num">{evalReport.ours_overall_pct}%</div>
              <div className="metric-note">vs {evalReport.baseline_overall_pct}% naive RAG baseline</div>
            </div>
            <div className="metric-card">
              <label>Unseen Reality Test (5% Rubric)</label>
              <div className="metric-num">{evalReport.unseen_reality_test_pct}%</div>
              <div className="metric-note">Fabricated citations: {evalReport.fabricated_citation_rate_pct}%</div>
            </div>
          </>
        )}
      </div>

      {evalReport?.available && (
        <div className="two-col-even">
          <div className="sheet sheet-pad">
            <div className="section-title" style={{ marginBottom: 12 }}>
              <BarChart3 size={15} /> Baseline vs Our Neuro-Symbolic Architecture
            </div>
            <div className="compare-bar-wrap">
              <div className="compare-bar-label">
                <span>Naive Stateless RAG Baseline</span>
                <span>{evalReport.baseline_overall_pct}%</span>
              </div>
              <div className="compare-bar-bg">
                <div className="compare-bar-fg" style={{ width: `${evalReport.baseline_overall_pct}%`, background: '#94a3b8' }} />
              </div>
            </div>
            <div className="compare-bar-wrap">
              <div className="compare-bar-label">
                <span>Our System — Overall ({evalReport.total_scenarios} scenarios)</span>
                <span>{evalReport.ours_overall_pct}%</span>
              </div>
              <div className="compare-bar-bg">
                <div className="compare-bar-fg" style={{ width: `${evalReport.ours_overall_pct}%`, background: 'var(--teal)' }} />
              </div>
            </div>
            <div className="compare-bar-wrap">
              <div className="compare-bar-label">
                <span>Guardrail Refusal / Escalation</span>
                <span>{evalReport.guardrail_precision_recall_pct}%</span>
              </div>
              <div className="compare-bar-bg">
                <div className="compare-bar-fg" style={{ width: `${evalReport.guardrail_precision_recall_pct}%`, background: 'var(--accent)' }} />
              </div>
            </div>
            <div className="compare-bar-wrap">
              <div className="compare-bar-label">
                <span>Held-Out Unseen Reality Test</span>
                <span>{evalReport.unseen_reality_test_pct}%</span>
              </div>
              <div className="compare-bar-bg">
                <div className="compare-bar-fg" style={{ width: `${evalReport.unseen_reality_test_pct}%`, background: '#1d4ed8' }} />
              </div>
            </div>
            <div className="compare-bar-wrap">
              <div className="compare-bar-label">
                <span>Citation Coverage (Verified Sources)</span>
                <span>{evalReport.citation_coverage_pct}%</span>
              </div>
              <div className="compare-bar-bg">
                <div className="compare-bar-fg" style={{ width: `${evalReport.citation_coverage_pct}%`, background: 'var(--teal)' }} />
              </div>
            </div>
          </div>

          <div className="sheet sheet-pad">
            <div className="section-title" style={{ marginBottom: 10 }}>
              <IndianRupee size={15} /> Unit-Economics Scaling (INR / Month)
            </div>
            <p className="row-sub" style={{ marginBottom: 8 }}>{ue.disclaimer}</p>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Journeys / Mo</th>
                  <th>Hybrid Cloud</th>
                  <th>All-LLM Baseline</th>
                  <th>Local Infra Only</th>
                </tr>
              </thead>
              <tbody>
                {ue.scaling_table.map((row) => (
                  <tr key={row.journeys}>
                    <td className="mono"><strong>{row.journeys.toLocaleString('en-IN')}</strong></td>
                    <td className="mono" style={{ color: 'var(--teal)', fontWeight: 700 }}>
                      ₹{row.hybrid_inr.toLocaleString('en-IN')}
                    </td>
                    <td className="mono">₹{row.baseline_inr.toLocaleString('en-IN')}</td>
                    <td className="mono">₹{row.local_infra_only_inr.toLocaleString('en-IN')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ marginTop: 12, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {Object.entries(ue.hybrid_per_journey.breakdown_inr).map(([k, v]) => (
                <span key={k} className="provider-tag">
                  {k.replaceAll('_', ' ')}: ₹{v}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      {evalReport?.available && (
        <div className="two-col-even">
          <div className="sheet sheet-pad">
            <div className="section-title" style={{ marginBottom: 8 }}>Audio & Vision Quality Gate Benchmarks</div>
            <table className="data-table">
              <thead>
                <tr><th>Fixture File</th><th>Detected Status</th></tr>
              </thead>
              <tbody>
                {Object.entries(evalReport.audio_quality_gate_results).map(([k, v]) => (
                  <tr key={k}>
                    <td className="mono" style={{ fontSize: '0.76rem' }}>{k}</td>
                    <td><span className={`badge badge-${v.toLowerCase()}`}>{v}</span></td>
                  </tr>
                ))}
                {Object.entries(evalReport.image_quality_gate_results).map(([k, v]) => (
                  <tr key={k}>
                    <td className="mono" style={{ fontSize: '0.76rem' }}>{k}</td>
                    <td><span className={`badge badge-${v === 'READABLE' ? 'ready' : v.toLowerCase()}`}>{v}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="sheet sheet-pad">
            <div className="section-title" style={{ color: 'var(--crimson)', marginBottom: 8 }}>
              <AlertCircle size={15} /> Honest Failure Disclosure & Limitations
            </div>
            <div className="list-clean">
              {evalReport.known_disclosed_failures.map((f) => (
                <div key={f.case_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <span className="mono" style={{ fontSize: '0.74rem', color: 'var(--crimson)' }}>{f.case_id}</span>{' '}
                      {f.category}
                    </div>
                    <div className="row-sub"><strong>Cause:</strong> {f.root_cause}</div>
                    <div className="row-sub" style={{ color: 'var(--teal)' }}><strong>Mitigation:</strong> {f.mitigation}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

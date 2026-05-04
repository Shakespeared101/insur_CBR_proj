import React, { useState } from 'react'

function Step({ num, title, children, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="card" style={{ marginBottom: 0 }}>
      <div className="step-header" onClick={() => setOpen(o => !o)}>
        <div className="step-num">{num}</div>
        <div className="step-title">{title}</div>
        <span className={`chevron ${open ? 'open' : ''}`}>▼</span>
      </div>
      {open && <div className="step-body">{children}</div>}
    </div>
  )
}

function KV({ label, value }) {
  return (
    <div style={{ display: 'flex', gap: 8, marginBottom: 4 }}>
      <span className="text-muted" style={{ minWidth: 160, fontSize: '0.82rem' }}>{label}</span>
      <span style={{ fontWeight: 600, fontSize: '0.82rem' }}>{String(value ?? '—')}</span>
    </div>
  )
}

export default function ExplanationPanel({ result }) {
  const ml  = result?.ml_stage
  const cbr = result?.cbr_stage
  const hyb = result?.hybrid_stage

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <div className="card-title" style={{ marginBottom: 0 }}>Step-by-Step Decision Trace</div>

      {/* ── ML Stage ── */}
      <Step num="ML" title="Machine Learning Stage" defaultOpen>
        <KV label="LR Decision" value={`${ml?.lr?.decision} (p=${ml?.lr?.probability})`} />
        <KV label="RF Decision" value={`${ml?.rf?.decision} (p=${ml?.rf?.probability})`} />
        <KV label="Ensemble Decision" value={`${ml?.ensemble?.decision} (p=${ml?.ensemble?.probability})`} />
        <KV label="Ensemble Confidence" value={`${ml?.ensemble?.confidence_label} (${Math.round((ml?.ensemble?.confidence ?? 0) * 100)}%)`} />
        <KV label="CBR Triggered?" value={ml?.is_confident ? 'No (ML confident)' : 'Yes (ML uncertain)'} />
      </Step>

      {/* ── Retrieve ── */}
      {cbr && (
        <Step num="1" title="Retrieve — Find Similar Cases">
          <KV label="Cases Searched" value={cbr.retrieve_stage?.total_cases_searched?.toLocaleString()} />
          <KV label="Cases Retrieved (K)" value={cbr.retrieve_stage?.k} />
          <KV label="Top Match Similarity" value={
            cbr.retrieve_stage?.retrieved_cases?.[0]
              ? `${Math.round(cbr.retrieve_stage.retrieved_cases[0].similarity * 100)}%`
              : '—'
          } />
        </Step>
      )}

      {/* ── Reuse ── */}
      {cbr && (
        <Step num="2" title="Reuse — Weighted Voting">
          <KV label="Vote Summary" value={cbr.reuse_stage?.vote_summary} />
          <KV label="Risk Score" value={`${Math.round((cbr.reuse_stage?.risk_score ?? 0) * 100)}%`} />
          <KV label="Initial Decision" value={cbr.reuse_stage?.decision} />
          {cbr.reuse_stage?.vote_detail?.length > 0 && (
            <div style={{ marginTop: 10 }}>
              <table>
                <thead>
                  <tr>
                    <th>Case ID</th>
                    <th>Decision</th>
                    <th>Similarity</th>
                    <th>Vote Weight</th>
                  </tr>
                </thead>
                <tbody>
                  {cbr.reuse_stage.vote_detail.map(v => (
                    <tr key={v.case_id}>
                      <td style={{ fontSize: '0.78rem' }}>{v.case_id}</td>
                      <td>
                        <span className={`badge badge-${v.decision === 'DECLINE' ? 'decline' : 'approve'}`}>
                          {v.decision}
                        </span>
                      </td>
                      <td>{Math.round(v.similarity * 100)}%</td>
                      <td>{v.vote_weight}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Step>
      )}

      {/* ── Revise ── */}
      {cbr && (
        <Step num="3" title="Revise — Rule-Based Adaptation">
          <KV label="Summary" value={cbr.revise_stage?.summary} />
          <KV label="Revised Decision" value={cbr.revise_stage?.revised_decision} />
          <KV label="Revised Risk" value={`${Math.round((cbr.revise_stage?.revised_risk ?? 0) * 100)}%`} />
          <KV label="Forced Override?" value={cbr.revise_stage?.forced ? 'Yes' : 'No'} />

          {cbr.revise_stage?.rules_fired?.length > 0 ? (
            <div style={{ marginTop: 10 }}>
              <div style={{ fontWeight: 700, fontSize: '0.8rem', color: '#6b7280', marginBottom: 6 }}>
                RULES FIRED
              </div>
              {cbr.revise_stage.rules_fired.map(r => (
                <div key={r.rule_id} style={{
                  background: '#fef9c3', border: '1px solid #fde68a',
                  borderRadius: 6, padding: '0.6rem 0.75rem', marginBottom: 6,
                }}>
                  <div style={{ fontWeight: 700, fontSize: '0.82rem' }}>
                    {r.rule_id}: {r.name}
                  </div>
                  <div style={{ fontSize: '0.8rem', color: '#374151', marginTop: 2 }}>
                    {r.explanation}
                  </div>
                  <div style={{ fontSize: '0.78rem', color: '#b45309', marginTop: 4 }}>
                    Effect: {r.effect}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-muted" style={{ fontSize: '0.82rem', marginTop: 8 }}>
              No rules fired.
            </p>
          )}
        </Step>
      )}

      {/* ── Hybrid ── */}
      <Step num="H" title={hyb?.method_used === 'CBR_FORCED' ? 'Hybrid — CBR Rule Override (FORCED)' : 'Hybrid Fusion — Final Decision'}>
        <KV label="Method" value={hyb?.method_used} />
        <KV label="Gating Triggered?" value={hyb?.gating_triggered ? 'Yes' : 'No'} />
        <KV label="ML Weight" value={`${Math.round((hyb?.ml_weight ?? 0) * 100)}%`} />
        <KV label="CBR Weight" value={`${Math.round((hyb?.cbr_weight ?? 0) * 100)}%`} />
        <KV label="ML Probability" value={hyb?.fusion_detail?.ml_probability} />
        <KV label="CBR Risk" value={hyb?.fusion_detail?.cbr_risk ?? 'N/A'} />
        <KV label="Final Risk" value={`${Math.round((hyb?.final_risk ?? 0) * 100)}%`} />
        <KV label="Final Confidence" value={`${Math.round((hyb?.final_confidence ?? 0) * 100)}%`} />
        <div style={{ marginTop: 10, padding: '0.6rem 0.75rem',
          background: '#eff6ff', borderRadius: 6, fontSize: '0.82rem', color: '#1e40af' }}>
          {hyb?.reasoning}
        </div>
      </Step>
    </div>
  )
}

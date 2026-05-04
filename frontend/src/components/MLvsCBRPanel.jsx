import React from 'react'

function RiskBar({ value, label }) {
  const pct = Math.round(value * 100)
  const color = value >= 0.5 ? '#dc2626' : '#16a34a'
  return (
    <div className="risk-bar-wrap">
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
        <span className="text-muted" style={{ fontSize: '0.8rem' }}>{label}</span>
        <span style={{ fontSize: '0.85rem', fontWeight: 700, color }}>{pct}%</span>
      </div>
      <div className="risk-bar-track">
        <div className="risk-bar-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
    </div>
  )
}

function ModelCard({ title, data }) {
  if (!data) return null
  const dec = data.decision || data.revised_decision
  const isDecline = dec === 'DECLINE'
  const prob = data.probability ?? data.risk_score ?? data.revised_risk
  const conf = data.confidence
  const confLabel = data.confidence_label

  return (
    <div style={{
      border: `2px solid ${isDecline ? '#fecaca' : '#bbf7d0'}`,
      borderRadius: 8, padding: '1rem', flex: 1, minWidth: 180,
    }}>
      <div style={{ fontWeight: 700, marginBottom: 8, fontSize: '0.85rem', color: '#6b7280' }}>
        {title}
      </div>
      <div style={{ marginBottom: 8 }}>
        <span className={`badge badge-${isDecline ? 'decline' : 'approve'}`}>{dec}</span>
        {confLabel && (
          <span className={`badge badge-${confLabel?.toLowerCase()}`}
            style={{ marginLeft: 6 }}>
            {confLabel} confidence
          </span>
        )}
      </div>
      {prob != null && <RiskBar value={prob} label="Risk Score" />}
      {conf != null && prob == null && <RiskBar value={conf} label="Confidence" />}
    </div>
  )
}

export default function MLvsCBRPanel({ result }) {
  const ml  = result?.ml_stage
  const cbr = result?.cbr_stage
  const hyb = result?.hybrid_stage

  return (
    <div className="card">
      <div className="card-title">ML vs CBR Comparison</div>

      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
        <ModelCard title="Logistic Regression" data={ml?.lr} />
        <ModelCard title="Random Forest" data={ml?.rf} />
        <ModelCard title="ML Ensemble" data={ml?.ensemble} />
        {cbr && (
          <ModelCard
            title="CBR (after Revise)"
            data={{
              decision: cbr.revise_stage?.revised_decision,
              risk_score: cbr.revise_stage?.revised_risk,
              confidence: null,
            }}
          />
        )}
      </div>

      {hyb && (
        <div style={{ marginTop: '1.25rem', padding: '0.75rem',
          background: hyb.method_used === 'CBR_FORCED' ? '#fef2f2' : '#f8fafc',
          borderRadius: 8,
          border: `1px solid ${hyb.method_used === 'CBR_FORCED' ? '#fecaca' : '#e0e4ea'}` }}>
          <div style={{ fontWeight: 700, marginBottom: 6, fontSize: '0.85rem',
            color: hyb.method_used === 'CBR_FORCED' ? '#dc2626' : undefined }}>
            {hyb.method_used === 'CBR_FORCED' ? 'CBR Hard Override — Rule Forced DECLINE' : 'Hybrid Fusion'}
          </div>
          <div style={{ fontSize: '0.85rem', color: '#4b5563', marginBottom: 8 }}>
            {hyb.reasoning}
          </div>
          <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap' }}>
            <span className="text-muted" style={{ fontSize: '0.8rem' }}>
              Method: <strong>{hyb.method_used}</strong>
            </span>
            <span className="text-muted" style={{ fontSize: '0.8rem' }}>
              ML weight: <strong>{Math.round(hyb.ml_weight * 100)}%</strong>
            </span>
            <span className="text-muted" style={{ fontSize: '0.8rem' }}>
              CBR weight: <strong>{Math.round(hyb.cbr_weight * 100)}%</strong>
            </span>
            <span className="text-muted" style={{ fontSize: '0.8rem' }}>
              Gating triggered: <strong>{hyb.gating_triggered ? 'Yes' : 'No'}</strong>
            </span>
          </div>
        </div>
      )}
    </div>
  )
}

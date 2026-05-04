import React from 'react'
import { useNavigate } from 'react-router-dom'
import MLvsCBRPanel from './MLvsCBRPanel'
import SimilarCasesPanel from './SimilarCasesPanel'
import ExplanationPanel from './ExplanationPanel'

function RiskGauge({ risk }) {
  const pct = Math.round(risk * 100)
  const color = risk >= 0.7 ? '#dc2626' : risk >= 0.5 ? '#d97706' : '#16a34a'
  return (
    <div style={{ marginBottom: '1rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
        <span className="text-muted" style={{ fontSize: '0.85rem' }}>Risk Score</span>
        <span style={{ fontWeight: 800, fontSize: '1.1rem', color }}>{pct}%</span>
      </div>
      <div className="risk-bar-track" style={{ height: 14 }}>
        <div className="risk-bar-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 4 }}>
        <span className="text-muted" style={{ fontSize: '0.72rem' }}>Low Risk</span>
        <span className="text-muted" style={{ fontSize: '0.72rem' }}>High Risk</span>
      </div>
    </div>
  )
}

export default function DecisionPage({ result }) {
  const navigate = useNavigate()
  const isDecline = result?.final_decision === 'DECLINE'
  const conf = Math.round((result?.final_confidence ?? 0) * 100)

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '1.5rem' }}>
        <h1 className="page-title" style={{ margin: 0 }}>Decision Result</h1>
        <button className="btn btn-ghost" onClick={() => navigate('/')}>
          ← New Claim
        </button>
      </div>

      {/* ── Summary Hero Card ── */}
      <div className="card" style={{
        borderLeft: `6px solid ${isDecline ? '#dc2626' : '#16a34a'}`,
        marginBottom: '1.25rem',
      }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '2rem', flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: 200 }}>
            <div className="card-title">Final Underwriting Decision</div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 12 }}>
              <span style={{
                fontSize: '2rem', fontWeight: 800,
                color: isDecline ? '#dc2626' : '#16a34a',
              }}>
                {result?.final_decision}
              </span>
              <span className={`badge badge-${isDecline ? 'decline' : 'approve'}`}
                style={{ fontSize: '0.85rem', padding: '4px 14px' }}>
                {conf}% confidence
              </span>
            </div>
            <RiskGauge risk={result?.final_risk ?? 0} />
          </div>

          <div style={{ flex: 1, minWidth: 200 }}>
            <div className="card-title">Method Used</div>
            <div style={{ fontWeight: 700, marginBottom: 8 }}>
              <span className={`tag${result?.method_used === 'CBR_FORCED' ? '' : ''}`}
                style={result?.method_used === 'CBR_FORCED'
                  ? { background: '#fee2e2', color: '#dc2626' } : {}}>
                {result?.method_used}
              </span>
            </div>
            <p style={{ fontSize: '0.85rem', color: '#374151', lineHeight: 1.6 }}>
              {result?.reasoning}
            </p>
            <div style={{ marginTop: 10 }}>
              <span className="text-muted" style={{ fontSize: '0.78rem' }}>
                Prediction ID: <code>{result?.prediction_id}</code>
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* ── Three-column layout on wide screens ── */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.25rem' }}>
        {/* Left column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <MLvsCBRPanel result={result} />
          <SimilarCasesPanel result={result} />
        </div>

        {/* Right column — step trace */}
        <div>
          <ExplanationPanel result={result} />
        </div>
      </div>
    </div>
  )
}

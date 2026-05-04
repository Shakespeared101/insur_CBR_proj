import React, { useState } from 'react'

function FeatureBreakdown({ breakdown }) {
  if (!breakdown) return null
  const entries = Object.entries(breakdown).sort(
    ([, a], [, b]) => (b.contribution ?? 0) - (a.contribution ?? 0)
  )
  return (
    <table style={{ marginTop: 8 }}>
      <thead>
        <tr>
          <th>Feature</th>
          <th>Query</th>
          <th>Case</th>
          <th>Similarity</th>
          <th>Contribution</th>
        </tr>
      </thead>
      <tbody>
        {entries.map(([feat, info]) => (
          <tr key={feat}>
            <td style={{ fontWeight: 600, fontSize: '0.8rem' }}>{feat}</td>
            <td className="text-muted">{String(info.query_value ?? '—')}</td>
            <td className="text-muted">{String(info.case_value ?? '—')}</td>
            <td>
              <div style={{ width: 60, display: 'inline-block' }}>
                <div style={{
                  height: 6, borderRadius: 999,
                  background: `hsl(${Math.round((info.raw_similarity ?? 0) * 120)}, 70%, 50%)`,
                  width: `${Math.round((info.raw_similarity ?? 0) * 100)}%`,
                  minWidth: 4,
                }} />
              </div>
              <span style={{ marginLeft: 6, fontSize: '0.78rem' }}>
                {Math.round((info.raw_similarity ?? 0) * 100)}%
              </span>
            </td>
            <td style={{ fontSize: '0.78rem', color: '#2563eb', fontWeight: 600 }}>
              +{(info.contribution ?? 0).toFixed(3)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function CaseRow({ item, rank }) {
  const [open, setOpen] = useState(false)
  const isDecline = item.decision === 'DECLINE'
  const sim = Math.round(item.similarity * 100)

  return (
    <div style={{
      border: '1px solid #e0e4ea', borderRadius: 8,
      marginBottom: 10, overflow: 'hidden',
    }}>
      <div
        onClick={() => setOpen(o => !o)}
        style={{
          display: 'flex', alignItems: 'center', gap: 12,
          padding: '0.75rem 1rem', cursor: 'pointer',
          background: open ? '#f8fafc' : '#fff',
        }}
      >
        <div style={{
          width: 28, height: 28, borderRadius: '50%',
          background: '#e0e7ff', color: '#2563eb',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontWeight: 700, fontSize: '0.8rem', flexShrink: 0,
        }}>{rank}</div>

        <div style={{ flex: 1 }}>
          <span style={{ fontWeight: 600, fontSize: '0.85rem' }}>{item.case_id}</span>
          <div className="text-muted" style={{ fontSize: '0.78rem', marginTop: 2 }}>
            {item.key_features?.incident_type} · {item.key_features?.incident_severity} ·
            ${Number(item.key_features?.total_claim_amount ?? 0).toLocaleString()}
          </div>
        </div>

        <span className={`badge badge-${isDecline ? 'decline' : 'approve'}`}>
          {item.decision}
        </span>
        <span className="sim-chip">{sim}% similar</span>
        <span style={{ color: '#9ca3af', fontSize: '0.8rem' }}>{open ? '▲' : '▼'}</span>
      </div>

      {open && (
        <div style={{ padding: '0.75rem 1rem', borderTop: '1px solid #e0e4ea' }}>
          {item.why_similar?.length > 0 && (
            <div style={{ marginBottom: 12 }}>
              <div style={{ fontWeight: 700, fontSize: '0.8rem', color: '#6b7280', marginBottom: 6 }}>
                WHY SIMILAR
              </div>
              {item.why_similar.map((b, i) => (
                <div key={i} style={{ fontSize: '0.82rem', color: '#374151', marginBottom: 3 }}>
                  {b}
                </div>
              ))}
            </div>
          )}
          <div style={{ fontWeight: 700, fontSize: '0.8rem', color: '#6b7280', marginBottom: 4 }}>
            FEATURE BREAKDOWN
          </div>
          <FeatureBreakdown breakdown={item.feature_breakdown} />
        </div>
      )}
    </div>
  )
}

export default function SimilarCasesPanel({ result }) {
  const cases = result?.cbr_stage?.retrieve_stage?.retrieved_cases
  if (!cases || cases.length === 0) {
    return (
      <div className="card">
        <div className="card-title">Similar Cases (Retrieve)</div>
        <p className="text-muted">No similar cases found or CBR not invoked.</p>
      </div>
    )
  }

  const k = result?.cbr_stage?.retrieve_stage?.k
  const total = result?.cbr_stage?.retrieve_stage?.total_cases_searched

  return (
    <div className="card">
      <div className="card-title">Similar Cases (Retrieve)</div>
      <p className="text-muted" style={{ marginBottom: '1rem' }}>
        Top {k} of {total?.toLocaleString()} cases searched — click a case to expand its feature breakdown.
      </p>
      {cases.map(item => (
        <CaseRow key={item.case_id} item={item} rank={item.rank} />
      ))}
    </div>
  )
}

import React, { useEffect, useState } from 'react'
import { listCases } from '../services/api'

const PAGE_SIZE = 20

export default function CaseBasePage() {
  const [data, setData]         = useState(null)
  const [offset, setOffset]     = useState(0)
  const [source, setSource]     = useState('')
  const [loading, setLoading]   = useState(false)
  const [error, setError]       = useState(null)

  async function load(off = 0, src = source) {
    setLoading(true)
    setError(null)
    try {
      const result = await listCases({ limit: PAGE_SIZE, offset: off, source: src || null })
      setData(result)
      setOffset(off)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load(0, source) }, [])   // eslint-disable-line

  function handleSourceChange(e) {
    const val = e.target.value
    setSource(val)
    load(0, val)
  }

  const total   = data?.total ?? 0
  const page    = Math.floor(offset / PAGE_SIZE) + 1
  const maxPage = Math.ceil(total / PAGE_SIZE)

  return (
    <div>
      <h1 className="page-title">Case Base</h1>

      <div className="card">
        <div style={{ display: 'flex', gap: '1rem', alignItems: 'center', marginBottom: '1rem' }}>
          <select value={source} onChange={handleSourceChange}
            style={{ padding: '0.4rem 0.7rem', borderRadius: 6,
              border: '1px solid #e0e4ea', fontSize: '0.85rem' }}>
            <option value="">All Sources</option>
            <option value="historical">Historical</option>
            <option value="retained">Retained</option>
          </select>
          <span className="text-muted" style={{ fontSize: '0.85rem' }}>
            {total.toLocaleString()} cases total
          </span>
          <button className="btn btn-ghost" style={{ marginLeft: 'auto' }}
            onClick={() => load(offset, source)}>
            Refresh
          </button>
        </div>

        {error && <div className="error-msg">{error}</div>}

        {loading && <div className="spinner" />}

        {!loading && data?.cases && (
          <>
            <table>
              <thead>
                <tr>
                  <th>Case ID</th>
                  <th>Source</th>
                  <th>Decision</th>
                  <th>Fraud</th>
                  <th>Severity</th>
                  <th>Incident Type</th>
                  <th>Claim ($)</th>
                  <th>Witnesses</th>
                  <th>Confidence</th>
                </tr>
              </thead>
              <tbody>
                {data.cases.map(c => {
                  const isDecline = c.decision === 'DECLINE'
                  return (
                    <tr key={c.id}>
                      <td style={{ fontFamily: 'monospace', fontSize: '0.78rem' }}>{c.id}</td>
                      <td><span className="tag">{c.source}</span></td>
                      <td>
                        <span className={`badge badge-${isDecline ? 'decline' : 'approve'}`}>
                          {c.decision}
                        </span>
                      </td>
                      <td style={{
                        color: c.summary?.fraud_reported === 'Y' ? '#dc2626' : '#16a34a',
                        fontWeight: 600, fontSize: '0.82rem',
                      }}>
                        {c.summary?.fraud_reported}
                      </td>
                      <td style={{ fontSize: '0.82rem' }}>{c.summary?.incident_severity}</td>
                      <td style={{ fontSize: '0.82rem' }}>{c.summary?.incident_type}</td>
                      <td style={{ fontSize: '0.82rem' }}>
                        ${Number(c.summary?.total_claim_amount ?? 0).toLocaleString()}
                      </td>
                      <td style={{ fontSize: '0.82rem', textAlign: 'center' }}>
                        {c.summary?.witnesses}
                      </td>
                      <td style={{ fontSize: '0.82rem' }}>
                        {c.confidence != null ? `${Math.round(c.confidence * 100)}%` : '—'}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>

            {/* Pagination */}
            <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center',
              marginTop: '1rem', justifyContent: 'flex-end' }}>
              <button className="btn btn-ghost"
                disabled={offset === 0}
                onClick={() => load(offset - PAGE_SIZE)}>
                ← Prev
              </button>
              <span className="text-muted" style={{ fontSize: '0.85rem' }}>
                Page {page} of {maxPage}
              </span>
              <button className="btn btn-ghost"
                disabled={offset + PAGE_SIZE >= total}
                onClick={() => load(offset + PAGE_SIZE)}>
                Next →
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

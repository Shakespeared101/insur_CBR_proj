import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { submitClaim } from '../services/api'

const INCIDENT_TYPES = [
  'Single Vehicle Collision',
  'Multi-vehicle Collision',
  'Vehicle Theft',
  'Parked Car',
]
const SEVERITY_LEVELS = ['Trivial Damage', 'Minor Damage', 'Major Damage', 'Total Loss']
const INCIDENT_TYPES_FULL = INCIDENT_TYPES

const DEFAULTS = {
  fraud_reported: 'N',
  incident_severity: 'Minor Damage',
  incident_type: 'Single Vehicle Collision',
  total_claim_amount: 30000,
  policy_deductable: 1000,
  months_as_customer: 120,
  age: 40,
  witnesses: 1,
  bodily_injuries: 0,
  number_of_vehicles_involved: 1,
  property_damage: 'NO',
  police_report_available: 'NO',
  authorities_contacted: 'Police',
  insured_sex: 'MALE',
  insured_education_level: 'College',
  insured_occupation: 'other-service',
  auto_make: 'Toyota',
  auto_year: 2018,
  injury_claim: 0,
  vehicle_claim: 0,
  policy_annual_premium: 1200,
  insured_relationship: 'own-child',
  policy_state: 'OH',
  policy_csl: '250/500',
  umbrella_limit: 0,
  property_claim: 0,
  incident_hour_of_the_day: 12,
  collision_type: 'Side Collision',
}

export default function InputForm({ onResult }) {
  const [form, setForm] = useState(DEFAULTS)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const navigate = useNavigate()

  function set(field, value) {
    setForm(prev => ({ ...prev, [field]: value }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      // Cast numeric fields
      const payload = {
        ...form,
        total_claim_amount: Number(form.total_claim_amount),
        policy_deductable: Number(form.policy_deductable),
        months_as_customer: Number(form.months_as_customer),
        age: Number(form.age),
        witnesses: Number(form.witnesses),
        bodily_injuries: Number(form.bodily_injuries),
        number_of_vehicles_involved: Number(form.number_of_vehicles_involved),
        auto_year: Number(form.auto_year),
        injury_claim: Number(form.injury_claim),
        vehicle_claim: Number(form.vehicle_claim),
        policy_annual_premium: Number(form.policy_annual_premium),
        umbrella_limit: Number(form.umbrella_limit),
        property_claim: Number(form.property_claim),
        incident_hour_of_the_day: Number(form.incident_hour_of_the_day),
      }
      const result = await submitClaim(payload)
      onResult(result)
      navigate('/decision')
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Server error')
    } finally {
      setLoading(false)
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <h1 className="page-title">New Insurance Claim</h1>

      {error && <div className="error-msg" style={{ marginBottom: '1rem' }}>{error}</div>}

      {/* ── Primary risk features ── */}
      <div className="card">
        <div className="card-title">Core Risk Features</div>
        <div className="form-grid">
          <div className="form-group">
            <label>Fraud Reported</label>
            <select value={form.fraud_reported} onChange={e => set('fraud_reported', e.target.value)}>
              <option value="N">No (N)</option>
              <option value="Y">Yes (Y)</option>
            </select>
          </div>

          <div className="form-group">
            <label>Incident Severity</label>
            <select value={form.incident_severity} onChange={e => set('incident_severity', e.target.value)}>
              {SEVERITY_LEVELS.map(s => <option key={s}>{s}</option>)}
            </select>
          </div>

          <div className="form-group">
            <label>Incident Type</label>
            <select value={form.incident_type} onChange={e => set('incident_type', e.target.value)}>
              {INCIDENT_TYPES_FULL.map(t => <option key={t}>{t}</option>)}
            </select>
          </div>

          <div className="form-group">
            <label>Total Claim Amount ($)</label>
            <input type="number" min="0" value={form.total_claim_amount}
              onChange={e => set('total_claim_amount', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Property Damage</label>
            <select value={form.property_damage} onChange={e => set('property_damage', e.target.value)}>
              <option value="NO">No</option>
              <option value="YES">Yes</option>
            </select>
          </div>

          <div className="form-group">
            <label>Witnesses</label>
            <input type="number" min="0" max="10" value={form.witnesses}
              onChange={e => set('witnesses', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Bodily Injuries</label>
            <input type="number" min="0" max="10" value={form.bodily_injuries}
              onChange={e => set('bodily_injuries', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Vehicles Involved</label>
            <input type="number" min="1" max="10" value={form.number_of_vehicles_involved}
              onChange={e => set('number_of_vehicles_involved', e.target.value)} />
          </div>
        </div>
      </div>

      {/* ── Policy & Customer ── */}
      <div className="card">
        <div className="card-title">Policy &amp; Customer</div>
        <div className="form-grid">
          <div className="form-group">
            <label>Months as Customer</label>
            <input type="number" min="0" value={form.months_as_customer}
              onChange={e => set('months_as_customer', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Age</label>
            <input type="number" min="16" max="100" value={form.age}
              onChange={e => set('age', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Policy Deductible ($)</label>
            <input type="number" min="0" value={form.policy_deductable}
              onChange={e => set('policy_deductable', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Annual Premium ($)</label>
            <input type="number" min="0" value={form.policy_annual_premium}
              onChange={e => set('policy_annual_premium', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Insured Sex</label>
            <select value={form.insured_sex} onChange={e => set('insured_sex', e.target.value)}>
              <option value="MALE">Male</option>
              <option value="FEMALE">Female</option>
            </select>
          </div>

          <div className="form-group">
            <label>Education Level</label>
            <select value={form.insured_education_level}
              onChange={e => set('insured_education_level', e.target.value)}>
              {['High School', 'College', 'Associate', 'MD', 'Masters', 'PhD', 'JD'].map(v =>
                <option key={v}>{v}</option>
              )}
            </select>
          </div>

          <div className="form-group">
            <label>Relationship</label>
            <select value={form.insured_relationship}
              onChange={e => set('insured_relationship', e.target.value)}>
              {['own-child', 'husband', 'not-in-family', 'other-relative', 'unmarried', 'wife'].map(v =>
                <option key={v}>{v}</option>
              )}
            </select>
          </div>

          <div className="form-group">
            <label>Policy State</label>
            <select value={form.policy_state} onChange={e => set('policy_state', e.target.value)}>
              {['OH', 'IL', 'IN'].map(v => <option key={v}>{v}</option>)}
            </select>
          </div>
        </div>
      </div>

      {/* ── Incident Details ── */}
      <div className="card">
        <div className="card-title">Incident Details</div>
        <div className="form-grid">
          <div className="form-group">
            <label>Police Report Available</label>
            <select value={form.police_report_available}
              onChange={e => set('police_report_available', e.target.value)}>
              <option value="NO">No</option>
              <option value="YES">Yes</option>
            </select>
          </div>

          <div className="form-group">
            <label>Authorities Contacted</label>
            <select value={form.authorities_contacted}
              onChange={e => set('authorities_contacted', e.target.value)}>
              {['Police', 'Fire', 'Ambulance', 'Other', 'None'].map(v =>
                <option key={v}>{v}</option>
              )}
            </select>
          </div>

          <div className="form-group">
            <label>Collision Type</label>
            <select value={form.collision_type} onChange={e => set('collision_type', e.target.value)}>
              {['Front Collision', 'Rear Collision', 'Side Collision', '?'].map(v =>
                <option key={v}>{v}</option>
              )}
            </select>
          </div>

          <div className="form-group">
            <label>Incident Hour (0–23)</label>
            <input type="number" min="0" max="23" value={form.incident_hour_of_the_day}
              onChange={e => set('incident_hour_of_the_day', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Auto Make</label>
            <input type="text" value={form.auto_make}
              onChange={e => set('auto_make', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Auto Year</label>
            <input type="number" min="1990" max="2025" value={form.auto_year}
              onChange={e => set('auto_year', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Injury Claim ($)</label>
            <input type="number" min="0" value={form.injury_claim}
              onChange={e => set('injury_claim', e.target.value)} />
          </div>

          <div className="form-group">
            <label>Vehicle Claim ($)</label>
            <input type="number" min="0" value={form.vehicle_claim}
              onChange={e => set('vehicle_claim', e.target.value)} />
          </div>
        </div>
      </div>

      <div style={{ marginTop: '1.5rem', display: 'flex', gap: '1rem' }}>
        <button type="submit" className="btn btn-primary" disabled={loading}>
          {loading ? 'Analysing…' : 'Analyse Claim'}
        </button>
        <button type="button" className="btn btn-ghost"
          onClick={() => setForm(DEFAULTS)}>
          Reset
        </button>
      </div>

      {loading && <div className="spinner" />}
    </form>
  )
}

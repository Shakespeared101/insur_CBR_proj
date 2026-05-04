import axios from 'axios'

const client = axios.create({ baseURL: '/api' })

/**
 * POST /predict — run the full CBR+ML pipeline on a new claim.
 * @param {object} claimData — form fields matching ClaimInput schema
 */
export async function submitClaim(claimData) {
  const { data } = await client.post('/predict', claimData)
  return data
}

/**
 * GET /cases — list case base entries (paginated).
 * @param {number} limit
 * @param {number} offset
 * @param {string|null} source — 'historical' | 'retained' | null (all)
 */
export async function listCases({ limit = 20, offset = 0, source = null } = {}) {
  const params = { limit, offset }
  if (source) params.source = source
  const { data } = await client.get('/cases', { params })
  return data
}

/**
 * GET /predictions/:id — retrieve full trace for a past prediction.
 * @param {string} id
 */
export async function getPrediction(id) {
  const { data } = await client.get(`/predictions/${id}`)
  return data
}

/**
 * GET /health — simple liveness check.
 */
export async function getHealth() {
  const { data } = await client.get('/health')
  return data
}

import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api'

function buildApiUrl(path) {
  if (!path.startsWith('/')) return `${API_BASE_URL}/${path}`
  return `${API_BASE_URL}${path}`
}

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
})

apiClient.interceptors.request.use(
  (config) => {
    return config
  },
  (error) => Promise.reject(error),
)

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (!error?.response) {
      return Promise.reject(
        new Error('Cannot reach backend API. Ensure FastAPI is running on port 8000.'),
      )
    }

    const message =
      error?.response?.data?.detail ||
      error?.message ||
      'Unexpected API error'
    return Promise.reject(new Error(message))
  },
)

export async function placeOrder(data) {
  const response = await apiClient.post('/orders/', data)
  return response.data
}

export async function getOrderHistory(symbol, limit = 20) {
  const response = await apiClient.get('/orders/history', {
    params: {
      symbol: symbol || undefined,
      limit,
    },
  })
  return response.data
}

export async function getAccountSummary() {
  const response = await apiClient.get('/account/summary')
  return response.data
}

export async function getAccountInsights() {
  const response = await apiClient.get('/account/insights')
  return response.data
}

export async function getPerformanceTimeline(limit = 120) {
  const response = await apiClient.get('/account/performance', {
    params: { limit },
  })
  return response.data
}

export async function cancelOrder(orderId, symbol) {
  const response = await apiClient.delete(`/orders/${orderId}`, {
    params: { symbol },
  })
  return response.data
}

export async function streamAIChat(message, context = {}) {
  const response = await fetch(buildApiUrl('/ai/chat'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ message, context }),
  })

  if (!response.ok) {
    let detail = 'AI streaming request failed'
    try {
      const payload = await response.json()
      detail = payload?.detail || detail
    } catch {
      // ignore json parsing failure
    }
    throw new Error(detail)
  }

  return response
}

export async function getAIStatus() {
  const response = await apiClient.get('/ai/status')
  return response.data
}

export async function getAIStarterPrompts() {
  const response = await apiClient.get('/ai/starter-prompts')
  return response.data?.prompts ?? []
}

export default apiClient

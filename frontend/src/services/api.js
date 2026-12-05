const baseUrl = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '')

class ApiError extends Error {
  constructor(status, detail) {
    let message = typeof detail === 'string' ? detail : detail?.message
    if (Array.isArray(detail?.errors) && detail.errors.length) {
      message = detail.errors.map(({ field, message }) => {
        const name = field.split('.').at(-1)
        return /^\d+$/.test(name) ? message : `${name}: ${message}`
      }).join(' ')
    }
    super(message || `Request failed (HTTP ${status}).`)
    this.committed = detail?.code === 'mutation_committed_index_unavailable'
  }
}

async function request(path, { method = 'GET', body, signal } = {}) {
  let response
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      signal,
      ...(body === undefined
        ? {}
        : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('Could not reach the API. Check that the backend is running and try again.')
  }

  if (!response.ok) {
    const payload = await response.json().catch(() => ({}))
    throw new ApiError(response.status, payload?.detail)
  }
  if (response.status === 204) return
  try {
    return await response.json()
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('The API returned an invalid response.')
  }
}

export const api = {
  list: (signal) => request('/documents', { signal }),
  get: (id, signal) => request(`/documents/${id}`, { signal }),
  create: (body) => request('/documents', { method: 'POST', body }),
  update: (id, body) => request(`/documents/${id}`, { method: 'PUT', body }),
  remove: (id) => request(`/documents/${id}`, { method: 'DELETE' }),
  search: (query, mode, signal) =>
    mode === 'question'
      ? request('/documents/query', { method: 'POST', body: { query }, signal })
      : request(`/documents/search?${new URLSearchParams({ q: query })}`, { signal }),
}

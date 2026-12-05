import { useEffect, useRef, useState } from 'react'
import { api } from '../services/api'

export default function SearchPage({ onView }) {
  const [mode, setMode] = useState('keyword')
  const [query, setQuery] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const searchRequest = useRef(null)

  useEffect(() => () => searchRequest.current?.abort(), [])

  async function handleSubmit(event) {
    event.preventDefault()
    if (loading) return
    if (!query.trim()) {
      setError('Enter a keyword or a question to search.')
      setResult(null)
      return
    }
    setLoading(true)
    setError('')
    setResult(null)
    const controller = new AbortController()
    searchRequest.current = controller
    try {
      setResult(await api.search(query.trim(), mode, controller.signal))
    } catch (failure) {
      if (failure.name !== 'AbortError') setError(failure.message)
    } finally {
      if (!controller.signal.aborted) setLoading(false)
    }
  }

  return (
    <section aria-labelledby="search-heading">
      <div className="page-heading">
        <h1 id="search-heading">Search documents</h1>
        <p>Find relevant documents with a keyword or a question.</p>
      </div>
      <form className="search-panel" onSubmit={handleSubmit}>
        <fieldset className="modes" disabled={loading}>
          <legend className="sr-only">Search mode</legend>
          <label>
            <input type="radio" name="mode" value="keyword" checked={mode === 'keyword'} onChange={(event) => setMode(event.target.value)} />
            Keyword search
          </label>
          <label>
            <input type="radio" name="mode" value="question" checked={mode === 'question'} onChange={(event) => setMode(event.target.value)} />
            Natural language query
          </label>
        </fieldset>
        <label className="sr-only" htmlFor="search-query">Search query</label>
        <div className="search-row">
          <input
            id="search-query"
            type="search"
            value={query}
            maxLength={500}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={mode === 'keyword' ? 'e.g. database design' : 'e.g. How can I optimize SQL queries?'}
          />
          <button className="button primary" type="submit" disabled={loading}>
            {loading ? 'Searching…' : 'Search'}
          </button>
        </div>
      </form>
      {error && <p className="notice error" role="alert">{error}</p>}
      {loading && <p className="notice" role="status">Searching documents…</p>}
      {result && (
        <section className="results" aria-label="Search results">
          <h2 aria-live="polite">
            {result.total_results} {result.total_results === 1 ? 'result' : 'results'} for “{result.query}”
          </h2>
          {result.total_results === 0 && (
            <p className="empty">No documents match this query. Try a different search term.</p>
          )}
          {result.results.map((document) => (
            <article className="document-card" key={document.id}>
              <div className="card-header">
                <div>
                  <span className="category">{document.category}</span>
                  <h3>{document.name}</h3>
                </div>
                <span className="score" title="Field-weighted BM25 relevance score">
                  Score <strong>{document.relevance_score.toFixed(3)}</strong>
                </span>
              </div>
              <p>{document.description}</p>
              <div className="evidence">
                <p><strong>Matched terms</strong> {document.matched_terms.join(', ')}</p>
                <p>{document.reason}</p>
              </div>
              <button className="button" onClick={() => onView(document.id)}>View document</button>
            </article>
          ))}
        </section>
      )}
    </section>
  )
}

import { useEffect, useState } from 'react'
import { dateFormat } from '../components/DocumentDetails'
import { api } from '../services/api'

export default function ManagePage({ onView, onEdit, onCreate, onMutation }) {
  const [documents, setDocuments] = useState([])
  const [loading, setLoading] = useState(true)
  const [deleting, setDeleting] = useState(null)
  const [listError, setListError] = useState('')
  const [deleteError, setDeleteError] = useState('')
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setListError('')
    api.list(controller.signal).then(setDocuments).catch((failure) => {
      if (failure.name !== 'AbortError') setListError(failure.message)
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [refresh])

  async function remove(document) {
    if (!window.confirm(`Delete “${document.name}”?`)) return
    setDeleting(document.id)
    setDeleteError('')
    let notice = { message: 'Document deleted.' }
    try {
      await api.remove(document.id)
    } catch (failure) {
      if (!failure.committed) {
        setDeleteError(failure.message)
        return
      }
      notice = { message: failure.message, warning: true }
    } finally {
      setDeleting(null)
    }
    onMutation(notice)
    setRefresh((value) => value + 1)
  }

  return (
    <section aria-labelledby="manage-heading">
      <div className="page-heading heading-actions">
        <div>
          <h1 id="manage-heading">Manage documents</h1>
          {!loading && !listError && (
            <p>{documents.length} {documents.length === 1 ? 'document' : 'documents'}</p>
          )}
        </div>
        <button className="button primary" onClick={onCreate}>Create document</button>
      </div>
      {loading && <p className="notice" role="status">Loading documents…</p>}
      {listError && <p className="notice error" role="alert">{listError}</p>}
      {deleteError && <p className="notice error" role="alert">{deleteError}</p>}
      {!loading && !listError && documents.length === 0 && (
        <p className="empty">There are no documents yet. Create one to start your collection.</p>
      )}
      <div className="document-list">
        {documents.map((document) => (
          <article className="document-card manage-card" key={document.id}>
            <div>
              <span className="category">{document.category}</span>
              <h2>{document.name}</h2>
              <p>{document.description}</p>
              <p className="metadata">Updated {dateFormat.format(new Date(document.updated_at))} UTC</p>
            </div>
            <div className="actions">
              <button className="button" onClick={() => onView(document.id)}>View</button>
              <button className="button" onClick={() => onEdit(document.id)}>Edit</button>
              <button className="button danger" disabled={deleting !== null} onClick={() => remove(document)}>
                {deleting === document.id ? 'Deleting…' : 'Delete'}
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}

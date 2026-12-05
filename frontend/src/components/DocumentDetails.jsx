import { useEffect, useRef, useState } from 'react'
import { api } from '../services/api'

export const dateFormat = new Intl.DateTimeFormat(undefined, {
  dateStyle: 'medium',
  timeStyle: 'short',
  timeZone: 'UTC',
})

export default function DocumentDetails({ id, onClose }) {
  const dialog = useRef(null)
  const [document, setDocument] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!dialog.current.open) dialog.current.showModal()
    const controller = new AbortController()
    api.get(id, controller.signal).then(setDocument).catch((failure) => {
      if (failure.name !== 'AbortError') setError(failure.message)
    })
    return () => controller.abort()
  }, [id])

  return (
    <dialog ref={dialog} onClose={onClose} aria-labelledby="document-heading">
      <header className="dialog-header">
        <h2 id="document-heading">{document?.name || 'Document details'}</h2>
        <form method="dialog">
          <button className="button" autoFocus>Close</button>
        </form>
      </header>
      {error && <p className="notice error" role="alert">{error}</p>}
      {!document && !error && <p role="status">Loading document…</p>}
      {document && (
        <>
          <span className="category">{document.category}</span>
          <p className="detail-description">{document.description}</p>
          <div className="document-content">{document.content}</div>
          <dl className="timestamps">
            <div><dt>Created (UTC)</dt><dd>{dateFormat.format(new Date(document.created_at))}</dd></div>
            <div><dt>Updated (UTC)</dt><dd>{dateFormat.format(new Date(document.updated_at))}</dd></div>
          </dl>
        </>
      )}
    </dialog>
  )
}

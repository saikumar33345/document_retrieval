import { useEffect, useState } from 'react'
import { api } from '../services/api'

const fields = [
  { name: 'name', label: 'Document name', limit: 160 },
  { name: 'category', label: 'Category', limit: 80 },
  { name: 'description', label: 'Description', limit: 500, rows: 3 },
  { name: 'content', label: 'Content', limit: 50_000, rows: 10 },
]
const emptyForm = { name: '', category: '', description: '', content: '' }

export default function DocumentForm({ id, onSaved, onCancel }) {
  const [values, setValues] = useState(emptyForm)
  const [loading, setLoading] = useState(Boolean(id))
  const [loadFailed, setLoadFailed] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!id) return
    const controller = new AbortController()
    api.get(id, controller.signal).then(({ name, category, description, content }) => {
      setValues({ name, category, description, content })
    }).catch((failure) => {
      if (failure.name !== 'AbortError') {
        setLoadFailed(true)
        setError(failure.message)
      }
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [id])

  async function save(event) {
    event.preventDefault()
    const body = { ...values, name: values.name.trim(), category: values.category.trim(), description: values.description.trim() }
    const blank = fields.find(({ name }) => !body[name].trim())
    if (blank) {
      setError(`${blank.label} is required.`)
      return
    }

    setSaving(true)
    setError('')
    try {
      if (id) await api.update(id, body)
      else await api.create(body)
      onSaved(id ? 'Document updated.' : 'Document created.')
    } catch (failure) {
      if (failure.committed) onSaved(failure.message)
      else setError(failure.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <section aria-labelledby="form-heading">
      <div className="page-heading">
        <h1 id="form-heading">{id ? 'Edit document' : 'Create document'}</h1>
        {!id && <p>Enter the document details and text below.</p>}
      </div>
      {loading && <p className="notice" role="status">Loading document…</p>}
      {error && <p className="notice error" role="alert">{error}</p>}
      <form className="form-card" onSubmit={save}>
        <fieldset disabled={loading || loadFailed || saving}>
          {fields.map(({ name, label, limit, rows }) => {
            const attributes = {
              id: name,
              name,
              value: values[name],
              required: true,
              maxLength: limit,
              onChange: (event) => setValues({ ...values, [name]: event.target.value }),
            }
            return (
              <div className="form-field" key={name}>
                <label htmlFor={name}>{label}</label>
                {rows ? <textarea {...attributes} rows={rows} /> : <input {...attributes} />}
              </div>
            )
          })}
        </fieldset>
        <div className="actions">
          <button type="submit" className="button primary" disabled={loading || loadFailed || saving}>
            {saving ? 'Saving…' : id ? 'Save changes' : 'Create document'}
          </button>
          <button type="button" className="button" onClick={onCancel} disabled={saving}>Cancel</button>
        </div>
      </form>
    </section>
  )
}

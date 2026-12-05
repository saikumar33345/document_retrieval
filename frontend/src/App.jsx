import { useState } from 'react'
import DocumentDetails from './components/DocumentDetails'
import DocumentForm from './pages/DocumentForm'
import ManagePage from './pages/ManagePage'
import SearchPage from './pages/SearchPage'

const sections = [
  ['search', 'Search'],
  ['manage', 'Manage documents'],
  ['form', 'Create document'],
]

export default function App() {
  const [section, setSection] = useState('search')
  const [editing, setEditing] = useState(null)
  const [viewing, setViewing] = useState(null)
  const [notice, setNotice] = useState(null)

  function navigate(destination, editId = null) {
    setNotice(null)
    setEditing(editId)
    setSection(destination)
  }

  function saved(message) {
    navigate('manage')
    setNotice(message)
  }

  return (
    <>
      <header className="topbar">
        <div className="shell topbar-inner">
          <span className="brand">Document Intelligence</span>
          <nav aria-label="Main navigation">
            {sections.map(([name, label]) => (
              <button
                key={name}
                aria-current={section === name && !editing ? 'page' : undefined}
                onClick={() => navigate(name)}
              >
                {label}
              </button>
            ))}
          </nav>
        </div>
      </header>
      <main className="shell main">
        {notice && (
          <p className={notice.warning ? 'notice warning' : 'notice success'} role="status">
            {notice.message}
          </p>
        )}
        {section === 'search' && <SearchPage onView={setViewing} />}
        {section === 'manage' && (
          <ManagePage
            onView={setViewing}
            onEdit={(id) => navigate('form', id)}
            onCreate={() => navigate('form')}
            onMutation={setNotice}
          />
        )}
        {section === 'form' && (
          <DocumentForm key={editing ?? 'new'} id={editing} onSaved={saved} onCancel={() => navigate('manage')} />
        )}
      </main>
      {viewing !== null && <DocumentDetails key={viewing} id={viewing} onClose={() => setViewing(null)} />}
    </>
  )
}

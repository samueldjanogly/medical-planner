import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity, ArrowUpRight, BookOpen, CalendarDays, Check, ChevronRight, FileText,
  FolderOpen, HeartPulse, MessageCircle, Search, Send, ShieldCheck, Sparkles,
  Trash2, UploadCloud, X
} from 'lucide-react'
import './styles.css'

const API_URL = 'http://127.0.0.1:8000'
const PAGE_PATHS = {
  overview: '/',
  library: '/library',
  upload: '/upload',
  passport: '/passport',
  chat: '/chat'
}

function pageFromPath(pathname) {
  const page = Object.entries(PAGE_PATHS).find(([, path]) => path === pathname)
  return page?.[0] || 'overview'
}

function formatDate(date) {
  if (!date) return 'Unknown date'
  return new Date(date).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

function App() {
  const today = new Date()
  const defaultStart = new Date(today.getFullYear() - 1, today.getMonth(), today.getDate())
  const [documents, setDocuments] = useState([])
  const [view, setView] = useState(() => pageFromPath(window.location.pathname))
  const [query, setQuery] = useState('')
  const [searchResults, setSearchResults] = useState(null)
  const [selectedDoc, setSelectedDoc] = useState(null)
  const [files, setFiles] = useState([])
  const [uploading, setUploading] = useState(false)
  const [uploadResults, setUploadResults] = useState([])
  const [summary, setSummary] = useState(null)
  const [summaryLoading, setSummaryLoading] = useState(false)
  const [passportStart, setPassportStart] = useState(defaultStart.toISOString().slice(0, 10))
  const [passportEnd, setPassportEnd] = useState(today.toISOString().slice(0, 10))
  const [chatMessage, setChatMessage] = useState('')
  const [chatMessages, setChatMessages] = useState([])
  const [notice, setNotice] = useState('')

  useEffect(() => {
    const path = PAGE_PATHS[view]
    if (window.location.pathname !== path) {
      window.history.pushState({}, '', path)
    }

    const handleBackForward = () => setView(pageFromPath(window.location.pathname))
    window.addEventListener('popstate', handleBackForward)
    return () => window.removeEventListener('popstate', handleBackForward)
  }, [view])

  async function loadDocuments() {
    try {
      const response = await fetch(`${API_URL}/documents/all`)
      const data = await response.json()
      setDocuments(data.documents || [])
    } catch {
      setNotice('Backend unavailable. Start FastAPI on port 8000.')
    }
  }

  useEffect(() => { loadDocuments() }, [])

  async function runSearch(event) {
    event?.preventDefault()
    if (!query.trim()) { setSearchResults(null); return }
    try {
      const response = await fetch(`${API_URL}/search/`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query })
      })
      const data = await response.json()
      setSearchResults(data.results || [])
      setView('library')
    } catch { setNotice('Search could not connect to the backend.') }
  }

  async function uploadFiles() {
    if (!files.length) return
    setUploading(true); setUploadResults([])
    const formData = new FormData()
    files.forEach(({ file, name }) => {
      const renamedFile = new File([file], name.trim() || file.name, { type: file.type })
      formData.append('files', renamedFile)
    })
    try {
      const response = await fetch(`${API_URL}/documents/upload-batch`, { method: 'POST', body: formData })
      const data = await response.json()
      setUploadResults(data.results || [])
      await loadDocuments()
      if ((data.results || []).some(result => result.success)) setNotice('Document processing complete.')
    } catch { setNotice('Upload could not connect to the backend.') }
    finally { setUploading(false) }
  }

  async function deleteDocument(id) {
    if (!window.confirm('Delete this document and its stored PDF?')) return
    await fetch(`${API_URL}/documents/${id}`, { method: 'DELETE' })
    setDocuments(current => current.filter(doc => doc.id !== id))
    setSelectedDoc(null)
  }

  async function generateSummary() {
    if (passportStart > passportEnd) {
      setNotice('Start date must be before the end date.')
      return
    }
    setSummaryLoading(true)
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 30000)
    try {
      const response = await fetch(`${API_URL}/summarize-visit/`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ start_date: passportStart, end_date: passportEnd }),
        signal: controller.signal
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Summary request failed')
      setSummary(data)
    } catch { setNotice('Summary generation timed out or could not connect to the backend.') }
    finally {
      clearTimeout(timeout)
      setSummaryLoading(false)
    }
  }

  async function sendChat(event) {
    event.preventDefault()
    if (!chatMessage.trim() || !selectedDoc) return
    const nextMessages = [...chatMessages, { role: 'user', content: chatMessage }]
    setChatMessages(nextMessages); setChatMessage('')
    try {
      const response = await fetch(`${API_URL}/documents/chat`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ document_id: selectedDoc.id, messages: nextMessages })
      })
      const data = await response.json()
      setChatMessages([...nextMessages, { role: 'assistant', content: data.reply || data.detail || 'No response.' }])
    } catch { setNotice('Chat could not connect to the backend.') }
  }

  const visibleDocs = query.trim() && searchResults !== null ? searchResults : documents
  const navItems = [
    { id: 'overview', label: 'Overview', icon: Activity },
    { id: 'library', label: 'Document library', icon: FolderOpen },
    { id: 'passport', label: 'Visit passport', icon: ShieldCheck },
    { id: 'chat', label: 'Ask MediVault', icon: MessageCircle }
  ]

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><HeartPulse size={20} /></div><span>MediVault</span></div>
      <div className="workspace-label">Personal health workspace</div>
      <nav>{navItems.map(item => <button key={item.id} className={view === item.id ? 'nav-item active' : 'nav-item'} onClick={() => setView(item.id)}><item.icon size={18} /><span>{item.label}</span>{item.id === 'library' && <b>{documents.length}</b>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="privacy"><ShieldCheck size={16} /><span><strong>Private by design</strong><small>Your records stay in your workspace.</small></span></div><div className="profile"><div className="avatar">SV</div><span><strong>Sam's workspace</strong><small>Local account</small></span></div></div>
    </aside>
    <main className="main-content">
      {notice && <div className="notice"><Check size={16} /> {notice}<button onClick={() => setNotice('')}><X size={15} /></button></div>}
      {view === 'overview' && <Overview documents={documents} setView={setView} setSelectedDoc={setSelectedDoc} />}
      {view === 'library' && <Library documents={visibleDocs} total={documents.length} query={query} setQuery={setQuery} onSearch={runSearch} setSelectedDoc={setSelectedDoc} deleteDocument={deleteDocument} clearSearch={() => { setQuery(''); setSearchResults(null) }} setView={setView} />}
      {view === 'upload' && <Upload files={files} setFiles={setFiles} uploading={uploading} uploadFiles={uploadFiles} results={uploadResults} />}
      {view === 'passport' && <Passport summary={summary} loading={summaryLoading} generate={generateSummary} startDate={passportStart} endDate={passportEnd} setStartDate={setPassportStart} setEndDate={setPassportEnd} />}
      {view === 'chat' && <Chat documents={documents} selectedDoc={selectedDoc} setSelectedDoc={setSelectedDoc} messages={chatMessages} message={chatMessage} setMessage={setChatMessage} send={sendChat} />}
      {selectedDoc && view !== 'chat' && <DocumentPanel doc={selectedDoc} close={() => setSelectedDoc(null)} deleteDocument={deleteDocument} ask={() => setView('chat')} />}
    </main>
  </div>
}

function PageTitle({ eyebrow, title, copy, action }) { return <div className="page-title"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{copy}</p></div>{action}</div> }

function Overview({ documents, setView, setSelectedDoc }) {
  const recent = documents.slice(0, 4)
  return <section className="page"><PageTitle eyebrow="Good morning, Sam" title="Your health, in one clear view." copy="A calm, searchable home for the medical records that matter." action={<button className="primary-button" onClick={() => setView('upload')}><UploadCloud size={17} /> Upload records</button>} />
    <div className="hero-band"><div><span className="hero-kicker"><Sparkles size={15} /> Health workspace</span><h2>Every record has a place.<br /><em>Every detail stays close.</em></h2><p>Keep your care history organized, searchable, and ready when you need it.</p></div><div className="hero-graphic"><div className="pulse-line">∿∿∿∿∿</div><div className="hero-ring"><HeartPulse size={34} /></div></div></div>
    <div className="stats"><div><span className="stat-icon teal"><FileText size={18} /></span><strong>{documents.length}</strong><small>Total records</small></div><div><span className="stat-icon coral"><CalendarDays size={18} /></span><strong>{documents.filter(d => d.category).length}</strong><small>Classified records</small></div><div><span className="stat-icon gold"><BookOpen size={18} /></span><strong>{new Set(documents.map(d => d.category).filter(Boolean)).size}</strong><small>Care categories</small></div></div>
    <div className="section-heading"><div><h3>Recently added</h3><p>Your latest medical records, ready to explore.</p></div><button className="text-button" onClick={() => setView('library')}>View all <ArrowUpRight size={16} /></button></div>
    <div className="record-list">{recent.length ? recent.map(doc => <RecordRow key={doc.id} doc={doc} onClick={() => setSelectedDoc(doc)} />) : <EmptyState setView={setView} />}</div>
  </section>
}

function RecordRow({ doc, onClick }) { return <button className="record-row" onClick={onClick}><span className="file-icon"><FileText size={20} /></span><span className="record-main"><strong>{doc.filename}</strong><small>{doc.category || 'Uncategorized'} <i /> {doc.record_type || 'Medical record'}</small></span><span className="record-date">{formatDate(doc.uploaded_at)}</span><ChevronRight size={18} className="row-arrow" /></button> }
function EmptyState({ setView }) { return <div className="empty-state"><FolderOpen size={28} /><h3>Your library is waiting</h3><p>Upload your first medical record to start building your timeline.</p><button className="primary-button" onClick={() => setView('upload')}><UploadCloud size={16} /> Upload a record</button></div> }

function Library({ documents, total, query, setQuery, onSearch, setSelectedDoc, deleteDocument, clearSearch, setView }) {
  const [sortOrder, setSortOrder] = useState('newest')
  const sortedDocuments = [...documents].sort((first, second) => {
    if (sortOrder === 'name') return first.filename.localeCompare(second.filename)
    const firstDate = new Date(first.uploaded_at || 0).getTime()
    const secondDate = new Date(second.uploaded_at || 0).getTime()
    return sortOrder === 'newest' ? secondDate - firstDate : firstDate - secondDate
  })

  return <section className="page"><PageTitle eyebrow="Your records" title="Document library" copy={`${total} record${total === 1 ? '' : 's'} in your secure workspace.`} action={<button className="primary-button" onClick={() => setView('upload')}><UploadCloud size={17} /> Upload records</button>} /><div className="library-toolbar"><form className="local-search" onSubmit={onSearch}><Search size={17} /><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search by name, diagnosis, or medication" /></form>{query && <button className="text-button" onClick={clearSearch}>Clear search</button>}<label className="sort-control"><span>Sort</span><select value={sortOrder} onChange={event => setSortOrder(event.target.value)}><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="name">Name</option></select></label><span className="result-count">{documents.length} shown</span></div><div className="record-list">{sortedDocuments.length ? sortedDocuments.map(doc => <div className="record-row-wrap" key={doc.id}><RecordRow doc={doc} onClick={() => setSelectedDoc(doc)} /><button className="delete-button" onClick={() => deleteDocument(doc.id)} title="Delete record"><Trash2 size={16} /></button></div>) : query ? <div className="empty-state"><Search size={28} /><h3>No results found</h3><p>Try a different name, diagnosis, or medication.</p><button className="secondary-button" onClick={clearSearch}>Clear search</button></div> : <EmptyState setView={setView} />}</div></section>
}

function Upload({ files, setFiles, uploading, uploadFiles, results }) { return <section className="page narrow-page"><PageTitle eyebrow="Add to your library" title="Bring records together." copy="Upload PDFs, XML, scans, and notes. MediVault will organize the details for you." /><label className="drop-zone"><input type="file" multiple accept=".pdf,.txt,.docx,.png,.jpg,.jpeg,.xml,.json,.csv" onChange={e => setFiles(Array.from(e.target.files).map(file => ({ file, name: file.name })))} /><span className="upload-cloud"><UploadCloud size={25} /></span><strong>Drop files here or browse</strong><small>PDF, XML, DOCX, PNG, JPG, CSV up to 25 MB each</small></label>{files.length > 0 && <div className="selected-files">{files.map((item, index) => <div key={`${item.file.name}-${index}`}><FileText size={17} /><span><input className="filename-input" value={item.name} onChange={event => setFiles(files.map((current, currentIndex) => currentIndex === index ? { ...current, name: event.target.value } : current))} aria-label={`File name for ${item.file.name}`} /><small>{(item.file.size / 1024 / 1024).toFixed(2)} MB</small></span><button onClick={() => setFiles(files.filter((_, currentIndex) => currentIndex !== index))}><X size={16} /></button></div>)}<button className="primary-button full" disabled={uploading} onClick={uploadFiles}>{uploading ? 'Processing records...' : <><Sparkles size={17} /> Upload & organize</>}</button></div>}{results.length > 0 && <div className="upload-results"><h3>Processing results</h3>{results.map(result => <div className={result.success ? 'result-success' : 'result-fail'} key={result.filename}>{result.success ? <Check size={17} /> : <X size={17} />}<span><strong>{result.filename}</strong><small>{result.success ? `${result.record_type || 'Record'} · ${result.category || 'Uncategorized'}` : result.error}</small></span></div>)}</div>}</section> }

function Passport({ summary, loading, generate, startDate, endDate, setStartDate, setEndDate }) { return <section className="page narrow-page"><PageTitle eyebrow="Clinical overview" title="Visit passport" copy="Choose a date range, then generate a clear view of your care history." action={<button className="primary-button" onClick={generate} disabled={loading}><Sparkles size={17} /> {loading ? 'Analyzing...' : 'Generate summary'}</button>} /><div className="date-range"><label><span>From</span><input type="date" value={startDate} max={endDate} onChange={event => setStartDate(event.target.value)} /></label><ChevronRight size={17} className="date-arrow" /><label><span>To</span><input type="date" value={endDate} min={startDate} onChange={event => setEndDate(event.target.value)} /></label></div>{summary ? <div className="passport-card"><div className="passport-meta"><span><ShieldCheck size={17} /> MediVault clinical summary</span><small>{summary.doc_count} documents · {summary.date_range}</small></div><div className="summary-copy">{summary.summary}</div></div> : <div className="passport-empty"><div className="passport-symbol"><HeartPulse size={28} /></div><h2>A clearer appointment starts here.</h2><p>Generate a consolidated summary from the records in your workspace. It will highlight diagnoses, tests, medications, and useful follow-ups.</p><button className="primary-button" onClick={generate}><Sparkles size={17} /> Create visit passport</button></div>}</section> }

function Chat({ documents, selectedDoc, setSelectedDoc, messages, message, setMessage, send }) { return <section className="page chat-page"><PageTitle eyebrow="Document intelligence" title="Ask MediVault" copy="Ask questions grounded in the record you select." /><div className="chat-layout"><aside className="chat-docs"><h3>Choose a record</h3>{documents.map(doc => <button className={selectedDoc?.id === doc.id ? 'chat-doc active' : 'chat-doc'} key={doc.id} onClick={() => { setSelectedDoc(doc); }}><FileText size={17} /><span><strong>{doc.filename}</strong><small>{doc.record_type || doc.category || 'Medical record'}</small></span></button>)}</aside><div className="chat-window">{selectedDoc ? <><div className="chat-header"><span className="file-icon"><FileText size={19} /></span><span><strong>{selectedDoc.filename}</strong><small>Grounded document chat</small></span></div><div className="messages">{messages.length === 0 && <div className="chat-welcome"><MessageCircle size={26} /><h3>What would you like to know?</h3><p>Ask about diagnoses, medications, dates, or findings in this record.</p></div>}{messages.map((msg, index) => <div className={`message ${msg.role}`} key={index}>{msg.content}</div>)}</div><form className="chat-input" onSubmit={send}><input value={message} onChange={e => setMessage(e.target.value)} placeholder="Ask about this record..." /><button className="primary-button icon-only" aria-label="Send message"><Send size={17} /></button></form></> : <div className="chat-welcome"><MessageCircle size={30} /><h3>Select a record to begin</h3><p>Your questions will be answered from the selected document only.</p></div>}</div></div></section> }

function DocumentPanel({ doc, close, deleteDocument, ask }) { return <div className="drawer-backdrop" onClick={close}><aside className="document-drawer" onClick={e => e.stopPropagation()}><button className="icon-button drawer-close" onClick={close}><X size={18} /></button><span className="eyebrow">Record details</span><h2>{doc.filename}</h2><div className="drawer-tags"><span>{doc.category || 'Uncategorized'}</span><span>{doc.record_type || 'Medical record'}</span></div><div className="drawer-section"><small>Summary</small><p>{doc.summary || 'No summary available.'}</p></div><div className="drawer-section"><small>Body parts</small><p>{(doc.body_parts || []).join(', ') || 'Not specified'}</p></div><div className="drawer-actions"><button className="primary-button" onClick={ask}><MessageCircle size={16} /> Ask about record</button>{doc.file_url && <a className="secondary-button" href={doc.file_url} target="_blank" rel="noreferrer"><ArrowUpRight size={16} /> Open file</a>}<button className="danger-button" onClick={() => deleteDocument(doc.id)}><Trash2 size={16} /> Delete record</button></div></aside></div> }

createRoot(document.getElementById('root')).render(<App />)

export default App

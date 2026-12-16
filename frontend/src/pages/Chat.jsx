import { useCallback, useEffect, useRef, useState } from 'react';
import { api, openDocument } from '../api.js';
import Logo from '../components/Logo.jsx';
import Spinner from '../components/Spinner.jsx';
import ErrorBanner from '../components/ErrorBanner.jsx';

const SCOPES = [
  { value: 'UNIVERSITY', label: 'University guides', icon: '🏰' },
  { value: 'PERSONAL', label: 'My PDFs', icon: '📜' },
];

const fmtDate = (iso) =>
  new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

// "[2]" in the answer points to citations[1].
function AnswerText({ text, citations, onOpen }) {
  return (
    <p className="msg-text">
      {text.split(/(\[\d+\])/g).map((part, i) => {
        const m = part.match(/^\[(\d+)\]$/);
        if (!m) return <span key={i}>{part}</span>;
        const c = citations[Number(m[1]) - 1];
        if (!c) return <span key={i}>{part}</span>;
        return (
          <button key={i} className="cite-mark" disabled={!c.available} onClick={() => onOpen(c)}
                  title={c.available ? `${c.filename}, page ${c.page_number}` : 'Source removed'}>
            {m[1]}
          </button>
        );
      })}
    </p>
  );
}

function Citations({ citations, onOpen }) {
  if (!citations?.length) return null;
  return (
    <ol className="citations">
      {citations.map((c, i) => (
        <li key={c.chunk_id + i} className={`citation${c.available ? '' : ' gone'}`}>
          <span className="cite-num">{i + 1}</span>
          <div className="cite-body">
            {c.available ? (
              <>
                <strong>{c.filename}</strong> <span className="muted small">page {c.page_number}</span>
                {c.passage && <blockquote>{c.passage}</blockquote>}
                <button className="btn ghost tiny" onClick={() => onOpen(c)}>Open page {c.page_number}</button>
              </>
            ) : (
              <span className="muted">Source removed <span className="small">(page {c.page_number})</span></span>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}

export default function Chat() {
  const [conversations, setConversations] = useState([]);
  const [listLoading, setListLoading] = useState(true);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [msgLoading, setMsgLoading] = useState(false);
  const [scope, setScope] = useState('UNIVERSITY');
  const [documents, setDocuments] = useState([]);
  const [documentId, setDocumentId] = useState('');
  useEffect(() => {
    let current = true;
    setDocuments([]);
    setDocumentId('');
    const source = scope === 'PERSONAL' ? api.mine : api.university;
    source.list().then((items) => {
      if (current) setDocuments(items.filter((item) => item.status === 'ready'));
    }).catch((e) => { if (current) setError(e.message); });
    return () => { current = false; };
  }, [scope]);

  const [question, setQuestion] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [historyOpen, setHistoryOpen] = useState(false);
  const loadToken = useRef(0);
  const endRef = useRef(null);

  useEffect(() => {
    api.conversations.list().then(setConversations).catch((e) => setError(e.message)).finally(() => setListLoading(false));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, sending]);

  const openConversation = useCallback(async (id) => {
    const t = ++loadToken.current;
    setActiveId(id);
    setError('');
    setHistoryOpen(false);
    setMessages([]);
    setMsgLoading(true);
    try {
      const items = await api.conversations.messages(id);
      if (t === loadToken.current) setMessages(items);
    } catch (e) {
      if (t === loadToken.current) setError(e.message);
    } finally {
      if (t === loadToken.current) setMsgLoading(false);
    }
  }, []);

  function newChat() {
    loadToken.current++;
    setActiveId(null);
    setMessages([]);
    setMsgLoading(false);
    setError('');
    setHistoryOpen(false);
  }

  async function removeConversation(c) {
    if (!window.confirm(`Delete "${c.title}"? Its messages will be erased.`)) return;
    try {
      await api.conversations.remove(c.conversation_id);
      setConversations((l) => l.filter((x) => x.conversation_id !== c.conversation_id));
      if (c.conversation_id === activeId) newChat();
    } catch (e) {
      setError(e.message);
    }
  }

  async function openCitation(c) {
    try {
      await openDocument(c.document_id, c.page_number);
    } catch (e) {
      setError(e.message);
    }
  }

  async function send() {
    const q = question.trim();
    if (!q || sending || msgLoading) return;
    setSending(true);
    setError('');
    setQuestion('');
    setMessages((m) => [...m, { message_id: 'pending', role: 'user', text: q, citations: [] }]);
    let convId = activeId;
    try {
      if (!convId) {
        const conv = await api.conversations.create(q.slice(0, 60));
        convId = conv.conversation_id;
        loadToken.current++;
        setActiveId(convId);
        setConversations((l) => [conv, ...l]);
      }
      const turn = await api.conversations.ask(convId, q, scope, documentId);
      setMessages((m) => [...m.filter((x) => x.message_id !== 'pending'), ...turn.messages]);
    } catch (e) {
      const unsure = e.status === 0 || e.status >= 500;
      setError(unsure ? `${e.message} Your question may have been saved: check the history before asking again.` : e.message);
      setMessages((m) => m.filter((x) => x.message_id !== 'pending'));
      setQuestion(q);
      if (convId && unsure) {
        try { setMessages(await api.conversations.messages(convId)); } catch { /* keep current view */ }
      }
    } finally {
      setSending(false);
    }
  }

  function onKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      send();
    }
  }

  return (
    <div className="chat">
      <aside className={`chat-side${historyOpen ? ' open' : ''}`}>
        <button className="btn primary block" disabled={sending} onClick={newChat}>New chat</button>
        <h2 className="side-title">History</h2>
        {listLoading ? (
          <Spinner small label="Loading history…" />
        ) : conversations.length === 0 ? (
          <p className="muted small">No conversations yet. Ask your first question.</p>
        ) : (
          <ul className="conv-list">
            {conversations.map((c) => (
              <li key={c.conversation_id} className={c.conversation_id === activeId ? 'active' : ''}>
                <button className="conv-item" disabled={sending} onClick={() => openConversation(c.conversation_id)}>
                  <span className="conv-title">{c.title}</span>
                  <span className="muted small">{fmtDate(c.created_at)}</span>
                </button>
                <button className="conv-del" disabled={sending} onClick={() => removeConversation(c)} aria-label={`Delete ${c.title}`}>🗑</button>
              </li>
            ))}
          </ul>
        )}
      </aside>

      <section className="chat-main">
        <button className="btn ghost history-toggle" onClick={() => setHistoryOpen((o) => !o)}>
          {historyOpen ? 'Hide history' : 'Show history'}
        </button>
        <div className="chat-scroll">
          {msgLoading && <Spinner label="Opening the conversation…" />}
          {!msgLoading && messages.length === 0 && (
            <div className="chat-empty">
              <Logo size={72} />
              <h2>What do you want to know?</h2>
              <p className="muted">Pick where the wizard should look, then ask your question.</p>
            </div>
          )}
          {messages.map((m) =>
            m.role === 'user' ? (
              <div key={m.message_id} className="bubble user"><p className="msg-text">{m.text}</p></div>
            ) : (
              <div key={m.message_id} className={`bubble wizard${m.outcome === 'no_context' ? ' quiet' : ''}`}>
                <Logo size={30} />
                <div className="bubble-body">
                  {m.outcome === 'no_context' && <span className="pill gold">Nothing found in the selected PDFs</span>}
                  <AnswerText text={m.text} citations={m.citations} onOpen={openCitation} />
                  <Citations citations={m.citations} onOpen={openCitation} />
                </div>
              </div>
            ),
          )}
          {sending && (
            <div className="bubble wizard">
              <Logo size={30} />
              <div className="bubble-body"><Spinner label="The wizard is searching the PDFs…" /></div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        <div className="composer">
          <ErrorBanner message={error} onClose={() => setError('')} />
          <div className="scope" role="radiogroup" aria-label="Where should the wizard look?">
            {SCOPES.map((s) => (
              <button key={s.value} role="radio" aria-checked={scope === s.value}
                      className={`scope-btn${scope === s.value ? ' on' : ''}`} disabled={sending} onClick={() => setScope(s.value)}>
                <span aria-hidden="true">{s.icon}</span> {s.label}
              </button>
            ))}
          </div>
          {documents.length > 0 && (
            <label className="small">Document{' '}
              <select aria-label="Document" value={documentId} disabled={sending} onChange={(e) => setDocumentId(e.target.value)}>
                <option value="">All documents in this collection</option>
                {documents.map((d) => <option key={d.document_id} value={d.document_id}>{d.filename}</option>)}
              </select>
            </label>
          )}
          <div className="composer-row">
            <textarea rows={2} maxLength={4000} value={question} disabled={sending}
                      placeholder={scope === 'UNIVERSITY' ? 'Ask about the university guides…' : 'Ask about your own PDFs…'}
                      onChange={(e) => setQuestion(e.target.value)} onKeyDown={onKeyDown} />
            <button className="btn primary" onClick={send} disabled={sending || msgLoading || !question.trim()}>Ask</button>
          </div>
        </div>
      </section>
    </div>
  );
}

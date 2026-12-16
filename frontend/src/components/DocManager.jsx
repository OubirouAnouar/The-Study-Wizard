import { useCallback, useEffect, useRef, useState } from 'react';
import { api, openDocument } from '../api.js';
import ErrorBanner from './ErrorBanner.jsx';
import Spinner from './Spinner.jsx';

const MAX_BYTES = 20 * 1024 * 1024;
const STATUS = {
  ready: { label: 'Ready', tone: 'mint' },
  indexing: { label: 'Indexing…', tone: 'gold' },
  failed: { label: 'Failed', tone: 'pink' },
};

export default function DocManager({ title, intro, emptyText, source }) {
  const [docs, setDocs] = useState(null);
  const [error, setError] = useState('');
  const [uploading, setUploading] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef(null);

  const load = useCallback(async () => {
    try {
      setDocs(await source.list());
    } catch (e) {
      setError(e.message);
      setDocs((d) => d ?? []);
    }
  }, [source]);

  useEffect(() => {
    load();
  }, [load]);

  async function upload(file) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.pdf')) return setError('Only PDF files are accepted.');
    if (file.size > MAX_BYTES) return setError('This PDF is larger than 20 MB.');
    setError('');
    setUploading(true);
    try {
      await source.upload(file);
    } catch (e) {
      setError(e.message);
    } finally {
      await load();
      setUploading(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  }

  async function run(id, action) {
    setBusyId(id);
    setError('');
    try {
      await action();
    } catch (e) {
      setError(e.message);
    } finally {
      await load();
      setBusyId(null);
    }
  }

  const remove = (d) => {
    if (window.confirm(`Delete "${d.filename}"? Its content will no longer be searchable.`)) {
      run(d.document_id, () => source.remove(d.document_id));
    }
  };

  return (
    <section className="page">
      <h1>{title}</h1>
      <p className="muted lead">{intro}</p>
      <ErrorBanner message={error} onClose={() => setError('')} />

      <label
        className={`dropzone${dragging ? ' drag' : ''}${uploading ? ' busy' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files?.[0]); }}
      >
        <input ref={fileRef} type="file" accept="application/pdf,.pdf" disabled={uploading}
               onChange={(e) => upload(e.target.files?.[0])} />
        {uploading ? (
          <Spinner label="Reading and indexing your PDF. This can take a few seconds…" />
        ) : (
          <>
            <span className="dz-icon" aria-hidden="true">📜</span>
            <strong>Drop a PDF here or click to choose one</strong>
            <span className="muted small">PDF only, up to 20 MB</span>
          </>
        )}
      </label>

      {docs === null ? (
        <Spinner label="Fetching the scrolls…" />
      ) : docs.length === 0 ? (
        <p className="empty">{emptyText}</p>
      ) : (
        <ul className="doc-list">
          {docs.map((d) => {
            const st = STATUS[d.status] || { label: d.status, tone: 'gold' };
            const busy = busyId === d.document_id;
            return (
              <li key={d.document_id} className="doc">
                <div className="doc-info">
                  <strong className="doc-name">{d.filename}</strong>
                  <span className="muted small">
                    {d.status === 'ready' ? `${d.chunk_count} passages indexed` : d.error_code || ''}
                  </span>
                </div>
                <span className={`pill ${st.tone}`}>{st.label}</span>
                <div className="doc-actions">
                  {busy && <Spinner small label="" />}
                  {d.status === 'ready' && (
                    <button className="btn ghost" disabled={busy}
                            onClick={() => run(d.document_id, () => openDocument(d.document_id, 1))}>Open</button>
                  )}
                  {d.status === 'failed' && (
                    <button className="btn gold" disabled={busy}
                            onClick={() => run(d.document_id, () => api.retryDocument(d.document_id))}>Retry</button>
                  )}
                  <button className="btn danger" disabled={busy} onClick={() => remove(d)}>Delete</button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

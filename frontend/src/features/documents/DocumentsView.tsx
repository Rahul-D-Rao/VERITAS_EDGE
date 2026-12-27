import React, { useRef, useState } from 'react';
import { CheckCircle2, FileUp, RefreshCw, Trash2, AlertTriangle } from 'lucide-react';
import { api, DocumentRecord } from '../../services/api';

export const DocumentsView: React.FC<{
  documents: DocumentRecord[];
  onRefresh: () => void;
}> = ({ documents, onRefresh }) => {
  const inputRef = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [chunkSize, setChunkSize] = useState(750);
  const [chunkOverlap, setChunkOverlap] = useState(120);

  const handleFile = async (file: File) => {
    setErrorMsg(null);
    setStatusMsg(null);
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setErrorMsg('Only PDF files are accepted by the ingestion pipeline.');
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('chunk_size', String(chunkSize));
      fd.append('chunk_overlap', String(chunkOverlap));
      const res = await api.uploadDocument(fd);
      if (res.duplicate) {
        setStatusMsg(`Duplicate detected (identical SHA-256). Existing document: ${res.document.title}`);
      } else {
        setStatusMsg(`Ingested ${res.document.title} (${res.document.page_count} pages, ${res.document.chunk_count} chunks indexed locally).`);
      }
      onRefresh();
    } catch (err: any) {
      setErrorMsg(err.message || 'PDF ingestion failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleReindex = async (doc: DocumentRecord) => {
    setStatusMsg(`Re-indexing ${doc.title} with chunk_size=${chunkSize}, overlap=${chunkOverlap}…`);
    setErrorMsg(null);
    try {
      const res = await api.reindexDocument(doc.id, chunkSize, chunkOverlap);
      setStatusMsg(`Re-indexed ${res.vectors} vectors (${res.dimensions}-dim FAISS).`);
      onRefresh();
    } catch (err: any) {
      setErrorMsg(err.message || 'Re-index failed.');
    }
  };

  const handleDelete = async (doc: DocumentRecord) => {
    if (!confirm(`Delete "${doc.title}" and its local FAISS index?`)) return;
    await api.deleteDocument(doc.id);
    onRefresh();
  };

  return (
    <div className="page-body">
      <div className="page-header">
        <div>
          <h1>Document Library</h1>
          <p className="page-subtitle">
            Page-preserving PDF ingestion, SHA-256 deduplication, paragraph-aware chunking, and persistent local FAISS vector indexing.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <label className="mono" style={{ fontSize: 11 }}>
            Chunk&nbsp;
            <input
              type="number"
              className="input-field mono"
              value={chunkSize}
              min={250}
              max={1800}
              step={50}
              onChange={(e) => setChunkSize(Number(e.target.value))}
              style={{ width: 72 }}
            />
          </label>
          <label className="mono" style={{ fontSize: 11 }}>
            Overlap&nbsp;
            <input
              type="number"
              className="input-field mono"
              value={chunkOverlap}
              min={0}
              max={400}
              step={20}
              onChange={(e) => setChunkOverlap(Number(e.target.value))}
              style={{ width: 66 }}
            />
          </label>
        </div>
      </div>

      <div
        className={`dropzone ${drag ? 'drag' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          const f = e.dataTransfer.files?.[0];
          if (f) handleFile(f);
        }}
        onClick={() => inputRef.current?.click()}
        style={{ marginBottom: 20 }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,application/pdf"
          hidden
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFile(f);
            e.target.value = '';
          }}
        />
        <FileUp size={24} color="var(--accent)" style={{ marginBottom: 6 }} />
        <div style={{ fontWeight: 600 }}>
          {uploading ? 'Extracting pages, chunking, and building local FAISS index…' : 'Drop a PDF here or click to import locally'}
        </div>
        <div className="mono" style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 4 }}>
          Max 60 MB · Local-only processing · No document bytes leave this device
        </div>
      </div>

      {statusMsg && (
        <div className="tag tag-verified" style={{ padding: '8px 12px', marginBottom: 14, fontSize: 12 }}>
          <CheckCircle2 size={14} /> {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div className="tag tag-abstain" style={{ padding: '8px 12px', marginBottom: 14, fontSize: 12 }}>
          <AlertTriangle size={14} /> {errorMsg}
        </div>
      )}

      <div className="data-table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Document</th>
              <th className="num">Pages</th>
              <th className="num">Chunks</th>
              <th className="num">Chunk Config</th>
              <th className="num">Size</th>
              <th>Status</th>
              <th>Source / Publication</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {documents.map((d) => (
              <tr key={d.id}>
                <td>
                  <div style={{ fontWeight: 600 }}>{d.title}</div>
                  <div className="mono" style={{ fontSize: 10.5, color: 'var(--ink-muted)' }}>
                    {d.filename} · sha256:{d.sha256.slice(0, 12)}
                  </div>
                </td>
                <td className="num">{d.page_count}</td>
                <td className="num">{d.chunk_count}</td>
                <td className="num">{d.chunk_size}/{d.chunk_overlap}</td>
                <td className="num">{(d.file_size_bytes / 1e6).toFixed(2)} MB</td>
                <td>
                  <span className={`tag ${d.needs_ocr ? 'tag-partial' : 'tag-verified'}`}>
                    {d.needs_ocr ? 'needs OCR' : d.status}
                  </span>
                </td>
                <td style={{ maxWidth: 260, fontSize: 12, color: 'var(--ink-secondary)' }}>
                  {d.publication_info || 'Local upload'}
                  {d.source_url && (
                    <div>
                      <a href={d.source_url} target="_blank" rel="noreferrer" className="mono" style={{ fontSize: 10.5 }}>
                        Source URL ↗
                      </a>
                    </div>
                  )}
                </td>
                <td>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button className="btn btn-sm" onClick={() => handleReindex(d)} title="Re-index with current chunk config">
                      <RefreshCw size={12} /> Re-index
                    </button>
                    <button className="btn btn-sm" onClick={() => handleDelete(d)} title="Delete document">
                      <Trash2 size={12} />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

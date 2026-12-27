import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  FileText,
  Layers,
  Loader2,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { api, DocumentRecord, QueryResponse } from '../../services/api';

interface ChatItem {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  meta?: QueryResponse;
}

const SAMPLE_PROMPTS = [
  'What is the total number of credits for the B.Tech AI and Data Science R22 program?',
  'Compare R22 total and PCC credits against the AICTE Model Curriculum recommendations.',
  'What is the annual tuition fee and hostel fee charged for students in INR?',
  'Which courses are listed under Vertical I (Machine Intelligence)?',
];

export const WorkspaceView: React.FC<{ documents: DocumentRecord[] }> = ({ documents }) => {
  const [selectedDocId, setSelectedDocId] = useState<string>(documents[0]?.id || '');
  const [question, setQuestion] = useState('');
  const [mode, setMode] = useState<'dense' | 'hybrid'>('hybrid');
  const [topK, setTopK] = useState(4);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatItem[]>([]);
  const [activeTab, setActiveTab] = useState<'pdf' | 'trace' | 'text'>('pdf');
  const [viewerPage, setViewerPage] = useState<number>(18);
  const [pageText, setPageText] = useState<string>('');
  const [activeTrace, setActiveTrace] = useState<QueryResponse['retrieval_trace'] | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!selectedDocId && documents.length > 0) {
      setSelectedDocId(documents[0].id);
    }
  }, [documents, selectedDocId]);

  const activeDoc = documents.find((d) => d.id === selectedDocId) || documents[0];

  useEffect(() => {
    if (activeDoc && activeTab === 'text') {
      api.getPageText(activeDoc.id, viewerPage).then((d) => setPageText(d.text)).catch(() => setPageText('Unable to load extracted page text.'));
    }
  }, [activeDoc, viewerPage, activeTab]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages, loading]);

  const submitQuery = async (textOverride?: string) => {
    const q = (textOverride ?? question).trim();
    if (!q || !activeDoc || loading) return;
    setError(null);
    setQuestion('');
    setMessages((prev) => [...prev, { id: `u_${Date.now()}`, role: 'user', content: q }]);
    setLoading(true);
    try {
      const res = await api.queryDocument({
        document_id: activeDoc.id,
        question: q,
        conversation_id: conversationId,
        top_k: topK,
        retrieval_mode: mode,
        max_tokens: 180,
      });
      setConversationId(res.conversation_id);
      setActiveTrace(res.retrieval_trace);
      if (res.citations?.length > 0) {
        setViewerPage(res.citations[0].page_number);
        setActiveTab('pdf');
      } else if (res.retrieval_trace?.pages_retrieved?.length > 0) {
        setViewerPage(res.retrieval_trace.pages_retrieved[0]);
      }
      setMessages((prev) => [
        ...prev,
        { id: res.message_id, role: 'assistant', content: res.answer, meta: res },
      ]);
    } catch (err: any) {
      setError(err.message || 'Local query failed');
    } finally {
      setLoading(false);
    }
  };

  if (!activeDoc) {
    return (
      <div className="page-body">
        <div className="panel">
          <div className="panel-body">
            <h2>No Documents Indexed</h2>
            <p className="page-subtitle">Open the Document Library to ingest a PDF (40+ pages) before running local RAG queries.</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="workspace-grid">
      {/* Left: Grounded Q&A Stream */}
      <section className="ws-chat-pane" aria-label="Document question and answer workspace">
        <div className="ws-doc-bar">
          <FileText size={15} color="var(--accent)" />
          <select
            aria-label="Select active document"
            className="input-field"
            value={activeDoc.id}
            onChange={(e) => {
              setSelectedDocId(e.target.value);
              setViewerPage(1);
            }}
            style={{ maxWidth: 320, fontWeight: 500 }}
          >
            {documents.map((d) => (
              <option key={d.id} value={d.id}>
                {d.title} ({d.page_count} pp.)
              </option>
            ))}
          </select>

          <select
            aria-label="Retrieval mode"
            className="input-field mono"
            value={mode}
            onChange={(e) => setMode(e.target.value as 'dense' | 'hybrid')}
            style={{ fontSize: 11.5 }}
          >
            <option value="hybrid">Hybrid BM25+RRF</option>
            <option value="dense">Dense FAISS</option>
          </select>

          <select
            aria-label="Top-K passages"
            className="input-field mono"
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            style={{ fontSize: 11.5 }}
          >
            {[3, 4, 5, 6].map((k) => (
              <option key={k} value={k}>top_k={k}</option>
            ))}
          </select>

          <span className="tag tag-info mono" style={{ marginLeft: 'auto' }}>
            {activeDoc.chunk_count} chunks
          </span>
        </div>

        <div className="ws-messages" ref={scrollRef}>
          {messages.length === 0 && (
            <div style={{ marginTop: 12 }}>
              <h2 style={{ fontSize: 24, marginBottom: 8 }}>Interrogate the source document locally.</h2>
              <p style={{ color: 'var(--ink-secondary)', maxWidth: '62ch', marginBottom: 18 }}>
                Answers use retrieved passages from <strong>{activeDoc.title}</strong> ({activeDoc.page_count} pages).
                When local model inference is unavailable, the workspace returns concise source excerpts instead of inventing a response.
                Citations are checked against extracted page text before display.
              </p>

              <div style={{ borderTop: '1px solid var(--rule)', paddingTop: 14 }}>
                <div className="kpi-label" style={{ marginBottom: 10 }}>Suggested verification prompts</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {SAMPLE_PROMPTS.map((sp) => (
                    <button
                      key={sp}
                      className="citation-chip"
                      onClick={() => submitQuery(sp)}
                      style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}
                    >
                      <span>{sp}</span>
                      <ArrowRight size={14} color="var(--accent)" />
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {messages.map((m) =>
            m.role === 'user' ? (
              <div key={m.id} className="msg-user">{m.content}</div>
            ) : (
              <motion.article
                key={m.id}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.18 }}
                className={`msg-assistant ${m.meta?.grounding_status || ''}`}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  {m.meta?.grounding_status === 'grounded' && (
                    <span className="tag tag-verified"><ShieldCheck size={11} /> Grounded & Verified</span>
                  )}
                  {m.meta?.grounding_status === 'abstained' && (
                    <span className="tag tag-abstain"><ShieldAlert size={11} /> Abstained — No Evidence</span>
                  )}
                  {m.meta?.grounding_status === 'partial' && (
                    <span className="tag tag-partial">Partially Verified</span>
                  )}
                  {m.meta?.grounding_status === 'unverified' && (
                    <span className="tag tag-accent">Unverified Citation</span>
                  )}
                  {m.meta?.model_name?.startsWith('Extractive local fallback') && (
                    <span className="tag tag-info">Source excerpt · local LLM unavailable</span>
                  )}
                  {m.meta && (
                    <>
                      <span className="mono" style={{ fontSize: 10.5, color: 'var(--ink-muted)' }}>
                        {(m.meta.latency_ms / 1000).toFixed(1)}s
                      </span>
                      <span className="mono" style={{ fontSize: 10.5, color: 'var(--ink-muted)' }}>
                        {Math.round(m.meta.memory_rss_mb)} MB RSS
                      </span>
                      <button
                        className="btn btn-sm"
                        style={{ marginLeft: 'auto', fontSize: 10.5, padding: '2px 7px' }}
                        onClick={() => {
                          setActiveTrace(m.meta!.retrieval_trace);
                          setActiveTab('trace');
                        }}
                      >
                        <Search size={11} /> Trace
                      </button>
                    </>
                  )}
                </div>

                <p className="msg-answer">{m.content}</p>

                {m.meta?.citations && m.meta.citations.length > 0 && (
                  <div className="citation-list">
                    <div className="kpi-label">Verified Supporting Evidence</div>
                    {m.meta.citations.map((c, idx) => (
                      <button
                        key={idx}
                        className="citation-chip"
                        onClick={() => {
                          setViewerPage(c.page_number);
                          setActiveTab('pdf');
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 3 }}>
                          <span className="tag tag-accent mono">Page {c.page_number}</span>
                          {c.section_heading && (
                            <span style={{ fontSize: 11, color: 'var(--ink-muted)' }}>{c.section_heading}</span>
                          )}
                          <span className={`tag ${c.verified ? 'tag-verified' : 'tag-partial'}`} style={{ marginLeft: 'auto' }}>
                            {c.verified ? `verified (${Math.round(c.overlap_score * 100)}%)` : 'review'}
                          </span>
                        </div>
                        <div style={{ fontSize: 12, color: 'var(--ink-secondary)', fontStyle: 'italic' }}>
                          “{c.passage}”
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </motion.article>
            ),
          )}

          {loading && (
            <div className="msg-assistant" style={{ borderLeftColor: 'var(--info)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: 'var(--info)' }}>
                <Loader2 size={15} className="spin" />
                <span className="mono" style={{ fontSize: 12 }}>
                  Retrieving top-{topK} passages ({mode}) &amp; running local CPU inference…
                </span>
              </div>
              <style>{`.spin { animation: sp 1s linear infinite; } @keyframes sp { to { transform: rotate(360deg); } }`}</style>
            </div>
          )}

          {error && (
            <div className="tag tag-abstain" style={{ padding: '10px 12px', fontSize: 12 }}>
              Error: {error}
            </div>
          )}
        </div>

        <div className="ws-composer">
          <form
            className="composer-form"
            onSubmit={(e) => {
              e.preventDefault();
              submitQuery();
            }}
          >
            <textarea
              className="composer-input"
              placeholder="Ask a question grounded strictly in the selected document…"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  submitQuery();
                }
              }}
              aria-label="Question input"
            />
            <button type="submit" className="btn btn-primary" disabled={loading || !question.trim()} style={{ height: 44, padding: '0 18px' }}>
              <Sparkles size={14} /> Ask Locally
            </button>
          </form>
        </div>
      </section>

      {/* Right: Integrated Evidence / PDF Page Viewer */}
      <aside className="ws-evidence-pane" aria-label="PDF evidence and retrieval trace viewer">
        <div className="evidence-tabs">
          <button className={`evidence-tab ${activeTab === 'pdf' ? 'active' : ''}`} onClick={() => setActiveTab('pdf')}>
            PDF Page
          </button>
          <button className={`evidence-tab ${activeTab === 'text' ? 'active' : ''}`} onClick={() => setActiveTab('text')}>
            Extracted Text
          </button>
          <button className={`evidence-tab ${activeTab === 'trace' ? 'active' : ''}`} onClick={() => setActiveTab('trace')}>
            Retrieval Trace {activeTrace ? `(${activeTrace.chunks.length})` : ''}
          </button>
        </div>

        {activeTab !== 'trace' && (
          <div className="pdf-controls">
            <button
              className="btn btn-sm"
              disabled={viewerPage <= 1}
              onClick={() => setViewerPage((p) => Math.max(1, p - 1))}
              aria-label="Previous PDF page"
            >
              <ChevronLeft size={14} /> Prev
            </button>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span className="mono" style={{ fontSize: 11.5 }}>Page</span>
              <input
                type="number"
                className="input-field mono"
                min={1}
                max={activeDoc.page_count}
                value={viewerPage}
                onChange={(e) => {
                  const n = Number(e.target.value);
                  if (n >= 1 && n <= activeDoc.page_count) setViewerPage(n);
                }}
                style={{ width: 62, textAlign: 'center', padding: '4px 6px' }}
              />
              <span className="mono" style={{ fontSize: 11.5, color: 'var(--ink-muted)' }}>/ {activeDoc.page_count}</span>
            </div>
            <button
              className="btn btn-sm"
              disabled={viewerPage >= activeDoc.page_count}
              onClick={() => setViewerPage((p) => Math.min(activeDoc.page_count, p + 1))}
              aria-label="Next PDF page"
            >
              Next <ChevronRight size={14} />
            </button>
          </div>
        )}

        <div className="evidence-content">
          {activeTab === 'pdf' && (
            <img
              key={`${activeDoc.id}_${viewerPage}`}
              src={`/api/documents/${activeDoc.id}/pages/${viewerPage}/render?dpi=110`}
              alt={`PDF page ${viewerPage} of ${activeDoc.title}`}
              className="pdf-page-img"
            />
          )}

          {activeTab === 'text' && (
            <pre
              className="mono"
              style={{
                whiteSpace: 'pre-wrap',
                fontSize: 11.5,
                lineHeight: 1.55,
                color: 'var(--ink-secondary)',
                margin: 0,
              }}
            >
              {pageText || 'Loading extracted text…'}
            </pre>
          )}

          {activeTab === 'trace' && (
            <div>
              {!activeTrace ? (
                <p style={{ color: 'var(--ink-muted)', fontSize: 13 }}>
                  Run a question in the workspace to inspect dense FAISS scores, BM25 lexical scores, and Reciprocal Rank Fusion rankings.
                </p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    <span className="tag tag-info">mode: {activeTrace.mode}</span>
                    <span className="tag">searched: {activeTrace.total_chunks_searched} chunks</span>
                    <span className="tag">pages: {activeTrace.pages_retrieved.join(', ')}</span>
                  </div>
                  {activeTrace.chunks.map((c) => (
                    <div key={c.chunk_id} className="panel">
                      <div className="panel-header" style={{ padding: '8px 12px' }}>
                        <span className="mono" style={{ fontSize: 11, fontWeight: 600 }}>
                          #{c.rank} · Page {c.page_number}
                        </span>
                        <span className="mono" style={{ fontSize: 10.5, color: 'var(--ink-muted)' }}>
                          dense {c.dense_score.toFixed(3)} {c.retrieval_mode === 'hybrid' ? `· bm25 ${c.lexical_score.toFixed(3)}` : ''} · score {c.combined_score.toFixed(3)}
                        </span>
                      </div>
                      <div className="panel-body" style={{ padding: '10px 12px' }}>
                        <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--accent)', marginBottom: 4 }}>
                          {c.section_heading}
                        </div>
                        <div style={{ fontSize: 12, color: 'var(--ink-secondary)', lineHeight: 1.5 }}>
                          {c.text.slice(0, 380)}{c.text.length > 380 ? '…' : ''}
                        </div>
                        <button
                          className="btn btn-sm"
                          style={{ marginTop: 8 }}
                          onClick={() => {
                            setViewerPage(c.page_number);
                            setActiveTab('pdf');
                          }}
                        >
                          <Layers size={12} /> Open Page {c.page_number}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
};

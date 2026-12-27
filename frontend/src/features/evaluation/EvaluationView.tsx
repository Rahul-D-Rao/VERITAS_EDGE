import React, { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { api } from '../../services/api';

export const EvaluationView: React.FC = () => {
  const [questionsData, setQuestionsData] = useState<any>(null);
  const [artifacts, setArtifacts] = useState<any>(null);
  const [phase, setPhase] = useState<'baseline' | 'experiment'>('baseline');
  const [category, setCategory] = useState<'all' | 'easy' | 'hard' | 'not_in_document'>('all');

  useEffect(() => {
    api.getEvalQuestions().then(setQuestionsData);
    api.getEvalArtifacts().then(setArtifacts);
  }, []);

  const activeRun = artifacts?.[phase];
  const rows: any[] = activeRun?.results || questionsData?.questions || [];
  const filtered = rows.filter((r) => category === 'all' || r.category === category);
  const sum = activeRun?.summary;

  return (
    <div className="page-body">
      <div className="page-header">
        <div>
          <h1>Evaluation Laboratory</h1>
          <p className="page-subtitle">
            25-question local benchmark dataset (10 Easy · 10 Hard · 5 Not in Document) executed directly on the local GGUF model with real latency, RSS memory, and citation verification.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button className={`btn ${phase === 'baseline' ? 'btn-primary' : ''}`} onClick={() => setPhase('baseline')}>
            Baseline (Dense FAISS)
          </button>
          <button className={`btn ${phase === 'experiment' ? 'btn-primary' : ''}`} onClick={() => setPhase('experiment')}>
            Experiment (Hybrid RRF)
          </button>
          {activeRun && (
            <>
              <a className="btn" href={`/api/evaluation/export/${phase}?fmt=csv`} download>
                <Download size={13} /> CSV
              </a>
              <a className="btn" href={`/api/evaluation/export/${phase}?fmt=json`} download>
                <Download size={13} /> JSON
              </a>
            </>
          )}
        </div>
      </div>

      {sum ? (
        <div className="kpi-strip">
          <div className="kpi-cell">
            <div className="kpi-label">Answerable Acc.</div>
            <div className="kpi-value">{sum.answerable_accuracy_pct}%</div>
            <div className="kpi-note">{sum.answerable_accuracy_ratio} (Easy {sum.easy_accuracy_ratio} · Hard {sum.hard_accuracy_ratio})</div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Abstention Acc.</div>
            <div className="kpi-value">{sum.abstention_accuracy_pct}%</div>
            <div className="kpi-note">{sum.abstention_ratio} absent · {sum.false_answers_unanswerable} false</div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Recall@4</div>
            <div className="kpi-value">{sum.recall_at_k_pct}%</div>
            <div className="kpi-note">Citations valid: {sum.citation_validity_pct}%</div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Unsupported</div>
            <div className="kpi-value">{sum.unsupported_claims_pct}%</div>
            <div className="kpi-note">{sum.unsupported_claims_count} / {sum.total_questions} responses</div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Avg Latency</div>
            <div className="kpi-value">{(sum.latency_avg_ms / 1000).toFixed(1)}s</div>
            <div className="kpi-note">Median {(sum.latency_median_ms / 1000).toFixed(1)}s · Max {(sum.latency_max_ms / 1000).toFixed(1)}s</div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Peak Process RSS</div>
            <div className="kpi-value">{Math.round(sum.memory_peak_rss_mb)} MB</div>
            <div className="kpi-note">Base {Math.round(sum.memory_baseline_rss_mb)} MB</div>
          </div>
        </div>
      ) : (
        <div className="panel" style={{ marginBottom: 20 }}>
          <div className="panel-body">
            <span className="tag tag-partial">Pending Execution</span>{' '}
            <span style={{ fontSize: 13, color: 'var(--ink-secondary)' }}>
              No completed <strong>{phase}</strong> run JSON found yet. Viewing the verified 25-question ground-truth dataset below.
            </span>
          </div>
        </div>
      )}

      <div style={{ display: 'flex', gap: 6, marginBottom: 14, flexWrap: 'wrap' }}>
        {(['all', 'easy', 'hard', 'not_in_document'] as const).map((cat) => (
          <button
            key={cat}
            className={`btn btn-sm ${category === cat ? 'btn-accent' : ''}`}
            onClick={() => setCategory(cat)}
          >
            {cat === 'all' ? 'All (25)' : cat === 'easy' ? 'Easy (10)' : cat === 'hard' ? 'Hard (10)' : 'Not in Document (5)'}
          </button>
        ))}
      </div>

      <div className="data-table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Category</th>
              <th>Question</th>
              <th>Expected / Pages</th>
              {activeRun && <th>Generated Answer</th>}
              {activeRun && <th>Status</th>}
              {activeRun && <th className="num">Latency</th>}
            </tr>
          </thead>
          <tbody>
            {filtered.map((r: any) => {
              const qid = r.question_id || r.id;
              return (
                <tr key={qid}>
                  <td className="mono" style={{ fontWeight: 600 }}>{qid}</td>
                  <td>
                    <span className={`tag ${r.category === 'easy' ? 'tag-verified' : r.category === 'hard' ? 'tag-info' : 'tag-abstain'}`}>
                      {r.category}
                    </span>
                  </td>
                  <td style={{ maxWidth: 280 }}>{r.question}</td>
                  <td style={{ maxWidth: 260, fontSize: 12, color: 'var(--ink-secondary)' }}>
                    {r.expected_answer}
                    {r.expected_pages?.length > 0 && (
                      <div className="mono" style={{ fontSize: 10.5, color: 'var(--accent)', marginTop: 2 }}>
                        Expected p. {r.expected_pages.join(', ')}
                      </div>
                    )}
                  </td>
                  {activeRun && (
                    <td style={{ maxWidth: 290, fontSize: 12 }}>
                      {r.generated_answer}
                      <div className="mono" style={{ fontSize: 10.5, color: 'var(--ink-muted)', marginTop: 2 }}>
                        Retrieved p. {r.retrieved_pages?.join(', ') || '—'}
                      </div>
                    </td>
                  )}
                  {activeRun && (
                    <td>
                      {r.correctness_score >= 1.0 ? (
                        <span className="tag tag-verified">PASS</span>
                      ) : r.correctness_score > 0 ? (
                        <span className="tag tag-partial">PARTIAL</span>
                      ) : (
                        <span className="tag tag-abstain">FAIL</span>
                      )}
                      {r.needs_human_review ? (
                        <div className="mono" style={{ fontSize: 9.5, color: 'var(--partial)', marginTop: 2 }}>review</div>
                      ) : null}
                    </td>
                  )}
                  {activeRun && <td className="num">{(r.latency_ms / 1000).toFixed(1)}s</td>}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};

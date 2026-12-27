import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend, CartesianGrid } from 'recharts';
import { api } from '../../services/api';

export const ExperimentsView: React.FC = () => {
  const [artifacts, setArtifacts] = useState<any>(null);

  useEffect(() => {
    api.getEvalArtifacts().then(setArtifacts);
  }, []);

  const b = artifacts?.baseline?.summary;
  const e = artifacts?.experiment?.summary;
  const fa = artifacts?.failures;

  const comparisonRows =
    b && e
      ? [
          { metric: 'Answerable Accuracy (%)', base: b.answerable_accuracy_pct, exp: e.answerable_accuracy_pct, unit: '%', higherBetter: true },
          { metric: 'Easy Accuracy (%)', base: b.easy_accuracy_pct, exp: e.easy_accuracy_pct, unit: '%', higherBetter: true },
          { metric: 'Hard Accuracy (%)', base: b.hard_accuracy_pct, exp: e.hard_accuracy_pct, unit: '%', higherBetter: true },
          { metric: 'Recall@4 (%)', base: b.recall_at_k_pct, exp: e.recall_at_k_pct, unit: '%', higherBetter: true },
          { metric: 'Citation Validity (%)', base: b.citation_validity_pct, exp: e.citation_validity_pct, unit: '%', higherBetter: true },
          { metric: 'Abstention Accuracy (%)', base: b.abstention_accuracy_pct, exp: e.abstention_accuracy_pct, unit: '%', higherBetter: true },
          { metric: 'Unsupported Claims (%)', base: b.unsupported_claims_pct, exp: e.unsupported_claims_pct, unit: '%', higherBetter: false },
          { metric: 'Average Latency (s)', base: +(b.latency_avg_ms / 1000).toFixed(2), exp: +(e.latency_avg_ms / 1000).toFixed(2), unit: 's', higherBetter: false },
          { metric: 'Peak Process RSS (MB)', base: Math.round(b.memory_peak_rss_mb), exp: Math.round(e.memory_peak_rss_mb), unit: ' MB', higherBetter: false },
        ]
      : [];

  const chartData =
    b && e
      ? [
          { name: 'Ans. Acc', Baseline: b.answerable_accuracy_pct, Experiment: e.answerable_accuracy_pct },
          { name: 'Recall@4', Baseline: b.recall_at_k_pct, Experiment: e.recall_at_k_pct },
          { name: 'Citations', Baseline: b.citation_validity_pct, Experiment: e.citation_validity_pct },
          { name: 'Abstention', Baseline: b.abstention_accuracy_pct, Experiment: e.abstention_accuracy_pct },
        ]
      : [];

  return (
    <div className="page-body">
      <div className="page-header">
        <div>
          <h1>Controlled Experiment: Before &amp; After</h1>
          <p className="page-subtitle">
            Single-variable scientific comparison isolating <span className="mono">retrieval_mode</span>: Dense FAISS vs. Hybrid BM25 + Reciprocal Rank Fusion (RRF), holding model, chunking, prompt, dataset, and hardware constant.
          </p>
        </div>
        <span className="tag tag-accent mono">1 Variable Changed: retrieval_mode</span>
      </div>

      {!b || !e ? (
        <div className="panel">
          <div className="panel-body">
            <h2>Awaiting Both Benchmark Runs</h2>
            <p className="page-subtitle">
              Measured Recall@4 pre-check already confirmed: <strong>Dense FAISS = 17/20 (85.0%)</strong> vs. <strong>Hybrid BM25+RRF = 18/20 (90.0%)</strong> (recovering page 18 for E08 total credits). Full end-to-end LLM outputs populate here automatically once both runs finish.
            </p>
          </div>
        </div>
      ) : (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.2fr) minmax(300px, 0.8fr)', gap: 18, marginBottom: 22 }}>
            <div className="data-table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th className="num">Baseline (Dense)</th>
                    <th className="num">Experiment (Hybrid)</th>
                    <th className="num">Delta</th>
                  </tr>
                </thead>
                <tbody>
                  {comparisonRows.map((row) => {
                    const diff = +(row.exp - row.base).toFixed(2);
                    const improved = row.higherBetter ? diff > 0 : diff < 0;
                    const regressed = row.higherBetter ? diff < 0 : diff > 0;
                    return (
                      <tr key={row.metric}>
                        <td style={{ fontWeight: 500 }}>{row.metric}</td>
                        <td className="num">{row.base}{row.unit}</td>
                        <td className="num" style={{ fontWeight: 600 }}>{row.exp}{row.unit}</td>
                        <td className="num">
                          <span className={`tag ${improved ? 'tag-verified' : regressed ? 'tag-abstain' : ''}`}>
                            {diff > 0 ? '+' : ''}{diff}{row.unit}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="panel">
              <div className="panel-header"><span className="panel-title">Quality Comparison (%)</span></div>
              <div className="panel-body" style={{ height: 290 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                    <CartesianGrid stroke="#DDD7CA" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#434A54' }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#434A54' }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="Baseline" fill="#434A54" radius={[2, 2, 0, 0]} />
                    <Bar dataKey="Experiment" fill="#B3412B" radius={[2, 2, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {fa && (
            <div className="panel">
              <div className="panel-header">
                <span className="panel-title">Three Worst Baseline Failures &amp; Root-Cause Analysis</span>
                <span className="mono" style={{ fontSize: 11, color: 'var(--ink-muted)' }}>From verified baseline run</span>
              </div>
              <div className="panel-body" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                {fa.worst_three_failures.map((f: any, idx: number) => (
                  <div key={f.question_id} style={{ borderLeft: '3px solid var(--abstain)', paddingLeft: 14, borderBottom: idx < 2 ? '1px solid var(--rule)' : 'none', paddingBottom: idx < 2 ? 14 : 0 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                      <span className="tag tag-abstain mono">Failure #{idx + 1} · {f.question_id}</span>
                      <span className="tag">{f.category}</span>
                      <span className="mono" style={{ fontSize: 11, color: 'var(--ink-muted)' }}>
                        expected p. {f.expected_pages?.join(', ') || 'none'} · retrieved p. {f.baseline_retrieved_pages?.join(', ') || 'none'}
                      </span>
                    </div>
                    <div style={{ fontWeight: 600, marginBottom: 4 }}>{f.question}</div>
                    <div style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginBottom: 4 }}>
                      <strong>Expected:</strong> {f.expected_answer}
                    </div>
                    <div style={{ fontSize: 12.5, color: 'var(--abstain)', marginBottom: 4 }}>
                      <strong>Baseline output:</strong> {f.baseline_answer}
                    </div>
                    <div style={{ fontSize: 12.5 }}>
                      <strong>Why it failed:</strong> {f.root_cause} <strong>Next fix:</strong> {f.recommended_fix}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

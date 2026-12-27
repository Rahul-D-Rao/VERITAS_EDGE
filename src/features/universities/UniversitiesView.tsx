import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { Download, ExternalLink, Search } from 'lucide-react';
import { api, UniversityRecord } from '../../services/api';

export const UniversitiesView: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [query, setQuery] = useState('');
  const [stateFilter, setStateFilter] = useState('all');
  const [selected, setSelected] = useState<UniversityRecord | null>(null);

  useEffect(() => {
    api.getUniversities().then((d) => {
      setData(d);
      if (d.universities?.length) setSelected(d.universities[0]);
    });
  }, []);

  if (!data) return <div className="page-body"><p className="mono">Loading 25 Indian State Private Universities dataset…</p></div>;

  const list: UniversityRecord[] = data.universities || [];
  const states = ['all', ...Array.from(new Set(list.map((u) => u.state))).sort()];
  const filtered = list.filter(
    (u) =>
      (stateFilter === 'all' || u.state === stateFilter) &&
      (u.name.toLowerCase().includes(query.toLowerCase()) || u.city.toLowerCase().includes(query.toLowerCase())),
  );

  const weights = data.weights || {};
  const weightKeys = Object.keys(weights);

  return (
    <div className="page-body">
      <div className="page-header">
        <div>
          <h1>25 Private Universities in India</h1>
          <p className="page-subtitle">
            Strictly UGC-listed <strong>State Private Universities</strong> scored on a transparent 100-point AI-enabled campus rubric using public sources only. Missing public disclosures are tracked separately via Evidence Completeness.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <a className="btn btn-primary" href="/api/universities/export?fmt=xlsx" download>
            <Download size={13} /> Excel (.xlsx, Formulas)
          </a>
          <a className="btn" href="/api/universities/export?fmt=csv" download>
            <Download size={13} /> CSV
          </a>
          <a className="btn" href="/api/universities/export?fmt=json" download>
            <Download size={13} /> JSON
          </a>
        </div>
      </div>

      {/* Top 5 Summary Strip */}
      <div className="kpi-strip">
        {(data.top_five || []).map((u: UniversityRecord) => (
          <div
            key={u.id}
            className="kpi-cell"
            style={{ cursor: 'pointer' }}
            onClick={() => setSelected(u)}
          >
            <div className="kpi-label">Rank #{u.rank} · {u.state}</div>
            <div className="kpi-value">{u.overall_score} <span style={{ fontSize: 13, color: 'var(--ink-muted)' }}>/100</span></div>
            <div className="kpi-note" style={{ color: 'var(--ink-primary)', fontWeight: 600 }}>{u.name}</div>
          </div>
        ))}
      </div>

      <div style={{ display: 'flex', gap: 10, marginBottom: 14, flexWrap: 'wrap', alignItems: 'center' }}>
        <div style={{ position: 'relative' }}>
          <Search size={13} style={{ position: 'absolute', left: 9, top: 9, color: 'var(--ink-muted)' }} />
          <input
            className="input-field"
            placeholder="Filter university or city…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            style={{ paddingLeft: 28, width: 240 }}
          />
        </div>
        <select className="input-field" value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}>
          {states.map((s) => (
            <option key={s} value={s}>{s === 'all' ? 'All States' : s}</option>
          ))}
        </select>
        <span className="mono" style={{ fontSize: 11, color: 'var(--ink-muted)', marginLeft: 'auto' }}>
          Showing {filtered.length} / {list.length} verified institutions
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.35fr) minmax(320px, 0.65fr)', gap: 18, alignItems: 'start' }}>
        <div className="data-table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>#</th>
                <th>University</th>
                <th>State</th>
                <th className="num">AI/DS (25)</th>
                <th className="num">Infra (20)</th>
                <th className="num">Res (15)</th>
                <th className="num">Ind (15)</th>
                <th className="num">Gov (15)</th>
                <th className="num">Score /100</th>
                <th className="num">Evidence</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((u) => (
                <tr
                  key={u.id}
                  className={`clickable ${selected?.id === u.id ? 'selected' : ''}`}
                  onClick={() => setSelected(u)}
                >
                  <td className="mono" style={{ fontWeight: 700 }}>{u.rank}</td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{u.name}</div>
                    <div className="mono" style={{ fontSize: 10, color: 'var(--ink-muted)' }}>{u.category} · {u.city}</div>
                  </td>
                  <td style={{ fontSize: 12 }}>{u.state}</td>
                  <td className="num">{u.weighted_scores.ai_ds_capability}</td>
                  <td className="num">{u.weighted_scores.digital_infra}</td>
                  <td className="num">{u.weighted_scores.research_ecosystem}</td>
                  <td className="num">{u.weighted_scores.industry_innovation}</td>
                  <td className="num">{u.weighted_scores.governance_security}</td>
                  <td className="num" style={{ fontWeight: 700, color: 'var(--accent)' }}>{u.overall_score.toFixed(1)}</td>
                  <td className="num">
                    <span className={`tag ${u.evidence_completeness_pct >= 100 ? 'tag-verified' : 'tag-partial'}`}>
                      {u.evidence_completeness_pct}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selected && (
          <div className="panel" style={{ position: 'sticky', top: 70 }}>
            <div className="panel-header">
              <span className="panel-title">Rank #{selected.rank} Profile</span>
              <span className="tag tag-accent mono">{selected.overall_score.toFixed(2)} / 100</span>
            </div>
            <div className="panel-body">
              <h2 style={{ fontSize: 20, marginBottom: 4 }}>{selected.name}</h2>
              <div className="mono" style={{ fontSize: 11, color: 'var(--ink-muted)', marginBottom: 10 }}>
                {selected.city}, {selected.state} · {selected.category}
              </div>
              <p style={{ fontSize: 12.5, color: 'var(--ink-secondary)', marginBottom: 10 }}>
                {selected.highlights}
              </p>
              <div style={{ fontSize: 11.5, marginBottom: 14, padding: '8px 10px', background: 'var(--bg-subtle)', border: '1px solid var(--rule)' }}>
                <strong>Eligibility:</strong> {selected.eligibility_evidence}
              </div>

              <div style={{ height: 180, marginBottom: 14 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={weightKeys.map((k) => ({
                      name: k.split('_')[0].toUpperCase(),
                      score: selected.ratings[k],
                    }))}
                    margin={{ top: 4, right: 8, left: -24, bottom: 0 }}
                  >
                    <CartesianGrid stroke="#DDD7CA" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                    <YAxis domain={[0, 5]} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="score" fill="#16191D" radius={[2, 2, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginBottom: 14 }}>
                {weightKeys.map((k) => (
                  <div key={k} style={{ fontSize: 11.5 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 2 }}>
                      <span>{weights[k].label.split('&')[0].trim()}</span>
                      <span className="mono">
                        {selected.ratings[k]}/5 ({selected.weighted_scores[k]}/{weights[k].weight})
                      </span>
                    </div>
                    <div className="score-bar">
                      <div
                        className={`score-bar-fill ${selected.evidence_flags[k] ? 'verified' : 'accent'}`}
                        style={{ width: `${(selected.ratings[k] / 5) * 100}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div style={{ borderTop: '1px solid var(--rule)', paddingTop: 10 }}>
                <div className="kpi-label" style={{ marginBottom: 6 }}>Public Sources</div>
                {selected.sources.map((s, idx) => (
                  <div key={idx} style={{ fontSize: 11.5, marginBottom: 4 }}>
                    <a href={s.url} target="_blank" rel="noreferrer">
                      {s.title} <ExternalLink size={10} style={{ verticalAlign: 'middle' }} />
                    </a>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

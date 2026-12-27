import React, { useEffect, useState } from 'react';
import { Clock, Film, PlayCircle } from 'lucide-react';
import { api } from '../../services/api';

export const PitchView: React.FC = () => {
  const [pitch, setPitch] = useState<any>(null);

  useEffect(() => {
    api.getPitch().then(setPitch);
  }, []);

  if (!pitch) return <div className="page-body"><p className="mono">Loading 3-minute executive pitch package…</p></div>;

  const scenes: any[] = pitch.storyboard?.scenes || [];
  const totalSec = scenes.reduce((acc, s) => acc + (s.duration_s || 0), 0) || 180;

  return (
    <div className="page-body">
      <div className="page-header">
        <div>
          <h1>Three-Minute Executive Pitch</h1>
          <p className="page-subtitle">
            Tailored for a University Vice Chancellor or Enterprise CTO: why on-device AI protects sensitive institutional data, live product demo of real RAG citations, measured benchmarks, and adoption roadmap.
          </p>
        </div>
        <span className="tag tag-info mono"><Clock size={11} /> Target: {totalSec}s (1920×1080)</span>
      </div>

      {/* Rendered Video Panel */}
      <div className="panel" style={{ marginBottom: 20 }}>
        <div className="panel-header">
          <span className="panel-title"><Film size={13} style={{ verticalAlign: 'middle' }} /> Pitch Video &amp; Export Status</span>
          <span className={`tag ${pitch.video_exists ? 'tag-verified' : 'tag-partial'}`}>
            {pitch.video_exists ? `Rendered (${pitch.video_size_mb} MB MP4)` : 'Assets & Storyboard Ready'}
          </span>
        </div>
        <div className="panel-body">
          {pitch.video_exists ? (
            <video controls style={{ width: '100%', maxWidth: 960, border: '1px solid var(--rule-strong)', background: '#000' }}>
              <source src="/api/pitch/video" type="video/mp4" />
            </video>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, color: 'var(--ink-secondary)' }}>
              <PlayCircle size={20} color="var(--accent)" />
              <span>Timed 180s script, storyboard JSON, and Remotion production project are ready under <span className="mono">pitch/</span>.</span>
            </div>
          )}
        </div>
      </div>

      {/* Visual Timeline Bar */}
      {scenes.length > 0 && (
        <div style={{ marginBottom: 22 }}>
          <div className="kpi-label" style={{ marginBottom: 8 }}>180-Second Narrative Structure</div>
          <div style={{ display: 'flex', width: '100%', border: '1px solid var(--rule-strong)', overflow: 'hidden' }}>
            {scenes.map((s, idx) => (
              <div
                key={s.id}
                style={{
                  width: `${(s.duration_s / totalSec) * 100}%`,
                  background: idx % 2 === 0 ? 'var(--bg-surface)' : 'var(--bg-subtle)',
                  borderRight: idx < scenes.length - 1 ? '1px solid var(--rule)' : 'none',
                  padding: '8px 6px',
                  fontSize: 10.5,
                  textAlign: 'center',
                }}
              >
                <div className="mono" style={{ fontWeight: 700, color: 'var(--accent)' }}>{s.duration_s}s</div>
                <div style={{ fontWeight: 500, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{s.title}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Storyboard Table */}
      <div className="data-table-wrap" style={{ marginBottom: 22 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>Timecode</th>
              <th>Scene</th>
              <th className="num">Dur.</th>
              <th>Visual Direction</th>
              <th>Spoken Narration</th>
            </tr>
          </thead>
          <tbody>
            {scenes.map((s) => (
              <tr key={s.id}>
                <td className="mono" style={{ whiteSpace: 'nowrap' }}>{s.timecode}</td>
                <td style={{ fontWeight: 600 }}>{s.title}</td>
                <td className="num">{s.duration_s}s</td>
                <td style={{ fontSize: 12, color: 'var(--ink-secondary)', maxWidth: 260 }}>{s.visual}</td>
                <td style={{ fontSize: 12.5 }}>{s.narration}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Full Script */}
      {pitch.script_md && (
        <div className="panel">
          <div className="panel-header"><span className="panel-title">Complete Timed Narration Script</span></div>
          <div className="panel-body">
            <pre style={{ whiteSpace: 'pre-wrap', fontFamily: 'var(--font-sans)', fontSize: 13, lineHeight: 1.65, margin: 0 }}>
              {pitch.script_md}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
};

import React, { useEffect, useState } from 'react';
import { Cpu, HardDrive, Lock, Power, RefreshCw, ShieldCheck } from 'lucide-react';
import { api, SystemSnapshot } from '../../services/api';

export const SystemView: React.FC = () => {
  const [sys, setSys] = useState<SystemSnapshot | null>(null);
  const [logs, setLogs] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);

  const loadAll = async () => {
    const [s, l] = await Promise.all([api.getSystem(), api.getLogs(40)]);
    setSys(s);
    setLogs(l.logs || []);
  };

  useEffect(() => {
    loadAll();
  }, []);

  const toggleModel = async () => {
    if (!sys) return;
    setBusy(true);
    try {
      if (sys.model.loaded) {
        await api.unloadModel();
      } else {
        await api.loadModel();
      }
      await loadAll();
    } finally {
      setBusy(false);
    }
  };

  if (!sys) {
    return <div className="page-body"><p className="mono">Reading real hardware metrics via psutil…</p></div>;
  }

  return (
    <div className="page-body">
      <div className="page-header">
        <div>
          <h1>System &amp; Privacy Telemetry</h1>
          <p className="page-subtitle">
            Live local measurements from <span className="mono">psutil</span>, pinned model provenance, vector store status, and network-isolation posture.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn" onClick={loadAll}><RefreshCw size={13} /> Refresh</button>
          <button className="btn btn-primary" disabled={busy} onClick={toggleModel}>
            <Power size={13} /> {busy ? 'Working…' : sys.model.loaded ? 'Unload LLM' : 'Load LLM into RAM'}
          </button>
        </div>
      </div>

      <div className="kpi-strip">
        <div className="kpi-cell">
          <div className="kpi-label">CPU Usage</div>
          <div className="kpi-value">{sys.cpu_usage_pct}%</div>
          <div className="kpi-note">{sys.cpu_cores_logical} logical cores</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">System RAM</div>
          <div className="kpi-value">{sys.ram_used_gb} / {sys.ram_total_gb} GB</div>
          <div className="kpi-note">{sys.ram_available_gb} GB available ({sys.ram_percent}%)</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Process RSS</div>
          <div className="kpi-value">{Math.round(sys.process_rss_mb)} MB</div>
          <div className="kpi-note">Backend + runtime memory</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Free Disk</div>
          <div className="kpi-value">{sys.disk_free_gb} GB</div>
          <div className="kpi-note">of {sys.disk_total_gb} GB mounted</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">LLM State</div>
          <div className="kpi-value" style={{ fontSize: 20, paddingTop: 4 }}>
            {sys.model.loaded ? 'Loaded' : 'Idle (Lazy)'}
          </div>
          <div className="kpi-note">
            {sys.model.load_time_s ? `Loaded in ${sys.model.load_time_s}s` : 'Loads on first query'}
          </div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: 18, marginBottom: 20 }}>
        <div className="panel">
          <div className="panel-header">
            <span className="panel-title"><Cpu size={13} style={{ verticalAlign: 'middle' }} /> Model &amp; Runtime Provenance</span>
            <span className="tag tag-verified">{sys.model.parameters_combined}</span>
          </div>
          <div className="panel-body">
            <table className="data-table">
              <tbody>
                <tr><td className="mono" style={{ width: 150 }}>Model</td><td><strong>{sys.model.name}</strong></td></tr>
                <tr><td className="mono">Repository</td><td className="mono" style={{ fontSize: 11 }}>{sys.model.repo}</td></tr>
                <tr><td className="mono">Revision SHA</td><td className="mono" style={{ fontSize: 11 }}>{sys.model.revision.slice(0, 16)}…</td></tr>
                <tr><td className="mono">Quantization</td><td className="mono">{sys.model.quantization} ({sys.model.file_size_gb} GB)</td></tr>
                <tr><td className="mono">Parameters</td><td>LM: {sys.model.parameters_lm} · Vision: {sys.model.parameters_vision}</td></tr>
                <tr><td className="mono">License</td><td>{sys.model.license}</td></tr>
                <tr><td className="mono">Runtime</td><td>{sys.model.runtime} · n_ctx={sys.model.n_ctx} · threads={sys.model.n_threads}</td></tr>
                <tr><td className="mono">Embeddings</td><td>{sys.embedding.name} ({sys.embedding.dimensions}-dim, {sys.embedding.license})</td></tr>
                <tr><td className="mono">GPU Status</td><td>{sys.gpu_note}</td></tr>
              </tbody>
            </table>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <span className="panel-title"><Lock size={13} style={{ verticalAlign: 'middle' }} /> Privacy &amp; Local Boundary</span>
            <span className="tag tag-verified"><ShieldCheck size={11} /> Local-Only</span>
          </div>
          <div className="panel-body">
            <table className="data-table">
              <tbody>
                <tr><td className="mono" style={{ width: 165 }}>API Binding</td><td className="mono">{sys.privacy.bind_host}</td></tr>
                <tr><td className="mono">Cloud LLM Calls</td><td><span className="tag tag-verified">DISABLED (0)</span></td></tr>
                <tr><td className="mono">Remote Embeddings</td><td><span className="tag tag-verified">DISABLED (0)</span></td></tr>
                <tr><td className="mono">Telemetry</td><td><span className="tag tag-verified">DISABLED</span></td></tr>
                <tr><td className="mono">FAISS Indexes</td><td className="mono">{sys.vector_store.index_count} ({sys.vector_store.total_size_mb} MB)</td></tr>
                <tr><td className="mono">OS / Python</td><td className="mono">{sys.os} · Python {sys.python_version}</td></tr>
              </tbody>
            </table>
            <p style={{ fontSize: 12, color: 'var(--ink-secondary)', marginTop: 12, lineHeight: 1.5 }}>
              <HardDrive size={12} style={{ verticalAlign: 'middle' }} /> {sys.privacy.security_note}
            </p>
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <span className="panel-title">Recent Local Runtime Logs</span>
          <span className="mono" style={{ fontSize: 11, color: 'var(--ink-muted)' }}>{logs.length} entries</span>
        </div>
        <div className="data-table-wrap" style={{ border: 'none' }}>
          <table className="data-table">
            <thead>
              <tr><th>Time (UTC)</th><th>Level</th><th>Component</th><th>Message</th></tr>
            </thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="mono" style={{ fontSize: 11, whiteSpace: 'nowrap' }}>{l.created_at?.replace('T', ' ').slice(0, 19)}</td>
                  <td><span className={`tag ${l.level === 'ERROR' ? 'tag-abstain' : 'tag-info'}`}>{l.level}</span></td>
                  <td className="mono" style={{ fontSize: 11 }}>{l.component}</td>
                  <td style={{ fontSize: 12 }}>{l.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Activity,
  Building2,
  FileText,
  FlaskConical,
  GitCompare,
  Menu,
  MessageSquareText,
  Presentation,
  X,
} from 'lucide-react';
import { api, DocumentRecord, SystemSnapshot } from '../services/api';
import { WorkspaceView } from '../features/workspace/WorkspaceView';
import { DocumentsView } from '../features/documents/DocumentsView';
import { EvaluationView } from '../features/evaluation/EvaluationView';
import { ExperimentsView } from '../features/experiments/ExperimentsView';
import { UniversitiesView } from '../features/universities/UniversitiesView';
import { SystemView } from '../features/system/SystemView';
import { PitchView } from '../features/pitch/PitchView';

type ViewId = 'workspace' | 'documents' | 'evaluation' | 'experiments' | 'universities' | 'system' | 'pitch';

const NAV_ITEMS: { id: ViewId; label: string; group: string; icon: React.ReactNode }[] = [
  { id: 'workspace', label: 'Ask & Verify', group: 'Core RAG', icon: <MessageSquareText size={15} /> },
  { id: 'documents', label: 'Document Library', group: 'Core RAG', icon: <FileText size={15} /> },
  { id: 'evaluation', label: 'Evaluation Lab', group: 'Measure', icon: <FlaskConical size={15} /> },
  { id: 'experiments', label: 'Before / After', group: 'Measure', icon: <GitCompare size={15} /> },
  { id: 'universities', label: 'India Top 25', group: 'Research', icon: <Building2 size={15} /> },
  { id: 'pitch', label: '3-Min Pitch', group: 'Delivery', icon: <Presentation size={15} /> },
  { id: 'system', label: 'System & Privacy', group: 'Delivery', icon: <Activity size={15} /> },
];

export const App: React.FC = () => {
  const [view, setView] = useState<ViewId>('workspace');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [system, setSystem] = useState<SystemSnapshot | null>(null);

  const refreshDocs = () => {
    api.getDocuments().then((d) => setDocuments(d.documents || [])).catch(() => {});
  };

  useEffect(() => {
    refreshDocs();
    api.getSystem().then(setSystem).catch(() => {});
  }, []);

  const currentNav = NAV_ITEMS.find((n) => n.id === view)!;

  return (
    <div className="app-shell">
      <aside className={`nav-rail ${mobileOpen ? 'open' : ''}`} aria-label="Main navigation">
        <div className="brand-block">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span className="brand-mark">
              <span className="brand-dot" />
              Veritas Edge
            </span>
            {mobileOpen && (
              <button className="btn btn-sm" onClick={() => setMobileOpen(false)} aria-label="Close navigation">
                <X size={14} />
              </button>
            )}
          </div>
          <div className="brand-sub">On-Device AI Research Instrument</div>
        </div>

        <nav className="nav-list">
          {['Core RAG', 'Measure', 'Research', 'Delivery'].map((grp) => (
            <React.Fragment key={grp}>
              <div className="nav-section-label">{grp}</div>
              {NAV_ITEMS.filter((i) => i.group === grp).map((item) => (
                <button
                  key={item.id}
                  className={`nav-item ${view === item.id ? 'active' : ''}`}
                  onClick={() => {
                    setView(item.id);
                    setMobileOpen(false);
                  }}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </button>
              ))}
            </React.Fragment>
          ))}
        </nav>

        <div className="nav-footer">
          <div className="local-indicator">
            <span className="local-indicator-dot" />
            100% LOCAL · 127.0.0.1
          </div>
          <div>{system?.model.name || 'Ministral 3 3B Instruct'}</div>
          <div>{system?.model.quantization || 'Q4_K_M'} · {system?.model.parameters_combined || '< 4B'}</div>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="topbar-title-group">
            <button className="mobile-menu-btn" onClick={() => setMobileOpen(true)} aria-label="Open menu">
              <Menu size={16} />
            </button>
            <span className="topbar-title">{currentNav.label}</span>
            <span className="topbar-meta">
              {documents.length} PDF{documents.length === 1 ? '' : 's'} indexed · zero cloud LLM calls
            </span>
          </div>
          <div className="topbar-right">
            {system && (
              <span className={`tag mono ${system.model.loaded ? 'tag-verified' : 'tag-info'}`}>
                LLM: {system.model.loaded ? 'READY' : 'LAZY IDLE'}
              </span>
            )}
            <span className="tag mono">
              {system ? `${system.ram_available_gb} GB free RAM` : 'Local'}
            </span>
          </div>
        </header>

        <AnimatePresence mode="wait">
          <motion.main
            key={view}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.14 }}
            style={{ flex: 1 }}
          >
            {view === 'workspace' && <WorkspaceView documents={documents} />}
            {view === 'documents' && <DocumentsView documents={documents} onRefresh={refreshDocs} />}
            {view === 'evaluation' && <EvaluationView />}
            {view === 'experiments' && <ExperimentsView />}
            {view === 'universities' && <UniversitiesView />}
            {view === 'pitch' && <PitchView />}
            {view === 'system' && <SystemView />}
          </motion.main>
        </AnimatePresence>
      </div>
    </div>
  );
};

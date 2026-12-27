export interface DocumentRecord {
  id: string;
  title: string;
  filename: string;
  sha256: string;
  file_size_bytes: number;
  page_count: number;
  non_empty_pages: number;
  chunk_count: number;
  source_url?: string;
  publication_info?: string;
  license_info?: string;
  retrieval_date?: string;
  status: string;
  needs_ocr: number;
  chunk_size: number;
  chunk_overlap: number;
  created_at: string;
  last_accessed_at: string;
}

export interface Citation {
  document_id: string;
  document_title: string;
  page_number: number;
  passage: string;
  chunk_id: string | null;
  section_heading: string | null;
  verified: boolean;
  verification_reason: string;
  overlap_score: number;
}

export interface RetrievedChunk {
  chunk_id: string;
  page_number: number;
  section_heading: string;
  text: string;
  dense_score: number;
  lexical_score: number;
  combined_score: number;
  rank: number;
  retrieval_mode: string;
}

export interface QueryResponse {
  conversation_id: string;
  message_id: string;
  document_id: string;
  document_title: string;
  question: string;
  answer: string;
  abstained: boolean;
  grounding_status: 'grounded' | 'partial' | 'abstained' | 'unverified';
  citations: Citation[];
  latency_ms: number;
  memory_rss_mb: number;
  model_name: string;
  tokens_completion?: number;
  retrieval_trace: {
    mode: string;
    top_k: number;
    total_chunks_searched: number;
    top_dense_score: number;
    top_combined_score: number;
    pages_retrieved: number[];
    chunks: RetrievedChunk[];
  };
}

export interface SystemSnapshot {
  os: string;
  os_version: string;
  machine: string;
  processor: string;
  python_version: string;
  cpu_cores_physical: number;
  cpu_cores_logical: number;
  cpu_usage_pct: number;
  ram_total_gb: number;
  ram_used_gb: number;
  ram_available_gb: number;
  ram_percent: number;
  process_rss_mb: number;
  disk_total_gb: number;
  disk_free_gb: number;
  gpu_detected: boolean;
  gpu_note: string;
  model: {
    name: string;
    repo: string;
    revision: string;
    quantization: string;
    filename: string;
    license: string;
    parameters_lm: string;
    parameters_vision: string;
    parameters_combined: string;
    file_size_gb: number;
    sha256: string;
    runtime: string;
    file_present: boolean;
    loaded: boolean;
    load_time_s: number | null;
    load_rss_mb: number | null;
    n_ctx: number;
    n_threads: number;
  };
  embedding: {
    name: string;
    license: string;
    dimensions: number;
    runtime: string;
  };
  vector_store: {
    index_count: number;
    total_size_mb: number;
    index_dir: string;
    embedding_model: string;
    embedding_loaded: boolean;
  };
  privacy: {
    bind_host: string;
    external_llm_calls: boolean;
    external_embedding_calls: boolean;
    telemetry_enabled: boolean;
    local_data_dir: string;
    sqlite_db_path: string;
    security_note: string;
  };
}

export interface UniversityRecord {
  id: string;
  rank: number;
  name: string;
  category: string;
  state: string;
  city: string;
  website: string;
  eligibility_evidence: string;
  highlights: string;
  ratings: Record<string, number>;
  weighted_scores: Record<string, number>;
  overall_score: number;
  evidence_completeness_pct: number;
  evidence_flags: Record<string, boolean>;
  sources: { title: string; url: string; accessed: string }[];
}

export const api = {
  async getSystem(): Promise<SystemSnapshot> {
    const r = await fetch('/api/system');
    if (!r.ok) throw new Error('Failed to load system status');
    return r.json();
  },
  async loadModel() {
    const r = await fetch('/api/model/load', { method: 'POST' });
    if (!r.ok) throw new Error((await r.json()).detail || 'Model load failed');
    return r.json();
  },
  async unloadModel() {
    const r = await fetch('/api/model/unload', { method: 'POST' });
    if (!r.ok) throw new Error('Model unload failed');
    return r.json();
  },
  async getLogs(limit = 50) {
    const r = await fetch(`/api/logs?limit=${limit}`);
    return r.json();
  },
  async getDocuments(): Promise<{ documents: DocumentRecord[] }> {
    const r = await fetch('/api/documents');
    if (!r.ok) throw new Error('Failed to fetch documents');
    return r.json();
  },
  async uploadDocument(formData: FormData) {
    const r = await fetch('/api/documents/upload', { method: 'POST', body: formData });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || 'Upload failed');
    return data;
  },
  async reindexDocument(docId: string, chunk_size: number, chunk_overlap: number) {
    const r = await fetch(`/api/documents/${docId}/reindex`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chunk_size, chunk_overlap }),
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || 'Re-index failed');
    return data;
  },
  async deleteDocument(docId: string) {
    const r = await fetch(`/api/documents/${docId}`, { method: 'DELETE' });
    if (!r.ok) throw new Error('Delete failed');
    return r.json();
  },
  async getPageText(docId: string, pageNumber: number) {
    const r = await fetch(`/api/documents/${docId}/pages/${pageNumber}`);
    if (!r.ok) throw new Error('Failed to fetch page text');
    return r.json();
  },
  async queryDocument(payload: {
    document_id: string;
    question: string;
    conversation_id?: string | null;
    top_k: number;
    retrieval_mode: 'dense' | 'hybrid';
    max_tokens?: number;
  }): Promise<QueryResponse> {
    const r = await fetch('/api/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || 'Query failed');
    return data;
  },
  async getEvalQuestions() {
    const r = await fetch('/api/evaluation/questions');
    return r.json();
  },
  async getEvalArtifacts() {
    const r = await fetch('/api/evaluation/artifacts');
    return r.json();
  },
  async getUniversities() {
    const r = await fetch('/api/universities');
    return r.json();
  },
  async getPitch() {
    const r = await fetch('/api/pitch');
    return r.json();
  },
};

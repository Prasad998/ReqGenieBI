import React, { useEffect, useState, useCallback } from "react";
import { RefreshCw, Database, FileText } from "lucide-react";
import { getKbMetadata, getKbFiles, getKbStatus } from "../../../utils/api";
import StatCard from "../shared/StatCard";

const DOMAIN = "Pharma";
const PAGE_SIZE = 15;

export default function OverviewTab() {
  const [metadata, setMetadata] = useState(null);
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const [files, setFiles] = useState([]);
  const [filesTotal, setFilesTotal] = useState(0);
  const [typeFilter, setTypeFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [filesLoading, setFilesLoading] = useState(false);

  const loadMetadata = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [meta, kbStatus] = await Promise.all([getKbMetadata(DOMAIN), getKbStatus()]);
      setMetadata(meta);
      setStatus(kbStatus);
    } catch (e) {
      setError(String(e.message || e));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadFiles = useCallback(async () => {
    setFilesLoading(true);
    try {
      const res = await getKbFiles({ domain: DOMAIN, documentType: typeFilter || undefined, limit: PAGE_SIZE, offset });
      setFiles(res.files || []);
      setFilesTotal(res.total || 0);
    } catch (e) {
      setError(String(e.message || e));
    } finally {
      setFilesLoading(false);
    }
  }, [typeFilter, offset]);

  useEffect(() => { loadMetadata(); }, [loadMetadata]);
  useEffect(() => { loadFiles(); }, [loadFiles]);

  const docTypes = metadata?.documents_by_type ? Object.keys(metadata.documents_by_type) : [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-800 flex items-center gap-2">
          <Database size={18} /> Knowledge Base Overview
        </h2>
        <button
          onClick={loadMetadata}
          className="flex items-center gap-1 text-sm px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-50"
        >
          <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
        </button>
      </div>

      {error && <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</div>}

      {status?.knowledge_base_subjects && (
        <div>
          <div className="text-sm font-medium text-slate-600 mb-2">Active backend per subject</div>
          <div className="flex flex-wrap gap-2">
            {status.knowledge_base_subjects.map((s) => (
              <span key={s.subject} className="text-xs px-2.5 py-1 rounded-full bg-slate-100 border border-slate-300">
                {s.subject}: <span className="font-semibold">{s.backend}</span>
              </span>
            ))}
          </div>
        </div>
      )}

      {metadata && (
        <>
          <div className="flex flex-wrap gap-3">
            <StatCard label="Documents in manifest" value={metadata.total_documents_in_manifest} />
            <StatCard
              label="Physically present"
              value={metadata.documents_physically_present}
              tone={metadata.documents_physically_present < metadata.total_documents_in_manifest ? "warn" : "good"}
            />
            <StatCard label="Relationships" value={metadata.total_relationships} />
            <StatCard label="Golden questions" value={metadata.golden_dataset?.total_questions} />
            <StatCard label="Ingested chunks" value={metadata.ingested_chunks_info?.n_chunks} />
          </div>

          {metadata.documents_physically_present < metadata.total_documents_in_manifest && (
            <div className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
              Only {metadata.documents_physically_present} of {metadata.total_documents_in_manifest} documents are
              physically present on disk (this project ships a sample). See synthetic_enterprise_dataset/SAMPLE_NOTE.md
              to regenerate the full corpus.
            </div>
          )}

          <div>
            <div className="text-sm font-medium text-slate-600 mb-2">Documents by type</div>
            <div className="flex flex-wrap gap-2">
              {Object.entries(metadata.documents_by_type || {}).map(([type, count]) => (
                <button
                  key={type}
                  onClick={() => { setTypeFilter(type === typeFilter ? "" : type); setOffset(0); }}
                  className={`text-xs px-2.5 py-1 rounded-full border transition ${
                    typeFilter === type
                      ? "bg-slate-800 text-white border-slate-800"
                      : "bg-white border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  {type}: {count}
                </button>
              ))}
            </div>
          </div>

          {metadata.golden_dataset?.by_category && (
            <div>
              <div className="text-sm font-medium text-slate-600 mb-2">Golden dataset by category</div>
              <div className="flex flex-wrap gap-2">
                {Object.entries(metadata.golden_dataset.by_category).map(([cat, count]) => (
                  <span key={cat} className="text-xs px-2.5 py-1 rounded-full bg-blue-50 border border-blue-200">
                    {cat}: {count}
                  </span>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      <div>
        <div className="flex items-center justify-between mb-2">
          <div className="text-sm font-medium text-slate-600 flex items-center gap-1">
            <FileText size={14} /> Files {typeFilter && <>— filtered: {typeFilter}</>}
          </div>
          <div className="text-xs text-slate-500">
            {filesTotal > 0 ? `${offset + 1}-${Math.min(offset + PAGE_SIZE, filesTotal)} of ${filesTotal}` : ""}
          </div>
        </div>

        <div className="overflow-x-auto border border-slate-200 rounded-lg">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="text-left px-3 py-2">Document ID</th>
                <th className="text-left px-3 py-2">Type</th>
                <th className="text-left px-3 py-2">Project</th>
                <th className="text-left px-3 py-2">Title</th>
                <th className="text-left px-3 py-2">On disk?</th>
              </tr>
            </thead>
            <tbody>
              {filesLoading ? (
                <tr><td colSpan={5} className="px-3 py-4 text-center text-slate-400">Loading…</td></tr>
              ) : files.length === 0 ? (
                <tr><td colSpan={5} className="px-3 py-4 text-center text-slate-400">No files found.</td></tr>
              ) : (
                files.map((f) => (
                  <tr key={f.document_id} className="border-t border-slate-100">
                    <td className="px-3 py-2 font-mono text-xs">{f.document_id}</td>
                    <td className="px-3 py-2">{f.document_type}</td>
                    <td className="px-3 py-2 text-xs">{f.project}</td>
                    <td className="px-3 py-2 text-xs truncate max-w-[280px]" title={f.title}>{f.title}</td>
                    <td className="px-3 py-2">
                      {f.file_present_on_disk ? (
                        <span className="text-green-700 text-xs">✓ yes</span>
                      ) : (
                        <span className="text-slate-400 text-xs">not sampled</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-end gap-2 mt-2">
          <button
            disabled={offset === 0}
            onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
            className="text-xs px-3 py-1 rounded border border-slate-300 disabled:opacity-40"
          >
            Prev
          </button>
          <button
            disabled={offset + PAGE_SIZE >= filesTotal}
            onClick={() => setOffset(offset + PAGE_SIZE)}
            className="text-xs px-3 py-1 rounded border border-slate-300 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}

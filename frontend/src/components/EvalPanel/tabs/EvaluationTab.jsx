import React, { useState } from "react";
import { BarChart3, Loader2, PlayCircle } from "lucide-react";
import { runRetrievalEval, runFullEval } from "../../../utils/api";

export default function EvaluationTab() {
  const [mode, setMode] = useState("retrieval"); // "retrieval" | "full"
  const [k, setK] = useState(5);
  const [useReranker, setUseReranker] = useState(false);
  const [maxQuestions, setMaxQuestions] = useState(20);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [elapsedS, setElapsedS] = useState(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    const t0 = performance.now();
    try {
      const res = mode === "retrieval"
        ? await runRetrievalEval({ domain: "Pharma", k, useReranker })
        : await runFullEval({ domain: "Pharma", k, useReranker, maxQuestions });
      setResult(res);
    } catch (e) {
      setError(String(e.message || e));
    } finally {
      setElapsedS(((performance.now() - t0) / 1000).toFixed(1));
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-slate-800 flex items-center gap-2">
        <BarChart3 size={18} /> Evaluation Runner
      </h2>

      <div className="flex gap-2">
        <button
          onClick={() => setMode("retrieval")}
          className={`text-sm px-3 py-1.5 rounded-lg border ${mode === "retrieval" ? "bg-slate-800 text-white border-slate-800" : "border-slate-300"}`}
        >
          Retrieval-only (fast)
        </button>
        <button
          onClick={() => setMode("full")}
          className={`text-sm px-3 py-1.5 rounded-lg border ${mode === "full" ? "bg-slate-800 text-white border-slate-800" : "border-slate-300"}`}
        >
          Full pipeline (retrieval + generation)
        </button>
      </div>

      <p className="text-sm text-slate-500">
        {mode === "retrieval"
          ? "Recall@K / Precision@K / MRR / NDCG against all 120 golden questions — no LLM calls, always fast."
          : "Adds Context Relevance / Answer Correctness / Faithfulness (lexical-overlap proxies unless a real LLM is configured). Makes one LLM call per answerable question if Azure credentials are set — capped below to stay responsive."}
      </p>

      <div className="flex flex-wrap items-center gap-4 text-sm">
        <label className="flex items-center gap-2">
          k: <input type="number" min={1} max={20} value={k} onChange={(e) => setK(Number(e.target.value))} className="w-16 border border-slate-300 rounded px-2 py-1" />
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={useReranker} onChange={(e) => setUseReranker(e.target.checked)} />
          Use reranker
        </label>
        {mode === "full" && (
          <label className="flex items-center gap-2">
            Max questions:
            <input type="number" min={1} max={120} value={maxQuestions} onChange={(e) => setMaxQuestions(Number(e.target.value))} className="w-20 border border-slate-300 rounded px-2 py-1" />
            <span className="text-xs text-slate-400">(120 = full golden set, slower)</span>
          </label>
        )}
        <button
          onClick={run}
          disabled={loading}
          className="flex items-center gap-2 bg-slate-800 text-white px-4 py-1.5 rounded-lg text-sm hover:bg-slate-700 disabled:opacity-50 ml-auto"
        >
          {loading ? <Loader2 size={14} className="animate-spin" /> : <PlayCircle size={14} />}
          Run eval
        </button>
      </div>

      {error && <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</div>}

      {result && mode === "retrieval" && (
        <div className="space-y-3">
          <div className="text-xs text-slate-500">backend: {result.backend} · elapsed: {elapsedS}s</div>
          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th className="text-left px-3 py-2">Metric</th>
                  <th className="text-left px-3 py-2">Overall</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(result.overall || {}).map(([k2, v]) => (
                  <tr key={k2} className="border-t border-slate-100">
                    <td className="px-3 py-2 font-mono text-xs">{k2}</td>
                    <td className="px-3 py-2">{v === null ? "—" : String(v)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {result.by_category && (
            <details className="text-sm">
              <summary className="cursor-pointer text-slate-600">By category</summary>
              <pre className="text-xs bg-slate-50 border border-slate-200 rounded p-3 mt-2 overflow-x-auto">
                {JSON.stringify(result.by_category, null, 2)}
              </pre>
            </details>
          )}
        </div>
      )}

      {result && mode === "full" && (
        <div className="space-y-2">
          <div className="text-xs text-slate-500">
            backend: {result.backend} · questions used: {result.n_questions_used} · elapsed: {elapsedS}s
            {result.generation_methods_seen?.length > 0 && <> · generation: {result.generation_methods_seen.join(", ")}</>}
          </div>
          {result.generation_methods_seen && !result.generation_methods_seen.includes("llm") && (
            <div className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded px-3 py-2">
              Generation method was extractive_fallback, not llm — Faithfulness will trivially score near 1.0
              (see docs/EVALUATION.md). Configure Azure OpenAI credentials for a real generation signal.
            </div>
          )}
          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-sm">
              <tbody>
                {Object.entries(result)
                  .filter(([k2]) => !["generation_methods_seen", "backend", "n_questions_used"].includes(k2))
                  .map(([k2, v]) => (
                    <tr key={k2} className="border-t border-slate-100">
                      <td className="px-3 py-2 font-mono text-xs text-slate-500">{k2}</td>
                      <td className="px-3 py-2">{v === null ? "—" : String(v)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

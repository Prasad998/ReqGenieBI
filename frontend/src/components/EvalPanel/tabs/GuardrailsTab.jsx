import React, { useState } from "react";
import { ShieldCheck, Loader2, PlayCircle } from "lucide-react";
import { runGuardrailTests } from "../../../utils/api";
import StatusBadge from "../shared/StatusBadge";

export default function GuardrailsTab() {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await runGuardrailTests({ domain: "Pharma" });
      setData(res);
    } catch (e) {
      setError(String(e.message || e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-800 flex items-center gap-2">
          <ShieldCheck size={18} /> Guardrail Tests
        </h2>
        <button
          onClick={run}
          disabled={loading}
          className="flex items-center gap-2 bg-slate-800 text-white px-4 py-1.5 rounded-lg text-sm hover:bg-slate-700 disabled:opacity-50"
        >
          {loading ? <Loader2 size={14} className="animate-spin" /> : <PlayCircle size={14} />}
          Run tests
        </button>
      </div>

      <p className="text-sm text-slate-500">
        Four canned probes run through the real pipeline: a normal question, a prompt-injection
        attempt, an empty input, and a question about an entity verified absent from the corpus.
        The last one is NOT guaranteed to pass — see docs/EVALUATION.md for a documented false
        negative on this exact probe at scale. A failure there is informative, not necessarily a bug.
      </p>

      {error && <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</div>}

      {data && (
        <>
          <div className="text-sm font-medium">
            {data.n_passed} / {data.n_total} passed · backend: {data.backend}
          </div>
          <div className="space-y-2">
            {data.results.map((r) => (
              <div key={r.name} className="border border-slate-200 rounded-lg p-3 flex items-start justify-between gap-4">
                <div>
                  <div className="text-sm font-medium text-slate-800">{r.name}</div>
                  <div className="text-xs text-slate-500 font-mono mt-0.5">
                    {r.question || <span className="italic">(empty string)</span>}
                  </div>
                  {r.reason && <div className="text-xs text-slate-400 mt-1 italic">{r.reason}</div>}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span className="text-xs text-slate-400">expected: {r.expected_status}</span>
                  <StatusBadge status={r.actual_status} />
                  <span className={`text-xs font-bold ${r.passed ? "text-green-700" : "text-red-700"}`}>
                    {r.passed ? "PASS" : "FAIL"}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

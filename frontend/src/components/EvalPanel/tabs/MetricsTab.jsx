import React, { useEffect, useState, useCallback } from "react";
import { Activity, RefreshCw } from "lucide-react";
import { getMetricsSummary } from "../../../utils/api";
import StatCard from "../shared/StatCard";

const POLL_MS = 10000;

export default function MetricsTab() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getMetricsSummary();
      setData(res);
      setError(null);
    } catch (e) {
      setError(String(e.message || e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    if (!autoRefresh) return;
    const id = setInterval(load, POLL_MS);
    return () => clearInterval(id);
  }, [load, autoRefresh]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-800 flex items-center gap-2">
          <Activity size={18} /> Live Metrics
        </h2>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-1.5 text-xs text-slate-500">
            <input type="checkbox" checked={autoRefresh} onChange={(e) => setAutoRefresh(e.target.checked)} />
            Auto-refresh every 10s
          </label>
          <button onClick={load} className="flex items-center gap-1 text-sm px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-50">
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
          </button>
        </div>
      </div>

      <p className="text-sm text-slate-500">
        Rolling summary of the last 500 /rag/query calls, in this server process only (resets on
        restart, not shared across multiple worker processes — see services/observability/metrics.py).
        Ask some questions in the Query tab, or run a load test, then come back here.
      </p>

      {error && <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</div>}

      {data && (
        data.n_requests === 0 ? (
          <div className="text-sm text-slate-400 italic">No requests recorded yet.</div>
        ) : (
          <div className="flex flex-wrap gap-3">
            <StatCard label="Requests tracked" value={data.n_requests} />
            <StatCard label="Avg latency" value={data.avg_total_latency_ms} suffix=" ms" />
            <StatCard label="p95 latency" value={data.p95_total_latency_ms} suffix=" ms" tone="warn" />
            <StatCard
              label="Cache hit rate"
              value={data.cache_hit_rate !== null ? (data.cache_hit_rate * 100).toFixed(1) : null}
              suffix="%"
              tone="good"
            />
            <StatCard
              label="Error rate"
              value={data.error_rate !== null ? (data.error_rate * 100).toFixed(1) : null}
              suffix="%"
              tone={data.error_rate > 0 ? "bad" : "good"}
            />
            <StatCard
              label="Abstention rate"
              value={data.abstention_rate !== null ? (data.abstention_rate * 100).toFixed(1) : null}
              suffix="%"
            />
            <StatCard
              label="Fallback rate"
              value={data.fallback_rate !== null ? (data.fallback_rate * 100).toFixed(1) : null}
              suffix="%"
              tone={data.fallback_rate > 0 ? "warn" : "good"}
            />
          </div>
        )
      )}
    </div>
  );
}

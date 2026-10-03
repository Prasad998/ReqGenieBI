import React, { useState } from "react";
import { Zap, Loader2, PlayCircle } from "lucide-react";
import { runLoadTest } from "../../../utils/api";
import StatCard from "../shared/StatCard";

export default function LoadTestTab() {
  const [question, setQuestion] = useState("What is the load frequency for DIM_PATIENT?");
  const [nRequests, setNRequests] = useState(20);
  const [concurrency, setConcurrency] = useState(5);
  const [useCache, setUseCache] = useState(false);
  const [useReranker, setUseReranker] = useState(true);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await runLoadTest({
        domain: "Pharma", question, nRequests, concurrency, useCache, useReranker,
      });
      setResult(res);
    } catch (e) {
      setError(String(e.message || e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-slate-800 flex items-center gap-2">
        <Zap size={18} /> Load Test
      </h2>
      <p className="text-sm text-slate-500">
        Not the same as locustfile.py — that drives the real deployed API over HTTP with Locust's
        exact 50-user/5-per-sec parameters and was never run against a live server in this
        project's history. This is a lighter, always-available substitute: real concurrency,
        in-process, against the actual RAG pipeline — gives real p95/p99 numbers without needing a
        separate Locust process.
      </p>

      <textarea
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        rows={2}
        className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
      />

      <div className="flex flex-wrap items-center gap-4 text-sm">
        <label className="flex items-center gap-2">
          Requests:
          <input type="number" min={1} max={200} value={nRequests} onChange={(e) => setNRequests(Number(e.target.value))} className="w-20 border border-slate-300 rounded px-2 py-1" />
        </label>
        <label className="flex items-center gap-2">
          Concurrency:
          <input type="number" min={1} max={50} value={concurrency} onChange={(e) => setConcurrency(Number(e.target.value))} className="w-20 border border-slate-300 rounded px-2 py-1" />
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={useReranker} onChange={(e) => setUseReranker(e.target.checked)} />
          Reranker
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={useCache} onChange={(e) => setUseCache(e.target.checked)} />
          Use cache (compares cached vs uncached latency)
        </label>
        <button
          onClick={run}
          disabled={loading}
          className="flex items-center gap-2 bg-slate-800 text-white px-4 py-1.5 rounded-lg text-sm hover:bg-slate-700 disabled:opacity-50 ml-auto"
        >
          {loading ? <Loader2 size={14} className="animate-spin" /> : <PlayCircle size={14} />}
          Run load test
        </button>
      </div>

      {error && <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</div>}

      {result && (
        <div className="space-y-3">
          <div className="text-xs text-slate-500">
            backend: {result.backend} · {result.n_requests} requests · concurrency {result.concurrency} · cache {result.used_cache ? "on" : "off"}
          </div>
          <div className="flex flex-wrap gap-3">
            <StatCard label="Requests/sec" value={result.requests_per_sec} />
            <StatCard label="Avg latency" value={result.avg_latency_ms} suffix=" ms" />
            <StatCard label="Median latency" value={result.median_latency_ms} suffix=" ms" />
            <StatCard label="p95 latency" value={result.p95_latency_ms} suffix=" ms" tone="warn" />
            <StatCard label="p99 latency" value={result.p99_latency_ms} suffix=" ms" tone="warn" />
            <StatCard label="Min / Max" value={`${result.min_latency_ms} / ${result.max_latency_ms}`} suffix=" ms" />
            <StatCard
              label="Failure rate"
              value={result.failure_rate !== null ? (result.failure_rate * 100).toFixed(1) : null}
              suffix="%"
              tone={result.failure_rate > 0 ? "bad" : "good"}
            />
          </div>
        </div>
      )}
    </div>
  );
}

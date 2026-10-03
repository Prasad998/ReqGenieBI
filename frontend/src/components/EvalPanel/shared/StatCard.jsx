import React from "react";

export default function StatCard({ label, value, suffix = "", tone = "default" }) {
  const toneClass =
    tone === "good" ? "text-green-700" :
    tone === "bad" ? "text-red-700" :
    tone === "warn" ? "text-yellow-700" :
    "text-slate-800";

  return (
    <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm min-w-[140px]">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`text-2xl font-bold ${toneClass}`}>
        {value === null || value === undefined ? "—" : value}
        {value !== null && value !== undefined ? suffix : ""}
      </div>
    </div>
  );
}

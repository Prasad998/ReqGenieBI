import React from "react";

const STYLES = {
  ok: "bg-green-100 text-green-800 border-green-300",
  pass: "bg-green-100 text-green-800 border-green-300",
  abstained: "bg-yellow-100 text-yellow-800 border-yellow-300",
  rejected: "bg-red-100 text-red-800 border-red-300",
  fail: "bg-red-100 text-red-800 border-red-300",
  generation_failed: "bg-red-100 text-red-800 border-red-300",
  unknown: "bg-gray-100 text-gray-700 border-gray-300",
};

export default function StatusBadge({ status }) {
  const key = (status || "unknown").toLowerCase();
  const style = STYLES[key] || STYLES.unknown;
  return (
    <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-semibold border ${style}`}>
      {status}
    </span>
  );
}

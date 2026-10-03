// src/components/Revisor/AlertBanner.jsx
import React from "react";
import { CheckCircle, AlertCircle } from "lucide-react";

export default function AlertBanner({ type = "success", message = "" }) {
  const isSuccess = type === "success";
  return (
    <div className={`px-3 py-2 rounded-md text-sm border ${isSuccess ? "bg-green-50 text-green-800 border-green-200" : "bg-red-50 text-red-800 border-red-200"}`}>
      <div className="flex items-center gap-2">
        {isSuccess ? <CheckCircle className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
        <span>{message}</span>
      </div>
    </div>
  );
}

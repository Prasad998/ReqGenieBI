//C:\Users\A8144\OneDrive - Axtria\Documents\GenAIproject\27-1\Requirement_genie_bi\frontend\src\components\Genie\FileUpload.jsx
import React from "react";
import uploadIcon from "../../assets/upload.svg";

export default function FileUpload({ files = [], onFiles, isDragging, setIsDragging, fileInputRef }) {
  return (
    <div>
      <input ref={fileInputRef} type="file" accept=".doc,.docx,.txt" multiple className="hidden" onChange={(e) => onFiles(Array.from(e.target.files || []))} />
      <div onClick={() => fileInputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
        onDragLeave={(e) => { e.preventDefault(); setIsDragging(false); }}
        onDrop={(e) => { e.preventDefault(); setIsDragging(false); onFiles(Array.from(e.dataTransfer.files || [])); }}
        className={`mt-2 rounded-xl border-2 border-dashed px-4 py-6 bg-[#F8FAFC] flex flex-col gap-3 text-left cursor-pointer transition ${isDragging ? "border-[#0297EE] bg-blue-50" : "border-slate-300 hover:border-[#0297EE]"}`}
      >
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="flex items-start gap-3">
            <img src={uploadIcon} className="h-8 w-8" alt="upload" />
            <div>
              <p className="text-xs font-medium text-slate-700">Drag & drop or <span className="text-slate-700">Click to choose files</span></p>
              <p className="mt-1 text-xs text-slate-500">Accepts .doc, .docx, .txt - max 10 MB each</p>
            </div>
          </div>

          <button type="button" onClick={(e) => { e.stopPropagation(); fileInputRef.current?.click(); }} className="inline-flex items-center justify-center px-4 py-2 rounded-lg text-sm font-medium shadow-sm" style={{ background: "#0297EE", color: "#fff" }}>
            Choose file
          </button>
        </div>

        {files.length > 0 && (
          <div className="mt-3 w-full max-w-3xl rounded-md bg-white border border-slate-200 px-3 py-2 text-left">
            <p className="text-xs font-semibold text-slate-700 mb-2">Selected file(s)</p>
            <ul className="space-y-2 max-h-48 overflow-auto">
              {files.map((f, i) => (
                <li key={`${f.name}-${i}`} className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-slate-700 truncate">{f.name}</div>
                    <div className="text-xs text-slate-400">{(f.size / 1024).toFixed(1)} KB</div>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}

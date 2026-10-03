//frontend\src\components\Genie\DetailForm.jsx
import React, { useRef } from "react";
import Dropdown from "./Dropdown.jsx";
import FileUpload from "./FileUpload.jsx";

export default function DetailForm({
  clientName, setClientName,
  projectName, setProjectName,
  domain, setDomain,
  prompt, setPrompt,
  transcriptFiles, setTranscriptFiles,
  isDragging, setIsDragging,
  onGenerate, touched, markTouched
}) {
  const fileInputRef = useRef(null);
  const domainOptions = ["Healthcare","Finance","E-Commerce","Sales","Marketing","Operations"];

  const handleFiles = (files) => {
    // keep validation here
    const valid = files.filter(f => f.size <= 10 * 1024 * 1024);
    if (files.length !== valid.length) alert("Some files exceeded 10MB and were skipped.");
    setTranscriptFiles((prev) => {
      const map = new Map(prev.map(p => [`${p.name}::${p.size}`, p]));
      valid.forEach(v => map.set(`${v.name}::${v.size}`, v));
      return Array.from(map.values());
    });
  };

  return (
    <div className="space-y-5 mt-6">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <div>
          <label className="block text-sm font-semibold text-gray-700">Client Name <span className="text-red-500">*</span></label>
          <input value={clientName} onChange={(e) => setClientName(e.target.value)} onBlur={() => markTouched("clientName")}
            className={`mt-1 block w-full rounded-md border px-3 h-10 focus:ring-2 focus:ring-[#00A1FF] ${touched.clientName && !clientName.trim() ? "border-red-300" : "border-gray-200"}`}
            placeholder="Enter Client Name" />
        </div>

        <div>
          <label className="block text-sm font-semibold text-gray-700">Project Name <span className="text-red-500">*</span></label>
          <input value={projectName} onChange={(e) => setProjectName(e.target.value)} onBlur={() => markTouched("projectName")}
            className={`mt-1 block w-full rounded-md border px-3 h-10 focus:ring-2 focus:ring-[#00A1FF] ${touched.projectName && !projectName.trim() ? "border-red-300" : "border-gray-200"}`}
            placeholder="Enter Project Name" />
        </div>

        <div>
          <label className="mb-1 block text-sm font-semibold text-gray-700">Data Source Domain <span className="text-red-500">*</span></label>
          <Dropdown value={domain} onChange={(v) => { setDomain(v); markTouched("domain"); }} options={domainOptions} placeholder="Enter Domain" />
        </div>
      </div>

      <div>
        <label className="block text-sm font-semibold text-gray-700">Prompt (optional)</label>
        <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={4}
          className="mt-1 block w-full rounded-md border px-3 py-2 focus:ring-2 focus:ring-[#00A1FF]" placeholder="Add any specific requirements..." />
      </div>

      <div>
        <label className="block text-sm font-semibold text-gray-700">Upload Requirement Transcript <span className="text-red-500">*</span></label>
        <FileUpload files={transcriptFiles} onFiles={handleFiles} isDragging={isDragging} setIsDragging={setIsDragging} fileInputRef={fileInputRef} />
        {touched.transcript && transcriptFiles.length === 0 && <p className="text-xs text-red-600 mt-1">Transcript is required.</p>}
      </div>

      <div className="mt-6 flex justify-end">
        <button onClick={onGenerate} className="generate-btn" type="button">Generate Requirement Doc</button>
      </div>
    </div>
  );
}

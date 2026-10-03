// src/components/Genie/Genie.jsx
import React, { useRef, useState } from "react";
import upload from "../../assets/upload.svg";
import Dropdown from "./Dropdown";
import { generateRequirements } from "../../utils/api";
import { useNavigate } from "react-router-dom";

export default function Genie() {
  const navigate = useNavigate();

  const [clientName, setClientName] = useState("");
  const [projectName, setProjectName] = useState("");
  const [domain, setDomain] = useState("");
  const [prompt, setPrompt] = useState("");
  const [files, setFiles] = useState([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [supportingFiles, setSupportingFiles] = useState([]);
  const supportingFileRef = useRef(null);


  const fileRef = useRef(null);
  const domainOptions = ["Sales", "Finance", "Marketing", "CallTranscripts"];

  const handleFileChange = (e) => {
    const chosen = Array.from(e.target.files || []);
    setFiles([...chosen]);
  };

  // ✅ MUST be inside Genie()
  const handleGenerate = async () => {
    if (!clientName || !projectName || !domain || files.length === 0) {
      alert("Please fill all required fields.");
      return;
    }

    const fd = new FormData();
    fd.append("client_name", clientName);
    fd.append("project_name", projectName);
    fd.append("domain", domain);
    fd.append("prompt", prompt);
    fd.append("transcript_file", files[0]);

    supportingFiles.forEach((file) => {
      fd.append("supporting_files", file);
    });

    try {
      setIsSubmitting(true);
      const res = await generateRequirements(fd);
      sessionStorage.setItem("previewData", JSON.stringify(res));
      navigate("/preview", {
        state: {
          clientName,
          projectName,
          domain,
          transcriptFile: files[0]?.name,
          supportingFiles: supportingFiles.map(f => f.name),
          result: res,
        },
      });

    } catch (err) {
      console.error("Generation error:", err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="rounded-2xl px-4 py-6 min-h-[320px] w-full mx-auto"
      style={{ background: "#FFFFFFD9", border: "1px solid #00A1FF" }}
    >
      {/* Header */}
      <h2 className="text-lg font-semibold text-gray-800">
        Generate Requirements Documents
      </h2>
      <p className="text-sm text-gray-600 mt-1">
        Fill details, upload transcript(s) and Generate to preview
      </p>

      {/* ---------------- STEP INDICATOR ---------------- */}
      <div className="mt-6 flex justify-center">
        <div className="flex items-center gap-6">
          {/* Step 1 */}
          <button className="flex items-center gap-2">
            <div className="flex h-5 w-5 items-center justify-center rounded-full bg-[#171717] text-white text-xs">
              1
            </div>
            <span className="text-sm font-semibold text-[#171717]">
              Details
            </span>
          </button>

          {/* Dot – dashed – dot */}
          <div className="flex items-center">
            <div className="h-2 w-2 rounded-full bg-[#171717]" />
            <div className="h-px w-12 border-t border-dashed border-[#171717]" />
            <div className="h-2 w-2 rounded-full bg-[#ABABAB]" />
          </div>

          {/* Step 2 */}
          <button className="flex items-center gap-2 opacity-50">
            <div className="flex h-5 w-5 items-center justify-center rounded-full bg-[#ABABAB] text-white text-xs">
              2
            </div>
            <span className="text-sm font-semibold text-[#ABABAB]">
              Preview
            </span>
          </button>
        </div>
      </div>

      {/* ---------------- FORM CONTENT ---------------- */}
      <div className="space-y-6 mt-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <div>
            <label className="text-sm font-semibold text-gray-700">
              Client Name <span className="text-red-500">*</span>
            </label>
            <input
              value={clientName}
              onChange={(e) => setClientName(e.target.value)}
              className="mt-1 w-full border rounded-md px-3 h-10 text-sm"
              placeholder="Enter Client Name"
            />
          </div>

          <div>
            <label className="text-sm font-semibold text-gray-700">
              Project Name <span className="text-red-500">*</span>
            </label>
            <input
              value={projectName}
              onChange={(e) => setProjectName(e.target.value)}
              className="mt-1 w-full border rounded-md px-3 h-10 text-sm"
              placeholder="Enter Project Name"
            />
          </div>

          <div>
            <label className="text-sm font-semibold text-gray-700">
              Data Source Domain <span className="text-red-500">*</span>
            </label>
            <Dropdown
              value={domain}
              onChange={setDomain}
              options={domainOptions}
              placeholder="Select Domain"
              className="mt-1"
            />
          </div>
        </div>

        {/* Prompt */}
        <div>
          <label className="block text-sm font-semibold text-gray-700">
            Prompt (optional)
          </label>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            rows={4}
            className="mt-1 w-full rounded-md border px-3 py-2 text-sm"
            placeholder="Add context or instructions..."
          />
        </div>

        {/* Upload */}
        <div>
          <label className="text-sm font-semibold text-gray-700">
            Upload Requirement Transcript <span className="text-red-500">*</span>
          </label>

          <input
            ref={fileRef}
            type="file"
            className="hidden"
            accept=".doc,.docx,.txt"
            onChange={handleFileChange}
          />

          <div
            className="mt-2 rounded-xl border-2 border-dashed px-4 py-6 bg-[#F8FAFC]"
            onClick={() => fileRef.current.click()}
          >
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div className="flex gap-2">
                <img src={upload} alt="upload" className="h-8" />
                <div>
                  <p className="text-xs font-medium text-slate-700">
                    Drag & drop or <span className="font-semibold">Click to choose files</span>
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Accepts .doc, .docx, .txt — max 10 MB
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  fileRef.current.click();
                }}
                className="px-4 py-2 text-sm rounded-lg"
                style={{ background: "#0297EE", color: "#FFFFFF" }}
              >
                Choose file
              </button>
            </div>

            {files.length > 0 && (
              <div className="mt-3 bg-white border px-3 py-2 rounded-md">
                <p className="text-xs font-semibold text-slate-700 mb-1">
                  Selected file(s)
                </p>
                {files.map((f, i) => (
                  <div key={i} className="flex justify-between text-sm border-b py-1">
                    <span className="truncate">{f.name}</span>
                    <span className="text-xs text-gray-400">
                      {(f.size / 1024).toFixed(1)} KB
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Supporting Documents Upload */}
        <div>
          <label className="text-sm font-semibold text-gray-700">
            Upload Supporting Documents (Optional)
          </label>

          <input
            ref={supportingFileRef}
            type="file"
            className="hidden"
            multiple
            accept=".pdf,.doc,.docx,.xlsx"
            onChange={(e) =>
              setSupportingFiles(Array.from(e.target.files || []))
            }
          />

          <div
            className="mt-2 rounded-xl border-2 border-dashed px-4 py-6 bg-[#F8FAFC] cursor-pointer"
            onClick={() => supportingFileRef.current.click()}
          >
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div className="flex gap-2">
                <img src={upload} alt="upload" className="h-8" />
                <div>
                  <p className="text-xs font-medium text-slate-700">
                    Drag & drop or <span className="font-semibold">Click to choose files</span>
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Accepts PDF, DOCX, XLSX
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  supportingFileRef.current.click();
                }}
                className="px-4 py-2 text-sm rounded-lg"
                style={{ background: "#E9EFFC", color: "#2465EC" }}
              >
                Choose files
              </button>
            </div>

            {supportingFiles.length > 0 && (
              <div className="mt-3 bg-white border px-3 py-2 rounded-md">
                <p className="text-xs font-semibold text-slate-700 mb-1">
                  Selected supporting files
                </p>
                {supportingFiles.map((f, i) => (
                  <div key={i} className="flex justify-between text-sm border-b py-1">
                    <span className="truncate">{f.name}</span>
                    <span className="text-xs text-gray-400">
                      {(f.size / 1024).toFixed(1)} KB
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>



        {/* Submit */}
        <div className="flex justify-end">
          <button
            onClick={handleGenerate}
            disabled={isSubmitting}
            className="px-6 py-3 rounded-lg text-white font-semibold shadow"
            style={{ background: "#0297EE" }}
          >
            {isSubmitting ? "Generating..." : "Generate Requirement Doc"}
          </button>
        </div>
      </div>
    </div>
  );
}

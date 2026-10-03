//frontend\src\components\Genie\PreviewPanel.jsx
import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { downloadUrl } from "../../utils/api";

export default function PreviewPanel() {
  const navigate = useNavigate();
  const [brd, setBrd] = useState(null);

  useEffect(() => {
    const saved = sessionStorage.getItem("previewData");
    if (!saved) {
      navigate("/");
      return;
    }

    const parsed = JSON.parse(saved);

    const brdJson = parsed?.brd;

    if (!brdJson) {
      navigate("/");
      return;
    }


    setBrd({
      ...brdJson,
        __pdfPath: parsed?.debug?.brd_pdf_path || null,
        __docxPath: parsed?.debug?.brd_docx_path || parsed?.docx_file || null,
    });
  }, [navigate]);

  if (!brd) {
    return <div className="p-6 text-center">Preparing preview…</div>;
  }

  return (
    <div className="w-full flex justify-center px-4">
      <div
        className="w-full max-w-[1400px] mx-auto my-6 p-8 rounded-2xl"
        style={{ background: "#FFFFFFD9", border: "1px solid #00A1FF" }}
      >
        {/* ---------------- STEP INDICATOR (SAME AS GENIE) ---------------- */}
        <div className="mt-2 mb-8 flex justify-center">
          <div className="flex items-center gap-6">
            {/* Step 1 */}
            <button className="flex items-center gap-2 opacity-50">
              <div className="flex h-5 w-5 items-center justify-center rounded-full bg-[#ABABAB] text-white text-xs">
                1
              </div>
              <span className="text-sm font-semibold text-[#ABABAB]">
                Details
              </span>
            </button>

            {/* Dot – dashed – dot */}
            <div className="flex items-center">
              <div className="h-2 w-2 rounded-full bg-[#ABABAB]" />
              <div className="h-px w-12 border-t border-dashed border-[#ABABAB]" />
              <div className="h-2 w-2 rounded-full bg-[#171717]" />
            </div>

            {/* Step 2 */}
            <button className="flex items-center gap-2">
              <div className="flex h-5 w-5 items-center justify-center rounded-full bg-[#171717] text-white text-xs">
                2
              </div>
              <span className="text-sm font-semibold text-[#171717]">
                Preview
              </span>
            </button>
          </div>
        </div>

        {/* ---------------- HEADER ---------------- */}
        <h1 className="text-lg font-semibold text-gray-800">
          Business Requirement Document – Preview
        </h1>
        <p className="text-sm text-gray-600 mt-1 mb-6">
          Review, edit and validate the generated BRD before finalizing
        </p>

        {/* ---------------- PROJECT INFO (SEPARATE BOXES) ---------------- */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
          <InfoBox label="Client Name" value={brd.project_info?.client_name} />
          <InfoBox label="Project Name" value={brd.project_info?.project_name} />
          <InfoBox label="Domain" value={brd.project_info?.domain} />
        </div>

        {/* ---------------- DOCUMENT PREVIEW (SEPARATE DIV) ---------------- */}
        {brd.__pdfPath && (
          <div className="mt-10">
            <h3 className="text-sm font-semibold text-gray-800 mb-2">
              Generated BRD Document Preview
            </h3>

            <div className="border rounded-xl overflow-hidden bg-white relative">
              <div className="absolute inset-0 flex items-center justify-center bg-white z-10 pointer-events-none">
                <span className="text-sm text-gray-400">Loading document preview…</span>
              </div>

              <iframe
                title="BRD PDF Preview"
                src={downloadUrl(brd.__pdfPath)}
                className="w-full h-[70vh]"
                onLoad={(e) => {
                  e.target.previousSibling.style.display = "none";
                }}
              />
            </div>

          </div>
        )}

        {/* ---------------- ACTION BUTTONS (BELOW PREVIEW) ---------------- */}
        <div className="mt-6 flex justify-end gap-3">
          {brd.__docxPath && (
            <a
              href={downloadUrl(brd.__docxPath)}
              className="px-5 py-2 rounded-lg border text-sm"
            >
              Download DOCX
            </a>
          )}

          {brd.__pdfPath && (
            <a
              href={downloadUrl(brd.__pdfPath)}
              className="px-5 py-2 rounded-lg border text-sm"
            >
              Download PDF
            </a>
          )}

          <button
            onClick={() => navigate("/revisor/1")}
            className="px-6 py-2 rounded-lg text-white text-sm font-semibold"
            style={{ background: "#0297EE" }}
          >
            Edit in Revisor
          </button>
        </div>
      </div>
    </div>
  );
}

/* ---------------- UI HELPERS ---------------- */

function InfoBox({ label, value }) {
  return (
    <div className="p-4 rounded-lg border bg-[#F8FAFC]">
      <div className="text-xs text-gray-500 mb-1">{label}</div>
      <div className="text-sm font-semibold text-gray-800">
        {value || "—"}
      </div>
    </div>
  );
}

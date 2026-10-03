// src/components/Revisor/RevisorPage.jsx

import React, { useState, useEffect } from "react";
import SectionSidebar from "./SectionSidebar";
import EditorPanel from "./EditorPanel";
import AITools from "./AITools";
import VersionHistory from "./VersionHistory";

export default function RevisorPage() {
  const [brd, setBrd] = useState(null);
  const [activeSection, setActiveSection] = useState("project_background");
  const [editorContent, setEditorContent] = useState("");
  const [versions, setVersions] = useState([]);

  useEffect(() => {
    const saved = sessionStorage.getItem("previewData");
    if (saved) {
      const parsed = JSON.parse(saved);
      const brdJson = parsed?.pipeline_result?.brd;

      // Convert BRD values to HTML string for the editor
      setBrd(brdJson);
      setEditorContent(convertToEditableHTML(brdJson[activeSection]));
    }
  }, []);

  // When switching sections
  useEffect(() => {
    if (brd && activeSection) {
      setEditorContent(convertToEditableHTML(brd[activeSection]));
    }
  }, [activeSection, brd]);

  // Convert BRD strings/lists to HTML for Quill
  const convertToEditableHTML = (value) => {
    if (Array.isArray(value)) {
      return value.map((v) => `<p>• ${v}</p>`).join("");
    }
    return value || "";
  };

  // Save back to BRD
  const handleSaveSection = () => {
    const updated = { ...brd };

    // Convert HTML → text/list
    updated[activeSection] = editorContent
      .replace(/<p>/g, "")
      .replace(/<\/p>/g, "\n")
      .split("\n")
      .map((x) => x.replace("• ", "").trim())
      .filter(Boolean);

    setBrd(updated);

    // Save full BRD back to session storage
    const saved = JSON.parse(sessionStorage.getItem("previewData"));
    saved.pipeline_result.brd = updated;
    sessionStorage.setItem("previewData", JSON.stringify(saved));

    // Add to version history
    setVersions((prev) => [
      { timestamp: new Date().toLocaleTimeString(), section: activeSection },
      ...prev
    ]);
  };

  if (!brd) {
    return <p className="text-gray-500 p-6">Loading BRD…</p>;
  }

  return (
    <div className="flex flex-col h-full p-6">
      <h1 className="text-xl font-bold mb-4">Review & Edit BRD Document</h1>

      <div className="grid grid-cols-[240px_1fr_260px] gap-6 h-[calc(100vh-140px)]">

        {/* LEFT SIDEBAR */}
        <SectionSidebar active={activeSection} onChange={setActiveSection} />

        {/* EDITOR PANEL */}
        <EditorPanel
          content={editorContent}
          setContent={setEditorContent}
          onSave={handleSaveSection}
        />

        {/* RIGHT PANEL */}
        <div className="flex flex-col gap-4">
          <AITools setContent={setEditorContent} content={editorContent} />
          <VersionHistory versions={versions} />
        </div>

      </div>
    </div>
  );
}

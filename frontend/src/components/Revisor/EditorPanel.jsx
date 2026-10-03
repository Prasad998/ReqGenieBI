// src/components/Revisor/EditorPanel.jsx

import ReactQuill from "react-quill";
import "react-quill/dist/quill.snow.css";

export default function EditorPanel({ content, setContent, onSave }) {
  return (
    <div className="bg-white rounded-xl border border-blue-200 shadow-sm p-4 overflow-hidden">
      <h3 className="font-semibold text-gray-700 mb-3">Editor</h3>

      <div className="h-[calc(100%-50px)]">
        <ReactQuill
          value={content}
          onChange={setContent}
          className="h-full"
          theme="snow"
        />
      </div>

      <div className="flex justify-end mt-3">
        <button
          onClick={onSave}
          className="px-4 py-2 rounded-md bg-blue-600 text-white text-sm"
        >
          Save Section
        </button>
      </div>
    </div>
  );
}

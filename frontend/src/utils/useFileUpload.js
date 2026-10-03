import { useState } from "react";

export default function useFileUpload() {
  const [files, setFiles] = useState([]);

  function addFiles(list) {
    const arr = Array.from(list || []);
    const ok = arr.filter(f => f.size <= 10 * 1024 * 1024);
    if (arr.length !== ok.length) alert("Some files > 10MB skipped.");
    setFiles(prev => {
      const map = new Map();
      prev.forEach(p => map.set(`${p.name}::${p.size}`, p));
      ok.forEach(p => map.set(`${p.name}::${p.size}`, p));
      return Array.from(map.values());
    });
  }

  function removeFile(index) {
    setFiles(prev => prev.filter((_, i) => i !== index));
  }

  function clear() { setFiles([]); }

  return { files, setFiles: addFiles, removeFile, clear };
}

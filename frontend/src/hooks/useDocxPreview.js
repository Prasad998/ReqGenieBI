//frontend\src\hooks\useDocxPreview.js
import { useState } from "react";
import mammoth from "mammoth";
import DOMPurify from "dompurify";

export default function useDocxPreview() {
  const [html, setHtml] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function renderArrayBufferToHtml(arrayBuffer) {
    setError(null);
    setLoading(true);
    try {
      const result = await mammoth.convertToHtml({ arrayBuffer }, {
        convertImage: mammoth.images.inline(element =>
          element.read("base64").then(imageBuffer => ({ src: `data:${element.contentType};base64,${imageBuffer}` }))
        )
      });
      const wrapped = `<div class="docx-render">${result.value}</div>`;
      const clean = DOMPurify.sanitize(wrapped, { SAFE_FOR_TEMPLATES: true });
      setHtml(clean);
      return clean;
    } catch (e) {
      setError(String(e));
      throw e;
    } finally {
      setLoading(false);
    }
  }

  return { html, loading, error, setHtml, renderArrayBufferToHtml };
}

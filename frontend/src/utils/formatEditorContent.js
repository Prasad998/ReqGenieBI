// small helper: convert array/list to HTML format for editor preview
export function requirementsToCardsHtml(requirements = []) {
  if (!Array.isArray(requirements) || requirements.length === 0) return "<p><em>No requirements</em></p>";

  const columns = Object.keys(requirements[0]);
  let html = '<div style="display:flex;flex-direction:column;gap:20px;">';
  requirements.forEach((req, idx) => {
    html += `<div style="background:white;padding:12px;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,0.06)"><h4 style="color:#4472C4;margin:0 0 8px;font-weight:700">Requirement ${idx+1}</h4><table style="width:100%;border-collapse:collapse;">`;
    columns.forEach((col) => {
      const val = req[col] ?? "—";
      html += `<tr><td style="width:35%;padding:8px;font-weight:600;border:1px solid #eee;background:#f9f9f9">${col}</td><td contenteditable="true" style="padding:8px;border:1px solid #eee">${String(val)}</td></tr>`;
    });
    html += `</table></div>`;
  });
  html += '</div>';
  return html;
}

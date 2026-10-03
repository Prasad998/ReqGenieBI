//C:\Users\A8144\OneDrive - Axtria\Documents\GenAIproject\27-1\Requirement_genie_bi\frontend\src\utils\extractFilename.js
export default function extractFilename(maybePath) {
  if (!maybePath) return null;
  let p = String(maybePath);
  try { p = decodeURIComponent(p); } catch {}
  p = p.trim().replace(/\\/g, "/");
  while (p.endsWith("/")) p = p.slice(0, -1);
  const parts = p.split("/");
  return parts.length ? parts[parts.length - 1] : p;
}

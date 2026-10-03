const BASE_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000";

export { BASE_URL };

/**
 * 1️⃣ Generate BRD
 */
export async function generateRequirements(formData) {
  const res = await fetch(
    `${BASE_URL}/requirement-genie/generate`,
    {
      method: "POST",
      body: formData,
    }
  );

  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`Generate failed (${res.status}): ${text}`);
  }

  return res.json();
}

/**
 * 2️⃣ Download URL (matches backend)
 */
export function downloadUrl(path) {
  if (!path) return "";
  return `${BASE_URL}/requirement-genie/download?path=${encodeURIComponent(path)}`;
}

/**
 * 3️⃣ Direct download
 */
export function downloadBrdFile(path) {
  window.open(downloadUrl(path), "_blank");
}

/**
 * ---------------------------------------------------------------
 * Eval Panel APIs -- these back /eval-panel (see components/EvalPanel/).
 * Every function here is a thin wrapper over routers/rag_router.py.
 * ---------------------------------------------------------------
 */

async function jsonFetch(url, options) {
  const res = await fetch(url, options);
  const text = await res.text();
  let data;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { raw: text };
  }
  if (!res.ok) {
    const detail = data?.detail || data?.raw || res.statusText;
    const err = new Error(`${res.status}: ${detail}`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

/** GET /health, /readiness */
export function getHealth() {
  return jsonFetch(`${BASE_URL}/health`);
}
export function getReadiness() {
  return jsonFetch(`${BASE_URL}/readiness`);
}

/** GET /kb/status -- which backend each KB subject is actually using */
export function getKbStatus() {
  return jsonFetch(`${BASE_URL}/kb/status`);
}

/** GET /kb/metadata?domain=Pharma -- corpus-level stats */
export function getKbMetadata(domain = "Pharma") {
  return jsonFetch(`${BASE_URL}/kb/metadata?domain=${encodeURIComponent(domain)}`);
}

/** GET /kb/files -- paginated manifest browse */
export function getKbFiles({ domain = "Pharma", documentType, project, limit = 25, offset = 0 } = {}) {
  const params = new URLSearchParams({ domain, limit, offset });
  if (documentType) params.set("document_type", documentType);
  if (project) params.set("project", project);
  return jsonFetch(`${BASE_URL}/kb/files?${params.toString()}`);
}

/** POST /rag/query -- ask a question */
export function askRagQuestion({ question, domain = "Pharma", k = 5, useReranker = true }) {
  return jsonFetch(`${BASE_URL}/rag/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, domain, k, use_reranker: useReranker }),
  });
}

/** POST /eval/run -- retrieval-only evaluation against the golden set */
export function runRetrievalEval({ domain = "Pharma", k = 5, useReranker = false, goldenDatasetPath } = {}) {
  return jsonFetch(`${BASE_URL}/eval/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      domain, k, use_reranker: useReranker,
      golden_dataset_path: goldenDatasetPath || null,
    }),
  });
}

/** POST /eval/run-full -- retrieval + generation + guardrails evaluation */
export function runFullEval({ domain = "Pharma", k = 5, useReranker = false, maxQuestions = 20, goldenDatasetPath } = {}) {
  return jsonFetch(`${BASE_URL}/eval/run-full`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      domain, k, use_reranker: useReranker,
      max_questions: maxQuestions,
      golden_dataset_path: goldenDatasetPath || null,
    }),
  });
}

/** GET /guardrails/test-cases */
export function getGuardrailTestCases() {
  return jsonFetch(`${BASE_URL}/guardrails/test-cases`);
}

/** POST /guardrails/run-tests */
export function runGuardrailTests({ domain = "Pharma" } = {}) {
  return jsonFetch(`${BASE_URL}/guardrails/run-tests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ domain }),
  });
}

/** POST /loadtest/run -- in-process concurrent load test */
export function runLoadTest({
  domain = "Pharma",
  question = "What is the load frequency for DIM_PATIENT?",
  nRequests = 20,
  concurrency = 5,
  k = 5,
  useReranker = true,
  useCache = false,
} = {}) {
  return jsonFetch(`${BASE_URL}/loadtest/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      domain, question, n_requests: nRequests, concurrency, k,
      use_reranker: useReranker, use_cache: useCache,
    }),
  });
}

/** GET /metrics/summary -- rolling in-process request metrics */
export function getMetricsSummary() {
  return jsonFetch(`${BASE_URL}/metrics/summary`);
}

/** POST /kb/ingest -- (re-)ingest a manifest-driven document set */
export function runKbIngest({ domain = "Pharma", datasetRoot, chunkSize = 128, overlap = 16, backend = "auto" }) {
  return jsonFetch(`${BASE_URL}/kb/ingest`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      domain, dataset_root: datasetRoot, chunk_size: chunkSize, overlap, backend,
    }),
  });
}

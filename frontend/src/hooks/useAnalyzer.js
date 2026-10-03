import { useState } from "react";
import { postAnalyze } from "../utils/api";

export default function useAnalyzer() {
  const [progress, setProgress] = useState(0);
  const [submitting, setSubmitting] = useState(false);

  async function analyze(formData) {
    setSubmitting(true);
    setProgress(0);
    try {
      const resp = await postAnalyze(formData, (p) => setProgress(p));
      return resp;
    } finally {
      setSubmitting(false);
      setProgress(0);
    }
  }

  return { analyze, progress, submitting };
}

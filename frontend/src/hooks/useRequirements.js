import { useState, useEffect } from "react";
import { BASE_URL } from "../utils/api";

/**
 * Simple fetch for /api/requirements/latest (adjust endpoint if needed)
 */
export default function useRequirements(enabled = false) {
  const [requirements, setRequirements] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!enabled) return;
    (async () => {
      setLoading(true); setError(null);
      try {
        const res = await fetch(`${BASE_URL}/api/requirements/latest`);
        if (!res.ok) throw new Error(`Status ${res.status}`);
        const json = await res.json();
        const data = Array.isArray(json.table) ? json.table : Array.isArray(json) ? json : json.requirements || [];
        setRequirements(Array.isArray(data) ? data : []);
      } catch (e) {
        setError(String(e));
        setRequirements([]);
      } finally { setLoading(false); }
    })();
  }, [enabled]);

  return { requirements, loading, error, setRequirements };
}

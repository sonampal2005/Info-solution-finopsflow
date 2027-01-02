const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

function buildQueryString(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, val]) => {
    if (val !== undefined && val !== null && val !== "" && val !== "ALL") {
      qs.set(key, String(val));
    }
  });
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

async function fetchJson(path, signal, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    signal,
  });
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = await response.json();
      detail = errBody?.detail?.message || errBody?.detail || errBody?.message || detail;
    } catch {
      // Ignore non-JSON error payloads
    }
    const err = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    err.status = response.status;
    throw err;
  }
  return response.json();
}

export async function fetchFinOpsAnalytics(
  { provider, startDate, endDate, granularity = "daily" },
  signal
) {
  const costQuery = buildQueryString({
    start_date: startDate,
    end_date: endDate,
    provider,
  });
  const trendsQuery = buildQueryString({
    start_date: startDate,
    end_date: endDate,
    provider,
    granularity,
  });
  const unitQuery = buildQueryString({
    start_date: startDate,
    end_date: endDate,
    granularity,
  });

  const [summary, providers, services, trends, unitEconomics] = await Promise.all([
    fetchJson(`/api/cost/summary${costQuery}`, signal),
    fetchJson(`/api/cost/providers${costQuery}`, signal),
    fetchJson(`/api/cost/services${costQuery}`, signal),
    fetchJson(`/api/cost/trends${trendsQuery}`, signal),
    fetchJson(`/api/unit-economics${unitQuery}`, signal),
  ]);

  return {
    summary,
    providers,
    services,
    trends,
    unitEconomics,
  };
}

export async function fetchAnomalies(
  { provider, startDate, endDate, severity = "ALL", alertOnly = false } = {},
  signal
) {
  const listQuery = buildQueryString({
    start_date: startDate,
    end_date: endDate,
    provider,
    severity: severity && severity !== "ALL" ? severity : undefined,
    alert_only: alertOnly ? "true" : undefined,
  });
  const summaryQuery = buildQueryString({
    start_date: startDate,
    end_date: endDate,
    provider,
  });

  const [list, summary] = await Promise.all([
    fetchJson(`/api/anomalies${listQuery}`, signal),
    fetchJson(`/api/anomalies/summary${summaryQuery}`, signal),
  ]);

  return { list, summary };
}

export async function triggerAnomalyDetection(
  { retrain = false, notify = true, forceNotify = false } = {},
  signal
) {
  return fetchJson("/api/anomalies/detect", signal, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      retrain,
      notify,
      force_notify: forceNotify,
    }),
  });
}

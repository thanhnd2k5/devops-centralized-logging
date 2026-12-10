const listeners = new Set();

export function onApiActivity(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function emitActivity(entry) {
  for (const fn of listeners) {
    fn(entry);
  }
}

export async function apiRequest(path, options = {}) {
  const {
    method = "GET",
    body,
    headers = {},
    silent = false,
  } = options;

  const started = performance.now();
  const reqHeaders = { ...headers };
  let payload;
  if (body !== undefined) {
    reqHeaders["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  const response = await fetch(path, {
    method,
    headers: reqHeaders,
    body: payload,
    cache: "no-store",
  });

  const latencyMs = Math.round((performance.now() - started) * 10) / 10;
  const requestId = response.headers.get("X-Request-ID") || "";
  const upstream = response.headers.get("X-Upstream-Instance") || "";

  let data = null;
  const text = await response.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { raw: text };
    }
  }

  const effectiveRequestId = requestId || data?.request_id || "";

  if (!silent) {
    emitActivity({
      id: `${Date.now()}-${Math.random().toString(16).slice(2, 7)}`,
      timestamp: new Date().toLocaleTimeString("vi-VN"),
      method,
      path,
      status: response.status,
      ok: response.ok,
      latencyMs,
      upstream: upstream || data?.instance || "",
      requestId: effectiveRequestId,
    });
  }

  return {
    status: response.status,
    ok: response.ok,
    data,
    latencyMs,
    upstream: upstream || data?.instance || "",
    requestId: effectiveRequestId,
  };
}

export function formatVnd(amount) {
  return new Intl.NumberFormat("vi-VN", {
    style: "currency",
    currency: "VND",
    maximumFractionDigits: 0,
  }).format(Number(amount || 0));
}

import { useCallback, useEffect, useState } from "react";
import {
  FiExternalLink,
  FiPlay,
  FiRefreshCw,
  FiServer,
  FiTerminal,
  FiTrash2,
  FiZap,
} from "react-icons/fi";
import { toast } from "sonner";
import { apiRequest } from "../api/client";
import { useStore } from "../context/StoreContext";
import { CopyIdButton } from "../components/CopyIdButton";

export function OpsPage() {
  const { traces } = useStore();
  const [overview, setOverview] = useState(null);
  const [lastNode, setLastNode] = useState("—");
  const [lbHits, setLbHits] = useState({ "nginx-web-1": 0, "nginx-web-2": 0 });
  const [runningJob, setRunningJob] = useState("");
  const [progress, setProgress] = useState({ done: 0, total: 0 });
  const [statusFilter, setStatusFilter] = useState("all");

  const refreshOverview = useCallback(async () => {
    const res = await apiRequest("/api/ops/overview", { silent: true });
    if (res.ok && res.data) {
      setOverview(res.data);
    }
  }, []);

  const pingWebPool = async (count = 1) => {
    for (let i = 0; i < count; i += 1) {
      const res = await apiRequest("/web/products");
      const inst = res.data?.instance || res.upstream;
      if (inst) {
        setLastNode(inst);
        setLbHits((prev) => ({ ...prev, [inst]: (prev[inst] || 0) + 1 }));
      }
    }
  };

  useEffect(() => {
    refreshOverview();
    pingWebPool(1);
  }, [refreshOverview]);

  const runMixedProbe = async () => {
    if (runningJob) return;
    setRunningJob("mixed");
    const plan = [
      () => apiRequest("/web/products"),
      () => apiRequest("/api/products"),
      () => apiRequest("/api/orders/ok"),
      () => apiRequest("/api/orders/bad-request"),
      () => apiRequest("/api/orders/unauthorized"),
      () => apiRequest("/api/orders/rate-limit"),
      () => apiRequest("/api/orders/slow"),
      () => apiRequest("/api/orders/critical"),
      () => apiRequest("/api/orders/crash"),
      () => apiRequest("/api/bad-gateway"),
    ];
    setProgress({ done: 0, total: plan.length });
    for (let i = 0; i < plan.length; i += 1) {
      await plan[i]();
      setProgress({ done: i + 1, total: plan.length });
    }
    await refreshOverview();
    setRunningJob("");
    toast.success("Đã gửi xong 10 request hỗn hợp (2xx/4xx/5xx)");
  };

  const runSpike5xx = async () => {
    if (runningJob) return;
    setRunningJob("spike");
    const routes = [
      "/api/orders/critical",
      "/api/orders/crash",
      "/api/orders/timeout",
      "/api/bad-gateway",
    ];
    const total = 40;
    setProgress({ done: 0, total });
    for (let i = 0; i < total; i += 1) {
      await apiRequest(routes[i % routes.length], {
        headers: { "X-Demo-Batch": "ops-ui-spike-5xx" },
      });
      setProgress({ done: i + 1, total });
    }
    await refreshOverview();
    setRunningJob("");
    toast.success("Đã bơm 40 lỗi 5xx — kiểm tra Grafana Alerting (~20-30s)");
  };

  const handleClearAlerts = async () => {
    const res = await apiRequest("/api/ops/alerts", { method: "DELETE", silent: true });
    if (res.ok) {
      toast.success("Đã xóa lịch sử alert trên alert-webhook");
      refreshOverview();
    } else {
      toast.error("alert-webhook hiện không khả dụng");
    }
  };

  const alerts = overview?.alerts || [];
  const totalLb = lbHits["nginx-web-1"] + lbHits["nginx-web-2"];
  const web1Pct = totalLb ? Math.round((lbHits["nginx-web-1"] / totalLb) * 100) : 50;
  const filteredTraces = traces.filter((tr) => {
    if (statusFilter === "2xx") return tr.status >= 200 && tr.status < 300;
    if (statusFilter === "4xx") return tr.status >= 400 && tr.status < 500;
    if (statusFilter === "5xx") return tr.status >= 500;
    return true;
  });

  return (
    <div className="w-full space-y-6 px-4 py-8 sm:px-8 lg:px-14">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-zinc-200/80 pb-4 sm:flex-row sm:items-end dark:border-zinc-800">
        <div>
          <div className="flex items-center gap-2 font-mono text-xs text-zinc-500 dark:text-zinc-400">
            <span className="inline-flex h-2 w-2 rounded-full bg-emerald-500" />
            <span>SYSTEM OPS · CENTRALIZED LOGGING LAB</span>
          </div>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-zinc-950 dark:text-white">
            Operations &amp; Observability Console
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href="http://127.0.0.1:5601"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 py-1.5 font-mono text-xs font-medium text-zinc-700 transition hover:border-zinc-400 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
          >
            <span>Kibana :5601</span>
            <FiExternalLink className="h-3.5 w-3.5" />
          </a>
          <a
            href="http://127.0.0.1:3000"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 py-1.5 font-mono text-xs font-medium text-zinc-700 transition hover:border-zinc-400 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
          >
            <span>Grafana :3000</span>
            <FiExternalLink className="h-3.5 w-3.5" />
          </a>
          <button
            type="button"
            onClick={refreshOverview}
            className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900"
          >
            <FiRefreshCw className="h-3.5 w-3.5" />
            <span>Làm mới</span>
          </button>
        </div>
      </div>

      {/* Telemetry Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-zinc-200/90 bg-white p-4 dark:border-zinc-800 dark:bg-[#14161A]">
          <p className="font-mono text-[11px] uppercase tracking-wider text-zinc-500">
            Web Upstream Node
          </p>
          <p className="mt-1 font-mono text-lg font-semibold text-zinc-950 dark:text-white">
            {lastNode}
          </p>
          <div className="mt-2.5 flex h-1.5 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
            <div className="bg-zinc-900 dark:bg-zinc-200" style={{ width: `${web1Pct}%` }} />
            <div className="flex-1 bg-[#D94E1F]" />
          </div>
          <p className="mt-1.5 font-mono text-[11px] text-zinc-500 tabular-nums">
            web-1: {lbHits["nginx-web-1"]} · web-2: {lbHits["nginx-web-2"]}
          </p>
        </div>

        <div className="rounded-xl border border-zinc-200/90 bg-white p-4 dark:border-zinc-800 dark:bg-[#14161A]">
          <p className="font-mono text-[11px] uppercase tracking-wider text-zinc-500">
            Order Backend
          </p>
          <p className="mt-1 flex items-center gap-2 font-mono text-lg font-semibold text-zinc-950 dark:text-white">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            <span>{overview?.order_service === "ok" ? "healthy" : "checking"}</span>
          </p>
          <p className="mt-2 font-mono text-[11px] text-zinc-500">
            {overview?.instance || "order-service-1"} (:8001)
          </p>
        </div>

        <div className="rounded-xl border border-zinc-200/90 bg-white p-4 dark:border-zinc-800 dark:bg-[#14161A]">
          <p className="font-mono text-[11px] uppercase tracking-wider text-zinc-500">
            Session Orders
          </p>
          <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-zinc-950 dark:text-white">
            {overview?.recent_orders?.length ?? 0}
          </p>
          <p className="mt-2 font-mono text-[11px] text-zinc-500">
            In-memory order records
          </p>
        </div>

        <div className="rounded-xl border border-zinc-200/90 bg-white p-4 dark:border-zinc-800 dark:bg-[#14161A]">
          <p className="font-mono text-[11px] uppercase tracking-wider text-zinc-500">
            Alert Webhook (:9099)
          </p>
          <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-zinc-950 dark:text-white">
            {overview?.webhook_available ? `${alerts.length} events` : "offline"}
          </p>
          <p className="mt-2 font-mono text-[11px] text-zinc-500">
            {overview?.webhook_available ? "POST /alerts active" : "Requires --profile loki/all"}
          </p>
        </div>
      </div>

      {/* Probe Toolbar */}
      <section className="rounded-xl border border-zinc-200/90 bg-white p-4 dark:border-zinc-800 dark:bg-[#14161A]">
        <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-center">
          <div className="flex items-center gap-2.5">
            <FiTerminal className="h-4 w-4 text-zinc-500" />
            <div>
              <h2 className="text-sm font-semibold text-zinc-950 dark:text-white">
                Synthetic Traffic &amp; Alerting Probe
              </h2>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Kiểm tra round-robin upstream, phát sinh 2xx/4xx/5xx và kích hoạt Grafana NginxHigh5xxSpike
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={Boolean(runningJob)}
              onClick={() => pingWebPool(6)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-[#FAF9F7] px-3 py-1.5 font-mono text-xs font-medium text-zinc-800 transition hover:border-zinc-400 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
            >
              <FiServer className="h-3.5 w-3.5" />
              <span>Ping LB (6x)</span>
            </button>
            <button
              type="button"
              disabled={Boolean(runningJob)}
              onClick={runMixedProbe}
              className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-1.5 font-mono text-xs font-medium text-white transition hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
            >
              <FiPlay className="h-3.5 w-3.5" />
              <span>Mixed Probe (10x)</span>
            </button>
            <button
              type="button"
              disabled={Boolean(runningJob)}
              onClick={runSpike5xx}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#D94E1F] px-3 py-1.5 font-mono text-xs font-medium text-white transition hover:bg-[#b53d14] disabled:opacity-50"
            >
              <FiZap className="h-3.5 w-3.5" />
              <span>5xx Spike (40x · D07)</span>
            </button>
          </div>
        </div>

        {runningJob && (
          <div className="mt-3">
            <div className="flex justify-between font-mono text-[11px] text-zinc-500">
              <span>Running {runningJob}...</span>
              <span className="tabular-nums">
                {progress.done}/{progress.total}
              </span>
            </div>
            <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
              <div
                className="h-full bg-[#D94E1F] transition-all"
                style={{
                  width: `${progress.total ? (progress.done / progress.total) * 100 : 0}%`,
                }}
              />
            </div>
          </div>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Alert Webhook Feed */}
        <section className="overflow-hidden rounded-xl border border-zinc-200/90 bg-white lg:col-span-5 dark:border-zinc-800 dark:bg-[#14161A]">
          <div className="flex items-center justify-between border-b border-zinc-100 px-4 py-3 dark:border-zinc-800">
            <h2 className="font-mono text-xs font-semibold uppercase tracking-wider text-zinc-700 dark:text-zinc-300">
              Webhook Alerts (:9099)
            </h2>
            <button
              type="button"
              onClick={handleClearAlerts}
              className="inline-flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-rose-600"
            >
              <FiTrash2 className="h-3.5 w-3.5" />
              <span>Xóa</span>
            </button>
          </div>
          {alerts.length === 0 ? (
            <p className="p-8 text-center text-xs text-zinc-500">
              Chưa ghi nhận webhook alert nào.
            </p>
          ) : (
            <div className="max-h-96 divide-y divide-zinc-100 overflow-y-auto dark:divide-zinc-800">
              {alerts.map((al, idx) => (
                <div key={`${al.received_at}-${idx}`} className="p-3.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`rounded px-1.5 py-0.5 font-mono text-[11px] font-semibold uppercase ${
                        al.status === "firing"
                          ? "bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300"
                          : "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300"
                      }`}
                    >
                      {al.status}
                    </span>
                    <span className="font-mono text-[11px] text-zinc-400">{al.received_at}</span>
                  </div>
                  <p className="mt-1.5 font-medium text-zinc-900 dark:text-zinc-100">
                    {al.title || "Grafana Alert"}
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Browser Request Trace Stream */}
        <section className="overflow-hidden rounded-xl border border-zinc-200/90 bg-white lg:col-span-7 dark:border-zinc-800 dark:bg-[#14161A]">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-100 px-4 py-3 dark:border-zinc-800">
            <h2 className="font-mono text-xs font-semibold uppercase tracking-wider text-zinc-700 dark:text-zinc-300">
              Request Traces (X-Request-ID)
            </h2>
            <div className="flex gap-1">
              {["all", "2xx", "4xx", "5xx"].map((cls) => (
                <button
                  key={cls}
                  type="button"
                  onClick={() => setStatusFilter(cls)}
                  className={`rounded px-2 py-0.5 font-mono text-[11px] font-medium transition ${
                    statusFilter === cls
                      ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
                      : "text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
                  }`}
                >
                  {cls}
                </button>
              ))}
            </div>
          </div>

          {filteredTraces.length === 0 ? (
            <p className="p-8 text-center text-xs text-zinc-500">
              Chưa có request nào khớp bộ lọc.
            </p>
          ) : (
            <div className="max-h-96 divide-y divide-zinc-100 overflow-y-auto dark:divide-zinc-800">
              {filteredTraces.map((tr) => (
                <div
                  key={tr.id}
                  className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span
                        className={`rounded px-1.5 py-0.5 font-mono text-[11px] font-semibold tabular-nums ${
                          tr.status >= 500
                            ? "bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300"
                            : tr.status >= 400
                              ? "bg-amber-100 text-amber-800 dark:bg-amber-500/20 dark:text-amber-300"
                              : "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300"
                        }`}
                      >
                        {tr.status}
                      </span>
                      <span className="truncate font-mono font-medium text-zinc-900 dark:text-zinc-100">
                        {tr.method} {tr.path}
                      </span>
                    </div>
                    <p className="mt-0.5 font-mono text-[11px] text-zinc-400 tabular-nums">
                      {tr.timestamp} · {tr.latencyMs} ms{tr.upstream ? ` · ${tr.upstream}` : ""}
                    </p>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <CopyIdButton requestId={tr.requestId} compact />
                    <CopyIdButton
                      requestId={`request_id: "${tr.requestId}"`}
                      label="KQL"
                      compact
                    />
                    <CopyIdButton
                      requestId={`{log_type=~"nginx_access|app_json"} | json | request_id="${tr.requestId}"`}
                      label="LogQL"
                      compact
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

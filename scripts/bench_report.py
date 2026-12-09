#!/usr/bin/env python3
"""Build D08 evidence (d08-results.json, d08-raw-metrics.csv, benchmark-summary.md, PNG charts)
from the per-profile files written by scripts/bench_measure.py (d08-efk.json, d08-loki.json).

Every number in the outputs comes from those two files (NFR-06); nothing is typed in by hand.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

MIB = 1048576


def mib(b: float) -> float:
    return round(b / MIB, 3)


def sc(d: dict) -> float:
    """storage + collector RAM (the logging pipeline itself, without UI/workload)."""
    return round(d["storage"]["mem_mib"] + d["collector"]["mem_mib"], 2)


def ratio(a: float, b: float) -> str:
    return f"{a / b:.2f}x" if b else "n/a"


def main() -> int:
    out_dir = Path(sys.argv[1])
    efk = json.loads((out_dir / "d08-efk.json").read_text(encoding="utf-8-sig"))
    loki = json.loads((out_dir / "d08-loki.json").read_text(encoding="utf-8-sig"))
    (out_dir / "d08-results.json").write_text(json.dumps({"efk": efk, "loki": loki}, indent=2, ensure_ascii=False) + "\n",
                                              encoding="utf-8")

    E, L = efk, loki
    Ei, Li = E["ingest"], L["ingest"]
    Es, Ls = E["storage"], L["storage"]
    e_idle_sc, l_idle_sc = sc(E["idle"]["by_role"]), sc(L["idle"]["by_role"])
    e_peak_sc = round(Ei["peak_ram_by_role_mib"]["storage"] + Ei["peak_ram_by_role_mib"]["collector"], 2)
    l_peak_sc = round(Li["peak_ram_by_role_mib"]["storage"] + Li["peak_ram_by_role_mib"]["collector"], 2)
    gen_id_overhead = Es["comparable_bytes"] / Es["auto_id_reference_bytes"] - 1 if Es.get("auto_id_reference_bytes") else None

    # ------------------------------------------------------------------ CSV
    rows = [
        ["metric", "unit", "efk", "loki", "notes"],
        ["raw_dataset_lines", "lines", E["dataset"]["lines"], L["dataset"]["lines"], "10000 gateway + 5000 web-1 + 5000 web-2 (80/14/6% 2xx/4xx/5xx), synthetic"],
        ["raw_dataset_size_mib", "MiB", E["dataset"]["raw_mib"], L["dataset"]["raw_mib"], "regenerated before each profile, timestamps in the last 5 min"],
        ["ram_idle_total_mib", "MiB", E["idle"]["total_mem_mib"], L["idle"]["total_mem_mib"], "all containers of the profile (median of idle frames)"],
        ["ram_idle_storage_collector_mib", "MiB", e_idle_sc, l_idle_sc, "ES+Fluent Bit vs Loki+Alloy (pipeline only, no UI/workload)"],
        ["ram_idle_ui_mib", "MiB", E["idle"]["by_role"]["ui"]["mem_mib"], L["idle"]["by_role"]["ui"]["mem_mib"], "Kibana vs Grafana"],
        ["ram_peak_total_mib", "MiB", Ei["peak_ram_mib"], Li["peak_ram_mib"], "max over ingest window + tail"],
        ["ram_peak_storage_collector_mib", "MiB", e_peak_sc, l_peak_sc, "pipeline only"],
        ["cpu_avg_pct", "%", Ei["avg_cpu_pct"], Li["avg_cpu_pct"], "sum over containers, mean of stats frames in window"],
        ["cpu_peak_pct", "%", Ei["peak_cpu_pct"], Li["peak_cpu_pct"], "sum over containers"],
        ["stats_frames_in_window", "frames", Ei["stats_frames_in_window"], Li["stats_frames_in_window"], "docker stats ~1 Hz; few frames = coarse CPU/RAM"],
        ["time_to_queryable_sec", "s", Ei["ingest_sec"], Li["ingest_sec"], "atomic mv -> count == 20000 (includes fixed flush/refresh/batch delays)"],
        ["first_visible_sec", "s", Ei["first_visible_sec"], Li["first_visible_sec"], "atomic mv -> first record queryable"],
        ["throughput_lps", "lines/s", Ei["throughput_lps"], Li["throughput_lps"], "20000 / time_to_queryable_sec"],
        ["measurement_resolution_sec", "s", Ei["resolution_sec"], Li["resolution_sec"], "actual count-poll period"],
        ["disk_volume_total_mib", "MiB", mib(Es["volume_total_bytes"]), mib(Ls["volume_total_bytes"]), "whole data volume; Loki includes WAL"],
        ["disk_comparable_mib", "MiB", mib(Es["comparable_bytes"]), mib(Ls["comparable_bytes"]), "ES store.size after forcemerge vs Loki excl. WAL after flush"],
        ["disk_comparable_ratio_vs_raw", "x", Es["comparable_ratio_vs_raw"], Ls["comparable_ratio_vs_raw"], "comparable / raw"],
        ["es_store_auto_id_reference_mib", "MiB", mib(Es.get("auto_id_reference_bytes", 0)), "", "same docs with ES auto _id (cost of Generate_ID)"],
        ["loki_wal_mib", "MiB", "", mib(Ls["volume_breakdown_bytes"].get("wal", 0)), "uncompressed WAL, replayed on restart"],
        ["loki_flush_wait_sec", "s", "", Ls.get("flush_wait_sec"), "POST /flush until queue empty and chunks stable"],
    ]
    for q in ("Q1", "Q2", "Q3", "Q4"):
        eq, lq = E["queries"][q], L["queries"][q]
        rows.append([f"{q}_cold_ms", "ms", eq["cold_ms"], lq["cold_ms"], "first execution"])
        rows.append([f"{q}_warm_median_ms", "ms", eq["warm_median_ms"], lq["warm_median_ms"],
                     f"runs_efk={eq['runs_ms']} hits={eq['hits']} | runs_loki={lq['runs_ms']} hits={lq['hits']}"])
    with (out_dir / "d08-raw-metrics.csv").open("w", encoding="utf-8", newline="") as fp:
        csv.writer(fp).writerows(rows)

    # ------------------------------------------------------------------ Markdown
    iters = E["params"]["iterations"]
    gen_id_line = (f"- **Chi phí `Generate_ID`:** cùng 20.000 document nếu dùng `_id` tự sinh của ES chỉ chiếm "
                   f"`{mib(Es['auto_id_reference_bytes'])}` MiB; `_id` dạng băm nội dung (để retry không tạo bản trùng) "
                   f"làm index lớn hơn **{gen_id_overhead * 100:.1f}%**. Đây là đánh đổi có chủ đích (độ tin cậy > dung lượng).\n"
                   if gen_id_overhead is not None else "")
    q_rows = "\n".join(
        f"| `{q}` | {desc} | `{E['queries'][q]['cold_ms']}` | `{E['queries'][q]['warm_median_ms']}` | `{E['queries'][q]['hits']}` "
        f"| `{L['queries'][q]['cold_ms']}` | `{L['queries'][q]['warm_median_ms']}` | `{L['queries'][q]['hits']}` |"
        for q, desc in (("Q1", "100 lỗi `5xx` mới nhất"), ("Q2", "Tổng hợp theo `instance`"),
                        ("Q3", "Tìm URI `/api/orders/crash`"), ("Q4", "Tìm `request_id=bench-target-0001`"))
    )
    md = f"""# D08 — Kết quả Benchmark 20.000 dòng log: EFK vs Grafana Loki

- **Dataset:** `20.000` dòng Nginx JSON tổng hợp (`16.000` `2xx`, `2.800` `4xx`, `1.200` `5xx`), **{E['dataset']['raw_mib']} MiB** thô (EFK) / **{L['dataset']['raw_mib']} MiB** (Loki).
- **Quy trình:** mỗi profile chạy cô lập từ volume sạch, nạp bằng atomic `mv`; số đếm được poll mỗi ~{Ei['resolution_sec']}s (EFK) / ~{Li['resolution_sec']}s (Loki); RAM/CPU lấy từ luồng `docker stats` (~1 Hz) chạy nền; ES `_refresh` + `_forcemerge(1)`, Loki `POST /flush` chờ tới khi hàng đợi rỗng và `chunks/` ổn định.

## 1. Tài nguyên (RAM/CPU)

| Chỉ số | EFK | Loki | Tỷ lệ EFK/Loki |
|---|---|---|---|
| **RAM idle — pipeline** (storage + collector) | `{e_idle_sc}` MiB | `{l_idle_sc}` MiB | {ratio(e_idle_sc, l_idle_sc)} |
| RAM idle — giao diện (Kibana / Grafana) | `{E['idle']['by_role']['ui']['mem_mib']}` MiB | `{L['idle']['by_role']['ui']['mem_mib']}` MiB | {ratio(E['idle']['by_role']['ui']['mem_mib'], L['idle']['by_role']['ui']['mem_mib'])} |
| RAM idle — toàn profile | `{E['idle']['total_mem_mib']}` MiB | `{L['idle']['total_mem_mib']}` MiB | {ratio(E['idle']['total_mem_mib'], L['idle']['total_mem_mib'])} |
| **RAM peak khi ingest — pipeline** | `{e_peak_sc}` MiB | `{l_peak_sc}` MiB | {ratio(e_peak_sc, l_peak_sc)} |
| RAM peak — toàn profile | `{Ei['peak_ram_mib']}` MiB | `{Li['peak_ram_mib']}` MiB | {ratio(Ei['peak_ram_mib'], Li['peak_ram_mib'])} |
| CPU avg / peak (tổng các container) | `{Ei['avg_cpu_pct']}%` / `{Ei['peak_cpu_pct']}%` | `{Li['avg_cpu_pct']}%` / `{Li['peak_cpu_pct']}%` | — |
| Số mẫu `docker stats` trong cửa sổ đo | `{Ei['stats_frames_in_window']}` | `{Li['stats_frames_in_window']}` | — |

## 2. Thời gian đến khi truy vấn được (time-to-queryable)

| Chỉ số | EFK | Loki |
|---|---|---|
| Bản ghi đầu tiên truy vấn được | `{Ei['first_visible_sec']}s` | `{Li['first_visible_sec']}s` |
| Đủ `20.000/20.000` | `{Ei['ingest_sec']}s` | `{Li['ingest_sec']}s` |
| Quy đổi (dòng/giây) | `{Ei['throughput_lps']}` | `{Li['throughput_lps']}` |
| Độ phân giải phép đo | `±{Ei['resolution_sec']}s` | `±{Li['resolution_sec']}s` |

## 3. Dung lượng lưu trữ

| Chỉ số | EFK | Loki |
|---|---|---|
| **Dữ liệu so sánh được** | `{mib(Es['comparable_bytes'])}` MiB (`{Es['comparable_ratio_vs_raw']}x` thô) | `{mib(Ls['comparable_bytes'])}` MiB (`{Ls['comparable_ratio_vs_raw']}x` thô) |
| Định nghĩa | `store.size` của `nginx-logs-*` sau forcemerge (index + doc values + `_source`) | `loki-data` trừ `wal/` (chunks nén + index TSDB) |
| Toàn bộ volume | `{mib(Es['volume_total_bytes'])}` MiB | `{mib(Ls['volume_total_bytes'])}` MiB (trong đó WAL `{mib(Ls['volume_breakdown_bytes'].get('wal', 0))}` MiB) |

{gen_id_line}- **WAL của Loki** là bản ghi chưa nén để phục hồi khi restart, không phải dữ liệu lưu trữ lâu dài, nên không tính vào cột so sánh.

## 4. Độ trễ truy vấn (ms) — {iters} lượt/query: 1 lượt cold + {iters - 1} lượt warm

> Elasticsearch báo tổng số khớp (`hits.total`); Loki `query_range` báo số dòng trả về, bị chặn bởi `limit` (`Q1`, `Q3`).

| Query | Mô tả | EFK cold | EFK warm (trung vị) | Hits EFK | Loki cold | Loki warm (trung vị) | Returned Loki |
|---|---|---|---|---|---|---|---|
{q_rows}

## 5. Giới hạn khi diễn giải (bắt buộc nêu trong báo cáo)

1. **Quy mô 20.000 dòng là nhỏ.** Thời gian đến khi truy vấn được bao gồm các độ trễ cố định của pipeline (Fluent Bit `Flush 1`, ES `refresh_interval 1s`, Alloy gom batch ~1s), nên con số dòng/giây **không phải năng lực ingest tối đa** của từng stack.
2. **Dữ liệu tổng hợp có độ lặp cao** (ít URI, user-agent, IP lặp vòng) nên tỷ lệ nén của **cả hai** stack tốt hơn log thực tế.
3. **CPU/RAM lấy mẫu ~1 Hz**; với cửa sổ đo vài giây, CPU trung bình chỉ mang tính định hướng.
4. **Độ trễ truy vấn** ở quy mô này chỉ vài chục ms và bị chi phối bởi overhead HTTP; lượt warm được hưởng cache. Không nên suy ra tỷ lệ tốc độ cho dữ liệu lớn.
5. Môi trường single-node Docker Desktop; xem cấu hình máy đo tại `docs/evidence/D00-env/`.
"""
    (out_dir / "benchmark-summary.md").write_text(md, encoding="utf-8")

    # ------------------------------------------------------------------ Charts
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cbd5e1", "axes.linewidth": 0.8})
    role_colors = {"storage": "#1d4ed8", "collector": "#60a5fa", "ui": "#f59e0b", "alerting": "#a78bfa", "workload": "#cbd5e1"}
    role_labels = {"storage": "Storage (ES / Loki)", "collector": "Collector (Fluent Bit / Alloy)",
                   "ui": "UI (Kibana / Grafana)", "alerting": "Alert webhook", "workload": "Workload (nginx, app)"}

    # Chart 1: RAM by role (idle & peak), stacked
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.8), dpi=180)
    bars = [("EFK\nidle", E["idle"]["by_role"], "mem_mib"), ("EFK\npeak", Ei["peak_ram_by_role_mib"], None),
            ("Loki\nidle", L["idle"]["by_role"], "mem_mib"), ("Loki\npeak", Li["peak_ram_by_role_mib"], None)]
    bottoms = [0.0] * len(bars)
    for role in ("storage", "collector", "ui", "alerting", "workload"):
        vals = [(b[1][role][b[2]] if b[2] else b[1][role]) for b in bars]
        ax1.bar(range(len(bars)), vals, bottom=bottoms, color=role_colors[role], label=role_labels[role], width=0.6)
        bottoms = [x + y for x, y in zip(bottoms, vals)]
    for i, tot in enumerate(bottoms):
        ax1.annotate(f"{tot:.0f}", xy=(i, tot), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=9)
    ax1.set_xticks(range(len(bars)))
    ax1.set_xticklabels([b[0] for b in bars])
    ax1.set_ylabel("Memory (MiB)")
    ax1.set_title("RAM by role")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.set_ylim(0, max(bottoms) * 1.15)
    ax1.legend(fontsize=8, loc="upper right")

    # Chart 1b: storage
    labels = ["Raw JSON", "Comparable\nstorage", "Whole volume"]
    ev = [E["dataset"]["raw_mib"], mib(Es["comparable_bytes"]), mib(Es["volume_total_bytes"])]
    lv = [L["dataset"]["raw_mib"], mib(Ls["comparable_bytes"]), mib(Ls["volume_total_bytes"])]
    w = 0.36
    r1 = ax2.bar([i - w / 2 for i in range(3)], ev, width=w, label="EFK", color="#1d4ed8")
    r2 = ax2.bar([i + w / 2 for i in range(3)], lv, width=w, label="Loki", color="#16a34a")
    for r in list(r1) + list(r2):
        ax2.annotate(f"{r.get_height():.2f}", xy=(r.get_x() + r.get_width() / 2, r.get_height()), xytext=(0, 3),
                     textcoords="offset points", ha="center", fontsize=8)
    ax2.set_xticks(range(3))
    ax2.set_xticklabels(labels)
    ax2.set_ylabel("Size (MiB)")
    ax2.set_title("Disk after flush (Loki volume incl. WAL)")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.set_ylim(0, max(ev + lv) * 1.18)
    ax2.legend()
    plt.tight_layout()
    fig.savefig(out_dir / "d08-ram-and-disk.png", facecolor="white")
    plt.close(fig)

    # Chart 2: query latency, warm median bars + cold markers
    fig, ax = plt.subplots(figsize=(8.8, 4.6), dpi=180)
    qn = ["Q1\nlatest 100 5xx", "Q2\nagg by instance", "Q3\nURI filter", "Q4\nexact request_id"]
    qs = ("Q1", "Q2", "Q3", "Q4")
    ew = [E["queries"][q]["warm_median_ms"] for q in qs]
    lw = [L["queries"][q]["warm_median_ms"] for q in qs]
    ec = [E["queries"][q]["cold_ms"] for q in qs]
    lc = [L["queries"][q]["cold_ms"] for q in qs]
    b1 = ax.bar([i - w / 2 for i in range(4)], ew, width=w, label="EFK warm median", color="#1d4ed8")
    b2 = ax.bar([i + w / 2 for i in range(4)], lw, width=w, label="Loki warm median", color="#16a34a")
    ax.scatter([i - w / 2 for i in range(4)], ec, marker="v", color="#0f172a", zorder=3, label="cold (1st run)")
    ax.scatter([i + w / 2 for i in range(4)], lc, marker="v", color="#0f172a", zorder=3)
    for r in list(b1) + list(b2):
        ax.annotate(f"{r.get_height():.1f}", xy=(r.get_x() + r.get_width() / 2, r.get_height()), xytext=(0, 3),
                    textcoords="offset points", ha="center", fontsize=8)
    ax.set_xticks(range(4))
    ax.set_xticklabels(qn)
    ax.set_ylabel("Latency (ms)")
    ax.set_title(f"Query latency on 20,000 logs (1 cold + {iters - 1} warm runs)")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_ylim(0, max(ew + lw + ec + lc) * 1.2)
    ax.legend(fontsize=8)
    plt.tight_layout()
    fig.savefig(out_dir / "d08-query-latency.png", facecolor="white")
    plt.close(fig)

    print(f"[bench_report] wrote d08-results.json, d08-raw-metrics.csv, benchmark-summary.md, 2 PNG charts to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

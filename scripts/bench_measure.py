#!/usr/bin/env python3
"""D08 measurement core: one isolated profile run (idle -> ingest -> storage -> queries).

Called by scripts/run-benchmark.ps1 after the profile is up (and init-efk has run for efk).
Kept in Python (stdlib only) so the measurement logic is the same on Windows/macOS/Linux.

Design notes (ADR-008):
- Ingest completion is polled in-process every --poll-ms (default 200 ms). Resource sampling runs
  in a background `docker stats` stream (~1 Hz effective), so sampling never slows the count poll.
- `ingest_sec` = atomic mv start -> backend count reaches the expected total. It includes the fixed
  pipeline latency (Fluent Bit Flush 1s + ES refresh 1s / Alloy batch ~1s), so it is reported as
  "time-to-queryable", with its measurement resolution (= poll interval).
- Storage: ES `store.size` of nginx-logs-* after _refresh + _forcemerge(1). Loki: POST /flush, then
  wait until the flush queue is empty and /loki/chunks stops growing; report a per-directory
  breakdown and "excl. WAL" (chunks + TSDB index) as the comparable figure.
- RAM/CPU are also grouped by role (storage / collector / ui / workload / alerting) so EFK vs Loki
  can be compared without the UI (Kibana vs Grafana) dominating the totals.
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ES = "http://127.0.0.1:9200"
LOKI = "http://127.0.0.1:3100"
BATCH = "bench-20k"
EXPECTED = 20000
DATASET_FILES = ("bench-gateway.access.json.log", "bench-web-1.access.json.log", "bench-web-2.access.json.log")
STAGING = "/var/log/shared/.bench-staging"

PROFILE_CONTAINERS = {
    "efk": ["elasticsearch", "kibana", "fluent-bit", "nginx-gateway", "nginx-web-1", "nginx-web-2", "order-service"],
    "loki": ["loki", "alloy", "grafana", "alert-webhook", "nginx-gateway", "nginx-web-1", "nginx-web-2", "order-service"],
}
ROLE = {
    "elasticsearch": "storage", "loki": "storage",
    "fluent-bit": "collector", "alloy": "collector",
    "kibana": "ui", "grafana": "ui",
    "alert-webhook": "alerting",
    "nginx-gateway": "workload", "nginx-web-1": "workload", "nginx-web-2": "workload", "order-service": "workload",
}
ROLES = ("storage", "collector", "ui", "alerting", "workload")

_WALK_PY = (
    "import os,sys,json\n"
    "root=sys.argv[1]; out={}; seen=set()\n"
    "for top in sorted(os.listdir(root)):\n"
    "    tot=0; p0=os.path.join(root,top)\n"
    "    paths=[(p0,[],[top])] if os.path.isfile(p0) else os.walk(p0)\n"
    "    for dp,_,fs in paths:\n"
    "        for f in fs:\n"
    "            p=p0 if os.path.isfile(p0) else os.path.join(dp,f); st=os.lstat(p); k=(st.st_dev,st.st_ino)\n"
    "            if k not in seen: seen.add(k); tot+=st.st_size\n"
    "    out[top]=tot\n"
    "print(json.dumps(out))\n"
)


def log(msg: str) -> None:
    print(f"[bench_measure] {msg}", file=sys.stderr, flush=True)


# ----------------------------------------------------------------------------- HTTP helpers
def fetch(url: str, method: str = "GET", body: Any = None, timeout: float = 30) -> tuple[int, str]:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Connection": "close"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    last: Exception | None = None
    for attempt in range(3):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode()
        except (ConnectionResetError, http.client.RemoteDisconnected, urllib.error.URLError) as exc:
            last = exc
            time.sleep(0.05 * (attempt + 1))
    raise RuntimeError(f"HTTP {method} {url} failed: {last}")


def count_es() -> int:
    _, txt = fetch(f"{ES}/nginx-logs-*/_count", "POST", {"query": {"term": {"batch_id": BATCH}}}, timeout=5)
    return int(json.loads(txt)["count"])


def count_loki() -> int:
    expr = f'sum(count_over_time({{app="nginx"}} |= "{BATCH}" | json | batch_id="{BATCH}" [30m]))'
    _, txt = fetch(f"{LOKI}/loki/api/v1/query?" + urllib.parse.urlencode({"query": expr}), timeout=5)
    res = json.loads(txt)["data"]["result"]
    return int(float(res[0]["value"][1])) if res else 0


# ----------------------------------------------------------------------------- docker helpers
def docker(*args: str, check: bool = True, capture: bool = True) -> str:
    proc = subprocess.run(["docker", *args], capture_output=capture, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args)} failed: {proc.stderr.strip()}")
    return (proc.stdout or "").strip()


def volume_of(container: str, dest: str) -> str:
    mounts = json.loads(docker("inspect", container, "--format", "{{json .Mounts}}"))
    for m in mounts:
        if m.get("Destination") == dest and m.get("Name"):
            return m["Name"]
    raise RuntimeError(f"no named volume mounted at {dest} in {container}")


def walk_volume(volume: str) -> dict[str, int]:
    """Bytes per top-level entry of a named volume (hard links counted once)."""
    out = docker("run", "--rm", "-v", f"{volume}:/v:ro", "python:3.12-alpine", "python", "-c", _WALK_PY, "/v")
    return {k: int(v) for k, v in json.loads(out).items()}


_SIZE_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)\s*(B|KiB|MiB|GiB|kB|KB|MB|GB)$")
_SIZE_MUL = {"B": 1 / 1048576, "KiB": 1 / 1024, "MiB": 1, "GiB": 1024,
             "kB": 1000 / 1048576, "KB": 1000 / 1048576, "MB": 1e6 / 1048576, "GB": 1e9 / 1048576}


def mem_mib(mem_usage: str) -> float:
    m = _SIZE_RE.match(mem_usage.split("/")[0].strip())
    return float(m.group(1)) * _SIZE_MUL[m.group(2)] if m else 0.0


class StatsSampler:
    """Background `docker stats` stream. Each frame = one reading of every container (~1 Hz)."""

    def __init__(self, containers: list[str], t0: float) -> None:
        self.containers = containers
        self.t0 = t0
        self.frames: list[dict[str, Any]] = []
        self._proc: subprocess.Popen[str] | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> "StatsSampler":
        self._proc = subprocess.Popen(
            ["docker", "stats", "--format", "{{json .}}", *self.containers],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        )
        self._thread = threading.Thread(target=self._read, daemon=True)
        self._thread.start()
        return self

    def _read(self) -> None:
        assert self._proc and self._proc.stdout
        cur: dict[str, dict[str, float]] = {}
        last_sig = None
        for line in self._proc.stdout:
            for raw in re.findall(r"\{.*?\}", line):
                try:
                    o = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                name = o.get("Name") or o.get("Container")
                if name not in self.containers:
                    continue
                try:  # docker emits "--" placeholders until it has a reading
                    cpu = float(o["CPUPerc"].rstrip("%"))
                except (KeyError, ValueError):
                    continue
                cur[name] = {"cpu": cpu, "mem_mib": round(mem_mib(o["MemUsage"]), 2)}
                if len(cur) == len(self.containers):
                    sig = tuple((n, v["cpu"], v["mem_mib"]) for n, v in sorted(cur.items()))
                    if sig != last_sig:  # docker re-emits the same reading every 0.5 s; keep real updates only
                        self.frames.append({"t": round(time.perf_counter() - self.t0, 3), "containers": dict(cur)})
                        last_sig = sig
                    cur = {}

    def stop(self) -> None:
        if self._proc:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        if self._thread:
            self._thread.join(timeout=5)


def summarize_frame(frame: dict[str, Any]) -> dict[str, Any]:
    by_role = {r: {"mem_mib": 0.0, "cpu": 0.0} for r in ROLES}
    for name, v in frame["containers"].items():
        role = ROLE.get(name, "workload")
        by_role[role]["mem_mib"] += v["mem_mib"]
        by_role[role]["cpu"] += v["cpu"]
    return {
        "total_mem_mib": round(sum(v["mem_mib"] for v in frame["containers"].values()), 2),
        "total_cpu_pct": round(sum(v["cpu"] for v in frame["containers"].values()), 2),
        "by_role": {r: {"mem_mib": round(x["mem_mib"], 2), "cpu": round(x["cpu"], 2)} for r, x in by_role.items()},
        "containers": frame["containers"],
    }


def sample_steady(containers: list[str], seconds: float) -> dict[str, Any]:
    """Median over a few frames, used for idle RAM."""
    s = StatsSampler(containers, time.perf_counter()).start()
    time.sleep(seconds)
    s.stop()
    if not s.frames:
        raise RuntimeError("docker stats produced no frames")
    sums = [summarize_frame(f) for f in s.frames]
    med = lambda xs: round(statistics.median(xs), 2)  # noqa: E731
    return {
        "frames": len(sums),
        "total_mem_mib": med([x["total_mem_mib"] for x in sums]),
        "total_cpu_pct": med([x["total_cpu_pct"] for x in sums]),
        "by_role": {r: {"mem_mib": med([x["by_role"][r]["mem_mib"] for x in sums]),
                        "cpu": med([x["by_role"][r]["cpu"] for x in sums])} for r in ROLES},
        "containers": {n: {"mem_mib": med([x["containers"][n]["mem_mib"] for x in sums]),
                           "cpu": med([x["containers"][n]["cpu"] for x in sums])} for n in containers},
    }


# ----------------------------------------------------------------------------- phases
def stage_dataset(dataset_dir: Path) -> None:
    docker("exec", "nginx-gateway", "sh", "-c", f"rm -rf {STAGING} && mkdir -p {STAGING}")
    for f in DATASET_FILES:
        docker("cp", "-q", str(dataset_dir / f), f"nginx-gateway:{STAGING}/{f}")
    docker("exec", "nginx-gateway", "sh", "-c", f"chmod 0644 {STAGING}/*.log")


def measure_ingest(stack: str, poll_ms: int, timeout_s: float, tail_s: float) -> dict[str, Any]:
    counter = count_es if stack == "efk" else count_loki
    containers = PROFILE_CONTAINERS[stack]
    t0 = time.perf_counter()
    sampler = StatsSampler(containers, t0).start()
    time.sleep(1.5)  # at least one pre-ingest frame as baseline
    t_mv = time.perf_counter()
    docker("exec", "nginx-gateway", "sh", "-c", f"mv {STAGING}/*.log /var/log/shared/nginx/ && rmdir {STAGING}")
    mv_sec = time.perf_counter() - t_mv

    first_visible = None
    n = 0
    polls = 0
    deadline = t_mv + timeout_s
    while time.perf_counter() < deadline:
        try:
            n = counter()
        except RuntimeError:
            n = -1
        polls += 1
        now = time.perf_counter() - t_mv
        if n > 0 and first_visible is None:
            first_visible = now
        if n >= EXPECTED:
            break
        time.sleep(poll_ms / 1000.0)
    t_done = time.perf_counter()
    if n != EXPECTED:
        sampler.stop()
        raise RuntimeError(f"{stack}: expected {EXPECTED} records, got {n} (duplicates if greater)")
    time.sleep(tail_s)  # keep sampling briefly: indexing/merging continues after the count completes
    sampler.stop()

    ingest_sec = t_done - t_mv
    mv_rel = t_mv - t0
    window = [f for f in sampler.frames if mv_rel <= f["t"] <= mv_rel + ingest_sec + tail_s]
    sums = [summarize_frame(f) for f in window]
    if not sums:
        raise RuntimeError("no docker stats frames during ingestion window")
    peak_by_role = {r: round(max(x["by_role"][r]["mem_mib"] for x in sums), 2) for r in ROLES}
    return {
        "ingest_sec": round(ingest_sec, 3),
        "first_visible_sec": round(first_visible, 3) if first_visible is not None else None,
        "throughput_lps": round(EXPECTED / ingest_sec, 1),
        "poll_interval_ms": poll_ms,
        "resolution_sec": round(ingest_sec / max(1, polls), 3),  # actual poll period (sleep + query time)
        "polls": polls,
        "mv_sec": round(mv_sec, 3),
        "stats_frames_in_window": len(sums),
        "stats_window_sec": round(ingest_sec + tail_s, 3),
        "peak_ram_mib": round(max(x["total_mem_mib"] for x in sums), 2),
        "peak_cpu_pct": round(max(x["total_cpu_pct"] for x in sums), 2),
        "avg_cpu_pct": round(statistics.mean(x["total_cpu_pct"] for x in sums), 2),
        "peak_ram_by_role_mib": peak_by_role,
        "peak_cpu_by_role_pct": {r: round(max(x["by_role"][r]["cpu"] for x in sums), 2) for r in ROLES},
        "frames": [{"t": round(f["t"] - mv_rel, 3), **summarize_frame(f)} for f in window],
    }


def measure_storage(stack: str, raw_bytes: int, flush_timeout_s: float = 60) -> dict[str, Any]:
    if stack == "efk":
        fetch(f"{ES}/nginx-logs-*/_refresh", "POST", timeout=60)
        fetch(f"{ES}/nginx-logs-*/_forcemerge?max_num_segments=1", "POST", timeout=300)
        _, txt = fetch(f"{ES}/_cat/indices/nginx-logs-*?bytes=b&format=json&h=index,docs.count,store.size", timeout=10)
        rows = json.loads(txt)
        store = sum(int(r["store.size"]) for r in rows)
        time.sleep(2)
        breakdown = walk_volume(volume_of("elasticsearch", "/usr/share/elasticsearch/data"))
        total = sum(breakdown.values())
        auto_id_store = _auto_id_reference_store()
        return {
            "auto_id_reference_bytes": auto_id_store,
            "auto_id_reference_def": ("same 20k docs reindexed with ES auto-generated _id (forcemerge=1), "
                                      "to show the size cost of Fluent Bit Generate_ID (content-hash _id)"),
            "volume_total_bytes": total,
            "volume_breakdown_bytes": breakdown,
            "comparable_bytes": store,
            "comparable_def": "ES nginx-logs-* store.size (inverted index + doc values + _source) after forcemerge=1",
            "indices": rows,
            "flush_wait_sec": 0.0,
            "volume_ratio_vs_raw": round(total / raw_bytes, 3),
            "comparable_ratio_vs_raw": round(store / raw_bytes, 3),
        }

    # Loki: force flush, then wait for a quiet flush queue and a stable /loki/chunks size.
    vol = volume_of("loki", "/loki")
    t0 = time.perf_counter()
    st, _ = fetch(f"{LOKI}/flush", "POST", timeout=30)
    if st not in (200, 204):
        raise RuntimeError(f"Loki /flush returned {st}")
    prev_chunks = -1
    stable = 0
    while time.perf_counter() - t0 < flush_timeout_s:
        _, metrics = fetch(f"{LOKI}/metrics", timeout=10)
        m = re.search(r"^loki_ingester_flush_queue_length (\S+)$", metrics, re.M)
        queue = float(m.group(1)) if m else 0.0
        chunks = walk_volume(vol).get("chunks", 0)
        stable = stable + 1 if (queue == 0 and chunks == prev_chunks and chunks > 4096) else 0
        prev_chunks = chunks
        if stable >= 2:
            break
        time.sleep(1)
    else:
        raise RuntimeError("Loki flush did not settle (queue/chunks still changing)")
    flush_wait = time.perf_counter() - t0
    breakdown = walk_volume(vol)
    total = sum(breakdown.values())
    excl_wal = total - breakdown.get("wal", 0)
    return {
        "volume_total_bytes": total,
        "volume_breakdown_bytes": breakdown,
        "comparable_bytes": excl_wal,
        "comparable_def": "loki-data excluding wal/ (chunks + TSDB index + small metadata) after POST /flush settled",
        "chunks_bytes": breakdown.get("chunks", 0),
        "flush_wait_sec": round(flush_wait, 3),
        "volume_ratio_vs_raw": round(total / raw_bytes, 3),
        "comparable_ratio_vs_raw": round(excl_wal / raw_bytes, 3),
    }


def _auto_id_reference_store() -> int:
    """Reindex the benchmark docs with auto-generated _id into a scratch index and return its size.

    Fluent Bit Generate_ID makes _id a content hash (idempotent retries, no duplicates), which compresses
    worse than ES's time-based auto IDs. Measured here so the report can quantify that trade-off.
    """
    ref = "bench-autoid-ref"
    fetch(f"{ES}/{ref}", "DELETE", timeout=30) if _exists(ref) else None
    fetch(f"{ES}/{ref}", "PUT", {"settings": {"number_of_shards": 1, "number_of_replicas": 0}}, timeout=30)
    _, txt = fetch(f"{ES}/_reindex?wait_for_completion=true&refresh=true", "POST",
                   {"source": {"index": "nginx-logs-*"}, "dest": {"index": ref}, "script": {"source": "ctx._id = null"}},
                   timeout=300)
    if json.loads(txt).get("failures"):
        raise RuntimeError(f"auto-id reference reindex failed: {txt[:300]}")
    fetch(f"{ES}/{ref}/_forcemerge?max_num_segments=1", "POST", timeout=300)
    _, txt = fetch(f"{ES}/_cat/indices/{ref}?bytes=b&format=json&h=store.size", timeout=10)
    size = int(json.loads(txt)[0]["store.size"])
    fetch(f"{ES}/{ref}", "DELETE", timeout=30)
    return size


def _exists(index: str) -> bool:
    try:
        fetch(f"{ES}/{index}", "HEAD", timeout=10)
        return True
    except RuntimeError:
        return False


def measure_queries(stack: str, iterations: int) -> dict[str, Any]:
    """Run 1 cold + (iterations-1) warm executions per query; report cold separately from warm median."""
    out: dict[str, Any] = {}
    if stack == "efk":
        qs = {
            "Q1": {"size": 100, "sort": [{"@timestamp": "desc"}], "query": {"term": {"status_class": "5xx"}}},
            "Q2": {"size": 0, "aggs": {"by_instance": {"terms": {"field": "instance", "size": 10}}}},
            "Q3": {"size": 100, "query": {"term": {"uri.keyword": "/api/orders/crash"}}},
            "Q4": {"size": 10, "query": {"term": {"request_id": "bench-target-0001"}}},
        }
        for qid, body in qs.items():
            runs, hits = [], 0
            for _ in range(iterations):
                t = time.perf_counter()
                _, txt = fetch(f"{ES}/nginx-logs-*/_search", "POST", body, timeout=30)
                runs.append(round((time.perf_counter() - t) * 1000, 2))
                res = json.loads(txt)
                hits = (sum(b["doc_count"] for b in res["aggregations"]["by_instance"]["buckets"])
                        if qid == "Q2" else res["hits"]["total"]["value"])
            out[qid] = _query_stats(runs, hits)
        return out

    now_ns = int(time.time() * 1e9)
    start_ns = now_ns - 1800 * 10**9
    qs2 = {
        "Q1": ("range", '{app="nginx",status_class="5xx"}', 100),
        "Q2": ("instant", 'sum by (instance) (count_over_time({app="nginx"}[30m]))', 0),
        "Q3": ("range", '{app="nginx"} |= "/api/orders/crash"', 100),
        "Q4": ("range", '{app="nginx"} |= "bench-target-0001" | json | request_id="bench-target-0001"', 10),
    }
    for qid, (qtype, expr, lim) in qs2.items():
        runs, hits = [], 0
        for _ in range(iterations):
            if qtype == "instant":
                url = f"{LOKI}/loki/api/v1/query?" + urllib.parse.urlencode({"query": expr})
            else:
                url = f"{LOKI}/loki/api/v1/query_range?" + urllib.parse.urlencode(
                    {"query": expr, "start": str(start_ns), "end": str(now_ns), "limit": str(lim)})
            t = time.perf_counter()
            _, txt = fetch(url, timeout=30)
            runs.append(round((time.perf_counter() - t) * 1000, 2))
            res = json.loads(txt)["data"]["result"]
            hits = (sum(int(float(i["value"][1])) for i in res) if qtype == "instant"
                    else sum(len(s["values"]) for s in res))
        out[qid] = _query_stats(runs, hits)
    return out


def _query_stats(runs: list[float], hits: int) -> dict[str, Any]:
    warm = runs[1:] or runs
    return {
        "runs_ms": runs,
        "cold_ms": runs[0],
        "warm_median_ms": round(statistics.median(warm), 2),
        "warm_min_ms": min(warm),
        "warm_max_ms": max(warm),
        "median_ms": round(statistics.median(runs), 2),
        "hits": hits,
    }


# ----------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stack", required=True, choices=["efk", "loki"])
    ap.add_argument("--out", required=True, type=Path, help="Write this profile's result JSON here")
    ap.add_argument("--idle-wait", type=float, default=30, help="Seconds to settle before idle sampling")
    ap.add_argument("--idle-sample", type=float, default=6, help="Seconds of idle stats to take the median of")
    ap.add_argument("--iterations", type=int, default=6, help="Query executions per Q (1 cold + N-1 warm)")
    ap.add_argument("--poll-ms", type=int, default=200)
    ap.add_argument("--tail", type=float, default=3, help="Seconds to keep sampling after count completes")
    ap.add_argument("--timeout", type=float, default=180)
    args = ap.parse_args()

    repo = Path(__file__).resolve().parent.parent
    containers = PROFILE_CONTAINERS[args.stack]

    log(f"{args.stack}: settling {args.idle_wait:.0f}s, then sampling idle for {args.idle_sample:.0f}s")
    time.sleep(args.idle_wait)
    idle = sample_steady(containers, args.idle_sample)
    log(f"{args.stack}: idle RAM {idle['total_mem_mib']} MiB (storage+collector "
        f"{idle['by_role']['storage']['mem_mib'] + idle['by_role']['collector']['mem_mib']:.1f} MiB)")

    ds_dir = repo / "tmp" / "bench-20k"
    gen = subprocess.run(
        [sys.executable, str(repo / "scripts" / "traffic_generator.py"), "--mode", "dataset-20k",
         "--output-dir", str(ds_dir), "--batch", BATCH],
        capture_output=True, text=True, check=True,
    )
    raw_bytes = int(json.loads(gen.stdout)["total_bytes"])
    stage_dataset(ds_dir)

    log(f"{args.stack}: atomic mv of {EXPECTED} lines, polling count every {args.poll_ms} ms")
    ingest = measure_ingest(args.stack, args.poll_ms, args.timeout, args.tail)
    log(f"{args.stack}: queryable in {ingest['ingest_sec']}s (first visible {ingest['first_visible_sec']}s, "
        f"{ingest['stats_frames_in_window']} stats frames)")

    storage = measure_storage(args.stack, raw_bytes)
    log(f"{args.stack}: comparable storage {storage['comparable_bytes'] / 1048576:.3f} MiB "
        f"(volume {storage['volume_total_bytes'] / 1048576:.3f} MiB)")

    queries = measure_queries(args.stack, args.iterations)
    log(f"{args.stack}: queries done ({args.iterations} runs each: 1 cold + {args.iterations - 1} warm)")

    result = {
        "stack": args.stack,
        "dataset": {"lines": EXPECTED, "raw_bytes": raw_bytes, "raw_mib": round(raw_bytes / 1048576, 3), "batch": BATCH},
        "idle": idle,
        "ingest": ingest,
        "storage": storage,
        "queries": queries,
        "params": {"idle_wait": args.idle_wait, "idle_sample": args.idle_sample, "iterations": args.iterations,
                   "poll_ms": args.poll_ms, "tail": args.tail},
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"{args.stack}: wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# D08 — Kết quả Benchmark Định lượng 20.000 dòng log: EFK vs Grafana Loki

- **Dataset chuẩn hóa:** `20.000` dòng Nginx JSON (`16.000` `2xx`, `2.800` `4xx`, `1.200` `5xx`), kích thước thô **9.141 MiB** (EFK run) / **9.141 MiB** (Loki run).
- **Môi trường đo:** Single-node Docker Desktop (WSL2), mỗi profile chạy cô lập từ volume sạch sau `reset-env.ps1 -PurgeVolumes`, nạp bằng atomic `mv`, flush đĩa trước khi đo dung lượng (`_refresh` + `_forcemerge?max_num_segments=1` cho ES; `POST /flush` cho Loki).

## 1. Tài nguyên, Tốc độ Ingest & Dung lượng Lưu trữ

| Chỉ số | Stack A — EFK | Stack B — Grafana Loki | Nhận xét đối chứng |
|---|---|---|---|
| **RAM Idle (MiB)** | `1711.72` | `228.67` | Loki nhẹ hơn `7.49x` khi nhàn rỗi |
| **RAM Peak khi ingest 20k (MiB)** | `1747.75` | `310.01` | EFK cần heap JVM (ES) + Node.js (Kibana) |
| **CPU Avg / Peak (%)** | `260.33%` / `505.15%` | `131.29%` / `243.35%` | Tổng %CPU cộng dồn các container trong profile |
| **Thời gian Ingest 20k (s)** | `6.279s` | `6.218s` | Thời gian đến khi API đếm đủ `20.000/20.000` |
| **Throughput Ingest (dòng/giây)** | `3185.2` | `3216.5` | Tốc độ đọc + parse + mask + ghi kho lưu trữ |
| **Dung lượng Volume sau flush (MiB)** | `7.867` (`0.861x` thô) | `10.086` (`1.103x` thô) | Tổng kích thước `es-data` vs `loki-data` |
| **Chỉ phần Index / Chunks (MiB)** | `2.325` (`0.254x` thô) | `0.41` (`0.045x` thô) | `nginx-logs-*` store.size vs `/loki/chunks` |

## 2. Độ trễ Truy vấn Q1–Q4 (Trung vị 3 lượt, ms)

> *Lưu ý cột Hits:* Elasticsearch báo tổng số document khớp (`hits.total.value`) bất kể `size=100`, còn Loki `query_range` báo số dòng trả về theo `limit=100` (`Q1`, `Q3`).

| Query | Mô tả | EFK Median (ms) | EFK Runs (ms) | Total Matched (EFK) | Loki Median (ms) | Loki Runs (ms) | Returned (Loki) |
|---|---|---|---|---|---|---|---|
| `Q1` | 100 lỗi `5xx` mới nhất | `33.08` | `[86.19, 32.87, 33.08]` | `1200` | `30.54` | `[154.87, 30.54, 29.25]` | `100` |
| `Q2` | Tổng hợp theo `instance` | `20.66` | `[19.15, 36.95, 20.66]` | `20000` | `68.15` | `[156.79, 68.15, 48.26]` | `20000` |
| `Q3` | Tìm URI `/api/orders/crash` | `27.02` | `[42.39, 27.02, 26.33]` | `146` | `33.94` | `[33.94, 42.48, 33.86]` | `100` |
| `Q4` | Tìm `request_id=bench-target-0001` | `18.36` | `[18.36, 21.24, 17.99]` | `1` | `33.39` | `[63.04, 33.39, 33.26]` | `1` |

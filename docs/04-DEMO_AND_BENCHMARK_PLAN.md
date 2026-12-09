# 04 — Kế hoạch Kiểm chứng, Demo & Thực nghiệm Benchmark (v3.0)

| Phiên bản | Thay đổi chính |
|---|---|
| v1.0 | 8 kịch bản `D01`–`D08`, benchmark 20.000 log EFK vs Loki |
| v2.0 | Mở rộng 10 kịch bản `D01`–`D10` (3 stack ELK/EFK/Loki, ILM/Retention, benchmark 50k 2 chiều) |
| **v3.0** | **Tinh gọn thành 9 kịch bản sắc nét (`D01`–`D09`):** tập trung vào 2 stack đối chứng **EFK vs Loki** trên 3 Nginx + `order-service`; giữ đủ Multiline (`D04`), Disk Buffering (`D05`), PII Masking (`D06`), Alerting `5xx` (`D07`), Benchmark 20.000 log kèm quy trình đồng bộ timestamp & flush đĩa (`D08`), Schema Contract Verification (`D09`); đồng bộ kịch bản live demo gọn **6–7 phút** |

> **Trạng thái thực thi:** Đã hoàn tất triển khai và thực thi kiểm chứng đầy đủ `D01`–`D09` (kèm Benchmark 20.000 log `D08`), toàn bộ kết quả thật và ảnh chụp lưu tại `docs/evidence/`. Tên dịch vụ, đường dẫn tệp và lệnh thực thi tuân theo [02-ARCHITECTURE_AND_DESIGN.md](02-ARCHITECTURE_AND_DESIGN.md).

---

## 1. Danh mục 9 kịch bản kiểm chứng (`D01` – `D09`)

| Nhóm | Mã | Kịch bản kiểm chứng | Ánh xạ Yêu cầu |
|---|---|---|---|
| **Lõi tập trung & lọc** | `D01` | Gom log tập trung từ 3 Nginx + `order-service` về EFK & Loki | `FR-01`, `FR-04`, `FR-05` |
| **Lõi tập trung & lọc** | `D02` | Structured JSON Log, 5 Log Levels (`DEBUG`→`CRITICAL`) & lọc `2xx`/`4xx`/`5xx` | `FR-02`, `FR-03` |
| **Truy vết 2 tầng** | `D03` | Truy vết yêu cầu xuyên tầng bằng `X-Request-ID` & lọc slow request (`>= 0.5s`) | `FR-06` |
| **Độ tin cậy Pipeline** | `D04` | Gộp **Multiline Exception Stack Trace** trên Fluent Bit & Grafana Alloy | `FR-07` |
| **Độ tin cậy Pipeline** | `D05` | Chịu lỗi tạm thời: dừng Elasticsearch 30s, kiểm chứng Disk Buffering Fluent Bit | `FR-08` |
| **Bảo mật Pipeline** | `D06` | **PII Masking In-Flight:** che email, SĐT, số thẻ, `Bearer` token trên Fluent Bit & Alloy | `FR-09` |
| **Giám sát & Cảnh báo** | `D07` | Dashboard tổng hợp (Kibana & Grafana) & **Alerting tự động `5xx`** → `alert-webhook` | `FR-10` |
| **Đo đạc đối chứng** | `D08` | **Benchmark 20.000 log EFK vs Loki** (RAM, CPU, Throughput, Disk sau flush, Query `Q1`–`Q4`) | `FR-11`, `ADR-008` |
| **Hợp đồng & Tái lặp** | `D09` | Kiểm tra JSON Schema (`validate_contracts.py`) & dựng sạch từ volume trống (`<= 90s`) | `NFR-04`, `NFR-07` |

---

## 2. Quy chuẩn chuẩn bị trước mỗi lượt thử

1. **Ghi nhận môi trường (`D00-env`):** Lưu cấu hình CPU/RAM máy đo, phiên bản OS, `docker --version`, `docker compose version`, Git commit hash và digest toàn bộ Docker image vào `docs/evidence/D00-env/`.
2. **Cách ly trạng thái:** Chạy `scripts/reset-env.ps1 -PurgeVolumes` trước `D05` và trước **mỗi profile** trong `D08` để bảo đảm volume hoàn toàn trống.
3. **Xác nhận sức khỏe:** Đợi tất cả container của profile đang chạy đạt trạng thái `healthy` (`docker compose ps`) và kiểm tra log khởi động của `fluent-bit` / `alloy` không có lỗi cú pháp.
4. **Chuẩn bằng chứng (`NFR-06`):** Ảnh chụp màn hình Kibana/Grafana độ phân giải `1440 × 900` (ưu tiên Light Mode cho báo cáo in) kèm dữ liệu định lượng từ API JSON, `docker stats` và log thô.

---

## 3. Chi tiết từng kịch bản (`D01` – `D09`)

### D01 — Gom log đa container tập trung (3 Nginx + `order-service`)
- **Mục tiêu:** Chứng minh 4 container nguồn (`nginx-gateway-1`, `nginx-web-1`, `nginx-web-2`, `order-service-1`) cùng đổ log về kho tập trung trên cả EFK và Loki.
- **Thực hiện:** Chạy `docker compose --profile all up -d` → `scripts/init-efk.ps1` → bơm `python scripts/traffic_generator.py --mode mixed --count 150 --batch d01-smoke` → chờ <= 5s → chạy truy vấn thống kê theo `instance` trên Elasticsearch và Loki.
- **Tiêu chí đạt:** Cả 4 giá trị `instance` xuất hiện đầy đủ trên cả Kibana và Grafana; tổng số bản ghi khớp nhau giữa EFK và Loki cho `batch_id="d01-smoke"`.
- **Bằng chứng (`docs/evidence/D01-D03-core/`):** `d01-es-agg.json`, `d01-loki-agg.json`, ảnh chụp Kibana Discover & Grafana Explore.

---

### D02 — Structured JSON Log, 5 Log Levels & Lọc `2xx` / `4xx` / `5xx`
- **Mục tiêu:** Kiểm chứng log JSON chuẩn hóa, phân tách rõ 5 cấp độ `DEBUG`→`CRITICAL` tại `order-service` và lọc chính xác `2xx`/`4xx`/`5xx` tại cụm Nginx.
- **Thực hiện:**
  1. Bơm gói xác định (`--mode deterministic --batch d02-filter`):
     - `50` request `2xx` (`/web/products`, `/api/orders/ok`, `POST /api/orders` `201`)
     - `30` request `4xx` (`/web/not-found` `404`, `/api/orders/bad-request` `400`, `/api/orders/unauthorized` `401`, `/api/orders/rate-limit` `429`)
     - `20` request `5xx` (`/api/orders/critical` `500`, `/api/orders/crash` `500`, `/api/orders/timeout` `503`, `/api/bad-gateway` `502`)
  2. Truy vấn lọc trên **Kibana (KQL)**:
     - `batch_id: "d02-filter" and status_class: "2xx"` (tương tự `"4xx"`, `"5xx"`)
     - `batch_id: "d02-filter" and level: ("DEBUG" or "CRITICAL")` trên `app-logs-*`
  3. Truy vấn tương đương trên **Grafana (LogQL)**:
     - `{app="nginx", status_class="2xx"} | json | batch_id="d02-filter"` (tương tự `4xx`, `5xx`)
     - `{app="app", level=~"DEBUG|INFO|WARN|ERROR|CRITICAL"} | json | batch_id="d02-filter"`
- **Tiêu chí đạt:** `0` lỗi parse; tầng `nginx-gateway-1` đếm chính xác **50 (`2xx`) / 30 (`4xx`) / 20 (`5xx`)** trên cả ES và Loki; tầng ứng dụng hiển thị đủ 5 cấp độ `DEBUG`, `INFO`, `WARN`, `ERROR`, `CRITICAL`.
- **Bằng chứng (`docs/evidence/D01-D03-core/`):** `sample-nginx-raw.json`, `sample-app-raw.json`, ảnh chụp lọc `2xx`/`4xx`/`5xx` & 5 mức log trên Kibana và Grafana.

---

### D03 — Truy vết sự cố 2 tầng bằng `X-Request-ID` & Phát hiện Slow Request
- **Mục tiêu:** Kiểm chứng khả năng điều tra nguyên nhân gốc xuyên từ Reverse Proxy xuống Backend bằng mã tương quan (`FR-06`).
- **Thực hiện:**
  1. Gửi `GET /api/orders/critical` kèm `X-Request-ID: demo-trace-crit-01`.
  2. Gửi 3 request `GET /api/orders/slow` kèm `X-Request-ID: demo-slow-01..03`.
  3. Truy vấn `request_id: "demo-trace-crit-01"` trên Kibana (`nginx-logs-*,app-logs-*`) và `{log_type=~"nginx_access|app_json"} | json | request_id="demo-trace-crit-01"` trên Grafana.
  4. Lọc slow request bằng `request_time >= 0.5` (Nginx) và `duration_ms >= 500` (App).
- **Tiêu chí đạt:** Cùng `demo-trace-crit-01` trả về đủ cả dòng `nginx-gateway-1` (`500 ERROR`) nối liền với dòng `order-service-1` (`CRITICAL`, `DB_CONNECTION_LOST`); lọc slow request trả chính xác 3 yêu cầu `/api/orders/slow` (~0.8s).
- **Bằng chứng (`docs/evidence/D01-D03-core/`):** `d03-trace-result.json`, ảnh chụp chuỗi 2 tầng cùng `request_id`.

---

### D04 — Xử lý gộp Multiline Exception Stack Trace (Fluent Bit & Grafana Alloy)
- **Mục tiêu:** Chứng minh cả hai collector gộp trọn vẹn Python traceback nhiều dòng thành đúng 1 bản ghi duy nhất thay vì cắt nhỏ từng dòng (`FR-07`).
- **Thực hiện:**
  1. Bơm đúng **5 request** tới `GET /api/orders/crash` (mỗi request ghi ~10 dòng vật lý vào `/var/log/shared/app/order-service.multiline.log` → tổng ~50 dòng vật lý) kèm `X-Demo-Batch: d04-multi-01`.
  2. Chờ >= 3 giây để bộ đệm multiline flush bản ghi cuối.
  3. Đếm số bản ghi trên Elasticsearch (`app-logs-*` lọc `log_type: "app_multiline"` và `d04-multi-01`) và trên Grafana Loki (`count_over_time({log_type="app_multiline"} |= "d04-multi-01" [5m])`).
- **Tiêu chí đạt:** Số bản ghi lưu trong ES và Loki **đúng bằng 5** (không phải ~50); mỗi bản ghi giữ nguyên từ dòng tiêu đề `[ERROR]` đến dòng `TimeoutError:` cuối cùng.
- **Bằng chứng (`docs/evidence/D04-D05-multiline-buffer/`):** tệp nguồn `order-service.multiline.log`, ảnh chụp 1 traceback nguyên vẹn trên Kibana & Grafana và kết quả đếm `count == 5`.

---

### D05 — Chịu lỗi tạm thời: Dừng Elasticsearch 30s & Disk Buffering Fluent Bit
- **Mục tiêu:** Kiểm chứng pipeline EFK không làm mất log khi kho lưu trữ gián đoạn ngắn hạn (`FR-08`).
- **Thực hiện:**
  1. Khởi chạy sạch `--profile efk` + `scripts/init-efk.ps1`.
  2. Chạy `docker stop elasticsearch`.
  3. Bơm đúng **200 request** vào `GET /api/orders/ok` kèm `X-Demo-Batch: d05-outage-001` (sinh chính xác **400 dòng log**: 200 tại `nginx-gateway-1` + 200 tại `order-service-1`).
  4. Kiểm tra các chunk tồn tại trên đĩa tại `/var/log/flb-storage/chunks` và log retry của `fluent-bit`.
  5. Sau 30 giây → chạy `docker start elasticsearch` → đợi ES `healthy` và Fluent Bit flush hết chunk (<= 45s).
  6. Gọi Elasticsearch `_count` lọc `batch_id: "d05-outage-001"` trên `nginx-logs-*` và `app-logs-*`.
- **Tiêu chí đạt:** Đếm đủ **400/400** (200 tại `nginx-gateway-1` và 200 tại `order-service-1`), thất thoát `0` dòng.
- **Bằng chứng (`docs/evidence/D04-D05-multiline-buffer/`):** log retry/flush của Fluent Bit, danh sách tệp chunk trên đĩa và JSON `_count` từ ES API.

---

### D06 — Bảo mật Log In-Flight: PII Masking (Fluent Bit Lua & Grafana Alloy RE2)
- **Mục tiêu:** Chứng minh cả hai collector tự động ẩn dữ liệu nhạy cảm ngay trên đường ống trước khi ghi xuống Elasticsearch và Loki (`FR-09`, `ADR-010`).
- **Thực hiện:**
  1. Gửi 10 request tới `POST /api/orders`, `GET /api/orders/unauthorized` và `GET /api/orders/crash` mang dữ liệu PII giả lập cố định (`X-Demo-Batch: d06-pii-01`):
     - Email: `nguyenvana.test@example.com`
     - SĐT VN: `0987654321`
     - Số thẻ: `4532-1111-2222-3333`
     - Token: `Bearer eyJhbGciOiJIUzI1NiJ9.secretDemoToken123`
  2. Kiểm tra tệp nguồn trên volume `shared-logs` xác nhận chuỗi PII giả lập **tồn tại ở log thô** (cả trong `message`, nested `context` và multiline log).
  3. Tìm kiếm cả 4 chuỗi PII gốc trên **Elasticsearch** và **Grafana Loki**; sau đó kiểm tra sự hiện diện của `[REDACTED_EMAIL]`, `[REDACTED_PHONE]`, `[REDACTED_CARD]`, `[REDACTED_TOKEN]`.
- **Tiêu chí đạt:** Truy vấn 4 chuỗi PII gốc trên cả ES và Loki trả về **`0` bản ghi**; tất cả các bản ghi tương ứng của lô `d06-pii-01` hiển thị chính xác thẻ `[REDACTED_*]`.
- **Bằng chứng (`docs/evidence/D06-pii-masking/`):** ảnh & JSON so sánh trước/sau (log thô trên volume vs bản ghi trong ES & Loki), kết quả truy vấn `0` hits cho chuỗi gốc.

---

### D07 — Dashboard Tổng hợp & Alerting tự động lỗi `5xx` → Webhook
- **Mục tiêu:** Kiểm chứng trực quan hóa real-time trên Kibana/Grafana và tự động phát hiện đột biến lỗi `5xx` (`FR-10`, `ADR-006`).
- **Thực hiện:**
  1. Bơm traffic hỗn hợp 2 phút (`--mode mixed --count 400 --duration 120`) và kiểm tra **Kibana Dashboard** cùng **2 Grafana Dashboards** (Nginx Overview + App/Multiline/PII Audit).
  2. Xác nhận rule `NginxHigh5xxSpike` ở trạng thái **`Normal`** và `GET http://127.0.0.1:9099/alerts` trả về `[]`.
  3. Chạy `python scripts/traffic_generator.py --mode spike-5xx --count 40 --interval 0.5` (bơm 40 lỗi `500`/`502`/`503` trong 20 giây, vượt ngưỡng `> 10` lỗi/phút).
  4. Theo dõi Grafana Unified Alerting chuyển trạng thái `Normal → Pending → Firing` (~20–30s), gọi `GET http://127.0.0.1:9099/alerts` xác nhận nhận payload JSON `status: "firing"`.
  5. Ngừng bơm lỗi và chờ ~70s xác nhận rule tự quay về `Normal` và `alert-webhook` nhận bản tin `status: "resolved"`.
- **Tiêu chí đạt:** Tất cả panel hiển thị đúng không lỗi; ghi nhận trọn chu trình `Normal → Pending → Firing → Resolved` kèm payload JSON lưu tại `/data/alerts.jsonl`.
- **Bằng chứng (`docs/evidence/D07-dashboards-alerting/`):** ảnh chụp Kibana & Grafana Dashboards (1440px Light Mode), ảnh trạng thái `Firing`, tệp `alerts-payload.json`.

---

### D08 — Benchmark định lượng **20.000 dòng log**: EFK vs Grafana Loki
- **Dataset chuẩn hóa:** Đúng **20.000 dòng Structured JSON Nginx Log** (~7.5–8.5 MB văn bản JSON thô), phân bổ 3 tệp (`gateway`: 10.000, `web-1`: 5.000, `web-2`: 5.000), tỷ lệ **80% `2xx` (16.000), 14% `4xx` (2.800), 6% `5xx` (1.200)**, gắn `batch_id="bench-20k"` và chèn sẵn 10 mã mục tiêu `request_id="bench-target-0001..0010"` cho truy vấn `Q4`.
- **Quy trình đo công bằng & chống sai số (`ADR-008`):**
  0. **Phân lớp thực thi:** `scripts/run-benchmark.ps1` chỉ điều phối (reset → `up` → `init-efk`); toàn bộ phép đo nằm trong `scripts/bench_measure.py` và báo cáo trong `scripts/bench_report.py` (Python stdlib + matplotlib, chạy giống nhau trên Windows/macOS/Linux).
  1. Trước mỗi profile (`efk`, `loki`): chạy `scripts/reset-env.ps1 -PurgeVolumes`, khởi chạy cô lập profile, chờ 30 giây ổn định rồi lấy **trung vị** RAM/CPU trong 6 giây để ghi nhận **RAM Idle (MiB)**, tách theo vai trò: storage (ES/Loki), collector (Fluent Bit/Alloy), UI (Kibana/Grafana), workload, alert-webhook.
  2. **Đồng bộ timestamp:** sinh bộ dataset 20.000 dòng với `timestamp` nằm trong khoảng 5 phút gần nhất tại thời điểm chạy để bảo đảm mọi câu truy vấn `[30m]` của Loki phủ 100% dữ liệu.
  3. **Nạp nguyên tử (Atomic Move):** đưa 3 tệp dataset vào `/var/log/shared/nginx/` bằng thao tác `mv` nguyên tử (từ thư mục tạm trên cùng volume, tên tệp `bench-*.access.json.log` để không ghi đè tệp log Nginx đang mở). RAM/CPU được lấy từ luồng `docker stats` chạy nền (~1 Hz, loại bỏ khung lặp) trong suốt cửa sổ ingest + 3 giây sau đó → **RAM Peak (MiB, tổng & theo vai trò)** và **CPU Peak/Avg (%)**, kèm số khung mẫu thực tế.
  4. Số bản ghi (lọc `batch_id="bench-20k"` trên cả ES và Loki) được poll **trong tiến trình mỗi 200 ms**, tách khỏi việc lấy mẫu `docker stats`, ghi nhận **thời điểm bản ghi đầu tiên truy vấn được** và **thời điểm đủ `20.000`** (time-to-queryable) cùng **độ phân giải thực tế** (chu kỳ poll đo được). Throughput (dòng/giây) chỉ là quy đổi `20.000 / time-to-queryable` và **bao gồm độ trễ cố định của pipeline** (Fluent Bit `Flush 1`, ES refresh 1s, Alloy batch ~1s), không phải năng lực ingest tối đa.
  5. **Flush đĩa trước khi đo dung lượng volume (MB):**
     - **Elasticsearch:** gọi `POST /nginx-logs-*/_refresh` và `POST /nginx-logs-*/_forcemerge?max_num_segments=1`; chỉ số so sánh = `store.size` của `nginx-logs-*` (index + doc values + `_source`). Đồng thời reindex cùng 20.000 document sang một index tạm dùng `_id` tự sinh để **định lượng chi phí `Generate_ID`** (`_id` băm nội dung chống trùng khi retry).
     - **Loki:** gọi `POST http://127.0.0.1:3100/flush`, chờ tới khi `loki_ingester_flush_queue_length == 0` và kích thước `/loki/chunks` ổn định 2 lần đo liên tiếp; chỉ số so sánh = `loki-data` **trừ `wal/`** (chunks nén + index TSDB). WAL là bản ghi chưa nén để phục hồi, được báo riêng.
     - Đối chiếu cả hai với kích thước file JSON thô ban đầu để tính **tỷ lệ phình index / tỷ lệ nén đĩa**; báo cáo nêu rõ dữ liệu tổng hợp có độ lặp cao nên tỷ lệ nén lạc quan hơn log thực tế.
  6. **Độ trễ 4 câu truy vấn đối chứng (ms — mỗi query 6 lượt: báo riêng lượt đầu *cold* và trung vị 5 lượt *warm*; Q2 của Loki dùng instant query):**

| Mã Query | Mô tả truy vấn | Elasticsearch (`POST /nginx-logs-*/_search`) | Loki (`GET /loki/api/v1/query_range`) |
|---|---|---|---|
| `Q1` | Lấy 100 bản ghi lỗi `5xx` mới nhất | `term: { status_class: "5xx" }`, `size: 100` | `{app="nginx", status_class="5xx"}` (`limit=100`) |
| `Q2` | Tổng hợp số request theo từng `instance` | `terms` aggregation trên `instance` | `sum by (instance) (count_over_time({app="nginx"}[30m]))` |
| `Q3` | Tìm theo đường dẫn URI (`/api/orders/crash`) | `term: { "uri.keyword": "/api/orders/crash" }` | `{app="nginx"} \|= "/api/orders/crash"` |
| `Q4` | Tìm chính xác 1 `request_id` (`bench-target-0001`, bài thử high-cardinality) | `term: { request_id: "bench-target-0001" }` | `{app="nginx"} \|= "bench-target-0001" \| json \| request_id="bench-target-0001"` |

- **Bằng chứng (`docs/evidence/D08-benchmark/`):** `d08-raw-metrics.csv`, `benchmark-summary.md` và bộ biểu đồ PNG.

---

### D09 — Kiểm thử Hợp đồng Schema & Tái lặp sạch từ đầu
- **Mục tiêu:** Xác nhận toàn bộ log sinh ra tuân thủ JSON Schema `v1` và hệ thống dựng sạch từ volume trống trong `<= 90 giây` (`NFR-04`, `NFR-07`).
- **Thực hiện:** `reset-env.ps1 -PurgeVolumes` → `docker compose --profile all up -d` → `init-efk.ps1` → `verify-stack.ps1` (gọi `validate_contracts.py` và chạy smoke assertions cho `D01`–`D04`, `D06`).
- **Tiêu chí đạt:** `verify-stack.ps1` thoát mã `0`, `100%` assertion `PASS`, thời gian sẵn sàng `<= 90s`.
- **Bằng chứng (`docs/evidence/D09-contracts-verify/`):** log đầy đủ của `validate_contracts.py` và `verify-stack.ps1`.

---

## 4. Kịch bản Vận hành Demo Trực tiếp (6–7 phút)

> **Nguyên tắc vận hành:** Giữ buổi demo tập trung vào các kịch bản tương tác trực quan, thay đổi real-time ngay trên màn hình; không chạy lại bài đo 20.000 log (`D08`) hay chờ dừng ES 30s (`D05`) trực tiếp mà trình chiếu số liệu & bằng chứng đã kiểm chứng sẵn ở cuối phiên.

1. **Phút 0–1 (Khởi động & Tổng quan):** Chạy `docker compose ps` hiển thị 11 container `healthy` ở profile `all`; giới thiệu nhanh cấu trúc 3 Nginx + `order-service` đổ log vào cả EFK và Loki.
2. **Phút 1–3 (`D01` + `D02` + `D03` — Tập trung, Lọc & Truy vết):** Chạy `traffic_generator.py --mode mixed` → lọc trực tiếp `2xx`/`4xx`/`5xx` và 5 log levels trên cả **Kibana** & **Grafana** → copy 1 mã `X-Request-ID` của lỗi `500` để truy vết xuyên `nginx-gateway-1` → `order-service-1`.
3. **Phút 3–4.5 (`D04` + `D06` — Multiline & PII Masking):** Mở 1 bản ghi **Multiline Traceback** gộp nguyên vẹn trên Kibana/Grafana, rồi đối chiếu trực tiếp dòng log thô trên `shared-logs` (có số thẻ/email/token giả lập) với kết quả tìm kiếm trên Kibana/Grafana (ra `0` bản ghi lộ PII gốc, toàn bộ hiển thị `[REDACTED_*]`).
4. **Phút 4.5–6 (`D07` — Alerting `5xx` sống):** Mở Dashboard Grafana → chạy `traffic_generator.py --mode spike-5xx --count 40` → quan sát rule `NginxHigh5xxSpike` nhảy sang **`Firing`** và mở `http://127.0.0.1:9099/alerts` xem payload JSON vừa bắn về.
5. **Phút 6–7 (Tổng hợp số liệu đo sẵn `D05` & `D08`):** Chiếu nhanh kết quả Disk Buffering (`400/400` không mất log khi ES dừng) và biểu đồ đối chứng RAM/Disk/Query giữa EFK và Loki trên 20.000 dòng log.
- **Dự phòng (Fallback):** Quay sẵn video màn hình 4 phút phủ trọn chuỗi `D01`–`D07` lưu cục bộ trên máy demo để dự phòng sự cố phần cứng.

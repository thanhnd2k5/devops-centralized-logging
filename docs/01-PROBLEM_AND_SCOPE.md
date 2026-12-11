# 01 — Phân tích Bài toán, Yêu cầu & Phạm vi Hệ thống (v3.0)

| Phiên bản | Thay đổi chính |
|---|---|
| v1.0 | Khởi tạo đặc tả bài toán và phạm vi cơ bản (4 Nginx + EFK + Loki) |
| v2.0 | Mở rộng 3 stack (EFK/ELK/Loki), 2 microservice, PII Masking, ILM/Retention, Benchmark 50k 2 chiều |
| **v3.0** | **Tái định biên tinh gọn & chuẩn hóa kỹ thuật:** tập trung 2 stack đối chứng **EFK vs Grafana Loki** (bỏ Logstash runtime và ES ILM/Loki Retention live khỏi phạm vi triển khai, chuyển sang phân tích kiến trúc & Production Hardening); hợp nhất backend thành **01** microservice `order-service` (5 log levels + slow + PII + Multiline); chốt Benchmark **20.000 log** EFK vs Loki và vá toàn bộ điểm rủi ro kỹ thuật (`FR-01`–`FR-11`, `NFR-01`–`NFR-07`) |

---

## 1. Phân tích bài toán thực tiễn: Vì sao cần Quản lý Log Tập trung?

Trong hệ thống phân tán container hóa (Docker / Kubernetes), lưu lượng người dùng đi qua nhiều tầng từ Reverse Proxy (`nginx-gateway`), cụm web upstream (`nginx-web-1`, `nginx-web-2`) đến tầng ứng dụng nghiệp vụ (`order-service`). Cách theo dõi log rời rạc truyền thống (`docker logs`, SSH vào từng máy chủ rồi `grep`) thất bại vì **6 nguyên nhân cốt lõi**:

1. **Vòng đời tạm thời của container (Ephemeral Containers):** Container khi bị crash, OOMKilled hoặc redeploy sẽ mất toàn bộ log cục bộ nếu không được thu thập tập trung theo thời gian thực.
2. **Phân mảnh đa nút và đa tầng (Multi-Node / Multi-Hop Fragmentation):** Một yêu cầu lỗi `500`/`502` để lại dấu vết rải rác từ lớp Reverse Proxy đến ứng dụng; không thể truy nguyên nhân gốc (Root Cause Analysis) nhanh nếu thiếu mã tương quan (`X-Request-ID`) và kho tìm kiếm tập trung.
3. **Log phi cấu trúc & lỗi vỡ dòng (Unstructured & Multiline Breakage):** Log văn bản thuần đòi hỏi Regex/Grok tốn CPU và dễ lỗi khi dữ liệu chứa ký tự đặc biệt; đồng thời exception stack trace nhiều dòng của ứng dụng sẽ bị tách vụn thành hàng chục sự kiện rời rạc nếu collector không hỗ trợ gộp multiline.
4. **Thiếu năng lực thống kê, trực quan hóa và cảnh báo tự động:** Không thể theo dõi biểu đồ tỷ lệ `2xx`/`4xx`/`5xx` theo thời gian thực hay tự động bắn cảnh báo Webhook khi lỗi `5xx` tăng đột biến.
5. **Rủi ro lộ lọt thông tin nhạy cảm (PII Leakage):** Nếu ứng dụng vô tình ghi email, số điện thoại, số thẻ hoặc `Authorization` token vào log mà không có lớp làm sạch (masking) trên pipeline, kho log tập trung trở thành điểm rò rỉ dữ liệu nghiêm trọng.
6. **Phình dung lượng lưu trữ không kiểm soát:** Hệ thống vận hành dài hạn nếu thiếu chiến lược quản trị vòng đời log (Index Lifecycle Management / Retention) sẽ cạn kiệt ổ đĩa và làm gián đoạn dịch vụ.

**Mô hình giải pháp chuẩn DevOps (4 tầng):**
`Log Producers (3 Nginx + order-service) → Log Collectors / Processors (Parse, Multiline, PII Mask, Buffer) → Centralized Storage (Elasticsearch / Loki) → Visualization & Alerting (Kibana / Grafana + Webhook)`.

---

## 2. Phạm vi hệ thống (Scope Definition)

### 2.1. Trong phạm vi triển khai thực nghiệm (In-Scope)

| Nhóm | Thành phần cụ thể | Ghi chú kỹ thuật |
|---|---|---|
| **Tầng phát sinh log — Edge Nginx (3 container)** | `nginx-gateway` (Reverse Proxy / Load Balancer, gắn & chuyển tiếp `X-Request-ID`), `nginx-web-1`, `nginx-web-2` | Xuất **Structured JSON Access Log** 19 trường khớp JSON Schema `v1`; xử lý an toàn `$upstream_response_time` |
| **Tầng phát sinh log — Backend Microservice (1 container)** | `order-service` (Python 3.12 stdlib, `:8001`) | Phát sinh **Application Structured JSON Log** đủ 5 cấp độ (`DEBUG`, `INFO`, `WARN`, `ERROR`, `CRITICAL`), endpoint chậm `/api/orders/slow`, dữ liệu PII giả lập (`D06`) và **Multiline Exception Traceback** (`D04`) |
| **Stack A — EFK** | `Elasticsearch 8.17` + `Fluent Bit 3.2` + `Kibana 8.17` | JSON parser, **Multiline Parser**, **Lua PII Masking**, **Filesystem Disk Buffer** chống mất log (`D05`), ES Index Templates rõ kiểu dữ liệu, Kibana Lens Dashboard |
| **Stack B — Grafana Loki** | `Grafana Loki 3.4` (TSDB v13) + `Grafana Alloy` + `Grafana 11.6` + `alert-webhook` | Thay thế Promtail (EOL 02/03/2026); khóa **6 Low-Cardinality Labels**; **Alloy Multiline + Go RE2 PII Replace**; Grafana Auto-provisioned Dashboards & **Unified Alerting `5xx` → `alert-webhook`** (`D07`) |
| **Độ tin cậy & Bảo mật Pipeline** | Disk Buffering (`D05`) + Multiline (`D04`) + PII Masking in-flight (`D06`) | Kiểm chứng định lượng trên cả 2 stack: mất `0/400` log khi ES tắt 30s; gộp chính xác `5/5` traceback; `0` bản ghi lộ PII gốc trên ES & Loki |
| **Benchmark định lượng EFK vs Loki (`D08`)** | Tập chuẩn hóa **20.000 dòng Structured JSON** | Chạy cô lập từng profile (`efk`, `loki`) từ volume sạch, đồng bộ timestamp, đo RAM Idle/Peak, CPU%, Throughput (dòng/giây), dung lượng đĩa sau flush/forcemerge, độ trễ 4 query `Q1`–`Q4` (6 lượt: 1 cold + 5 warm lấy trung vị) |
| **Hợp đồng & Kiểm chứng tự động (`D09`)** | JSON Schema Contracts (`docs/contracts/*.json`) + `validate_contracts.py` + `verify-stack.ps1` + `traffic_generator.py` + `run-benchmark.ps1` + `reset-env.ps1` | Đảm bảo tái lặp đồng nhất 100% trên mọi máy triển khai |

### 2.2. Ngoài phạm vi triển khai thực nghiệm (Out-of-Scope)

Các hạng mục sau không dựng trong `docker-compose.yml` cục bộ để giữ kiến trúc tập trung, gọn nhẹ, dễ làm chủ toàn bộ cấu hình và vận hành mượt trên máy 16GB RAM (toàn bộ các hạng mục này được phân tích đối chiếu ở mức lý thuyết và kiến trúc Production trong báo cáo kỹ thuật):

- **Stack ELK chạy Logstash & nhánh benchmark Grok:** Đã có Stack EFK (Fluent Bit) cùng chia sẻ tầng lưu trữ Elasticsearch + giao diện Kibana; sự khác biệt giữa **Logstash (JVM) vs Fluentd (Ruby+C) vs Fluent Bit (C)** và **Structured JSON vs Unstructured Grok** được phân tích chuyên sâu ở góc độ kiến trúc trong báo cáo (`ADR-001`, `ADR-002`).
- **Elasticsearch ILM Live Rollover & Loki Compactor Per-Level Retention:** Vòng đời log dài hạn (Hot–Warm–Cold–Delete, rollover, retention theo mức độ log) được phân tích trong mục thiết kế Production Hardening (`ADR-007`).
- **Điều phối Kubernetes / Helm / DaemonSet** hoặc cụm đa máy chủ cloud.
- **Elasticsearch Multi-Node HA** (3+ master/data nodes) và **Loki Microservices Mode** gắn S3/MinIO object storage.
- **Tầng đệm Apache Kafka / Redis** giữa shipper và storage (dùng disk buffer cục bộ của Fluent Bit minh họa nguyên lý bền vững trong lab).
- **TLS/mTLS & Enterprise RBAC/SSO** trên Elasticsearch/Kibana (`ADR-007`).
- **Metrics backend (Prometheus/Mimir)** và **Distributed Tracing backend (Tempo/Jaeger)**.
- **Kibana Webhook Alerting** (thuộc tính năng license thương mại Elastic Gold/Platinum — giải thích tại `ADR-006`).

---

## 3. Yêu cầu Chức năng & Phi chức năng (Acceptance Criteria)

### 3.1. Yêu cầu chức năng (Functional Requirements)

| Mã | Mô tả yêu cầu | Cách kiểm chứng |
|---|---|---|
| `FR-01` | Hệ thống chạy đồng thời 3 container Nginx (`nginx-gateway`, `nginx-web-1`, `nginx-web-2`) và 1 microservice (`order-service`), định tuyến toàn bộ lưu lượng qua `nginx-gateway`. | `D01`: gọi `/web/*` và `/api/orders/*`; xác nhận đủ 4 container nguồn phát sinh log tập trung. |
| `FR-02` | Toàn bộ Nginx Access Log và Application JSON Log tuân thủ đúng hợp đồng JSON Schema tại `docs/contracts/*.json`, không phát sinh lỗi parse trên bất kỳ stack nào. | `D02`, `D09`: chạy `validate_contracts.py` kiểm tra mẫu log thật khớp `nginx-access-log.v1.json` & `app-log.v1.json`. |
| `FR-03` | Phân loại nhất quán HTTP `status_class` (`2xx`/`3xx`/`4xx`/`5xx`) → Nginx `level` (`INFO`/`WARN`/`ERROR`), và `order-service` phát sinh đủ 5 cấp độ `DEBUG`, `INFO`, `WARN`, `ERROR`, `CRITICAL`. | `D02`: bơm đủ nhóm mã trạng thái và đủ 5 mức log, lọc chính xác trên Kibana (KQL) và Grafana (LogQL). |
| `FR-04` | Stack **EFK** gom log từ cả 4 container nguồn về Elasticsearch (`nginx-logs-*`, `app-logs-*`) và hỗ trợ tìm kiếm/lọc trực quan trên Kibana. | `D01`, `D02`: kiểm tra dữ liệu và dashboard trên profile `efk`/`all`. |
| `FR-05` | Stack **Loki** (qua Grafana Alloy) gom chính xác cùng nguồn log về Loki và cho phép truy vấn lọc bằng LogQL trên Grafana Explore. | `D01`, `D02`: lọc nhãn `status_class`, `level`, `service`, `instance` và bóc tách JSON khi truy vấn. |
| `FR-06` | Truy vết cùng một yêu cầu đi xuyên từ `nginx-gateway` xuống `order-service` bằng `X-Request-ID`, đồng thời lọc được yêu cầu chậm (`request_time >= 0.5s` / `duration_ms >= 500`). | `D03`: gửi 1 request lỗi `500` (`/api/orders/critical`) và 3 request `/api/orders/slow` kèm `X-Request-ID`, tìm đủ chuỗi 2 tầng trên cả EFK & Loki. |
| `FR-07` | Xử lý gộp **Multiline Stack Trace** chính xác trên cả Fluent Bit và Grafana Alloy: 1 exception nhiều dòng được lưu thành đúng **1 bản ghi duy nhất**. | `D04`: kích hoạt 5 exception Python (~10 dòng vật lý/lỗi) trên `order-service`, xác nhận số bản ghi sinh ra bằng đúng `5` trên cả ES và Loki. |
| `FR-08` | Pipeline EFK không mất log khi Elasticsearch tạm gián đoạn trong ngắn hạn nhờ Filesystem Disk Buffering của Fluent Bit. | `D05`: dừng ES 30s, bơm 200 request `/api/orders/ok` (400 dòng log: 200 gateway + 200 app) gắn `batch_id`, bật lại ES và xác nhận đếm đủ `400/400`. |
| `FR-09` | **PII Masking** tự động ẩn `email`, `phone`, `card_number`, `Bearer token` ngay trên pipeline Fluent Bit (Lua) và Grafana Alloy (`stage.replace`) trước khi ghi xuống kho lưu trữ. | `D06`: gửi request chứa dữ liệu PII giả lập, xác nhận file log thô có chuỗi gốc nhưng truy vấn trên ES & Loki trả về `0` khớp chuỗi gốc và chỉ thấy thẻ `[REDACTED_*]`. |
| `FR-10` | Có Dashboard tổng hợp (Kibana Lens & 2 Grafana Auto-provisioned Dashboards) và **Alerting tự động lỗi `5xx`** trên Grafana Unified Alerting (`> 10` lỗi `5xx`/phút) gửi JSON Webhook tới `alert-webhook`. | `D07`: kiểm tra panel dashboards; bơm đợt 40 lỗi `5xx`, ghi nhận vòng đời `Normal → Pending → Firing → Resolved` và payload JSON tại `GET http://127.0.0.1:9099/alerts`. |
| `FR-11` | Bộ script benchmark tự động chạy **20.000 dòng Structured JSON** so sánh cô lập EFK vs Loki (RAM, CPU, Throughput, Disk sau flush, Query `Q1`–`Q4`), xuất báo cáo số liệu chuẩn hóa. | `D08`: chạy `run-benchmark.ps1`, xuất CSV/Markdown tại `docs/evidence/D08-benchmark/`. |

### 3.2. Yêu cầu phi chức năng (Non-Functional Requirements)

| Mã | Tiêu chí | Ngưỡng mục tiêu |
|---|---|---|
| `NFR-01` | **Tính di động đa hệ điều hành (Portability)** | Stack Docker Compose (volume chuẩn quyền) và các script Python (`traffic_generator.py`, `validate_contracts.py`, `bench_measure.py`, `bench_report.py`) chạy đồng nhất trên Windows (Docker Desktop/WSL2), macOS và Linux không phụ thuộc `/var/lib/docker/containers` hay `docker.sock` quyền root; bộ script điều phối `.ps1` thiết kế cho Windows PowerShell (trên macOS/Linux có thể chạy qua `pwsh` hoặc gọi trực tiếp `docker compose` + Python). |
| `NFR-02` | **Ngân sách tài nguyên máy triển khai (16GB RAM)** | Profile `all` (11 container) <= **4.8 GB RAM**; từng profile cô lập: `efk` <= **3.6 GB**, `loki` <= **1.6 GB**. |
| `NFR-03` | **Độ trễ đưa log vào hệ thống (Ingestion Latency)** | Log mới xuất hiện trên Kibana và Grafana trong vòng **<= 5 giây** ở tải bình thường. |
| `NFR-04` | **Tính tái lặp (Reproducibility)** | Dựng mới từ trạng thái sạch (`reset-env.ps1 -PurgeVolumes` → `up -d` → `init-efk.ps1`) sẵn sàng vận hành trong **<= 90 giây** (sau khi đã pull sẵn images). |
| `NFR-05` | **Kiểm soát độ phân tán nhãn Loki (Cardinality Hygiene)** | Loki chỉ đánh index tối đa **6 nhãn độ phân tán thấp** (`app`, `log_type`, `service`, `instance`, `level`, `status_class`); tuyệt đối không đưa `request_id`, `uri`, `remote_addr`, `batch_id` vào stream labels. |
| `NFR-06` | **Minh bạch bằng chứng (Evidence Integrity)** | 100% số liệu trong báo cáo & slide phải có tệp đầu ra thật lưu trong `docs/evidence/` kèm thông số phần cứng máy đo và thời điểm chạy. |
| `NFR-07` | **Nhất quán hợp đồng dữ liệu (Schema Compliance)** | 100% bản ghi mẫu kiểm thử tự động trong `D09` hợp lệ theo JSON Schema tại `docs/contracts/`. |

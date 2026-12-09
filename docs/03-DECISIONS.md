# 03 — Nhật ký Quyết định Kiến trúc (Architecture Decision Records — ADR)

| Phiên bản | Thay đổi chính |
|---|---|
| v1.0 | Ghi nhận 8 quyết định kiến trúc nền tảng (`ADR-001` → `ADR-008`) |
| v2.0 | Mở rộng sang 3 stack (`efk`/`elk`/`loki`), 2 microservice, PII Masking, ILM & Retention |
| **v3.0** | **Chốt kiến trúc tinh gọn 2 stack (`EFK` vs `Grafana Loki`):** bỏ Stack ELK/Logstash thực thi (`ADR-001`, `ADR-002`) và ES ILM/Loki Retention live (`ADR-007`), chuyển sang phân tích lý thuyết & Production Hardening; hợp nhất backend thành `order-service` (`ADR-009`); chuẩn hóa phương pháp flush đĩa benchmark 20k (`ADR-008`) và đặc tả PII riêng cho Lua & Go RE2 (`ADR-010`) |

Tài liệu này lưu lại **lý do kỹ thuật, phương án thay thế và đánh đổi** của mọi quyết định kiến trúc trọng yếu trong hệ thống.

---

## ADR-001: Triển khai đối chứng 2 stack (EFK & Grafana Loki) bằng 3 Docker Compose Profiles (`efk`, `loki`, `all`)

- **Trạng thái:** Accepted (cập nhật v3.0)
- **Bối cảnh:** Hai trường phái kiến trúc gom log tập trung lớn nhất hiện nay là **Full-Text Inverted Index (ELK/EFK)** và **Label-Only Index + Compressed Chunks (Grafana Loki)**. Ở phiên bản v2.0 trước đó có dự định dựng thêm Stack ELK (Logstash) thành stack thứ 3, nhưng đánh giá lại cho thấy ELK chia sẻ chung hoàn toàn Elasticsearch + Kibana với EFK, không tạo khác biệt trực quan khi demo trực tiếp trong khi lại tăng mạnh độ phức tạp cấu hình (Logstash DSL, Grok, JVM nặng ~1 GB RAM, khởi động chậm).
- **Quyết định:** Dựng **01 tệp `docker-compose.yml`** với **3 profiles** trên cùng cụm workload 4 container (`3 Nginx` + `order-service`):
  - `--profile all`: Workload + **EFK** + **Loki** + `alert-webhook` (11 container, dùng vận hành và demo song song).
  - `--profile efk`: Workload + **EFK** cô lập (dùng cho kiểm thử Disk Buffering `D05` và Benchmark `D08`).
  - `--profile loki`: Workload + **Loki + Alloy + Grafana + Webhook** cô lập (dùng cho kiểm thử Alerting `D07` và Benchmark `D08`).
- **Đánh đổi:** Không chạy đo thực nghiệm riêng cho Logstash và Grok → bù đắp bằng phân tích chuyên sâu cơ chế **Logstash vs Fluentd vs Fluent Bit** và **Structured JSON vs Grok** ở Chương 2 & Chương 3 của báo cáo dựa trên tài liệu chính thức.

---

## ADR-002: Chọn Fluent Bit làm Collector cho Stack EFK thay vì Logstash hoặc Fluentd

- **Trạng thái:** Accepted (cập nhật v3.0)
- **Bối cảnh:** Trong hệ sinh thái Elastic/CNCF có 3 collector phổ biến: **Logstash** (JVM), **Fluentd** (Ruby+C) và **Fluent Bit** (C thuần).

| Tiêu chí | Logstash (ELK) | Fluentd (EFK truyền thống) | Fluent Bit (EFK hiện đại) |
|---|---|---|---|
| Ngôn ngữ / Runtime | Java (JVM) | Ruby + C | C thuần |
| RAM tiêu thụ cơ bản | ~500 MB – 1 GB | ~60 – 150 MB | **~15 – 30 MB** |
| Khởi động | Chậm (30–60s) | Nhanh (~3–5s) | **Tức thì (< 1s)** |
| Xử lý / ETL | Rất mạnh (hàng trăm filter) | Rất mạnh (1.000+ plugin) | Gọn nhẹ (Parser + Lua script) |
| Output Elasticsearch | Built-in | Cần cài Ruby gem `fluent-plugin-elasticsearch` | **Built-in (`es`)** |
| Disk Buffering khi ES tắt | Persistent Queue | File Buffer | **Filesystem Storage Chunk (built-in)** |

- **Quyết định:** Chọn **Fluent Bit (`fluent/fluent-bit:3.2`)** cho Stack EFK vì nhẹ tài nguyên, tích hợp sẵn Elasticsearch output, Multiline parser, Lua filter cho PII Masking và Filesystem Disk Buffer.
- **Đánh đổi:** Fluent Bit không có kho plugin ETL đồ sộ bằng Fluentd/Logstash (trên hệ thống lớn thường triển khai mô hình kết hợp *Fluent Bit làm Forwarder ở biên → Fluentd/Logstash làm Aggregator ở trung tâm* — phân tích rõ trong báo cáo).

---

## ADR-003: Thu thập log qua Shared Named Docker Volume (mount `:ro` cho Collector)

- **Trạng thái:** Accepted (cập nhật v3.0)
- **Bối cảnh:** Ba mô hình gom log container phổ biến là (1) Docker Logging Driver, (2) Mount `/var/lib/docker/containers` + `docker.sock`, và (3) Shared Named Volume.
- **Quyết định:** Dùng **Shared Named Volume `shared-logs`** (`/var/log/shared/nginx/*.log` và `/var/log/shared/app/*.log`), chuẩn hóa quyền thư mục `0755` và tệp `0644` (`umask 0022`). Bốn container sinh log mount `:rw`, còn `fluent-bit` và `alloy` mount `:ro` kèm volume lưu checkpoint/positions tách riêng.
- **Lý do & Đánh đổi:**
  - *Ưu điểm:* Chạy đồng nhất 100% trên Windows Docker Desktop (WSL2), macOS và Linux; không cần đặc quyền root đọc `docker.sock`; bảo đảm EFK và Loki đọc **chính xác cùng 20.000 dòng byte-for-byte** trong `D08`.
  - *Nhược điểm:* Khác mô hình Kubernetes 12-Factor (container ghi `stdout/stderr`, kubelet xoay vòng file và DaemonSet tail `/var/log/containers/*.log`) → trình bày rõ sự khác biệt này trong Chương 2 & Chương 4 báo cáo.

---

## ADR-004: Chuẩn hóa Structured JSON Log (kèm xử lý an toàn `$upstream_response_time`)

- **Trạng thái:** Accepted (cập nhật v3.0)
- **Quyết định:**
  1. Toàn bộ 3 container Nginx phát sinh **Structured JSON Access Log** (`escape=json`) tuân thủ `docs/contracts/nginx-access-log.v1.json`, dùng chỉ thị `map` ánh xạ sẵn `status_class` (`2xx`..`5xx`) và `level` (`INFO`/`WARN`/`ERROR`), cùng `$req_id` kế thừa/sinh mới `X-Request-ID`.
  2. Trên `nginx-gateway`, tắt upstream retry (`proxy_next_upstream off;`) và dùng `map` regex trích số thực đầu tiên của `$upstream_response_time` (mặc định `0.000`) để không bao giờ phát sinh giá trị `"-"`, chuỗi rỗng hoặc chuỗi nhiều giá trị `"0.002, 0.004"` làm vỡ cú pháp JSON.
- **Đánh đổi:** Tệp log thô JSON lớn hơn plain-text khoảng 25–35%, nhưng loại bỏ chi phí Regex/Grok khi ingest, chống vỡ cấu trúc khi URI/User-Agent có ký tự đặc biệt và khớp 100% JSON Schema.

---

## ADR-005: Dùng Grafana Alloy thay Promtail (EOL 02/03/2026) và khóa 6 Low-Cardinality Labels trên Loki

- **Trạng thái:** Accepted (cập nhật v3.0)
- **Bối cảnh:** Promtail đã đạt trạng thái **End-of-Life (EOL) ngày 02/03/2026**; collector kế nhiệm chính thức của Grafana Labs là **Grafana Alloy** (tương thích OpenTelemetry).
- **Quyết định:**
  1. Triển khai **Grafana Alloy** (`grafana/alloy`) đọc đồng thời Nginx JSON logs, App JSON logs và Multiline tracebacks.
  2. Khóa cứng **6 stream labels độ phân tán thấp** trong Loki: `app`, `log_type` (`nginx_access` | `app_json` | `app_multiline`), `service`, `instance`, `level`, `status_class`. Tuyệt đối không đưa `request_id`, `uri`, `remote_addr`, `batch_id` vào stream labels (lọc động bằng `|=` và `| json` khi truy vấn).
- **Đánh đổi:** Số lượng stream luôn cực nhỏ (<= 22 stream), ngăn chặn tuyệt đối lỗi *high-cardinality index explosion*, đổi lại truy vấn tìm chính xác 1 `request_id` duy nhất sẽ chậm hơn Elasticsearch (được đo kiểm chứng trực tiếp tại `Q4` của `D08`).

---

## ADR-006: Triển khai Alerting tự động lỗi `5xx` trên Grafana OSS (Loki) kèm `alert-webhook`

- **Trạng thái:** Accepted
- **Bối cảnh:** Ở bản **Elastic Basic (miễn phí)**, các connector gửi thông báo ra ngoài của Kibana Alerting (Webhook, Slack, Email) bị khóa sau license thương mại (Gold/Platinum). Ngược lại, **Grafana OSS (miễn phí 100%)** hỗ trợ sẵn **Unified Alerting** dựa trên LogQL và bắn Webhook miễn phí.
- **Quyết định:** Cấu hình Alert Rule `NginxHigh5xxSpike` bằng Grafana Provisioning YAML gửi HTTP POST tới dịch vụ nội bộ `alert-webhook` (`:9099`, Python stdlib) ghi log vào `/data/alerts.jsonl` và mở `GET /alerts`.
- **Giá trị thực tế:** Vừa đảm bảo vận hành offline 100%, vừa là dẫn chứng xác thực về **TCO / ranh giới License** khi so sánh EFK và Loki.

---

## ADR-007: Cấu hình Elasticsearch/Kibana Dev Mode và Đưa ILM/Retention vào Phân tích Production Hardening

- **Trạng thái:** Accepted (cập nhật v3.0)
- **Quyết định:**
  1. Chạy Elasticsearch single-node (`discovery.type=single-node`, `xpack.security.enabled=false`, `ingest.geoip.downloader.enabled=false`, `ES_JAVA_OPTS=-Xms512m -Xmx512m`, `mem_limit: 1536m`), cấp `mem_limit: 1536m` (`NODE_OPTIONS=--max-old-space-size=768`) cho Kibana để tránh OOM khi khởi chạy và vẽ Lens, bind toàn bộ cổng host vào `127.0.0.1`.
  2. Không dựng live **Elasticsearch ILM Rollover** hay **Loki Compactor Retention** trong Docker Compose lab (vì phức tạp khi bootstrap alias và không quan sát được xóa thực tế theo chu kỳ ngày trong phiên lab ngắn), mà phân tích đầy đủ cơ chế **Hot–Warm–Cold–Delete (ES ILM)**, **Per-Level Retention (Loki Compactor)** và **TLS/RBAC/HA Cluster** trong mục **Production Hardening Checklist** của báo cáo.
  3. Grafana cho phép truy cập ẩn danh nhưng chỉ với vai trò **`Viewer`** (xem dashboard khi demo); mọi thao tác cấu hình/alerting/API cần đăng nhập `admin/admin`. Mật khẩu mặc định và `auth_enabled: false` của Loki vẫn là **dev mode** — đưa vào Production Hardening cùng mục 2.
  4. Index Template của ES được cài bởi job một lần `es-init` chạy **trước** `fluent-bit` (`depends_on: service_completed_successfully`) thay vì bởi script tay, loại bỏ khoảng hở để log đầu tiên bị dynamic mapping sai kiểu.

---

## ADR-008: Phương pháp Benchmark 20.000 dòng log đối chứng EFK vs Loki (`D08`)

- **Trạng thái:** Accepted (cập nhật v3.0)
- **Bối cảnh:** Quy mô **20.000 dòng Structured JSON** (~7.5–8.5 MB JSON thô) đủ lớn để bộc lộ rõ sự chênh lệch về RAM JVM vs Go, tỷ lệ phình/nén lưu trữ trên đĩa và độ trễ truy vấn inverted index vs chunk scan, nhưng vẫn hoàn tất gọn và ổn định trên máy 16GB RAM.
- **Quyết định:**
  1. Sinh dataset **20.000 dòng JSON** ngay trước mỗi lượt đo (đồng bộ `timestamp` về thời điểm hiện tại để khớp cửa sổ truy vấn `[30m]` của Loki), tỷ lệ 80% `2xx` (16.000), 14% `4xx` (2.800), 6% `5xx` (1.200), kèm 10 bản ghi đích `bench-target-0001..0010` cho câu `Q4`.
  2. Chạy cô lập từng profile (`efk`, `loki`) từ volume trống (`reset-env.ps1 -PurgeVolumes`), chờ ổn định 30s đo **RAM Idle** (trung vị, tách theo vai trò storage/collector/UI để so sánh pipeline không bị giao diện chi phối), sau đó đưa tệp dataset vào volume bằng thao tác **`mv` nguyên tử**.
  3. **Tách phép đếm khỏi phép lấy mẫu tài nguyên:** đếm bản ghi trong tiến trình mỗi 200 ms, `docker stats` chạy nền ~1 Hz. Lý do: phiên bản đầu chạy `docker stats --no-stream` + tiến trình đếm + `sleep 1` tuần tự (~3s/vòng), khiến thời gian ingest bị lượng tử hóa theo chu kỳ vòng lặp (EFK `6.279s` vs Loki `6.218s` — không phân biệt được). Chỉ số được báo cáo là **time-to-queryable** kèm độ phân giải đo.
  4. **Bắt buộc flush dữ liệu xuống đĩa trước khi đo dung lượng:** `_refresh` + `_forcemerge?max_num_segments=1` trên Elasticsearch; trên Loki gọi `POST /flush` rồi chờ hàng đợi flush rỗng và `chunks/` ổn định (không `sleep` cố định). So sánh ES `store.size` với Loki **không tính WAL**.
  5. Chạy `Q1`–`Q4` mỗi query **6 lượt** (1 cold + 5 warm), báo cáo riêng cold và trung vị warm, ghi rõ giới hạn môi trường single-node lab và dữ liệu tổng hợp.
- **Đánh đổi:** Ở quy mô 20.000 dòng, các chỉ số thời gian chịu ảnh hưởng của độ trễ cố định trong pipeline; kết luận chính rút ra từ RAM và dung lượng lưu trữ, còn thời gian và độ trễ truy vấn chỉ mang tính minh họa xu hướng.

---

## ADR-009: Hợp nhất Backend thành 01 Microservice Python nhẹ (`order-service`)

- **Trạng thái:** Accepted (cập nhật v3.0)
- **Bối cảnh:** Để minh họa trọn vẹn 5 log levels (`DEBUG`→`CRITICAL`), truy vết xuyên tầng `X-Request-ID`, slow endpoint, PII giả lập và Multiline Exception Traceback mà không tạo thêm dịch vụ trùng lặp trách nhiệm.
- **Quyết định:** Triển khai **01** dịch vụ duy nhất `services/order-service` (Python 3.12 stdlib thuần `http.server`, build < 5 giây, tiêu thụ < 25 MB RAM, không phụ thuộc pip internet), ghi 2 tệp tách biệt: `order-service.app.json.log` (JSON 5 cấp độ) và `order-service.multiline.log` (plain-text traceback khi gọi `/api/orders/crash` hoặc `/api/orders/timeout`).
- **Đánh đổi:** Stateless, không cần database thật (PostgreSQL/Redis) để giữ trọng tâm vào Logging Pipeline.

---

## ADR-010: Thực hiện PII Masking In-Flight trên Cả 2 Collector theo Chuẩn Pattern Riêng

- **Trạng thái:** Accepted (cập nhật v3.0)
- **Bối cảnh:** Áp dụng nguyên tắc phòng vệ chiều sâu (*Defense-in-Depth*): chặn rò rỉ dữ liệu nhạy cảm ngay trên đường ống log trước khi ghi xuống kho lưu trữ.
- **Quyết định:** Áp dụng đồng bộ 4 quy tắc ẩn danh (`email`, `card_number`, `phone` VN, `Bearer token`) tại:
  - **Fluent Bit:** `infra/efk/fluent-bit/pii_mask.lua` dùng **Lua Patterns** chuẩn (`%d`, `%w`, `%f[%d]`, duyệt đệ quy toàn bộ bảng record gồm cả nested `context`).
  - **Grafana Alloy:** `stage.replace` dùng **Go RE2** với named capture group `(?P<pii>...)` trên dòng thô, đặt **sau** `stage.json`/`stage.labels` (parse trước, che sau) để bước che không thể làm dòng mất nhãn; có thêm mẫu riêng cho số JSON trần 16 chữ số thay bằng chuỗi có nháy để giữ JSON hợp lệ.
  - **Giá trị kiểu số:** cả hai engine đều coi số có phần nguyên 16 chữ số (ví dụ `"amount": 4111111111111111`) là số thẻ và thay bằng chuỗi `"[REDACTED_CARD]"`; phía ES bật `ignore_malformed` trên index `app-logs-*` để tài liệu không bị từ chối khi trường đó đã map là `long`.
- **Đánh đổi:** Tốn thêm một lượng nhỏ CPU cho khớp mẫu trên pipeline, đổi lại bảo đảm `0` bản ghi chứa chuỗi PII gốc tồn tại trong Elasticsearch và Loki (`D06`).

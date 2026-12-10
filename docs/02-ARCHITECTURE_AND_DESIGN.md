# 02 — Thiết kế Kiến trúc & Đặc tả Kỹ thuật Chi tiết (v3.0)

| Phiên bản | Thay đổi chính |
|---|---|
| v1.0 | Topology 11 container (4 Nginx + EFK + Loki + Alert Webhook) |
| v2.0 | Mở rộng 13 service / 4 profiles (EFK/ELK/Loki), 2 microservice, PII Masking, ES ILM & Loki Retention |
| **v3.0** | **Kiến trúc tinh gọn & chuẩn hóa vận hành:** 11 dịch vụ / **3 Docker Compose profiles** (`efk`, `loki`, `all`); 2 tầng workload (3 Nginx + 1 Python microservice `order-service`); vá toàn bộ điểm kỹ thuật: tách rõ chuẩn **Lua pattern** vs **Go RE2** cho PII Masking, xử lý an toàn `$upstream_response_time`, chuẩn hóa quyền `shared-logs`, nâng `mem_limit` Kibana lên `1536m`, tắt ES GeoIP downloader, mở API flush ingester trên Loki cho benchmark đĩa |

Tài liệu này là bản vẽ kỹ thuật chuẩn để triển khai `docker-compose.yml`, `services/`, `infra/` và `scripts/`, nhất quán với [01-PROBLEM_AND_SCOPE.md](01-PROBLEM_AND_SCOPE.md), [03-DECISIONS.md](03-DECISIONS.md) và các tệp JSON Schema tại [contracts/README.md](contracts/README.md).

---

## 1. Kiến trúc tổng thể 2 tầng & 2 Ngăn xếp Quản lý Log

```text
                       [ Client / scripts/traffic_generator.py ]
                                  │ HTTP :8080 (+ X-Request-ID, X-Demo-Batch)
                                  ▼
                     ┌─────────────────────────────────────────┐
                     │      nginx-gateway (Reverse Proxy /     │
                     │      Load Balancer · JSON Access Log)   │
                     └───────┬────────────────────────┬────────┘
              /web/*         │                        │   /api/orders/*
             ┌───────────────┴───────┐                ▼
             ▼                       ▼       ┌────────────────────────────┐
    ┌─────────────────┐     ┌─────────────────┐   │       order-service        │
    │   nginx-web-1   │     │   nginx-web-2   │   │      (Python :8001)        │
    │  (Edge Web #1)  │     │  (Edge Web #2)  │   │ • 5 Log Levels JSON        │
    │  JSON Access    │     │  JSON Access    │   │ • Slow Route & PII Mẫu     │
    └────────┬────────┘     └────────┬────────┘   │ • Multiline Traceback      │
             │                       │            └─────────────┬──────────────┘
             └───────────────────────┴─────────────┬────────────┘
                                                   │ Ghi log vào volume chung (:rw, umask 0022)
                                                   ▼
          ╔══════════════════════════════════════════════════════════════════════════╗
          ║            Shared Docker Volume: shared-logs (/var/log/shared)           ║
          ║  • nginx/gateway.access.json.log      • app/order-service.app.json.log   ║
          ║  • nginx/web-1.access.json.log        • app/order-service.multiline.log  ║
          ║  • nginx/web-2.access.json.log                                           ║
          ╚══════════════════════════╤═══════════════════════════╤═══════════════════╝
                          mount :ro  │                           │  mount :ro
                  ┌──────────────────▼───────────────┐   ┌───────▼─────────────────────────┐
                  │   STACK A — EFK (efk, all)       │   │   STACK B — LOKI (loki, all)    │
                  │ ┌──────────────────────────────┐ │   │ ┌─────────────────────────────┐ │
                  │ │        Fluent Bit 3.2        │ │   │ │       Grafana Alloy         │ │
                  │ │ • JSON + Multiline Parser    │ │   │ │ • Multiline stage           │ │
                  │ │ • Lua PII Masking            │ │   │ │ • Go RE2 PII replace        │ │
                  │ │ • Filesystem Disk Buffer     │ │   │ │ • 6 Low-Cardinality Labels  │ │
                  │ └──────────────┬───────────────┘ │   │ └──────────────┬──────────────┘ │
                  │                ▼ Bulk API        │   │                ▼ Push API       │
                  │ ┌──────────────────────────────┐ │   │ ┌─────────────────────────────┐ │
                  │ │      Elasticsearch 8.17      │ │   │ │      Grafana Loki 3.4       │ │
                  │ │ • Inverted Index + Mapping   │ │   │ │ • TSDB v13 Index            │ │
                  │ │ • Index Templates            │ │   │ │ • Compressed Chunks         │ │
                  │ └──────────────┬───────────────┘ │   │ └──────────────┬──────────────┘ │
                  │                ▼ KQL             │   │                ▼ LogQL          │
                  │ ┌──────────────────────────────┐ │   │ ┌─────────────────────────────┐ │
                  │ │         Kibana 8.17          │ │   │ │        Grafana 11.6         │ │
                  │ │ • Discover + Lens (:5601)    │ │   │ │ • Explore + 2 Dashboards    │ │
                  │ └──────────────────────────────┘ │   │ │ • Unified Alerting (:3000)  │ │
                  └──────────────────────────────────┘   │ └──────────────┬──────────────┘ │
                                                         │                │ Webhook POST   │
                                                         │                ▼                │
                                                         │ ┌─────────────────────────────┐ │
                                                         │ │       alert-webhook         │ │
                                                         │ │    :9099 /alerts (JSONL)    │ │
                                                         │ └─────────────────────────────┘ │
                                                         └─────────────────────────────────┘
```

---

## 2. Hợp đồng Dịch vụ, Cổng, Profiles & Ngân sách Tài nguyên

Mạng nội bộ duy nhất: `logging-net` (bridge). Mọi cổng ánh xạ ra máy host đều ràng buộc vào `127.0.0.1` (`ADR-007`). Tổng cộng có **11 dịch vụ thường trực** trong `docker-compose.yml` thuộc **3 profiles** (`efk`, `loki`, `all`), cộng thêm **01 job khởi tạo một lần** `es-init` (profile `efk`/`all`) chạy xong là thoát nên không xuất hiện trong `docker compose ps` và không tiêu tốn RAM ở trạng thái vận hành.

> **Lưu ý image tag:** Phiên bản dưới đây là baseline mục tiêu; cần xác minh pull thành công và lưu digest thực tế vào `docs/evidence/D00-env/` ở Bước 0 triển khai.

| # | Service | Image / Build | Compose Profiles | Cổng Host → Container | `mem_limit` | Healthcheck |
|---|---|---|---|---|---|---|
| 1 | `nginx-gateway` | `nginx:1.27-alpine` | *(mặc định — luôn chạy)* | `127.0.0.1:8080:80` | `64m` | `GET /health` |
| 2 | `nginx-web-1` | Build `frontend/` (`node:22-alpine` → `nginx:1.27-alpine`) | *(mặc định — luôn chạy)* | *(nội bộ `:80`)* | `48m` | `GET /health` |
| 3 | `nginx-web-2` | Build `frontend/` (`node:22-alpine` → `nginx:1.27-alpine`) | *(mặc định — luôn chạy)* | *(nội bộ `:80`)* | `48m` | `GET /health` |
| 4 | `order-service` | Build `services/order-service` (`python:3.12-alpine`) | *(mặc định — luôn chạy)* | *(nội bộ `:8001`)* | `96m` | `GET /health` |
| 5 | `elasticsearch` | `docker.elastic.co/elasticsearch/elasticsearch:8.17.2` | `efk`, `all` | `127.0.0.1:9200:9200` | `1536m` (`JVM 512m`) | `GET /_cluster/health` |
| 6 | `kibana` | `docker.elastic.co/kibana/kibana:8.17.2` | `efk`, `all` | `127.0.0.1:5601:5601` | `1536m` (`Node 768m`) | `GET /api/status` |
| 7 | `fluent-bit` | `fluent/fluent-bit:3.2` | `efk`, `all` | `127.0.0.1:2020:2020` | `128m` | `GET /api/v1/health` |
| 8 | `loki` | `grafana/loki:3.4.2` | `loki`, `all` | `127.0.0.1:3100:3100` | `512m` | `GET /ready` |
| 9 | `alloy` | `grafana/alloy:v1.8.2` | `loki`, `all` | `127.0.0.1:12345:12345` | `256m` | `GET /-/ready` |
| 10 | `grafana` | `grafana/grafana:11.6.0` | `loki`, `all` | `127.0.0.1:3000:3000` | `384m` | `GET /api/health` |
| 11 | `alert-webhook` | Build `services/alert-webhook` (`python:3.12-alpine`) | `loki`, `all` | `127.0.0.1:9099:9099` | `64m` | `GET /health` |
| — | `es-init` *(job một lần)* | `docker.elastic.co/elasticsearch/elasticsearch:8.17.2` (dùng lại image, chỉ chạy `bash` + `curl`) | `efk`, `all` | — | `64m` | `Exited (0)` — `fluent-bit` chờ `service_completed_successfully` |

### Ngân sách RAM trần theo từng Profile (đối chiếu `NFR-02`)

| Profile | Số container chạy | Tổng `mem_limit` cộng dồn | Ngưỡng `NFR-02` |
|---|---|---|---|
| Base Workload (3 Nginx + `order-service`) | 4 | `256 MiB` (~0.25 GiB) | — |
| `--profile efk` (Base + ES + Kibana + Fluent Bit) | 7 | `3456 MiB` (~3.38 GiB) | `<= 3.6 GB` |
| `--profile loki` (Base + Loki + Alloy + Grafana + Webhook) | 8 | `1472 MiB` (~1.44 GiB) | `<= 1.6 GB` |
| `--profile all` (Base + EFK + Loki + Webhook) | 11 | `4672 MiB` (~4.56 GiB) | `<= 4.8 GB` |

### Danh sách Docker Named Volumes & Quy ước quyền truy cập

| Volume | Mount | Vai trò |
|---|---|---|
| `shared-logs` | 4 Workload (`:rw`), `fluent-bit` & `alloy` (`:ro`) | Chứa toàn bộ tệp log nguồn (`nginx/`, `app/`) |
| `es-data` | `elasticsearch` (`/usr/share/elasticsearch/data`) | Dữ liệu Lucene index của Elasticsearch (đo dung lượng `D08`) |
| `flb-state` | `fluent-bit` (`/var/log/flb-storage`) | Checkpoint SQLite riêng cho từng input (`flb_tail_nginx.db`, `flb_tail_app.db`, `flb_tail_multiline.db`) và disk chunk buffer (`D05`) |
| `loki-data` | `loki` (`/loki`) | TSDB index và chunk nén của Loki (đo dung lượng `D08`) |
| `alloy-state` | `alloy` (`/var/lib/alloy/data`) | Lưu tệp vị trí đọc (`positions.yml`) của Grafana Alloy |
| `grafana-data` | `grafana` (`/var/lib/grafana`) | Trạng thái SQLite & alerting của Grafana |
| `webhook-data` | `alert-webhook` (`/data`) | Lưu tệp bằng chứng cảnh báo `alerts.jsonl` (`D07`) |

> **Quy ước quyền `shared-logs`:** Mọi container ghi log (`nginx-*`, `order-service`) tạo sẵn thư mục `/var/log/shared/nginx` và `/var/log/shared/app` với quyền `0755` và thiết lập `umask 0022` (tệp log có quyền `0644`) ngay trong entrypoint/startup để mọi UID của `fluent-bit` và `alloy` đọc được qua mount `:ro` không gặp `Permission Denied`.

---

## 3. Tầng Workload 2 lớp & Hợp đồng Định tuyến

Mọi request từ client đi qua `nginx-gateway` (`http://127.0.0.1:8080`). Gateway giữ nguyên header `X-Request-ID` nếu client gửi lên hoặc tự sinh `$request_id`, chuyển tiếp `X-Request-ID` và `X-Demo-Batch` xuống mọi upstream và trả lại `X-Request-ID` trong response header.

| Đường dẫn qua `nginx-gateway` | Dịch vụ đích | Mã HTTP | `status_class` / Level | Hành vi log sinh ra |
|---|---|---|---|---|
| `GET /health` | Gateway trực tiếp | `200` | `access_log off` | Không ghi log để tránh nhiễu số đếm |
| `GET /` & `/web/assets/*`, `/web/images/*` | Gateway / Web Pool | `302` / `200` | `access_log off` | Chuyển hướng về `/web/` và phục vụ bundle/ảnh tĩnh không làm nhiễu access log |
| `GET /web/` & `/web/products` | `web_pool` (`nginx-web-1`, `nginx-web-2`) | `200` | `2xx` / `INFO` | Cân bằng tải round-robin (giao diện React SPA tại `/web/` & JSON endpoint tại `/web/products`) |
| `GET /web/not-found` | `web_pool` (`nginx-web-1`, `nginx-web-2`) | `404` | `4xx` / `WARN` | Lỗi tài nguyên không tồn tại tại tầng Web |
| `GET /api/products` & `/api/products/<id>` | `order-service:8001` | `200` / `404` | `2xx` / `INFO` hoặc `WARN` | Danh mục sản phẩm cửa hàng; sản phẩm kho đối tác (`?stock_check=partner`) ngủ `0.72s` sinh slow log tự nhiên |
| `GET /api/orders` | `order-service:8001` | `200` | `2xx` / `INFO` | Danh sách đơn hàng gần đây trong phiên (số thẻ đã che `****-3333`) kèm `request_id` |
| `GET/DELETE /api/ops/*` | `order-service:8001` | `200` | `access_log off` | Tóm tắt trạng thái hạ tầng & đọc/xóa feed từ `alert-webhook` phục vụ `/web/ops` không gây nhiễu log |
| `GET /api/orders/ok` | `order-service:8001` | `200` | `2xx` / `INFO` | Ghi đúng 1 dòng `INFO` (phục vụ đối chiếu chính xác số dòng ở `D05`: 200 req = 200 gateway + 200 app = 400 dòng) |
| `POST /api/orders` | `order-service:8001` | `201` | `2xx` / `DEBUG` + `INFO` | Ghi log `DEBUG` (chi tiết payload) + `INFO` (tạo đơn) kèm dữ liệu PII giả lập (`email`, `phone`, `card_number`, `Bearer` token) phục vụ `D02` & `D06` |
| `GET /api/orders/bad-request` | `order-service:8001` | `400` | `4xx` / `WARN` | App ghi `WARN` dữ liệu không hợp lệ |
| `GET /api/orders/unauthorized` | `order-service:8001` | `401` | `4xx` / `WARN` | App ghi `WARN` kèm `Bearer` token giả lập (`D06`) |
| `GET /api/orders/rate-limit` | `order-service:8001` | `429` | `4xx` / `WARN` | App ghi `WARN` vượt ngưỡng tần suất |
| `GET /api/orders/slow` | `order-service:8001` | `200` | `2xx` / `WARN` (app) | Ngủ chủ động `0.8s`; Nginx ghi `request_time ~ 0.8s`, app ghi `WARN` slow endpoint (`D03`) |
| `GET /api/orders/critical` | `order-service:8001` | `500` | `5xx` / `CRITICAL` | App ghi JSON mức `CRITICAL` (`DB_CONNECTION_LOST`) phục vụ `D02` & `D03` |
| `GET /api/orders/crash` | `order-service:8001` | `500` | `5xx` / `ERROR` | Phát sinh **Python Multiline Traceback** (~10 dòng vật lý, có chứa `card_number` giả lập) vào `order-service.multiline.log` (`D04`, `D06`) |
| `GET /api/orders/timeout` | `order-service:8001` | `503` | `5xx` / `ERROR` | Phát sinh `503 Service Unavailable` + Multiline timeout traceback (`D04`, `D07`) |
| `GET /api/bad-gateway` | `127.0.0.1:59999` *(cổng chết)* | `502` | `5xx` / `ERROR` | Sinh lỗi `502 Bad Gateway` thực tại tầng Reverse Proxy (`D02`, `D07`) |

---

## 4. Hợp đồng Định dạng Log (3 Loại Log Nguồn)

Chi tiết schema máy đọc được đặt tại [contracts/nginx-access-log.v1.json](contracts/nginx-access-log.v1.json) và [contracts/app-log.v1.json](contracts/app-log.v1.json). Pipeline chỉ thu thập đúng 3 loại log dưới đây (không trộn Nginx `error.log` để giữ hợp đồng schema sạch).

### 4.1. Loại 1 — Nginx Structured JSON Access Log (`log_type: "nginx_access"`)
Ghi tại `/var/log/shared/nginx/{gateway,web-1,web-2}.access.json.log` gồm **19 trường**:
- Nhóm định danh & nhãn thấp: `timestamp` (ISO-8601), `app` (`"nginx"`), `log_type` (`"nginx_access"`), `service` (`"nginx-gateway"` | `"nginx-web"`), `instance` (`"nginx-gateway-1"` | `"nginx-web-1"` | `"nginx-web-2"`), `role` (`"gateway"` | `"upstream"`), `level` (`"INFO"` | `"WARN"` | `"ERROR"`), `status_class` (`"2xx"` | `"3xx"` | `"4xx"` | `"5xx"` | `"other"`).
- Nhóm ngữ cảnh HTTP & hiệu năng: `status` (integer), `method`, `uri`, `request_id`, `remote_addr`, `upstream_addr`, `request_time` (float), `upstream_response_time` (float), `body_bytes_sent` (integer), `http_user_agent`, `batch_id`.
- **An toàn kiểu số cho `upstream_response_time`:** `nginx-gateway` thiết lập `proxy_next_upstream off;` (tránh chuỗi nhiều giá trị phân cách dấu phẩy như `"0.002, 0.004"`) và dùng chỉ thị `map $upstream_response_time $upstream_rt_num` với regex `~^(?<rt>[0-9]+(?:\.[0-9]+)?)` lấy số thực (hoặc số nguyên) hợp lệ đầu tiên, mặc định `0.000` khi rỗng hoặc `"-"`.

### 4.2. Loại 2 — Application Structured JSON Log (`log_type: "app_json"`)
Ghi tại `/var/log/shared/app/order-service.app.json.log` gồm **13 trường**:
- `timestamp` (ISO-8601), `app` (`"app"`), `log_type` (`"app_json"`), `service` (`"order-service"`), `instance` (`"order-service-1"`), `level` (`"DEBUG"` | `"INFO"` | `"WARN"` | `"ERROR"` | `"CRITICAL"`), `status_class` (`"na"`), `request_id`, `batch_id`, `event` (vd `ORDER_CREATED`, `DB_CONNECTION_LOST`), `duration_ms` (float), `message` (chuỗi mô tả), `context` (object JSON metadata bổ sung).

### 4.3. Loại 3 — Application Multiline Exception Log (`log_type: "app_multiline"`)
Ghi tại `/var/log/shared/app/order-service.multiline.log` theo chuẩn plain-text traceback thực tế:
```text
2026-12-15 10:20:31,412 [ERROR] [service=order-service] [instance=order-service-1] [request_id=req-99a1] [batch_id=d04-multi] PaymentProcessingError: Upstream bank timeout for card 4532-1111-2222-3333
Traceback (most recent call last):
  File "/app/server.py", line 112, in handle_crash
    charge_remote_gateway(card_number, amount)
  File "/app/server.py", line 74, in charge_remote_gateway
    raise TimeoutError("Bank gateway did not respond within 3000ms")
TimeoutError: Bank gateway did not respond within 3000ms
```
- **Quy tắc nhận diện dòng đầu (First-line Regex) thống nhất trên 2 collector:**
  `^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} \[(DEBUG|INFO|WARN|ERROR|CRITICAL)\]`
- Mọi dòng tiếp theo không khớp mẫu đầu dòng đều được gộp vào sự kiện mở đầu đó — bảo đảm 1 exception = 1 sự kiện duy nhất (`D04`). Đặt `flush_timeout` / `max_wait_time = 2s` để sự kiện cuối cùng không bị kẹt quá lâu trong buffer.

### 4.4. Bộ 4 Quy tắc PII Masking phân tách theo Engine (`ADR-010`)

Do **Lua** dùng Lua Pattern (không hỗ trợ cú pháp PCRE như `\b`, `\d`, `\s`, `{n}`) còn **Grafana Alloy** dùng **Go RE2** (thay thế theo capture group), hai collector phải sử dụng đặc tả chính xác tương ứng dưới đây:

| Loại PII | Chuỗi thay thế | Fluent Bit — **Lua Pattern** (`pii_mask.lua`) | Grafana Alloy — **Go RE2** (`stage.replace` capture group) |
|---|---|---|---|
| Email | `[REDACTED_EMAIL]` | `[%w%._%%%+%-]+@[%w%.%-]+%.%a%a+` | `(?P<pii>[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})` |
| Số thẻ (16 số) | `[REDACTED_CARD]` | `%f[%d]%d%d%d%d[- ]?%d%d%d%d[- ]?%d%d%d%d[- ]?%d%d%d%d%f[%D]` | `(?:^\|[^0-9])(?P<pii>\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4})(?:[^0-9]\|$)` |
| Số điện thoại VN (`0...` / `+84...`) | `[REDACTED_PHONE]` | `%+84[- ]?[35789]...` và `%f[%d]0[35789]...%f[%D]` (hỗ trợ cả dạng liền và có `-` / khoảng trắng) | `(?:^\|[^0-9])(?P<pii>(?:\+84[- ]?\|0)[35789](?:\d{2}[- ]?\d{3}[- ]?\d{3}\|\d[- ]?\d{3}[- ]?\d{4}))(?:[^0-9]\|$)` |
| Bearer Token / JWT | `Bearer [REDACTED_TOKEN]` | `Bearer%s+[%w%-%.%_~%+/]+=*` | `Bearer\s+(?P<pii>[A-Za-z0-9\-._~+/]+=*)` → replace `[REDACTED_TOKEN]` |
| Số thẻ dạng **số JSON trần** (`"amount": 4111111111111111`) | `"[REDACTED_CARD]"` (chuỗi có nháy) | Nhánh `type(val) == "number"` trong `mask_value`: `1e15 <= |val| < 1e16` | `(?:^\|[^\\])":\s*(?P<pii>-?\d{16}(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*[,}\]]` → replace `"[REDACTED_CARD]"` (chạy trước mẫu thẻ tổng quát) |

- **Trên Fluent Bit:** `pii_mask.lua` duyệt đệ quy qua toàn bộ record Lua (cả trường chuỗi cấp 1 như `message`, `uri`, `log` lẫn mọi trường con trong nested table `context`) nên không làm hỏng cấu trúc JSON. Giá trị **kiểu số** có phần nguyên đúng 16 chữ số (ví dụ `{"amount": 4111111111111111}`) cũng bị thay bằng chuỗi `"[REDACTED_CARD]"`; `app-index-template.json` bật `index.mapping.ignore_malformed: true` để ES vẫn index tài liệu khi trường đó đã được map là `long` (trường bị bỏ qua được liệt kê trong `_ignored`).
- **Ranh giới số thống nhất 2 engine:** Lua dùng frontier `%f[%d]`/`%f[%D]`; RE2 không hỗ trợ lookaround nên dùng ký tự không-phải-số `(?:^|[^0-9])`…`(?:[^0-9]|$)` thay cho `\b` (vì `\b` bỏ sót số dính liền chữ cái/`_` hoặc escape JSON như `\n0987…`). Do ký tự biên bị "tiêu thụ", Alloy chạy mỗi mẫu thẻ/SĐT **2 lượt** để bắt các giá trị chỉ cách nhau 1 ký tự.
- **Trên Grafana Alloy:** thứ tự là **parse trước, che sau** — `stage.json` → `stage.timestamp` → `stage.labels` chạy trước, rồi mới tới chuỗi `stage.replace` trên dòng thô (giống thứ tự parser → Lua của Fluent Bit). Nhờ vậy nhãn/timestamp luôn được trích từ dòng gốc còn nguyên, và bước che PII không bao giờ làm một dòng mất hết nhãn (dòng không có nhãn sẽ bị Loki từ chối âm thầm). `stage.replace` chỉ thay đúng nội dung trong group `pii` bằng chuỗi ASCII thuần `[REDACTED_*]` (không chứa dấu `"` hay `\`) nên bảo toàn cú pháp JSON; riêng **số JSON trần 16 chữ số** đứng sau `":` được thay bằng chuỗi **có dấu nháy** `"[REDACTED_CARD]"` để `| json` trong LogQL vẫn parse được.

---

## 5. Thiết kế 2 Đường ống Thu thập & Lưu trữ

### 5.1. Stack A — EFK (`Elasticsearch 8.17` + `Fluent Bit 3.2` + `Kibana 8.17`)

1. **Fluent Bit (`infra/efk/fluent-bit/`):**
   - `[SERVICE]`: `Flush 1`, `HTTP_Server On` (`:2020`), `Health_Check On` (`/api/v1/health` trả `ok`/HTTP 200 hoặc `error`/HTTP 500 — dùng trong `init-efk.ps1` và `verify-stack.ps1`), `storage.path /var/log/flb-storage/chunks`, `storage.backlog.mem_limit 10M`, `scheduler.cap 10` (retry tối đa mỗi 10s, phục hồi nhanh sau `D05`).
   - 3 `[INPUT]` (`tail`) với `storage.type filesystem`, `Read_from_Head true`, mỗi input một tệp `DB /var/log/flb-storage/flb_tail_<input>.db` riêng (không dùng chung SQLite giữa các input):
     - Tag `nginx.access` ← `/var/log/shared/nginx/*.access.json.log` (Parser `json_nginx_iso`).
     - Tag `app.json` ← `/var/log/shared/app/*.app.json.log` (Parser `json_app_iso`).
     - Tag `app.multiline` ← `/var/log/shared/app/*.multiline.log` (`multiline.parser py_traceback`).
   - `[FILTER]` (`lua`): gọi `pii_mask.lua` làm sạch đệ quy toàn bộ 4 mẫu PII trên cả 3 tag.
   - `[OUTPUT]` (`es`): đẩy `nginx.access` vào `nginx-logs-YYYY.MM.DD`, `app.*` vào `app-logs-YYYY.MM.DD`, đặt `Suppress_Type_Name On`, `Retry_Limit False` (giữ log trên đĩa khi ES dừng ở `D05`), `Generate_ID On` (`_id` băm từ nội dung bản ghi → retry không sinh document trùng, giữ chính xác số đếm `400/400` và `20.000`).
2. **Elasticsearch (`infra/efk/elasticsearch/`):**
   - Cấu hình single-node lab: `discovery.type=single-node`, `xpack.security.enabled=false`, `ingest.geoip.downloader.enabled=false` (chạy offline sạch không gọi internet), `ES_JAVA_OPTS=-Xms512m -Xmx512m`.
   - `nginx-index-template.json` & `app-index-template.json`: `number_of_shards: 1`, `number_of_replicas: 0`, explicit mapping đúng kiểu dữ liệu (`keyword`, `integer`, `float`, `date`, `text`) cho từng trường hợp đồng; template `app` bật thêm `index.mapping.ignore_malformed: true` (phục vụ che PII kiểu số, Mục 4.4).
   - **Thứ tự cài template (chống race mapping):** job một lần `es-init` trong `docker-compose.yml` `PUT /_index_template/*` ngay khi ES `healthy`; `fluent-bit` khai báo `depends_on: es-init: condition: service_completed_successfully` nên **tài liệu đầu tiên** được index đã có mapping tường minh, không còn phụ thuộc vào việc người vận hành chạy script tay kịp lúc hay không.
3. **Kibana (`infra/efk/kibana/saved-objects.ndjson`):**
   - Cấp `mem_limit: 1536m` và `NODE_OPTIONS=--max-old-space-size=768` chống OOM khi khởi chạy và tải Lens.
   - `scripts/init-efk.ps1` kiểm tra Index Templates đã được `es-init` cài (báo lỗi rõ nếu thiếu) và import `saved-objects.ndjson` (export chuẩn từ Kibana 8.17.2) gồm 3 Data Views (`nginx-logs-*`, `app-logs-*`, `nginx-logs-*,app-logs-*`), 5 Saved Searches (`nginx-5xx-errors`, `nginx-slow-requests`, `app-multiline-tracebacks`, `app-pii-redacted`, `cross-tier-trace`) và Dashboard Lens `Centralized Logging - EFK Overview` (7 panels).

### 5.2. Stack B — Grafana Loki (`Loki 3.4` + `Grafana Alloy` + `Grafana 11.6` + `alert-webhook`)

1. **Grafana Alloy (`infra/loki/alloy/config.alloy`):**
   - **Luồng 1 (Nginx & App JSON):** `local.file_match` → `loki.source.file` → `loki.process` gồm: `stage.json` (trích xuất 6 nhãn thấp + `timestamp`) → `stage.timestamp` → `stage.labels` (gắn đúng **6 nhãn độ phân tán thấp**: `app`, `log_type`, `service`, `instance`, `level`, `status_class`) → `stage.label_drop` (`filename`) → `stage.replace` (5 mẫu PII Go RE2, gồm mẫu số JSON trần) → `loki.write`.
   - **Luồng 2 (Multiline Traceback):** `local.file_match` → `loki.source.file` → `loki.process` gồm: `stage.multiline` (regex đầu dòng ở Mục 4.3, `max_wait_time = "2s"`) → `stage.regex` (trích `level`, `service`, `instance`) → `stage.replace` (4 mẫu PII Go RE2) → `stage.static_labels` (`app="app"`, `log_type="app_multiline"`, `status_class="na"`) → `stage.labels` → `loki.write`.
   - **Kiểm soát Cardinality (`NFR-05`):** Tổng số stream tối đa trên lý thuyết = `15` (nginx) + `5` (app_json) + `2` (app_multiline) = **22 stream** — loại trừ hoàn toàn nguy cơ bùng nổ nhãn.
2. **Grafana Loki 3.4 (`infra/loki/loki-config.yaml`):**
   - `auth_enabled: false`, `schema_config` dùng `v13` + `store: tsdb` + `object_store: filesystem`.
   - `limits_config`: `ingestion_rate_mb: 32`, `ingestion_burst_size_mb: 64`, `per_stream_rate_limit: 16MB`, `reject_old_samples: true`, `reject_old_samples_max_age: 168h` (đủ rộng cho benchmark 20.000 log `D08` không bị `429`), `discover_service_name: []` (tắt label `service_name` mà Loki 3 tự gắn, giữ đúng 6 label theo `NFR-05`).
   - Sử dụng endpoint `POST http://127.0.0.1:3100/flush` trong kịch bản benchmark `D08` để đẩy toàn bộ chunk từ RAM ingester xuống đĩa, chờ hàng đợi flush rỗng và `chunks/` ổn định rồi mới đo dung lượng (không tính `wal/`).
3. **Grafana 11.6 Provisioning (`infra/loki/grafana/provisioning/`):**
   - **Phân quyền:** `GF_AUTH_ANONYMOUS_ENABLED=true` với `GF_AUTH_ANONYMOUS_ORG_ROLE=Viewer` — mở dashboard không cần đăng nhập để demo, nhưng mọi thao tác ghi (sửa datasource, xóa alert rule, API provisioning) trả `403` và cần đăng nhập `admin/admin`; `verify-stack.ps1` gửi Basic Auth khi gọi API provisioning.
   - `datasources/loki.yaml` (`uid: loki-main`).
   - `dashboards/`: 02 Dashboard JSON nạp tự động:
     1. **Nginx Traffic & Error Overview** (`2xx`/`4xx`/`5xx`, phân bố 3 container Nginx, Top error URIs, slow requests).
     2. **Application Logs, Multiline & PII Audit** (phân bố 5 mức `DEBUG`→`CRITICAL`, log Multiline Traceback từ `order-service`, bảng đối chứng log đã `[REDACTED_*]`).
   - `alerting/`: Rule **`NginxHigh5xxSpike`** đánh giá mỗi 10s:
     ```logql
     sum(count_over_time({app="nginx", log_type="nginx_access", instance="nginx-gateway-1", status_class="5xx"}[1m]))
     ```
     - Ngưỡng `Last > 10`, `for: 20s`, `noDataState: OK` → Contact Point Webhook `POST http://alert-webhook:9099/alerts` (`group_wait: 5s`, `group_interval: 15s`, `repeat_interval: 1m`).

---

## 6. Cấu trúc thư mục triển khai mục tiêu

```text
devops-centralized-logging/
├── docker-compose.yml
├── .gitignore
├── README.md
├── frontend/                   # React 19 + Vite + Tailwind v4 Storefront (/web/) & Ops Console (/web/ops)
├── docs/
│   ├── README.md
│   ├── 01-PROBLEM_AND_SCOPE.md
│   ├── 02-ARCHITECTURE_AND_DESIGN.md
│   ├── 03-DECISIONS.md
│   ├── 04-DEMO_AND_BENCHMARK_PLAN.md
│   ├── 05-WBS_AND_SCHEDULE.md
│   ├── contracts/
│   │   ├── README.md
│   │   ├── nginx-access-log.v1.json
│   │   └── app-log.v1.json
│   ├── evidence/
│   └── bao-cao/
├── services/
│   ├── order-service/        # Dockerfile + server.py (Python stdlib, 5 levels + slow + PII + Multiline)
│   └── alert-webhook/        # Dockerfile + server.py (POST/GET/DELETE /alerts + /data/alerts.jsonl)
├── infra/
│   ├── nginx/
│   │   ├── common/json-logging.conf
│   │   ├── gateway.conf
│   │   ├── web-1.conf
│   │   └── web-2.conf
│   ├── efk/
│   │   ├── fluent-bit/       # fluent-bit.conf, parsers.conf, pii_mask.lua
│   │   ├── elasticsearch/    # nginx-index-template.json, app-index-template.json
│   │   └── kibana/           # saved-objects.ndjson
│   └── loki/
│       ├── loki-config.yaml
│       ├── alloy/config.alloy
│       └── grafana/provisioning/
├── scripts/
│   ├── init-efk.ps1
│   ├── traffic_generator.py
│   ├── validate_contracts.py
│   ├── verify-stack.ps1
│   ├── run-benchmark.ps1     # điều phối D08 (reset → up → init-efk → bench_measure → bench_report)
│   ├── bench_measure.py      # đo 1 profile: idle, time-to-queryable, dung lượng sau flush, Q1–Q4 cold/warm
│   ├── bench_report.py       # sinh d08-results.json, CSV, benchmark-summary.md, biểu đồ PNG
│   └── reset-env.ps1
├── tests/                    # Unit & contract tests (pytest)
└── .github/workflows/ci.yml  # GitHub Actions CI
```

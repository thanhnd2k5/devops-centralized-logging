# Centralized Logging Lab — EFK & Grafana Loki

- **Phiên bản đặc tả:** **v3.0** (kiến trúc tinh gọn 2 tầng, 2 ngăn xếp đối chứng **EFK vs Grafana Loki**, tập trung vào độ tin cậy đường ống, bảo mật log in-flight, cảnh báo tự động và đo đạc định lượng thực tế).
- **Trạng thái hiện tại:** Đã hoàn thiện đặc tả thiết kế (`docs/`), mã nguồn hạ tầng (`docker-compose.yml`, `services/`, `infra/`, `scripts/`) và bộ bằng chứng thực nghiệm đầy đủ `D00`–`D09` (`docs/evidence/`). Bước tiếp theo là biên soạn báo cáo kỹ thuật & slide từ dữ liệu thực nghiệm.

---

## 1. Tóm tắt kiến trúc & Phạm vi hệ thống

Hệ thống mô phỏng cụm dịch vụ phân tán 2 tầng gồm **03 container Nginx** (`nginx-gateway`, `nginx-web-1`, `nginx-web-2`) và **01 backend microservice Python** (`order-service`), phát sinh đồng thời:
- **Nginx Structured JSON Access Logs** (`19` trường theo JSON Schema chuẩn, phân loại sẵn `2xx`/`3xx`/`4xx`/`5xx` và `INFO`/`WARN`/`ERROR`).
- **Application Structured JSON Logs** đủ 5 cấp độ (`DEBUG`, `INFO`, `WARN`, `ERROR`, `CRITICAL`) kèm mã tương quan xuyên tầng `X-Request-ID` và đường dẫn chậm (`/api/orders/slow`).
- **Multiline Exception Stack Traces** (lỗi nhiều dòng từ `order-service`) và dữ liệu giả lập chứa thông tin nhạy cảm (**PII**) để kiểm chứng cơ chế làm sạch log ngay trên pipeline.

Toàn bộ log được gom tập trung song song trên **02 ngăn xếp chuẩn DevOps** thông qua **3 Docker Compose profiles** (`efk`, `loki`, `all` — tổng **11 container**):

1. **Stack A — EFK:** `Elasticsearch 8.17` + `Fluent Bit 3.2` + `Kibana 8.17`
   - Hỗ trợ JSON parser, **Multiline Parser**, **Lua PII Masking** in-flight, **Filesystem Disk Buffering** chống mất log khi Elasticsearch tạm gián đoạn, Index Templates rõ kiểu dữ liệu và Kibana Lens Dashboard.
2. **Stack B — Grafana Loki:** `Grafana Loki 3.4` (TSDB v13) + `Grafana Alloy` (kế nhiệm Promtail đã EOL ngày 02/03/2026) + `Grafana 11.6` + `alert-webhook`
   - Kiểm soát nghiêm ngặt **6 nhãn độ phân tán thấp (Low-Cardinality Labels)**, xử lý **Multiline** & **PII Masking** qua `loki.process`, Auto-provisioned Dashboards và **Unified Alerting** tự động phát hiện đột biến lỗi `5xx` bắn JSON Webhook về `alert-webhook`.

### Các năng lực vận hành & thực nghiệm chính
- **Gom log đa container & Truy vết xuyên tầng (`D01`–`D03`):** Tập trung log từ 3 Nginx + `order-service`, lọc `2xx`/`4xx`/`5xx`, lọc 5 log levels, truy vết 1 yêu cầu từ `nginx-gateway` xuống `order-service` qua `X-Request-ID` và phát hiện slow request (`>= 0.5s`).
- **Xử lý Multiline & Chống mất log (`D04`–`D05`):** Gộp traceback nhiều dòng thành đúng 1 bản ghi nguyên vẹn trên cả Fluent Bit và Alloy; bảo toàn `100%` log nhờ disk buffering khi Elasticsearch tạm dừng 30 giây.
- **Bảo mật Log in-flight — PII Masking (`D06`):** Tự động che `email`, `phone`, `card_number` và `Bearer` token ngay trên đường ống collector trước khi lưu vào Elasticsearch và Loki.
- **Dashboard & Alerting tự động lỗi `5xx` (`D07`):** Grafana Unified Alerting (LogQL) chuyển đủ vòng đời `Normal → Pending → Firing → Resolved` và ghi nhận JSON Webhook tại `alert-webhook`.
- **Benchmark định lượng EFK vs Loki trên 20.000 dòng log (`D08`):** Đo cô lập trên từng profile từ volume sạch: RAM Idle/Peak, CPU%, Throughput ingest (dòng/giây), dung lượng lưu trữ đĩa sau flush/forcemerge và độ trễ truy vấn `Q1`–`Q4`.

---

## 2. Bản đồ tài liệu kỹ thuật (SSOT)

Đọc theo đúng thứ tự dưới đây. Quy tắc ưu tiên khi có xung đột xem tại [docs/README.md](docs/README.md).

| Thứ tự | Tài liệu | Mục đích |
|---|---|---|
| 00 | [docs/README.md](docs/README.md) | Bản đồ tài liệu, quy tắc nguồn sự thật và các điểm chờ xác minh môi trường |
| 01 | [docs/01-PROBLEM_AND_SCOPE.md](docs/01-PROBLEM_AND_SCOPE.md) | Phân tích bài toán, phạm vi In/Out-of-scope, yêu cầu chức năng (`FR-01`–`FR-11`) & phi chức năng (`NFR-01`–`NFR-07`) |
| 02 | [docs/02-ARCHITECTURE_AND_DESIGN.md](docs/02-ARCHITECTURE_AND_DESIGN.md) | Topology 11 dịch vụ / 3 profiles, port/volume/RAM contract, định tuyến 2 tầng, đặc tả EFK, Loki/Alloy, PII Masking (Lua & RE2), Multiline & Alerting |
| 03 | [docs/03-DECISIONS.md](docs/03-DECISIONS.md) | Nhật ký ADR (`ADR-001` → `ADR-010`) giải thích các quyết định kiến trúc & đánh đổi |
| 04 | [docs/04-DEMO_AND_BENCHMARK_PLAN.md](docs/04-DEMO_AND_BENCHMARK_PLAN.md) | 9 kịch bản kiểm chứng `D01`–`D09`, phương pháp benchmark 20.000 log (`D08`) và kịch bản vận hành demo trực tiếp |
| 05 | [docs/05-WBS_AND_SCHEDULE.md](docs/05-WBS_AND_SCHEDULE.md) | Phân rã WBS cho 5 thành viên (`M1`–`M5`) và lộ trình triển khai 4 tuần |
| 06 | [docs/contracts/README.md](docs/contracts/README.md) | Hợp đồng JSON Schema chuẩn hóa cho Nginx Access Log và Application Log (`v1`) |
| 07 | [docs/evidence/README.md](docs/evidence/README.md) | Quy chuẩn lưu bằng chứng thực nghiệm `D00`–`D09` |
| 08 | [docs/bao-cao/README.md](docs/bao-cao/README.md) | Khung Báo cáo kỹ thuật 6 chương, dàn ý Slide và tài liệu tổng hợp phản biện `DEFENSE_QA.md` |

---

## 3. Cấu trúc thư mục dự án (mục tiêu)

```text
devops-centralized-logging/
├── README.md
├── .gitignore
├── docker-compose.yml              # Profiles: base (3 Nginx + order-service), efk, loki, all
├── frontend/                       # React 19 + Vite + Tailwind Storefront (/web/) & System Ops Console (/web/ops)
├── docs/                           # Bộ tài liệu SSOT v3.0, JSON contracts, bằng chứng & báo cáo
│   ├── README.md
│   ├── 01-PROBLEM_AND_SCOPE.md
│   ├── 02-ARCHITECTURE_AND_DESIGN.md
│   ├── 03-DECISIONS.md
│   ├── 04-DEMO_AND_BENCHMARK_PLAN.md
│   ├── 05-WBS_AND_SCHEDULE.md
│   ├── contracts/
│   ├── evidence/
│   └── bao-cao/
├── services/                       # Mã nguồn dịch vụ Python nhẹ (stdlib thuần)
│   ├── order-service/              # Microservice đơn hàng (5 log levels + slow + PII mẫu + Multiline)
│   └── alert-webhook/              # Dịch vụ nhận & lưu JSON cảnh báo 5xx từ Grafana
├── infra/                          # Cấu hình hạ tầng Nginx, EFK, Loki
│   ├── nginx/                      # Gateway + web-1 + web-2 (JSON access log 19 trường, phục vụ frontend tĩnh)
│   ├── efk/                        # Fluent Bit (Lua PII, Multiline, Disk Buffer), ES Templates, Kibana
│   └── loki/                       # Loki 3.4 (TSDB v13), Alloy (6 labels, Multiline, RE2 PII), Grafana
├── scripts/                        # Script sinh traffic, contract test, benchmark 20k, verify & reset
├── tests/                          # Unit & config tests (contracts, services, PII rules, dataset-20k)
├── .github/workflows/ci.yml        # GitHub Actions CI (pytest + docker compose config + frontend build)
└── slides/                         # File slide thuyết trình và sơ đồ minh họa
```

---

## 4. Hướng dẫn vận hành nhanh

> **Lưu ý Windows:** Nếu lệnh `python` gặp Microsoft Store alias (`Python was not found`), hãy thay bằng `py` (các script `.ps1` đã tự động fallback sang `py`).

```powershell
# 1. Khởi chạy đồng thời Workload + EFK + Loki + Alert Webhook (11 container)
docker compose --profile all up -d

# 2. Khởi chạy cô lập từng stack để kiểm thử độ tin cậy & benchmark (D05, D08)
docker compose --profile efk up -d
docker compose --profile loki up -d

# 3. Import Kibana Saved Objects cho Stack EFK (Index Templates đã được job es-init cài tự động trước khi fluent-bit chạy)
powershell -ExecutionPolicy Bypass -File scripts/init-efk.ps1

# 4. Bơm traffic hỗn hợp 2xx/4xx/5xx + PII + Multiline + Slow request
python scripts/traffic_generator.py --mode mixed --count 500

# 5. Kích hoạt đợt lỗi 5xx cho kịch bản Alerting (D07)
python scripts/traffic_generator.py --mode spike-5xx --count 40

# 6. Chạy bộ Benchmark 20.000 log đối chứng EFK vs Loki (D08)
powershell -ExecutionPolicy Bypass -File scripts/run-benchmark.ps1

# 7. Kiểm chứng tự động Schema Contract & Smoke Test (D01–D04, D06, D09)
powershell -ExecutionPolicy Bypass -File scripts/verify-stack.ps1

# 8. Dọn sạch container và volume giữa các lượt thử
powershell -ExecutionPolicy Bypass -File scripts/reset-env.ps1 -PurgeVolumes

# 9. Mở giao diện Storefront & System Ops Console (sau khi stack đã chạy)
# http://127.0.0.1:8080/web/      (Cửa hàng NovaTech — tạo đơn/PII/slow/crash tự nhiên)
# http://127.0.0.1:8080/web/ops   (System Ops — kiểm tra Load Balancer, Alert Webhook & Stress Probe)
# http://127.0.0.1:5601           (Kibana)
# http://127.0.0.1:3000           (Grafana)
```

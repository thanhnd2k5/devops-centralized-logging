# Bản đồ Tài liệu Kỹ thuật — Centralized Logging (EFK & Grafana Loki)

Phiên bản đặc tả: **v3.0** · Lộ trình thực hiện: **3–4 tuần (`W1`–`W4`)** · Quy mô nhóm triển khai: **05 thành viên**.

Thư mục `docs/` là **nguồn sự thật duy nhất về mặt kỹ thuật (Single Source of Truth — SSOT)** của hệ thống. Mọi cấu hình trong `docker-compose.yml`, `services/`, `infra/`, kịch bản `scripts/`, báo cáo trong `docs/bao-cao/` và slide trong `slides/` đều phải nhất quán với bộ tài liệu này.

---

## Lịch sử phiên bản bộ tài liệu

| Phiên bản | Thay đổi chính |
|---|---|
| v1.0 | Khung đặc tả cơ bản (4 Nginx + EFK + Loki + Alerting `5xx` + Benchmark 20k) |
| v2.0 | Mở rộng sang 3 stack (EFK/ELK/Loki), 2 microservices, PII Masking, ES ILM & Loki Retention, Benchmark 50k 2 chiều |
| **v3.0** | **Tái định biên tinh gọn & chuẩn hóa kỹ thuật:** bỏ Stack ELK/Logstash thực thi và ES ILM/Loki Retention (chuyển sang phân tích kiến trúc & Production Hardening để tập trung chiều sâu vào 2 stack đối chứng **EFK vs Loki**); hợp nhất backend thành **01** microservice `order-service` (5 log levels + slow + PII + Multiline); tinh chỉnh Benchmark `D08` về **20.000 log** kèm quy trình flush đĩa chính xác cho ES & Loki; bổ sung đặc tả pattern riêng cho Lua & Go RE2, xử lý `$upstream_response_time` an toàn trên Nginx, nâng RAM Kibana lên `1536m` và chuẩn hóa quyền `shared-logs` |

---

## 1. Thứ tự đọc khuyến nghị

Đọc lần lượt từ trên xuống dưới trước khi triển khai cấu hình hoặc viết báo cáo kỹ thuật:

| # | Tài liệu | Nội dung chính | Trạng thái |
|---|---|---|---|
| 01 | [01-PROBLEM_AND_SCOPE.md](01-PROBLEM_AND_SCOPE.md) | Phân tích bài toán log phân tán, phạm vi In/Out-of-scope, `FR-01`–`FR-11` & `NFR-01`–`NFR-07` | Baseline v3.0 |
| 02 | [02-ARCHITECTURE_AND_DESIGN.md](02-ARCHITECTURE_AND_DESIGN.md) | Kiến trúc 2 tầng (3 Nginx + `order-service`) & 2 Stack Logging (`efk`, `loki`, `all` — 11 container), port/volume/RAM, PII Masking (Lua & RE2), Multiline & Alerting | Đã triển khai & xác minh digest |
| 03 | [03-DECISIONS.md](03-DECISIONS.md) | Nhật ký quyết định kiến trúc `ADR-001` → `ADR-010` và các đánh đổi kỹ thuật | Baseline v3.0 |
| 04 | [04-DEMO_AND_BENCHMARK_PLAN.md](04-DEMO_AND_BENCHMARK_PLAN.md) | 9 kịch bản kiểm chứng `D01`–`D09` (gồm Benchmark 20.000 log EFK vs Loki `D08`) và kịch bản demo trực tiếp 6–7 phút | Đã chạy & lưu bằng chứng `D01`–`D09` |
| 05 | [05-WBS_AND_SCHEDULE.md](05-WBS_AND_SCHEDULE.md) | Phân rã WBS L1/L2 cho 5 thành viên (`M1`–`M5`) theo lộ trình 4 tuần & Milestone Gates | Baseline v3.0 |
| 06 | [contracts/README.md](contracts/README.md) | Hợp đồng máy đọc được (JSON Schema) cho Nginx Access Log & Application Log (`v1`) | Đã kiểm chứng (`validate_contracts.py`) |
| 07 | [evidence/README.md](evidence/README.md) | Quy chuẩn lưu bằng chứng thực nghiệm `D00`–`D09` | Đã thu thập đầy đủ `D00`–`D09` |
| 08 | [bao-cao/README.md](bao-cao/README.md) | Cấu trúc Báo cáo kỹ thuật 6 chương, dàn ý Slide 20–22 trang & tài liệu ôn tập phản biện `DEFENSE_QA.md` | Sẵn sàng biên soạn |

---

## 2. Quy tắc ưu tiên khi có xung đột

```text
03-DECISIONS.md (ADR đã chốt)
        ↓
01-PROBLEM_AND_SCOPE.md (Phạm vi & tiêu chí nghiệm thu)
        ↓
02-ARCHITECTURE_AND_DESIGN.md + docs/contracts/*.json (Hợp đồng kỹ thuật, schema, port, pipeline)
        ↓
04-DEMO_AND_BENCHMARK_PLAN.md (Kịch bản kiểm chứng D01–D09)
        ↓
05-WBS_AND_SCHEDULE.md (Phân công & lộ trình triển khai)
        ↓
docs/bao-cao/* và slides/* (Trình bày kết quả, không tự tạo thông số ngoài evidence)
```

**Nguyên tắc bắt buộc:**
1. Không đưa thêm công cụ ngoài phạm vi (như Logstash, Kafka, Kubernetes, Tempo, Prometheus) vào `docker-compose.yml` khi chưa cập nhật ADR trong `03-DECISIONS.md`.
2. Mọi số liệu RAM, CPU, tốc độ ingest, dung lượng đĩa và độ trễ truy vấn trong báo cáo & slide **bắt buộc** trích từ dữ liệu chạy thật tại `docs/evidence/`.
3. Khi thay đổi bất kỳ trường JSON nào của log, phải cập nhật đồng bộ `docs/contracts/*.json`, bảng đặc tả trong `02-ARCHITECTURE_AND_DESIGN.md` và chạy lại contract check (`D09`).

---

## 3. Danh mục cần xác minh ở Bước 0 triển khai

- [x] Chốt phạm vi tinh gọn v3.0: 4 container workload (`3 Nginx` + `order-service`), 2 stack đối chứng (`EFK` + `Loki`) qua 3 Compose profiles (`efk`, `loki`, `all`).
- [x] Chốt các điểm vá kỹ thuật trong đặc tả: Lua pattern & Go RE2 riêng cho PII Masking, flush chunk Loki & forcemerge ES trước khi đo đĩa ở `D08`, nâng `mem_limit` Kibana lên `1536m`, tắt ES GeoIP downloader, chuẩn hóa `$upstream_response_time` và quyền `shared-logs`.
- [x] Xác minh pull thành công toàn bộ Docker image tags ở Bước 0 triển khai và ghi digest vào `docs/evidence/D00-env/`.
- [ ] Hoàn thiện gán danh sách thành viên vào Slot `M1`–`M5` và tạo nhánh phát triển trên Git (nếu chia nhóm nhiều máy).

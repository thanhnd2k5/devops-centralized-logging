# Khung Báo cáo Kỹ thuật, Slide & Tài liệu Phản biện (`docs/bao-cao/` — v3.0)

Thư mục này tổ chức toàn bộ tài liệu tổng hợp kết quả nghiên cứu, thiết kế hệ thống, kết quả thực nghiệm (`docs/evidence/`), dàn ý slide trình bày và bộ câu hỏi rà soát chéo kiến thức cho cả nhóm.

---

## 1. Cấu trúc 6 Chương Báo cáo Kỹ thuật

| Tệp dự kiến | Tiêu đề chương / mục | Phụ trách |
|---|---|---|
| `00-mo-dau-va-phan-cong.md` | Trang bìa, Lời mở đầu, Mục lục, Danh mục hình/bảng/từ viết tắt, Bảng phân công công việc | M5 (+ M1 rà soát) |
| `01-chuong-1-tong-quan-va-bai-toan.md` | **Chương 1: Tổng quan về Quản lý Log Tập trung**<br>• 1.1. Bài toán log phân tán trong hệ thống container/microservices & 6 nguyên nhân cần gom log tập trung<br>• 1.2. Mô hình đường ống xử lý log 4 tầng<br>• 1.3. Chuẩn hóa **Log Level** (`DEBUG`→`CRITICAL`), **Structured Logging** (JSON vs Unstructured text/Grok) và bài toán **Multiline Stack Trace** | M2 |
| `02-chuong-2-kien-truc-efk-va-loki.md` | **Chương 2: Kiến trúc các Hệ thống Quản lý Log Tập trung**<br>• 2.1. Kiến trúc ELK / EFK (Elasticsearch Inverted Index, so sánh **Logstash vs Fluentd vs Fluent Bit**, Disk Buffering, Kibana)<br>• 2.2. Kiến trúc Grafana Loki (Label-only Index TSDB v13, Compressed Chunks, Cardinality Hygiene, **Grafana Alloy** thay Promtail EOL 03/2026, LogQL)<br>• 2.3. Bảo mật Log in-flight (PII Masking) và Cơ chế Alerting từ log | M1 (2.1) + M3 (2.2, 2.3) |
| `03-chuong-3-so-sanh-va-ung-dung-thuc-te.md` | **Chương 3: So sánh Giải pháp & Khả năng Ứng dụng Thực tế**<br>• 3.1. Ma trận so sánh toàn diện **ELK / EFK vs Grafana Loki** (kiến trúc lưu trữ, tài nguyên, tốc độ tìm kiếm, license/TCO)<br>• 3.2. Các bẫy vận hành thực tế (Loki High-Cardinality Explosion, Elasticsearch JVM Heap & Split-Brain, chi phí Regex/Grok)<br>• 3.3. 03 Case study chọn kiến trúc theo quy mô doanh nghiệp (Startup / E-commerce vừa / Enterprise yêu cầu kiểm toán) | M4 |
| `04-chuong-4-thiet-ke-va-trien-khai-he-thong.md` | **Chương 4: Thiết kế và Triển khai Hệ thống Thực nghiệm**<br>• 4.1. Kiến trúc 2 tầng & 3 Docker Compose profiles (`efk`, `loki`, `all` — 11 container)<br>• 4.2. Thiết kế cụm 3 Nginx + `order-service` & Hợp đồng JSON Schema (`v1`)<br>• 4.3. Triển khai Stack EFK (Fluent Bit JSON/Multiline/Lua PII/Disk Buffer, ES Templates, Kibana)<br>• 4.4. Triển khai Stack Loki (Alloy 6 labels + Multiline + Go RE2 PII, Grafana 2 Dashboards & Alerting `5xx` → `alert-webhook`) | M1, M2, M3 |
| `05-chuong-5-ket-qua-kiem-chung-va-benchmark.md` | **Chương 5: Kết quả Kiểm chứng và Đánh giá Benchmark**<br>• 5.1. Kết quả kiểm chứng chức năng, độ tin cậy & bảo mật (`D01`–`D07`, `D09`)<br>• 5.2. Kết quả Benchmark `D08` (**20.000 log**: EFK vs Loki — RAM Idle/Peak, CPU, Throughput, dung lượng đĩa sau flush/forcemerge, độ trễ truy vấn `Q1`–`Q4`)<br>• 5.3. Thảo luận kỹ thuật và khuyến nghị từ số liệu đo thực tế | M4 (+ M1, M2, M3 bổ sung bằng chứng) |
| `06-ket-luan-va-tai-lieu-tham-khao.md` | **Chương 6: Production Hardening, Kết luận và Hướng phát triển**<br>• 6.1. Chênh lệch giữa Lab và Production (Multi-node HA, TLS/RBAC, 12-Factor `stdout/stderr` + Kubernetes DaemonSet, quản trị vòng đời log **Elasticsearch ILM Hot–Warm–Cold–Delete** & **Loki Compactor Per-Level Retention**, tầng đệm Kafka)<br>• 6.2. Kết luận & Hướng phát triển (OpenTelemetry hợp nhất Logs–Metrics–Traces)<br>• 6.3. Danh mục Tài liệu tham khảo (Elastic, CNCF Fluent, Grafana Labs, Nginx, OWASP/RFC) | M5 |
| `DEFENSE_QA.md` | **Tài liệu Rà soát Kiến thức & Phản biện Chéo** (Bản tóm tắt kiến trúc 1 trang + 25–30 câu hỏi kỹ thuật sâu theo 4 nhóm: Nguyên lý lưu trữ, Chi tiết cấu hình, Phân tích số liệu Benchmark, Tình huống sự cố vận hành) | M5 (+ cả nhóm đóng góp) |

---

## 2. Dàn ý Slide trình bày (20–22 trang · tổng 15–20 phút cho 5 thành viên)

1. **Slide 1–4 (M2 — 2.5 phút):** Bài toán log phân tán, 6 vấn đề cốt lõi, chuẩn 5 Log Levels, Structured JSON Log vs Unstructured Text, Multiline Stack Trace & kiến trúc cụm 3 Nginx + `order-service`.
2. **Slide 5–7 (M1 — 2.5 phút):** Kiến trúc ELK/EFK, cơ chế Inverted Index của Elasticsearch, so sánh Logstash vs Fluentd vs Fluent Bit & cơ chế Disk Buffering chống mất log.
3. **Slide 8–10 (M3 — 2.5 phút):** Kiến trúc Grafana Loki (TSDB v13 + Compressed Chunks + 6 Low-Cardinality Labels), Grafana Alloy (thay Promtail EOL 03/2026), PII Masking in-flight & Alerting `5xx` Webhook.
4. **Slide 11–13 (M1 + M2 + M3 — 6–7 phút):** **Demo trực tiếp** theo [04-DEMO_AND_BENCHMARK_PLAN.md](../04-DEMO_AND_BENCHMARK_PLAN.md#4-kịch-bản-vận-hành-demo-trực-tiếp-67-phút) (`D01`–`D03` lọc `2xx`/`4xx`/`5xx` & trace `X-Request-ID` → `D04` & `D06` Multiline Traceback & PII `[REDACTED_*]` → `D07` bơm spike `5xx` kích hoạt Alert `Firing` & xem JSON tại `alert-webhook`).
5. **Slide 14–18 (M4 — 2.5 phút):** Biểu đồ kết quả Benchmark 20.000 log (`D08` EFK vs Loki), kết quả Disk Buffering (`D05`), ma trận so sánh TCO/License và 3 Case study chọn kiến trúc.
6. **Slide 19–22 (M5 — 2 phút):** Production Hardening Checklist (HA, TLS/RBAC, ES ILM & Loki Retention, Kubernetes `stdout`), Kết luận, Hướng phát triển (OpenTelemetry) và Phiên hỏi đáp.

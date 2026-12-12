# Báo cáo Kỹ thuật — Hệ thống Quản lý Log Tập trung (`docs/bao-cao/`)

Thư mục này chứa toàn bộ mã nguồn Markdown, sơ đồ kỹ thuật SVG→PNG, ảnh chụp minh chứng thực tế từ `docs/evidence/` và pipeline đóng gói báo cáo Word (`.docx`) / PDF cho **Nhóm 7 — Lớp `RIPT1417-20261-01` — Học phần Thực hành DevOps**.

---

## 1. Cấu trúc tệp nguồn Báo cáo Kỹ thuật (`build.ps1`)

| Tệp hiện hành | Nội dung chính | Thành viên phụ trách chính |
|---|---|---|
| `00-bia.md` & `cover.json` | Trang bìa chuẩn PTIT–RIPT, Bảng 0.1 phân công 5 thành viên, Mục lục tự động, Danh mục từ viết tắt (Bảng 0.2), Lời mở đầu | M5 (`Nguyễn Đức Thành` — `B23DCCC152`) |
| `01-chuong-1-tong-quan.md` | **Chương 1: Tổng quan về quản lý log tập trung** (1.1 Bài toán phân mảnh đa tầng & pipeline 4 tầng; 1.2 Chuẩn mức log RFC 5424, JSON vs văn bản thuần, multiline; 1.3 Phạm vi & `FR-01`–`FR-11`, `NFR-01`–`NFR-07`) | M3 (`Nguyễn Trung Dân` — `B23DCCC028`) |
| `02-chuong-2-kien-truc.md` | **Chương 2: Kiến trúc các giải pháp quản lý log tập trung** (2.1 ELK/EFK, Elasticsearch Inverted Index, Logstash vs Fluentd vs Fluent Bit, Disk Buffering; 2.2 Loki TSDB v13, Compressed Chunks, Cardinality, Grafana Alloy thay Promtail EOL 03/2026, LogQL; 2.3 In-flight PII Masking & Unified Alerting) | M1 (`Nguyễn Xuân Bắc` — `B23DCCC016`) + M2 (`Đặng Thành Công` — `B23DCCC024`) |
| `03-chuong-3-so-sanh.md` | **Chương 3: So sánh giải pháp và khả năng ứng dụng thực tế** (3.1 Ma trận đối chiếu EFK vs Loki kèm mô hình license SSPL/ELv2/AGPLv3; 3.2 Ba bẫy vận hành thực tế; 3.3 Lựa chọn kiến trúc theo 3 quy mô doanh nghiệp) | M4 (`Phạm Xuân Kỳ` — `B23DCCC092`) |
| `04-chuong-4-thiet-ke-trien-khai.md` | **Chương 4: Thiết kế và triển khai hệ thống thực nghiệm** (4.1 Kiến trúc 2 tầng, 3 Docker Compose profiles `efk`/`loki`/`all` & 7 volumes; 4.2 Cụm 3 Nginx, `order-service`, giao diện React 19 `/web/` & `/web/ops`, JSON Schema v1; 4.3 Triển khai log pipeline EFK & Loki, quy tắc PII Lua Pattern vs Go RE2, Alerting Webhook) | M1 + M2 + M3 + M5 |
| `05-chuong-5-kiem-chung-benchmark.md` | **Chương 5: Kết quả kiểm chứng và đánh giá benchmark** (5.1 Môi trường & phương pháp đo công bằng; 5.2 Kết quả kiểm chứng `KB-01`–`KB-07` & `KB-09`, `9/9` ca `pytest`, ảnh thật Kibana/Grafana; 5.3 Benchmark 20.000 log RAM/CPU, Time-to-queryable, dung lượng sau flush/forcemerge, độ trễ `Q1`–`Q4` và 5 giới hạn phương pháp) | M4 (`Phạm Xuân Kỳ` — `B23DCCC092`) + cả nhóm đối chiếu bằng chứng |
| `06-chuong-6-hardening-ket-luan.md` | **Chương 6: Chuẩn hóa vận hành thực tế, kết luận và hướng phát triển** (6.1 Chuyển đổi Production Hardening: HA, TLS/mTLS, RBAC, 12-Factor DaemonSet, Kafka, ES ILM & Loki Compactor; 6.2 Tổng hợp đáp ứng `FR`/`NFR` & mở rộng OpenTelemetry; Tài liệu tham khảo `[1]`–`[18]`) | M5 (`Nguyễn Đức Thành` — `B23DCCC152`) |

---

## 2. Tài sản sơ đồ và quy trình đóng gói tài liệu

- `diagrams_spec.mjs` + `scripts/render_diagrams.mjs`: Sinh 5 sơ đồ SVG→PNG đơn sắc (`hinh-1-1`, `hinh-2-1`, `hinh-4-1`, `hinh-4-4`, `hinh-5-1`) trong `images/`.
- `images/`: Chứa 5 sơ đồ kỹ thuật, 2 ảnh giao diện Light Mode (`/web/`, `/web/ops`) và 9 ảnh minh chứng/biểu đồ (`hinh-5-2`..`hinh-5-10`).
- `build.ps1`: Chạy Docker `pandoc/core:3.8` ghép `00-*.md`..`06-*.md`, áp bộ lọc `ptit-layout.lua`, chạy hậu xử lý `scripts/polish_docx.ps1` và cập nhật mục lục qua Microsoft Word (`scripts/update_toc_word.ps1`) ra tệp `build/bao-cao.docx`.

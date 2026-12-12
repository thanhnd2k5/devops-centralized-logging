# 05 — Phân rã Công việc (WBS) & Lộ trình Triển khai 4 Tuần (v3.0)

| Phiên bản | Thay đổi chính |
|---|---|
| v1.0 | Lịch trình cơ bản 5 ngày |
| v2.0 | Lộ trình 4 tuần cho 3 stack (EFK/ELK/Loki) + ILM/Retention + Benchmark 50k 2 chiều |
| **v3.0** | **Cân bằng lại tải kỹ thuật cho 5 thành viên theo kiến trúc tinh gọn 2 stack (EFK vs Loki):** gỡ bỏ khối lượng triển khai Logstash/Grok và ES ILM/Loki Retention, hợp nhất tầng backend còn `order-service`, chuyển trọng tâm vào chất lượng cấu hình, độ tin cậy demo và kiểm chứng 20.000 log (`D01`–`D09`) |

- **Quy mô nhóm:** 05 thành viên (`M1` – `M5`).
- **Thời lượng kế hoạch:** **4 tuần (`Tuần 1` → `Tuần 4`)** — có thể co gọn còn 3 tuần bằng cách ghép nửa cuối Tuần 3 với đầu Tuần 4 nếu cần.
- **Nguyên tắc phối hợp:** Mỗi thành viên đều trực tiếp tham gia cả 3 mảng (Kỹ thuật/Thực nghiệm + Biên soạn tài liệu + Thuyết trình), đồng thời tham gia 2 buổi rà soát chéo toàn hệ thống theo `docs/bao-cao/DEFENSE_QA.md` để nắm vững toàn bộ kiến trúc.

---

## 1. Phân vai 5 thành viên (Slot M1 – M5)

| Slot | Thành viên (MSSV) | Mảng kỹ thuật & mã nguồn phụ trách | Phần Báo cáo phụ trách | Phần Slide & Thuyết trình |
|---|---|---|---|---|
| **M1** *(Nhóm trưởng)* | **Nguyễn Xuân Bắc** (`B23DCCC016`) | Khung `docker-compose.yml` (3 profiles `efk`, `loki`, `all`), Stack **EFK** (Fluent Bit: JSON, Multiline, `pii_mask.lua`, Disk Buffer; `es-init` & ES Index Templates; Kibana Saved Objects & `init-efk.ps1`); kiểm chứng `D05`, `D06` (EFK) | Chương 2 (2.1: Kiến trúc ELK/EFK, so sánh Logstash/Fluentd/Fluent Bit) + Chương 4 (hạ tầng Compose & triển khai EFK) | Phần 2: Kiến trúc ELK/EFK, Disk Buffer & Demo Kibana |
| **M2** | **Đặng Thành Công** (`B23DCCC024`) | Stack **Grafana Loki** (`Loki 3.4` TSDB v13 + **Grafana Alloy** 6 low-card labels, Multiline, Go RE2 PII Replace + Grafana Auto-provisioning 2 Dashboards) + **Alerting `5xx` & `services/alert-webhook`**; kiểm chứng `D06` (Loki), `D07` | Chương 2 (2.2–2.3: Kiến trúc Loki TSDB/Chunks, Alloy thay Promtail EOL 03/2026, PII in-flight & Alerting) + Chương 4 (triển khai Loki & Alerting `5xx`) | Phần 3: Kiến trúc Loki/Alloy, PII Masking & Demo Grafana + Alerting `5xx` |
| **M3** | **Nguyễn Trung Dân** (`B23DCCC028`) | Tầng Workload: 3 container **Nginx** (`gateway.conf`, `web-1.conf`, `web-2.conf`, `json-logging.conf` 19 trường, `X-Request-ID`, `$upstream_response_time`) + `services/order-service` (5 log levels, `/slow`, PII mẫu, Multiline traceback) + Contracts JSON Schema + `validate_contracts.py`; kiểm chứng `D01`–`D04`, `D09` | Chương 1 (Tổng quan, chuẩn 5 Log Levels, Structured Log & phạm vi) + Chương 4 (tầng Workload & Schema Contracts) | Phần 1: Bài toán log phân tán, Structured Log, 5 Levels & Demo Workload |
| **M4** | **Phạm Xuân Kỳ** (`B23DCCC092`) | Bộ công cụ sinh tải & tự động hóa (`traffic_generator.py`, `verify-stack.ps1`, `reset-env.ps1`), thiết kế & thực thi **Benchmark 20.000 log (`D08`)** (`run-benchmark.ps1`, `bench_measure.py`, `bench_report.py`: đồng bộ timestamp, atomic move, ES forcemerge + Loki flush, 4 query `Q1`–`Q4` × 6 lượt), phân tích đối chiếu TCO/License & Case Study | Chương 3 (Ma trận so sánh EFK vs Loki, bẫy vận hành & Case Study doanh nghiệp) + Chương 5 (Toàn bộ kết quả kiểm chứng & phân tích Benchmark `D08`) | Phần 4: Kết quả Benchmark 20k EFK vs Loki và khuyến nghị chọn kiến trúc |
| **M5** | **Nguyễn Đức Thành** (`B23DCCC152`) | Xây dựng ứng dụng web **React 19 / Vite** (`frontend/`: Storefront `/web/` và System Ops Console `/web/ops`), phát triển bộ kiểm thử tự động `pytest` (`tests/`), cấu hình CI (`.github/workflows/ci.yml`), vẽ sơ đồ kiến trúc và tổng biên tập báo cáo | Phần mở đầu (`00-bia.md`), Chương 4 (mục giao diện vận hành), Chương 6 (Production Hardening, Kết luận, Hướng phát triển & Tài liệu tham khảo) | Phần 5: Giao diện Ops, Production Hardening, Kết luận & điều phối Q&A |

---

## 2. Bảng phân rã công việc (WBS L1/L2)

Quy ước trạng thái: `Todo` / `In progress` / `Done`.

| ID | Cấp | Nội dung công việc | Owner | Depends | Đầu ra (Deliverable) | Mốc | Status |
|---|---|---|---|---|---|---|---|
| **WBS-1** | **L1** | **Đặc tả SSOT v3.0, Schema Contracts & Chuẩn bị Môi trường** | **M1** | — | Bộ `docs/` v3.0 + JSON Schema + `D00-env` | **Tuần 1** | **Done** |
| 1.1 | L2 | Hoàn thiện bộ tài liệu kỹ thuật `docs/01`–`05`, `docs/contracts/*.json`, `evidence/README.md`, `bao-cao/README.md` | M1 + M5 | — | Toàn bộ file đặc tả v3.0 | Tuần 1 | Done |
| 1.2 | L2 | Khởi tạo Git repo chung (nhánh `main` + feature branches), xác minh pull thành công toàn bộ Docker images & lưu digest môi trường | Cả nhóm | 1.1 | Repo Git + `docs/evidence/D00-env/` | Tuần 1 | Done |
| **WBS-2** | **L1** | **Tầng Workload (3 Nginx + `order-service`) & Bộ Scripts** | **M2** | WBS-1 | Cụm 4 container nguồn + bộ scripts | **Tuần 2** | **Done** |
| 2.1 | L2 | Cấu hình `nginx-gateway`, `nginx-web-1`, `nginx-web-2` (JSON 19 trường, `X-Request-ID`, `X-Demo-Batch`, `proxy_next_upstream off`, map `$upstream_response_time`, route `502`, `umask 0022`) | M2 | 1.2 | `infra/nginx/*` | Tuần 2 | Done |
| 2.2 | L2 | Code `services/order-service` (Python 3.12 stdlib: 5 log levels JSON, `/slow`, PII mẫu, `/crash` & `/timeout` sinh Multiline Traceback) | M2 | 2.1 | `services/order-service/*` | Tuần 2 | Done |
| 2.3 | L2 | Viết `traffic_generator.py` (`mixed`, `deterministic`, `spike-5xx`, `dataset-20k`), `validate_contracts.py` và `reset-env.ps1` | M2 | 2.2 | `scripts/traffic_generator.py`, `validate_contracts.py`, `reset-env.ps1` | Tuần 2 | Done |
| **WBS-3** | **L1** | **Triển khai Stack EFK (`docker-compose` + Fluent Bit + ES + Kibana)** | **M1** | 2.1 | Profiles `efk`, `all` chạy ổn định | **Tuần 2** | **Done** |
| 3.1 | L2 | Dựng `docker-compose.yml` 3 profiles (`efk`, `loki`, `all`) và cấu hình Fluent Bit (`fluent-bit.conf`, `parsers.conf`, `pii_mask.lua` dùng Lua patterns, Multiline, Disk Buffer) | M1 | 2.1 | `docker-compose.yml`, `infra/efk/fluent-bit/*` | Tuần 2 | Done |
| 3.2 | L2 | Tạo ES Index Templates (`nginx-logs-*`, `app-logs-*`), cấu hình Kibana (`1536m`), export `saved-objects.ndjson` và viết `scripts/init-efk.ps1` | M1 | 3.1 | `infra/efk/elasticsearch/*`, `kibana/*`, `init-efk.ps1` | Tuần 2 | Done |
| **WBS-4** | **L1** | **Triển khai Stack Loki, Alloy, Dashboards & Alerting `5xx`** | **M3** | 2.1 | Profile `loki` auto-provisioned + `alert-webhook` | **Tuần 2** | **Done** |
| 4.1 | L2 | Cấu hình `loki-config.yaml` (TSDB v13, giới hạn ingestion phù hợp benchmark 20k) và `alloy/config.alloy` (6 low-card labels, Multiline, Go RE2 `stage.replace` PII) | M3 | 3.1 | `infra/loki/loki-config.yaml`, `alloy/config.alloy` | Tuần 2 | Done |
| 4.2 | L2 | Auto-provisioning Grafana (Datasource Loki, 2 Dashboards JSON, Alert Rule `NginxHigh5xxSpike` + Webhook Contact Point) và code `services/alert-webhook` | M3 | 4.1 | `infra/loki/grafana/provisioning/*`, `services/alert-webhook/*` | Tuần 2 | Done |
| **WBS-5** | **L1** | **Kiểm chứng Chức năng (`D01`–`D07`, `D09`) & Benchmark 20k (`D08`)** | **M4** | WBS-2, 3, 4 | Toàn bộ bằng chứng thật tại `docs/evidence/` | **Tuần 3** | **Done** |
| 5.1 | L2 | Chạy & thu bằng chứng `D01`–`D04`, `D05` (ES outage buffer), `D06` (PII Masking trên cả 2 stack), `D07` (Dashboards + Alert `Firing`/`Resolved`) | M1 + M2 + M3 | 2.3, 3.2, 4.2 | `docs/evidence/D01-D03-core/` → `D07-dashboards-alerting/` | Tuần 3 | Done |
| 5.2 | L2 | Viết & chạy `scripts/run-benchmark.ps1` cho `D08` (EFK vs Loki × 20.000 log × 6 lượt, đồng bộ timestamp, atomic move, ES forcemerge + Loki flush) | M4 | 5.1 | `scripts/run-benchmark.ps1`, `docs/evidence/D08-benchmark/` | Tuần 3 | Done |
| 5.3 | L2 | Hoàn thiện `scripts/verify-stack.ps1` (`D09`), kiểm thử dựng sạch trên máy thành viên khác, **Code Freeze** và quay video dự phòng 4 phút | M2 + M4 | 5.2 | `scripts/verify-stack.ps1`, video dự phòng | Cuối Tuần 3 | Done |
| **WBS-6** | **L1** | **Báo cáo Kỹ thuật, Slide & Diễn tập Tổng thể** | **M5** | WBS-5 | Báo cáo PDF, Slide, `DEFENSE_QA.md` | **Tuần 4** | **In progress** |
| 6.1 | L2 | Các thành viên hoàn thiện bản thảo các chương báo cáo gắn chặt số liệu & ảnh chụp thật từ `docs/evidence/` | M1–M5 | 5.2 | `docs/bao-cao/00-*.md` → `06-*.md` | Đầu Tuần 4 | Done |
| 6.2 | L2 | Vẽ sơ đồ kiến trúc, luồng dữ liệu, biểu đồ benchmark (SVG→PNG), biên tập nhất quán và xuất Báo cáo `.docx` → `.pdf` | M5 | 6.1 | Báo cáo `.pdf` & bảng phân công | Giữa Tuần 4 | Done |
| 6.3 | L2 | Thiết kế Slide thuyết trình (20–22 trang) và hoàn thiện `docs/bao-cao/DEFENSE_QA.md` (25–30 câu hỏi phản biện chéo) | M5 + Cả nhóm | 6.2 | `slides/*`, `docs/bao-cao/DEFENSE_QA.md` | Giữa Tuần 4 | Todo |
| 6.4 | L2 | Diễn tập thuyết trình cả 5 thành viên (bấm giờ tổng 15–20 phút gồm live demo 6–7 phút) và rà soát chéo toàn bộ kiến trúc & cấu hình | Cả nhóm | 6.3 | Đóng gói sạch bản bàn giao cuối | Cuối Tuần 4 | Todo |

---

## 3. Lộ trình theo từng Tuần (Milestone Gates)

| Giai đoạn | Mục tiêu chốt (Gate Review) |
|---|---|
| **Tuần 1 — Nền tảng & Đặc tả** | Hoàn tất SSOT v3.0 + JSON Schema contracts; khởi tạo Git repo chung; toàn bộ thành viên kéo sẵn Docker images và xác nhận môi trường Docker Desktop (`D00-env`). |
| **Tuần 2 — Triển khai Toàn bộ Hạ tầng** | Hoàn thành 100% mã nguồn hạ tầng: 3 Nginx + `order-service` (`M2`), `docker-compose.yml` 3 profiles + Stack EFK (`M1`), Stack Loki + Alloy + Grafana Provisioning + `alert-webhook` (`M3`). Song song phác thảo lý thuyết Chương 1–3 (`M4`, `M5`). |
| **Tuần 3 — Kiểm chứng, Benchmark 20k & Code Freeze** | Hoàn tất kiểm chứng `D01`–`D07`, `D09` và Benchmark 20.000 log `D08` (`M4`), lưu đầy đủ bằng chứng thật vào `docs/evidence/`. Cuối Tuần 3 chốt **Code Freeze** và quay video dự phòng 4 phút. |
| **Tuần 4 — Báo cáo, Slide & Diễn tập** | Biên tập tổng thể Báo cáo PDF + sơ đồ + biểu đồ thật (`M5`), hoàn thiện Slide & `DEFENSE_QA.md`. Tổ chức 1–2 buổi diễn tập thuyết trình bấm giờ và hỏi đáp chéo toàn hệ thống trước khi đóng gói bàn giao. |

---

## 4. Mẫu Bảng phân công công việc

| STT | Thành viên | Mã SV | Vai trò | Nhiệm vụ cụ thể được phân công | Tỷ trọng đóng góp | Trạng thái |
|---|---|---|---|---|---|---|
| 1 | Nguyễn Xuân Bắc | `B23DCCC016` | Nhóm trưởng (`M1`) | Thiết kế `docker-compose.yml` (3 profiles), triển khai EFK (Fluent Bit JSON/Multiline/Lua PII/Disk Buffer, `es-init`, Index Templates, Kibana), kiểm chứng `D05`/`D06`, viết Chương 2 (`2.1`) & Chương 4 (`4.1`, EFK) | 20% | Đang thực hiện |
| 2 | Đặng Thành Công | `B23DCCC024` | Thành viên (`M2`) | Triển khai Stack Grafana Loki 3.4 + Grafana Alloy (6 nhãn, Multiline, Go RE2 PII), auto-provisioning 2 Dashboards + Alerting `5xx` & `services/alert-webhook` (`D06`/`D07`), viết Chương 2 (`2.2`–`2.3`) & Chương 4 (Loki/Alerting) | 20% | Đang thực hiện |
| 3 | Nguyễn Trung Dân | `B23DCCC028` | Thành viên (`M3`) | Cấu hình 3 container Nginx (JSON 19 trường), lập trình `services/order-service` (5 log levels, `/slow`, PII mẫu, Multiline), JSON Schema Contracts & `validate_contracts.py` (`D01`–`D04`, `D09`), viết Chương 1 & Chương 4 (`4.2` Workload) | 20% | Đang thực hiện |
| 4 | Phạm Xuân Kỳ | `B23DCCC092` | Thành viên (`M4`) | Phát triển `traffic_generator.py`, `verify-stack.ps1`, `reset-env.ps1` và bộ Benchmark 20.000 log (`run-benchmark.ps1`, `bench_measure.py`, `bench_report.py`), thực thi `D08`, viết Chương 3 & Chương 5 | 20% | Đang thực hiện |
| 5 | Nguyễn Đức Thành | `B23DCCC152` | Thành viên (`M5`) | Xây dựng ứng dụng web React 19 / Vite (`frontend/`: Storefront `/web/` & System Ops `/web/ops`), bộ kiểm thử `pytest` (`tests/`) và CI (`.github/workflows/ci.yml`), vẽ sơ đồ kiến trúc, biên tập báo cáo và viết Phần mở đầu, Chương 4 (giao diện), Chương 6 | 20% | Đang thực hiện |

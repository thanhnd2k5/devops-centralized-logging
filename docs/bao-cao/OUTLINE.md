# Dàn ý chi tiết Báo cáo Bài tập lớn — Quản lý log tập trung (EFK và Grafana Loki)

Tài liệu này khóa dàn ý tổng thể, bảng phân công cân bằng mã nguồn và báo cáo của 5 thành viên, nguồn tham khảo sơ cấp đã kiểm chứng và ngân sách bảng/hình trước khi viết nội dung vào các tệp `00-bia.md` đến `06-chuong-6-hardening-ket-luan.md`.

## 1. Thông tin hành chính và phân công cân bằng mã nguồn + báo cáo

- **Đơn vị:** Học viện Công nghệ Bưu chính Viễn thông — Viện Khoa học Kỹ thuật Bưu điện (`RIPT`)
- **Học phần:** Thực hành DevOps (`RIPT1417-20261-01`)
- **Đề tài:** Xây dựng hệ thống quản lý log tập trung với `EFK` và `Grafana Loki`
- **Nhóm thực hiện:** Nhóm 7 (`05` thành viên)

| Slot | Thành viên (MSSV) | Phạm vi mã nguồn, hạ tầng và thực nghiệm phụ trách | Phần báo cáo phụ trách |
| --- | --- | --- | --- |
| `M1` *(Nhóm trưởng)* | Nguyễn Xuân Bắc (`B23DCCC016`) | Thiết kế kiến trúc tổng thể; dựng `docker-compose.yml` 3 profiles (`efk`, `loki`, `all`); cấu hình Stack EFK (`Fluent Bit`: parser JSON/multiline, `pii_mask.lua`, disk buffer; job `es-init` cài Index Templates; Kibana Saved Objects & `init-efk.ps1`); kiểm chứng chịu lỗi tạm thời và ẩn dữ liệu nhạy cảm phía EFK. | Chương 2 (mục `2.1` kiến trúc ELK/EFK và so sánh collector) + Chương 4 (mục `4.1` hạ tầng Compose và mục `4.3` phần triển khai EFK). |
| `M2` | Đặng Thành Công (`B23DCCC024`) | Triển khai Stack Grafana Loki (`loki-config.yaml` TSDB v13, khóa 6 nhãn độ phân tán thấp); cấu hình Grafana Alloy (`config.alloy`: luồng JSON, multiline, Go RE2 ẩn dữ liệu nhạy cảm); tự động cung cấp 2 bảng điều khiển Grafana và quy tắc cảnh báo `5xx`; lập trình dịch vụ `services/alert-webhook`; kiểm chứng cảnh báo và ẩn dữ liệu nhạy cảm phía Loki. | Chương 2 (mục `2.2` kiến trúc Loki/Alloy và `2.3` bảo mật đường ống, cảnh báo) + Chương 4 (mục `4.3` phần triển khai Loki và Alerting). |
| `M3` | Nguyễn Trung Dân (`B23DCCC028`) | Cấu hình cụm 3 container Nginx (`gateway.conf`, `web-1.conf`, `web-2.conf`, `json-logging.conf`, `X-Request-ID`, xử lý `$upstream_response_time`); lập trình dịch vụ `services/order-service` (5 mức log, độ trễ xử lý, dữ liệu định danh người dùng, traceback đa dòng); chuẩn hóa hợp đồng JSON Schema `v1` và `validate_contracts.py`; kiểm chứng gom log, lọc và truy vết xuyên tầng. | Chương 1 (toàn bộ `1.1`–`1.3`) + Chương 4 (mục `4.2` tầng phát sinh log và hợp đồng dữ liệu). |
| `M4` | Phạm Xuân Kỳ (`B23DCCC092`) | Phát triển bộ công cụ sinh tải HTTP và kiểm định tự động (`traffic_generator.py`, `verify-stack.ps1`, `reset-env.ps1`); lập trình bộ đo benchmark 20.000 dòng (`run-benchmark.ps1`, `bench_measure.py`, `bench_report.py` với đồng bộ mốc thời gian, nạp nguyên tử và flush đĩa); thực thi thu thập số liệu benchmark đối chứng EFK và Loki; tổng hợp phân tích mô hình cấp phép, chi phí và tình huống doanh nghiệp. | Chương 3 (toàn bộ `3.1`–`3.3`) + Chương 5 (toàn bộ `5.1`–`5.3` phân tích kết quả kiểm chứng và benchmark). |
| `M5` | Nguyễn Đức Thành (`B23DCCC152`) | Xây dựng ứng dụng giao diện web React 19 và Vite (`frontend/`: Storefront `/web/` và System Ops Console `/web/ops` kiểm tra cân bằng tải, webhook cảnh báo và phát sinh tải); phát triển bộ kiểm thử tự động `pytest` (`tests/test_infra_configs.py`, `test_services.py`, `test_validate_contracts.py`); thiết lập luồng CI GitHub Actions (`.github/workflows/ci.yml`); vẽ bộ sơ đồ hệ thống và tổng biên tập báo cáo. | Phần mở đầu (`00-bia.md`), Chương 4 (phần giao diện vận hành), Chương 6 (toàn bộ `6.1`–`6.2` và Tài liệu tham khảo), biên tập nhất quán và đóng gói báo cáo. |

## 2. Cấu trúc chương mục và ngân sách bảng/hình (`OUTLINE`)

Tuân thủ giới hạn tối đa 3 cấp tiêu đề trong thân bài, viết hoa *Sentence case* cho tiểu mục, không dùng tiêu đề dạng câu hỏi và không chia tiểu mục vụn dưới 150 chữ.

### Phần mở đầu — `00-bia.md` (~4–5 trang)
- Trang bìa (`<!--PTIT_COVER_PAGE-->`) theo `cover.json` (PTIT + Viện KHKT Bưu điện RIPT, 2 logo).
- `BẢNG PHÂN CÔNG NHIỆM VỤ NHÓM THỰC HIỆN` (`Bảng 0.1. Phân công nhiệm vụ kỹ thuật và báo cáo của các thành viên`).
- `MỤC LỤC` (`<!--PTIT_TOC_PLACEHOLDER-->`).
- `DANH MỤC TỪ VIẾT TẮT` (`Bảng 0.2. Danh mục từ viết tắt và thuật ngữ sử dụng trong báo cáo`).
- `LỜI MỞ ĐẦU`.

### CHƯƠNG 1. TỔNG QUAN VỀ QUẢN LÝ LOG TẬP TRUNG — `01-chuong-1-tong-quan.md` (~15%)
- `1.1. Bài toán thu thập và quản lý log trong hệ thống phân tán`
  - 6 điểm nghẽn khi đọc log rời rạc trên container và mô hình đường ống xử lý 4 tầng.
  - **Hình 1.1** *(SVG→PNG)*: Sơ đồ bài toán phân mảnh log đa tầng và mô hình pipeline xử lý tập trung 4 tầng (phong cách 3 cột nền trắng thuần).
- `1.2. Chuẩn hóa cấp độ log, định dạng có cấu trúc và log đa dòng`
  - Đối chiếu hệ thống 5 cấp độ log (`DEBUG` → `CRITICAL`) theo chuẩn RFC 5424 và khuyến nghị OWASP.
  - So sánh log JSON có cấu trúc với log văn bản thuần kèm bài toán ngoại lệ nhiều dòng.
  - **Bảng 1.1**: Phân cấp 5 mức độ log ứng dụng và ánh xạ ngữ nghĩa theo RFC 5424.
  - **Bảng 1.2**: Đối chiếu log có cấu trúc JSON và log văn bản thuần cần biểu thức tách trường.
- `1.3. Phạm vi đề tài và bộ tiêu chí kiểm chứng`
  - Khoanh định rõ phạm vi triển khai thực nghiệm so với các thành phần phân tích ở mức kiến trúc sản xuất.
  - **Bảng 1.3**: Phạm vi triển khai thực nghiệm và các hạng mục định hướng kiến trúc mở rộng.
  - **Bảng 1.4**: Danh mục yêu cầu chức năng (`FR-01`–`FR-11`) và phi chức năng (`NFR-01`–`NFR-07`).

### CHƯƠNG 2. KIẾN TRÚC CÁC HỆ THỐNG QUẢN LÝ LOG TẬP TRUNG — `02-chuong-2-kien-truc.md` (~20%)
- `2.1. Kiến trúc ngăn xếp ELK và EFK`
  - Cơ chế chỉ mục đảo (*Inverted Index*) của Elasticsearch, phân biệt trường `text` và `keyword`.
  - So sánh kiến trúc 3 bộ thu thập `Logstash`, `Fluentd` và `Fluent Bit`; cơ chế đệm đĩa (*Filesystem Buffering*) theo khối `up`/`down` và sinh khóa chống trùng lặp `Generate_ID`.
  - **Bảng 2.1**: So sánh kỹ thuật giữa Logstash, Fluentd và Fluent Bit.
- `2.2. Kiến trúc Grafana Loki và bộ thu thập Grafana Alloy`
  - Cơ chế tách chỉ mục nhãn TSDB v13 và khối dữ liệu nén, nguyên tắc kiểm soát độ phân tán nhãn (*Cardinality Hygiene*).
  - Bối cảnh chuyển dịch từ Promtail (ngừng hỗ trợ từ 02/03/2026) sang Grafana Alloy (`loki.source.file`, `loki.process`, `loki.write`) và mô hình truy vấn LogQL.
  - **Hình 2.1** *(SVG→PNG)*: Sơ đồ đối sánh cơ chế lưu trữ giữa Elasticsearch (chỉ mục đảo toàn văn) và Grafana Loki (chỉ mục nhãn TSDB v13 kết hợp khối nén).
- `2.3. Bảo vệ dữ liệu nhạy cảm trên pipeline và cảnh báo tự động`
  - Nguyên lý làm sạch thông tin nhạy cảm (`PII Masking`) ngay trên đường ống theo khuyến nghị OWASP Logging Cheat Sheet trước khi ghi xuống kho lưu trữ.
  - Cơ chế đánh giá cảnh báo hợp nhất theo dòng thời gian và gửi thông báo tự động qua Webhook.

### CHƯƠNG 3. SO SÁNH GIẢI PHÁP VÀ KHẢ NĂNG ỨNG DỤNG THỰC TẾ — `03-chuong-3-so-sanh.md` (~15%)
- `3.1. Ma trận đối chiếu giải pháp EFK và Grafana Loki`
  - Đối chiếu kiến trúc lưu trữ, tiêu thụ bộ nhớ, đặc tính truy vấn, quản trị vòng đời log (`ILM` và `Compactor`), giấy phép mã nguồn mở (`AGPLv3`/`SSPL 1.0`/`ELv2` so với `AGPLv3`/`Apache-2.0`) và ranh giới tính năng cảnh báo thương mại.
  - **Bảng 3.1**: Ma trận so sánh giải pháp EFK và Grafana Loki trên 8 nhóm tiêu chí kỹ thuật và vận hành.
- `3.2. Các rủi ro vận hành thực tế cần kiểm soát`
  - Phân tích ba rủi ro thường gặp trong thực tế: bùng nổ độ phân tán nhãn ở Loki, áp lực bộ nhớ heap JVM và phân mảnh segment ở Elasticsearch, cùng chi phí CPU khi phân tích log thiếu cấu trúc.
- `3.3. Lựa chọn kiến trúc theo quy mô doanh nghiệp`
  - Áp dụng thực tế theo ba mô hình hệ thống: đội ngũ khởi nghiệp gọn nhẹ, hệ thống thương mại điện tử tầm trung và doanh nghiệp quy mô lớn cần tìm kiếm toàn văn cùng kiểm toán dài hạn.
  - **Bảng 3.2**: Khuyến nghị lựa chọn kiến trúc quản lý log theo quy mô và ràng buộc vận hành.

### CHƯƠNG 4. THIẾT KẾ VÀ TRIỂN KHAI HỆ THỐNG THỰC NGHIỆM — `04-chuong-4-thiet-ke-trien-khai.md` (~25%)
- `4.1. Kiến trúc tổng thể và tổ chức hạ tầng Docker Compose`
  - Kiến trúc 2 tầng phát sinh log kết hợp 2 ngăn xếp thu thập đối chứng qua 3 cấu hình chạy cô lập hoặc song song (`efk`, `loki`, `all`), quy ước quyền truy cập volume dùng chung và ngân sách bộ nhớ.
  - **Hình 4.1** *(SVG→PNG)*: Mô hình kiến trúc tổng quan 2 tầng phát sinh log và 2 đường ống thu thập EFK – Grafana Loki.
  - **Bảng 4.1**: Danh mục dịch vụ container, vai trò, cổng ánh xạ thực nghiệm và giới hạn bộ nhớ.
  - **Bảng 4.2**: Quy hoạch volume lưu trữ chia sẻ và phân tách trạng thái đọc log.
- `4.2. Thiết kế tầng sinh log và lược đồ dữ liệu JSON Schema`
  - Thiết kế cụm 3 container Nginx (1 reverse proxy và 2 máy chủ web cân bằng tải), xử lý chuẩn giá trị thời gian phản hồi upstream và truyền mã tương quan `X-Request-ID`.
  - Thiết kế dịch vụ ứng dụng `order-service` (5 cấp độ log, độ trễ xử lý, dữ liệu PII mô phỏng và traceback đa dòng), hai giao diện web phục vụ mô phỏng và kiểm tra vận hành cùng hợp đồng JSON Schema `v1`.
  - **Hình 4.2** *(Ảnh chụp thật)*: Giao diện cửa hàng trực tuyến xử lý đặt hàng và phát sinh log nghiệp vụ (`/web/`).
  - **Hình 4.3** *(Ảnh chụp thật)*: Giao diện điều hành kiểm tra cân bằng tải, cảnh báo Webhook và phát sinh tải thử nghiệm (`/web/ops`).
  - **Bảng 4.3**: Danh mục tuyến định tuyến kiểm thử và hành vi sinh log tương ứng.
  - **Bảng 4.4**: Đặc tả hợp đồng cấu trúc ba định dạng log nguồn (`nginx_access`, `app_json`, `app_multiline`).
- `4.3. Triển khai log pipeline EFK và Grafana Loki`
  - Cài đặt Fluent Bit (parser JSON, gộp multiline, lọc Lua đệ quy, đệm đĩa chịu lỗi), cơ chế khởi tạo template trước khi thu thập để tránh sai lệch kiểu ánh xạ trên Elasticsearch và tài nguyên Kibana.
  - Cài đặt Grafana Alloy (parse trước, che sau bằng Go RE2), khóa cứng 6 nhãn cardinality thấp (tối đa 22 stream), tự động nạp 2 bảng điều khiển Grafana và quy tắc cảnh báo đột biến lỗi `5xx` gửi tới `alert-webhook`.
  - **Hình 4.4** *(SVG→PNG)*: Lưu đồ xử lý log multiline, che PII trên pipeline và chu trình kích hoạt cảnh báo `5xx`.
  - **Bảng 4.5**: Đối chiếu biểu thức ẩn dữ liệu nhạy cảm trên Lua (Fluent Bit) và Go RE2 (Grafana Alloy).

### CHƯƠNG 5. KẾT QUẢ KIỂM CHỨNG VÀ ĐÁNH GIÁ BENCHMARK — `05-chuong-5-kiem-chung-benchmark.md` (~20%)
- `5.1. Phương pháp kiểm chứng, công cụ và môi trường đo`
  - Thiết kế 9 kịch bản kiểm chứng chức năng, chịu lỗi, bảo mật và đo định lượng trên 20.000 dòng log JSON chuẩn hóa (đồng bộ mốc thời gian, nạp nguyên tử, tách luồng lấy mẫu tài nguyên và flush dữ liệu xuống đĩa trước khi đo).
  - **Hình 5.1** *(SVG→PNG)*: Sơ đồ mô hình kiểm chứng chức năng, chịu lỗi và đo đạc đối chứng giữa hai ngăn xếp.
  - **Bảng 5.1**: Công cụ và thành phần phần mềm sử dụng trong kiểm chứng và đo đạc.
  - **Bảng 5.2**: Thông số môi trường container và phiên bản Docker image thực nghiệm.
- `5.2. Kết quả kiểm chứng chức năng, độ tin cậy, bảo mật và kiểm thử tự động`
  - Tổng hợp kết quả toàn bộ 8 kịch bản chức năng, phục hồi đệm đĩa (`400/400`), gộp đa dòng (`5/5`), ẩn dữ liệu nhạy cảm (`0` bản ghi lộ chuỗi gốc), vòng đời cảnh báo Webhook (`Normal → Pending → Firing → Resolved`), đối chiếu hợp đồng Schema và kiểm thử đơn vị tự động.
  - **Bảng 5.3**: Tổng hợp kết quả kiểm chứng chức năng, độ tin cậy và an toàn đường ống.
  - **Hình 5.2** *(Ảnh chụp thật)*: Kết quả truy vết yêu cầu lỗi xuyên hai tầng qua mã `X-Request-ID` trên Kibana Discover.
  - **Hình 5.3** *(Ảnh chụp thật)*: Bản ghi lỗi Python nhiều dòng được gộp nguyên vẹn và che số thẻ trên Kibana.
  - **Hình 5.4** *(Ảnh chụp thật)*: Dữ liệu nhạy cảm được ẩn thành các thẻ chuẩn hóa trên bản ghi ứng dụng.
  - **Hình 5.5** *(Ảnh chụp thật)*: Bảng điều khiển tổng quan phân tích log trên Kibana Lens.
  - **Hình 5.6** *(Ảnh chụp thật)*: Bảng điều khiển lưu lượng và phân loại mã trạng thái Nginx trên Grafana.
  - **Hình 5.7** *(Ảnh chụp thật)*: Bảng điều khiển log ứng dụng, đa dòng và kiểm toán ẩn dữ liệu nhạy cảm trên Grafana.
  - **Hình 5.8** *(Ảnh chụp thật)*: Trạng thái cảnh báo đột biến lỗi `5xx` đang kích hoạt (`Firing`) trên Grafana Unified Alerting.
- `5.3. Kết quả thực nghiệm benchmark 20.000 dòng log và thảo luận kỹ thuật`
  - Phân tích đối chứng tiêu thụ RAM/CPU ở trạng thái chờ và đỉnh nạp, thời điểm dữ liệu sẵn sàng truy vấn, dung lượng lưu trữ sau flush/forcemerge (kèm chi phí `22,3%` của khóa băm `Generate_ID`), độ trễ 4 truy vấn `Q1`–`Q4` qua 1 lượt cold và 5 lượt warm, cùng các giới hạn diễn giải ở quy mô 20.000 dòng.
  - **Bảng 5.4**: So sánh mức tiêu thụ RAM và CPU giữa hai ngăn xếp trên 20.000 dòng log.
  - **Bảng 5.5**: So sánh thời gian đến khi truy vấn được và dung lượng lưu trữ sau flush đĩa.
  - **Bảng 5.6**: Độ trễ bốn truy vấn đối chứng (`Q1`–`Q4`) giữa EFK và Grafana Loki.
  - **Hình 5.9** *(Biểu đồ PNG từ số liệu đo)*: Đối chiếu RAM theo vai trò và dung lượng lưu trữ sau flush của EFK và Loki.
  - **Hình 5.10** *(Biểu đồ PNG từ số liệu đo)*: Đối chiếu độ trễ bốn truy vấn `Q1`–`Q4` giữa EFK và Loki.

### CHƯƠNG 6. VẬN HÀNH THỰC TẾ, KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN — `06-chuong-6-hardening-ket-luan.md` (~5%)
- `6.1. Chuẩn hóa vận hành trên môi trường sản xuất`
  - Giải trình khoảng cách giữa môi trường thử nghiệm đơn nút và môi trường sản xuất, các biện pháp gia cố về tính sẵn sàng cao, bảo mật đường truyền, phân quyền, thu thập qua `stdout/stderr` trên Kubernetes và quản trị vòng đời log (`Elasticsearch ILM` và `Loki Compactor`).
  - **Bảng 6.1**: Đối chiếu cấu hình thử nghiệm và yêu cầu chuẩn hóa cho môi trường sản xuất.
- `6.2. Kết luận và hướng phát triển`
  - Khép vòng đối chiếu từ yêu cầu Chương 1 qua cơ chế thiết kế Chương 4 đến kết quả thực nghiệm Chương 5; đề xuất hướng mở rộng hợp nhất Logs, Metrics và Traces theo chuẩn OpenTelemetry.
  - **Bảng 6.2**: Tổng hợp mức độ đáp ứng yêu cầu đề tài theo cơ chế cài đặt và bằng chứng đo kiểm.
- `TÀI LIỆU THAM KHẢO` — Toàn bộ nguồn sơ cấp đã đọc kiểm chứng (Elastic, CNCF Fluent Bit, Grafana Labs, Nginx, IETF RFC 5424, OWASP, Docker, OpenTelemetry) kèm đường dẫn gốc và ngày truy cập `12/12/2026`.

## 3. Danh sách nguồn sơ cấp đã mở đọc kiểm chứng (ngày truy cập `12/12/2026`)

1. Elastic, *Index mapping and text analysis* & *Keyword type family*, https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword
2. Elastic, *Index lifecycle management (ILM) in Elasticsearch* & *Index lifecycle management phases and actions*, https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management
3. Elastic, *Persistent queues (PQ) | Logstash*, https://www.elastic.co/docs/reference/logstash/persistent-queues
4. Elastic, *Kibana connectors* & *Elastic self-managed subscriptions*, https://www.elastic.co/docs/reference/kibana/connectors-kibana & https://www.elastic.co/pdf/subscriptions-2026-12-07.pdf
5. Elastic, *FAQ on Software Licensing*, https://www.elastic.co/pricing/faq/licensing
6. CNCF / Fluent Bit, *Fluentd and Fluent Bit*, https://docs.fluentbit.io/manual/about/fluentd-and-fluent-bit
7. CNCF / Fluent Bit, *Buffering | Fluent Bit: Official Manual*, https://docs.fluentbit.io/manual/data-pipeline/buffering
8. CNCF / Fluent Bit, *Multiline parsing*, *Lua Filter* & *Elasticsearch Output (`Generate_ID`)*, https://docs.fluentbit.io/manual/data-pipeline/outputs/elasticsearch
9. Grafana Labs, *Loki architecture* & *Single Store TSDB (tsdb)*, https://grafana.com/docs/loki/latest/fundamentals/architecture & https://grafana.com/docs/loki/latest/operations/storage/tsdb
10. Grafana Labs, *Cardinality | Grafana Loki documentation* & *Label best practices*, https://grafana.com/docs/loki/latest/get-started/labels/cardinality/
11. Grafana Labs, *Log retention (Compactor)* & *Loki HTTP API (`POST /flush`)*, https://grafana.com/docs/loki/latest/operations/storage/retention/ & https://grafana.com/docs/loki/latest/api
12. Grafana Labs, *Migrate from Promtail to Grafana Alloy (EOL March 2, 2026)* & *loki.process*, https://grafana.com/docs/alloy/latest/set-up/migrate/from-promtail & https://grafana.com/docs/alloy/latest/reference/components/loki/loki.process
13. Grafana Labs, *Query Loki (LogQL)*, *Configure the webhook notifier for Alerting* & *Licensing*, https://grafana.com/docs/loki/latest/logql & https://grafana.com/docs/grafana/latest/alerting/contact-points/notifiers/webhook-notifier & https://grafana.com/licensing/
14. NGINX, *Module `ngx_http_log_module` (`escape=json`, `$request_id`, `$upstream_response_time`)*, https://nginx.org/en/docs/http/ngx_http_log_module.html
15. IETF (R. Gerhards), *RFC 5424: The Syslog Protocol*, https://datatracker.ietf.org/doc/rfc5424
16. OWASP Foundation, *Logging Cheat Sheet*, https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
17. Docker Inc., *Using profiles with Compose*, https://docs.docker.com/compose/how-tos/profiles
18. OpenTelemetry, *OpenTelemetry Logs & Logs API Specification*, https://opentelemetry.io/docs/concepts/signals/logs

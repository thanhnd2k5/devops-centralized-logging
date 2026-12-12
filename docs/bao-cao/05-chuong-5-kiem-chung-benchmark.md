# CHƯƠNG 5. KẾT QUẢ KIỂM CHỨNG VÀ ĐÁNH GIÁ BENCHMARK

## 5.1. Phương pháp kiểm chứng, công cụ và môi trường đo

Quá trình kiểm chứng hệ thống được tổ chức thành chín kịch bản thực nghiệm độc lập (`KB-01` đến `KB-09`) phủ đủ các nhóm yêu cầu chức năng (`FR-01`–`FR-11`) và phi chức năng (`NFR-01`–`NFR-07`) xác lập ở Chương 1, kết hợp với bộ kiểm thử tự động kiểm tra cấu hình và lược đồ JSON Schema. Mô hình tổng thể quá trình kiểm thử và đối chứng giữa hai ngăn xếp được thể hiện trên Hình 5.1.

![Hình 5.1. Sơ đồ mô hình kiểm chứng chức năng, chịu lỗi và đo đạc đối chứng trên 20.000 dòng log](images/hinh-5-1-mo-hinh-kiem-chung.png)

Theo mô hình ở Hình 5.1, trước mỗi lượt kiểm thử độ tin cậy (`KB-05`) và trước mỗi lượt đo benchmark (`KB-08`), toàn bộ container và volume được xóa sạch về trạng thái ban đầu để tránh sai số từ dữ liệu tồn dư. Công cụ kiểm thử tự động, kiểm định schema và đo đạc sử dụng trong quá trình thực nghiệm được liệt kê chi tiết tại Bảng 5.1.

*Bảng 5.1. Danh mục công cụ và thành phần đo kiểm sử dụng trong thực nghiệm*

| Hạng mục sử dụng | Công cụ / Thành phần | Nhà cung cấp / Cộng đồng | Phiên bản thực nghiệm | Vai trò chính |
| ---------------------------- | ------------------------------- | ------------------------- | ------------------------------ | ------------------------------------------------------------- |
| Điều phối và đo tài nguyên | Docker Engine & Docker Compose | Docker Inc. | `29.8.2` / `v5.5.1` | Chạy cô lập từng profile và lấy mẫu tài nguyên (`docker stats`) |
| Kiểm thử đơn vị & cấu hình | `Pytest` | Pytest-dev | `9.1.1` (`Python 3.14.7`) | Kiểm tra hàm dịch vụ, cấu hình pipeline và kiểm định schema |
| Kiểm định JSON Schema | Thư viện `jsonschema` | Cộng đồng mã nguồn mở | `4.26.0` (`Draft 2020-12`) | Xác minh cấu trúc toàn bộ log truy cập Nginx và log JSON |
| Sinh tải & đo đối chứng | Bộ đo Python và vẽ biểu đồ | PSF / Matplotlib | `Python 3.14.7` / `3.11.2` | Sinh 20.000 log JSON, truy vấn API mỗi `200 ms` và vẽ biểu đồ |

Hệ thống kiểm chứng và đo đạc chạy cô lập trên máy chủ container đơn nút được cấp `12` vCPU và `11,28 GiB` bộ nhớ RAM, giữ nguyên tám Docker image thống kê trong Bảng 5.2.

*Bảng 5.2. Thông số phiên bản Docker image trong môi trường thực nghiệm*

| Thành phần hệ thống | Docker image (tag) | Dung lượng image | Vai trò triển khai |
| -------------------- | -------------------------------------------------- | ---------------- | ----------------------------------------- |
| Máy chủ biên & web | `nginx:1.27-alpine` | `73,57 MB` | Image nền cho reverse proxy và hai nút web |
| Môi trường dịch vụ | `python:3.12-alpine` | `74,22 MB` | Nền chạy `order-service` và `alert-webhook` |
| Collector EFK | `fluent/fluent-bit:3.2` | `145,22 MB` | Thu thập, che PII Lua và đệm đĩa |
| Lưu trữ EFK | `docker.elastic.co/elasticsearch/elasticsearch:8.17.2` | `2.021,54 MB` | Kho chỉ mục đảo và tác vụ `es-init` |
| Giao diện EFK | `docker.elastic.co/kibana/kibana:8.17.2` | `1.951,03 MB` | Khám phá KQL và Lens Dashboard |
| Collector Loki | `grafana/alloy:v1.8.2` | `597,35 MB` | Thu thập, che PII Go RE2 và 6 nhãn |
| Lưu trữ Loki | `grafana/loki:3.4.2` | `151,23 MB` | Lược đồ TSDB `v13` và nén khối chunk |
| Giao diện & Cảnh báo | `grafana/grafana:11.6.0` | `873,21 MB` | Hai Dashboard và hệ thống cảnh báo |

Đối với kịch bản benchmark định lượng 20.000 dòng log (`KB-08`), phép đo tuân theo bốn nguyên tắc kiểm soát để bảo đảm tính công bằng và loại bỏ sai lệch giữa hai ngăn xếp. Trước hết, từng cấu hình (`efk` và `loki`) khởi chạy cô lập từ volume rỗng, chờ `30` giây ổn định rồi lấy trung vị RAM/CPU trong `6` giây ở trạng thái chờ (`idle`) tách riêng theo vai trò (lưu trữ, collector, giao diện, cảnh báo, workload) để đánh giá chính xác phần lõi pipeline. Tiếp theo, bộ dữ liệu chuẩn gồm `20.000` dòng Nginx JSON (`16.000` mã `2xx`, `2.800` mã `4xx`, `1.200` mã `5xx`, kèm `10` mã mục tiêu cho câu `Q4`, tổng dung lượng thô `9,141 MiB` tương đương `9.585.227` byte) được sinh với mốc thời gian nằm trong `5` phút gần nhất tại thời điểm chạy, sau đó đưa đồng thời ba tệp (`gateway`: `10.000`, `web-1`: `5.000`, `web-2`: `5.000`) vào thư mục đọc bằng thao tác di chuyển nguyên tử.

Trong lúc nạp dữ liệu, lệnh truy vấn đếm số bản ghi đã sẵn sàng lọc theo lô `20.000` dòng chạy định kỳ mỗi `200 ms` trong tiến trình chính, tách khỏi luồng nền lấy mẫu `docker stats` (~1 Hz) để chốt chính xác thời điểm truy vấn được bản ghi đầu tiên và thời điểm đủ `20.000` bản ghi với độ phân giải `±0,216s` ở EFK và `±0,242s` ở Loki. Cuối cùng, trước khi đo dung lượng đĩa, Elasticsearch gọi `_refresh` và `_forcemerge` gộp còn `1` phân mảnh (`segment`) để đọc dung lượng thực của chỉ mục `nginx-logs-*`, đồng thời lập chỉ mục lại cùng `20.000` document bằng `_id` tự sinh để định lượng chi phí của khóa chống trùng `Generate_ID`; phía Loki gọi API flush chunk [11] cho đến khi hàng đợi flush trống và kích thước thư mục `chunks` ổn định, loại trừ thư mục nhật ký phục hồi tạm thời `wal/`. Bốn câu truy vấn đối chứng (`Q1`–`Q4`) chạy `6` lượt mỗi câu để tách riêng lượt đầu (`cold`) khỏi trung vị `5` lượt sau (`warm`).

## 5.2. Kết quả kiểm chứng chức năng, độ tin cậy, bảo mật và kiểm thử tự động

Toàn bộ tám kịch bản kiểm chứng chức năng, chịu lỗi, ẩn PII trên pipeline và khởi tạo sạch (`KB-01` đến `KB-07` và `KB-09`) cùng bộ kiểm thử tự động `pytest` đều hoàn tất với kết quả đạt `100%` yêu cầu đặt ra. Riêng quá trình dựng sạch đồng thời 11 container ở cấu hình `all` từ volume trống đạt trạng thái sẵn sàng toàn bộ dịch vụ và nạp xong cấu hình Kibana/Grafana trong `39,66` giây (dưới trần `90` giây của `NFR-04`), và vòng kiểm định tự động hoàn tất toàn bộ khẳng định trong `48,36` giây. Bảng 5.3 tổng hợp kết quả thực nghiệm chi tiết cho từng kịch bản.

*Bảng 5.3. Tổng hợp kết quả kiểm chứng chức năng, độ tin cậy và bảo vệ PII trên pipeline*

| Mã kịch bản | Nội dung kiểm chứng | Dữ liệu và điều kiện chạy | Kết quả đo được trên thực nghiệm | Trạng thái |
| ------------ | ------------------------------------------------ | -------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- | ---------- |
| `KB-01` | Gom log đa container tập trung (`FR-01`) | Khởi chạy đồng thời 11 container; bơm lưu lượng hỗn hợp | Đủ cả 4 nguồn trên EFK và Loki với số đếm khớp nhau (`gateway`: 119, `web-1`: 14, `web-2`: 14, `order-service`: 123) | Đạt |
| `KB-02` | Log JSON, 5 cấp độ & lọc `2xx`/`4xx`/`5xx` (`FR-02`, `FR-03`) | Bơm gói xác định 50 `2xx`, 30 `4xx`, 20 `5xx` | Chính xác `50`/`30`/`20` tại Nginx và đủ 5 mức (`DEBUG: 15`, `INFO: 30`, `WARN: 22`, `ERROR: 10`, `CRITICAL: 5`) trên cả 2 kho | Đạt |
| `KB-03` | Truy vết 2 tầng `X-Request-ID` & slow (`FR-06`) | Gửi lỗi `500` gắn mã truy vết cố định và 3 yêu cầu chậm | Tìm đủ cặp log gateway (`500`) nối liền app (`CRITICAL`, `DB_CONNECTION_LOST`); lọc đúng `3/3` yêu cầu chậm (`≥ 0,5s`) | Đạt |
| `KB-04` | Gộp log Python traceback nhiều dòng (`FR-07`) | Bơm 5 yêu cầu `/api/orders/crash` (~50 dòng vật lý) | Số bản ghi trên cả Elasticsearch và Loki đều bằng đúng `5/5`, giữ nguyên vẹn toàn bộ khối `Traceback` | Đạt |
| `KB-05` | Chịu lỗi dừng Elasticsearch & đệm đĩa (`FR-08`) | Tắt ES `30s`, bơm `200` yêu cầu `/api/orders/ok` (400 dòng) | Các khối đệm ghi xuống volume `flb-state`; sau khi bật lại ES phục hồi đủ `400/400` bản ghi sau `22,41s` | Đạt |
| `KB-06` | Che PII in-flight Lua và Go RE2 (`FR-09`) | 10 yêu cầu chứa email, SĐT, số thẻ 16 số, `Bearer` token | Truy vấn 4 chuỗi gốc trên ES và Loki đều trả về `0` bản ghi; hiển thị đúng thẻ `[REDACTED_*]` (`8/8/10/7` khớp hai kho) | Đạt |
| `KB-07` | Bảng điều khiển & Alerting `5xx` Webhook (`FR-10`) | Bơm đợt `40` lỗi `5xx` trong 20s vượt ngưỡng `> 10` lỗi/phút | Quy tắc cảnh báo hoàn thành vòng `Normal → Pending → Firing → Resolved`; Webhook nhận đủ bản tin `firing` (`40` lỗi) và `resolved` | Đạt |
| `KB-09` | Lược đồ Schema & Kiểm thử tự động (`NFR-05`, `NFR-07`) | Kiểm định JSON Schema, nhãn Loki và chạy bộ `pytest` | `0` bản ghi sai schema (147 dòng Nginx, 105 app JSON, 18 multiline); Loki giữ đúng 6 nhãn (`0` nhãn thừa); `9/9` ca `pytest` đạt (`0,87s`) | Đạt |

Bằng chứng trực quan thu từ giao diện Kibana và Grafana khẳng định các cơ chế cốt lõi vận hành khớp với số liệu ở Bảng 5.3. Trên Hình 5.2, lọc theo mã `X-Request-ID` của giao dịch lỗi trên Kibana Discover trả về liền mạch dòng lỗi `500` ở `nginx-gateway-1` cùng bản ghi `CRITICAL` sự kiện `DB_CONNECTION_LOST` tại `order-service-1`.

![Hình 5.2. Kết quả truy vết yêu cầu lỗi xuyên hai tầng bằng mã X-Request-ID trên Kibana Discover](images/hinh-5-2-truy-vet-xuyen-tang-kibana.png)

Đối với kịch bản gộp log multiline (`KB-04`), Hình 5.3 cho thấy toàn bộ 5 lần kích hoạt lỗi chỉ tạo đúng `5` document trên Kibana, bên trong trường `log` giữ trọn vẹn từ dòng tiêu đề đầu tiên đến dòng lỗi `TimeoutError` cuối cùng và chuỗi số thẻ thanh toán đã được thay thế thành `[REDACTED_CARD]`.

![Hình 5.3. Bản ghi Python traceback nhiều dòng được gộp nguyên vẹn và che số thẻ trên Kibana](images/hinh-5-3-multiline-kibana.png)

Tương tự ở kịch bản che PII trên pipeline (`KB-06`), Hình 5.4 minh họa cấu trúc JSON lồng nhau của bản ghi ứng dụng sau khi đi qua bộ lọc: mọi trường lồng trong đối tượng `context` gồm `auth_header`, `email`, `phone` và `card_number` đều chuyển sang thẻ `[REDACTED_*]` nhưng vẫn bảo toàn kiểu dữ liệu và cấu trúc JSON hợp lệ.

![Hình 5.4. Dữ liệu nhạy cảm được ẩn thành các thẻ chuẩn hóa ngay trong cấu trúc JSON trên Kibana](images/hinh-5-4-pii-masking-kibana.png)

Trên lớp trực quan hóa tổng hợp (`KB-07`), bảng điều khiển Kibana Lens (Hình 5.5) hiển thị đầy đủ biểu đồ phân lớp `2xx`/`4xx`/`5xx`, tỷ trọng phân bổ giữa ba container Nginx (`nginx-gateway-1` chiếm `79,63%`, `nginx-web-1` chiếm `10,94%` và `nginx-web-2` chiếm `9,43%`), phân bố cấp độ ứng dụng và danh sách lỗi máy chủ `5xx`. Phía Grafana hiển thị hai bảng điều khiển nạp tự động tương ứng gồm tổng quan lưu lượng Nginx (Hình 5.6) và kiểm toán log ứng dụng, đa dòng cùng các bản ghi đã che PII (Hình 5.7).

![Hình 5.5. Bảng điều khiển tổng quan phân tích log trên Kibana Lens](images/hinh-5-5-kibana-dashboard-efk.png)

![Hình 5.6. Bảng điều khiển thống kê lưu lượng và lỗi Nginx theo thời gian thực trên Grafana](images/hinh-5-6-grafana-nginx-overview.png)

![Hình 5.7. Bảng điều khiển phân bố cấp độ log, traceback đa dòng và kiểm toán PII trên Grafana](images/hinh-5-7-grafana-app-multiline-pii.png)

Khi bơm đột biến 40 lỗi `5xx` vào cổng Nginx, quy tắc cảnh báo (`NginxHigh5xxSpike` hiển thị trên Hình 5.8) chuyển sang trạng thái kích hoạt `Firing` và đẩy bản tin JSON qua phương thức HTTP POST tới dịch vụ `alert-webhook`.

![Hình 5.8. Trạng thái cảnh báo đột biến lỗi 5xx đang kích hoạt (Firing) trên Grafana Unified Alerting](images/hinh-5-8-grafana-alert-firing.png)

## 5.3. Kết quả thực nghiệm benchmark 20.000 dòng log và thảo luận kỹ thuật

Số liệu đo đạc cô lập trên tập `20.000` dòng log Nginx JSON (`9,141 MiB` dữ liệu thô) cho thấy sự chênh lệch rõ rệt về tiêu thụ tài nguyên và dung lượng lưu trữ giữa hai kiến trúc. Bảng 5.4 tổng hợp mức sử dụng bộ nhớ RAM (trạng thái chờ và đỉnh lúc nạp) cùng tải CPU của hai ngăn xếp tách riêng theo vai trò thành phần.

*Bảng 5.4. So sánh mức tiêu thụ RAM và CPU giữa ngăn xếp EFK và Grafana Loki (20.000 dòng log)*

| Chỉ số tài nguyên đo được | Ngăn xếp EFK | Ngăn xếp Grafana Loki | Tỷ lệ EFK / Loki |
| ---------------------------------------- | ------------- | --------------------- | ---------------- |
| RAM chờ: lõi pipeline (Lưu trữ + Collector) | `1.121,05 MiB` | `85,15 MiB` | `13,17` lần |
| RAM chờ: giao diện (Kibana / Grafana) | `581,30 MiB` | `80,72 MiB` | `7,20` lần |
| RAM chờ: toàn cấu hình (gồm Workload) | `1.751,13 MiB` | `229,67 MiB` | `7,62` lần |
| RAM đỉnh khi nạp: lõi pipeline | `1.168,92 MiB` | `165,73 MiB` | `7,05` lần |
| RAM đỉnh khi nạp: toàn cấu hình | `1.800,58 MiB` | `309,95 MiB` | `5,81` lần |
| CPU trung bình / đỉnh (tổng container) | `143,6%` / `519,42%` (6 mẫu) | `123,1%` / `311,12%` (8 mẫu) | `-` |

Trên Bảng 5.4, riêng cặp lưu trữ và collector của `EFK` tiêu tốn `1.121,05 MiB` ở trạng thái chờ (`idle`) (trong đó `Elasticsearch` chiếm `1.115,14 MiB` và `Fluent Bit` chỉ chiếm `5,91 MiB`), cao gấp `13,17` lần so với cặp `Loki` (`46,95 MiB`) và `Grafana Alloy` (`38,20 MiB`). Khi tính cả giao diện, toàn cấu hình EFK đạt đỉnh `1.800,58 MiB` so với đỉnh đồng thời `309,95 MiB` của Loki (nếu cộng dồn riêng đỉnh cục bộ của từng vai trò tại các giây khác nhau trong cửa sổ nạp, giá trị tổng đạt `310,8 MiB` làm tròn `311 MiB` như hiển thị trên biểu đồ Hình 5.9).

*Bảng 5.5. So sánh thời gian đến khi truy vấn được và dung lượng lưu trữ sau flush đĩa*

| Chỉ số thời gian và dung lượng | Ngăn xếp EFK | Ngăn xếp Grafana Loki |
| ------------------------------------------------- | ------------------------------------- | -------------------------------------- |
| Thời điểm truy vấn được bản ghi đầu tiên | `2,813` giây | `1,066` giây |
| Thời điểm truy vấn đủ `20.000/20.000` bản ghi | `2,813` giây (`±0,216s`) | `4,835` giây (`±0,242s`) |
| Quy đổi tốc độ sẵn sàng trung bình (dòng/giây) | `7.109,3` dòng/giây | `4.136,1` dòng/giây |
| Dung lượng lưu trữ so sánh được sau flush | `3,126 MiB` (`0,342×` thô) | `0,408 MiB` (`0,045×` thô) |
| Thành phần tính dung lượng so sánh được | `store.size` của `nginx-logs-*` sau forcemerge | `loki-data` trừ `wal/` (`chunks` + TSDB) |
| Tổng dung lượng toàn bộ volume | `8,686 MiB` | `10,081 MiB` (trong đó WAL `9,674 MiB`) |

Số liệu ở Bảng 5.5 và biểu đồ bên phải Hình 5.9 cho thấy lợi thế nén đĩa nổi bật của Grafana Loki: sau khi flush hết các chunk từ bộ nhớ xuống đĩa, phần dữ liệu lưu trữ lâu dài của Loki chỉ chiếm `0,408 MiB` (`427.660` byte, giảm còn `4,5%` so với `9,141 MiB` văn bản thô), gọn hơn `7,66` lần so với `3,126 MiB` của Elasticsearch sau `forcemerge`. Cần lưu ý volume `loki-data` ghi nhận tổng `10,081 MiB` do còn giữ tệp nhật ký phục hồi `wal/` chưa nén (`9,674 MiB`) phục vụ an toàn khi khởi động lại tiến trình. Ở phía Elasticsearch, phép thử lập chỉ mục lại cùng `20.000` document bằng `_id` tự sinh chỉ chiếm `2,556 MiB`, qua đó định lượng được chi phí của tính năng `Generate_ID` chống trùng bản ghi làm tăng kích thước chỉ mục thêm `22,3%`, đánh đổi dung lượng lấy độ toàn vẹn dữ liệu.

![Hình 5.9. Biểu đồ đối chiếu mức sử dụng RAM theo vai trò và dung lượng lưu trữ sau flush giữa EFK và Loki](images/hinh-5-9-d08-ram-va-disk.png)

Về hiệu năng truy vấn trên bốn mẫu câu hỏi đặc trưng (`Q1`–`Q4`) tổng hợp tại Bảng 5.6 và trực quan hóa trên Hình 5.10, Elasticsearch cho độ trễ `warm` ổn định trong khoảng `10,52–19,70 ms` và đặc biệt nhanh ở câu truy vấn `Q4` tìm chính xác một mã `request_id` duy nhất (`10,42 ms` lượt `cold` và `10,52 ms` trung vị `warm`) nhờ chỉ mục đảo trực tiếp. Trái lại, do `request_id` không nằm trong tập 6 nhãn của Loki nên câu `Q4` trên Loki phải lọc trên luồng và giải nén đọc tuần tự, đẩy độ trễ `warm` lên `41,26 ms` (gần gấp 4 lần EFK), đồng thời câu tổng hợp `Q2` trên toàn bộ 20.000 dòng đạt `51,82 ms` so với `14,74 ms` của Elasticsearch.

*Bảng 5.6. Độ trễ bốn truy vấn đối chứng (ms) qua 1 lượt cold và trung vị 5 lượt warm*

| Mã truy vấn | Mô tả bài toán truy vấn | EFK (`cold` / `warm` ms) | Số bản ghi trả EFK | Loki (`cold` / `warm` ms) | Số dòng trả Loki |
| ----------- | ----------------------------------------------------- | ------------------------- | ------------------ | ------------------------- | ---------------- |
| `Q1` | Lấy `100` bản ghi lỗi `5xx` mới nhất | `33,34` / `19,70` | `1.200` khớp (`hits`) | `28,14` / `24,28` | `100` (`limit`) |
| `Q2` | Tổng hợp thống kê số yêu cầu theo từng `instance` | `26,48` / `14,74` | `20.000` | `51,79` / `51,82` | `20.000` |
| `Q3` | Tìm bản ghi theo đường dẫn `/api/orders/crash` | `22,31` / `17,60` | `146` khớp | `38,81` / `34,34` | `100` (`limit`) |
| `Q4` | Tìm chính xác 1 mã `request_id` duy nhất | `10,42` / `10,52` | `1` | `34,63` / `41,26` | `1` |

![Hình 5.10. Biểu đồ đối chiếu độ trễ truy vấn cold và trung vị warm giữa EFK và Loki trên 20.000 dòng log](images/hinh-5-10-d08-do-tre-truy-van.png)

Khi diễn giải kết quả benchmark trên Hình 5.9 và Hình 5.10, số liệu phản ánh bối cảnh cụ thể của phép đo `20.000` dòng trên cụm container đơn nút. Ở quy mô vài megabyte, thời gian sẵn sàng truy vấn chịu tác động lớn từ độ trễ cố định của chu kỳ flush `1` giây ở collector và chu kỳ làm mới `1` giây ở kho chỉ mục, nên giá trị `7.109,3` và `4.136,1` dòng/giây thể hiện độ trễ end-to-end ở tải nhỏ thay vì thông lượng tối đa của hai công cụ. Đồng thời, tập log tạo theo mẫu có mức lặp lại cao về URI và chuỗi `User-Agent` giúp tỷ lệ nén (`0,342×` và `0,045×`) thuận lợi hơn so với dữ liệu có nhiều chuỗi ngẫu nhiên, chu kỳ lấy mẫu `docker stats` khoảng `1 Hz` trong `5–8` giây nạp chỉ mang tính xu hướng cho CPU trung bình, và độ trễ vài chục mili-giây còn chịu tác động từ chi phí giao tiếp HTTP cùng bộ nhớ đệm truy vấn (`warm`), sẽ thay đổi rõ rệt khi mở rộng lên dữ liệu nhiều gigabyte trên cụm phân tán hoặc lưu trữ trên object storage S3.

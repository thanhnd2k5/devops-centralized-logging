# CHƯƠNG 3. SO SÁNH GIẢI PHÁP VÀ KHẢ NĂNG ỨNG DỤNG THỰC TẾ

## 3.1. Ma trận đối chiếu giải pháp EFK và Grafana Loki

Mặc dù cùng phục vụ mục tiêu thu thập, lưu trữ và truy vấn log tập trung, `EFK` và `Grafana Loki` đi theo hai hướng thiết kế đối lập về cấu trúc chỉ mục, chi phí tài nguyên và mô hình cấp phép vận hành. Bảng 3.1 tổng hợp đối chiếu hai ngăn xếp trên tám nhóm tiêu chí kỹ thuật và vận hành, đối chiếu từ tài liệu gốc của Elastic [1], [2], [4], [5], CNCF Fluent Bit [6], [7] và Grafana Labs [9], [10], [11], [13].

*Bảng 3.1. Ma trận so sánh giải pháp EFK và Grafana Loki trên tám nhóm tiêu chí*

| Tiêu chí đối chiếu | Ngăn xếp EFK (Elasticsearch + Fluent Bit + Kibana) | Ngăn xếp Grafana Loki (Loki + Grafana Alloy + Grafana) |
| -------------------------------- | ------------------------------------------------------------- | ----------------------------------------------------------------- |
| Nguyên lý đánh chỉ mục | Lập chỉ mục đảo toàn văn cho trường nội dung và doc values cho trường khóa [1] | Chỉ lập chỉ mục tập nhãn siêu dữ liệu TSDB `v13` và mốc thời gian; nội dung log nén thành chunk [9] |
| Ngôn ngữ truy vấn | `KQL` trên Kibana và `Query DSL` (JSON) trên Elasticsearch | `LogQL`: chọn luồng theo nhãn rồi lọc chuỗi và phân tích JSON/regex lúc đọc [13] |
| Tiêu thụ RAM cơ sở | Cao do Elasticsearch và Kibana chạy trên JVM và Node.js | Thấp nhờ kiến trúc Go biên dịch tĩnh, không duy trì chỉ mục toàn văn |
| Tốc độ tìm kiếm trường rời rạc | Rất nhanh trên các trường đã đánh chỉ mục, kể cả tìm một ID đơn lẻ | Phụ thuộc số luồng khớp nhãn và lượng dữ liệu nén cần giải nén quét lại |
| Dung lượng lưu trữ trên đĩa | Tăng cao do lưu đồng thời chỉ mục đảo, doc values và bản ghi `_source` | Rất gọn nhờ nén nội dung vào chunk và giữ chỉ mục nhãn nhỏ |
| Quản trị vòng đời dữ liệu | `ILM` chuyển pha `Hot → Warm → Cold → Frozen → Delete` [2] | `Compactor` nén chỉ mục 24 giờ và xóa chunk quá hạn `retention_period` [11] |
| Giấy phép mã nguồn mở | Elasticsearch và Kibana hỗ trợ đa tùy chọn `AGPLv3`, `SSPL 1.0`, `ELv2` (từ bản 8.16) [5]; Fluent Bit dùng `Apache-2.0` [6] | Loki và Grafana bản nguồn mở dùng `AGPLv3` [13]; một số thư viện giao thức đi kèm dùng `Apache-2.0` [13] |
| Tính năng cảnh báo Webhook miễn phí | Hạn chế: gói `Basic` chỉ hỗ trợ connector nội bộ (`Index`, `ServerLog`); Webhook yêu cầu gói trả phí [4] | Tích hợp sẵn trong Grafana OSS qua `Unified Alerting` và Webhook Contact Point [13] |

Qua đối chiếu ở Bảng 3.1, ưu thế lớn nhất của `EFK` nằm ở khả năng tìm kiếm toàn văn phức tạp, lọc theo hàng chục thuộc tính bất kỳ trong bản ghi JSON và tổng hợp đa chiều tốc độ cao mà không phải tính trước tất cả chiều phân tích lúc thu thập. Ngược lại, `Grafana Loki` tối ưu chi phí RAM và dung lượng lưu trữ khi triển khai trên hạ tầng dùng chung object storage (`S3/GCS`), đồng thời chia sẻ chung ngôn ngữ nhãn với hệ sinh thái giám sát Prometheus và cung cấp miễn phí hệ thống cảnh báo qua Webhook.

## 3.2. Các rủi ro vận hành thực tế cần kiểm soát

Quá trình vận hành thực tế hai ngăn xếp thường phát sinh ba rủi ro kỹ thuật phổ biến nếu thiếu thiết kế kỷ luật ngay từ đầu.

Rủi ro đầu tiên ở Grafana Loki là hiện tượng bùng nổ độ phân tán nhãn. Khi đội phát triển quen với mô hình cơ sở dữ liệu truyền thống hoặc Elasticsearch, họ dễ biến mọi trường JSON như `request_id`, `user_id`, địa chỉ IP nguồn hoặc đường dẫn API chứa tham số thành nhãn luồng của Loki. Mỗi giá trị mới mở một luồng log mới kèm chunk riêng trên bộ nhớ ingester, làm tệp chỉ mục TSDB phình lớn và flush sớm hàng nghìn chunk nhỏ chưa đầy xuống đĩa hoặc object storage, đẩy cao chi phí đọc ghi IOPS và làm nghẽn truy vấn [10]. Biện pháp bắt buộc là khóa cứng bộ nhãn dưới 10–15 khóa tĩnh và giữ mọi thuộc tính biến thiên cao trong thân log.

Rủi ro thứ hai phía Elasticsearch là áp lực bộ nhớ JVM Heap và sai lệch ánh xạ động. Theo mặc định khi chưa cài đặt Index Template, Elasticsearch tự đoán kiểu dữ liệu dựa trên document đầu tiên nhận được. Nếu document đầu tiên chứa trường số bị khuyết hoặc chuỗi rỗng nhưng các bản ghi sau lại là số thực như trường thời gian phản hồi, Elasticsearch có thể gắn sai kiểu ánh xạ và từ chối lưu các document tiếp theo. Ngoài ra, cấu hình kích thước Heap quá lớn trên nút tài nguyên thấp hoặc để nhiều phân mảnh nhỏ không được gộp làm tăng tần suất thu gom rác của JVM, gây giật độ trễ truy vấn và dễ dẫn tới lỗi hết bộ nhớ tiến trình.

Rủi ro thứ ba tác động lên cả hai ngăn xếp là chi phí xử lý khi không chuẩn hóa định dạng từ gốc. Giữ nguyên log văn bản tự do buộc tầng thu thập phải chạy chuỗi biểu thức chính quy (`Grok` hoặc `regex`) trên từng dòng ở tốc độ cao, hoặc đẩy gánh nặng tách trường sang thời điểm truy vấn trên Loki. Khi lưu lượng tăng đột biến hoặc xuất hiện URI dài bất thường, hiệu năng tách mẫu giảm mạnh; chuyển sang log JSON có cấu trúc ngay tại máy chủ web và dịch vụ ứng dụng tạo thành luồng log có cấu trúc ổn định xuyên suốt pipeline.

## 3.3. Lựa chọn kiến trúc theo quy mô doanh nghiệp

Không có một ngăn xếp nào tối ưu cho mọi bối cảnh; quyết định kiến trúc cần cân đối giữa chi phí hạ tầng, đội ngũ vận hành, nhu cầu tìm kiếm và yêu cầu tuân thủ kiểm toán. Bảng 3.2 đề xuất mô hình lựa chọn phù hợp cho ba nhóm tổ chức điển hình.

*Bảng 3.2. Khuyến nghị lựa chọn kiến trúc quản lý log theo quy mô và ràng buộc vận hành*

| Quy mô và bối cảnh hệ thống | Ngăn xếp khuyến nghị | Căn cứ kỹ thuật và đánh đổi vận hành |
| ------------------------------------------ | ------------------------------------ | ------------------------------------------------------------------------ |
| Nhóm phát triển nhỏ, startup ngân sách thấp | `Grafana Loki` + `Grafana Alloy` | Tiết kiệm RAM và dung lượng lưu trữ; tận dụng sẵn Grafana làm giao diện chung cho cả chỉ số Prometheus và log; có sẵn cảnh báo Webhook không tốn phí bản quyền. |
| Hệ thống thương mại điện tử tầm trung (nhiều microservice) | Kết hợp `Fluent Bit` / `Alloy` + `Loki` hoặc cụm `EFK` vừa | Tầng biên dùng Fluent Bit nhẹ tài nguyên; dùng Loki lưu access log dung lượng lớn theo thời gian và dùng Elasticsearch cho nhóm log giao dịch cần truy vết đa trường sâu. |
| Doanh nghiệp lớn, ngân hàng, yêu cầu tìm kiếm toàn văn và kiểm toán | `EFK` (hoặc `Fluent Bit` → `Logstash`/`Kafka` → `Elasticsearch` đa nút) | Yêu cầu tìm kiếm toàn văn tức thời trên mọi trường bất kỳ, phân tích dữ liệu bảo mật (`SIEM`), sẵn sàng đầu tư cụm nhiều nút, bộ đệm Kafka và gói bản quyền cảnh báo, phân quyền nâng cao. |

Từ Bảng 3.2 có thể thấy xu hướng thực tế tại nhiều doanh nghiệp đang chuyển từ triển khai thuần túy một hệ thống nặng nề sang phân tầng rõ bộ thu thập gọn nhẹ ở biên (`Fluent Bit` hoặc `Grafana Alloy`) và chọn động cơ lưu trữ phù hợp với mẫu truy vấn thực tế: `Loki` cho log vận hành khối lượng lớn nhạy cảm về chi phí lưu trữ, và `Elasticsearch` cho dữ liệu nghiệp vụ cần tìm kiếm toàn văn phức tạp.

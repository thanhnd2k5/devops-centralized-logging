# CHƯƠNG 2. KIẾN TRÚC CÁC HỆ THỐNG QUẢN LÝ LOG TẬP TRUNG

## 2.1. Kiến trúc ngăn xếp ELK và EFK

Trong hệ sinh thái Elastic và CNCF, ngăn xếp `ELK` (`Elasticsearch – Logstash – Kibana`) và biến thể hiện đại `EFK` (`Elasticsearch – Fluentd / Fluent Bit – Kibana`) sử dụng chung tầng lưu trữ Elasticsearch cùng giao diện phân tích Kibana, chỉ khác biệt ở lớp thu thập và tiền xử lý log [1], [6].

Elasticsearch là động cơ tìm kiếm và phân tích phân tán dựa trên cấu trúc chỉ mục đảo (*Inverted Index*). Thay vì quét tuần tự từng tệp văn bản khi có truy vấn, Elasticsearch tách giá trị của trường kiểu `text` qua bộ phân tích từ thành danh sách từ khóa, sau đó ánh xạ ngược mỗi từ khóa tới tập hợp ID document chứa từ khóa đó. Đối với các trường dữ liệu có cấu trúc dùng để lọc chính xác, sắp xếp và gom nhóm thống kê như mã trạng thái HTTP, địa chỉ IP, cấp độ log hay tên dịch vụ, tài liệu tham chiếu của Elastic quy định ánh xạ kiểu `keyword` thay vì `text` để giữ chuỗi nguyên vẹn không tách từ và tối ưu tác vụ tổng hợp [1]. Nhờ chỉ mục đảo và cấu trúc cột phụ trợ (`Doc Values`), Elasticsearch truy vấn rất nhanh ngay cả khi tìm một chuỗi đơn lẻ giữa hàng triệu document, nhưng đánh đổi bằng dung lượng chỉ mục lớn trên đĩa và mức tiêu thụ bộ nhớ JVM Heap cao.

Ở tầng thu thập đẩy dữ liệu vào Elasticsearch, ba bộ thu thập phổ biến nhất gồm `Logstash`, `Fluentd` và `Fluent Bit` mang đặc tính tài nguyên và khả năng xử lý khác nhau, được tổng hợp tại Bảng 2.1 theo tài liệu chính thức của Elastic và CNCF Fluent Bit [3], [6].

*Bảng 2.1. So sánh kỹ thuật giữa ba bộ thu thập Logstash, Fluentd và Fluent Bit*

| Tiêu chí kỹ thuật | Logstash | Fluentd | Fluent Bit |
| ----------------------------- | -------------------------------------------- | --------------------------------------------- | --------------------------------------------- |
| Ngôn ngữ và môi trường chạy | Java chạy trên máy ảo JVM | C kết hợp Ruby | Thuần ngôn ngữ C |
| Mức tiêu thụ RAM khởi điểm | Cao (thường từ 500 MB đến hơn 1 GB cho JVM) | Trung bình (trên 60 MB theo tài liệu CNCF) | Rất thấp (khoảng 450 KB ở cấu hình tối thiểu) |
| Phụ thuộc cài đặt | Yêu cầu gói chạy Java (JRE/JDK) | Cần trình thông dịch Ruby và hệ sinh thái gem | Không phụ thuộc bên ngoài (trừ plugin đặc thù) |
| Hệ sinh thái mở rộng | Hàng trăm plugin đầu vào, lọc và Grok | Hơn 1.000 plugin cộng đồng bên ngoài | Hơn 100 plugin tích hợp sẵn; hỗ trợ Lua và Wasm |
| Cơ chế đệm chống mất log | Hàng đợi bền vững trên đĩa (mặc định tắt) [3] | Bộ đệm tệp phân tách theo luồng xuất | Bộ đệm lai bộ nhớ và hệ thống tệp theo khối `up`/`down` [7] |
| Vai trò điển hình trong cụm | Bộ tổng hợp và chuyển đổi trung tâm | Bộ chuyển tiếp hoặc tổng hợp đa đích | Bộ thu thập biên gọn nhẹ trên từng nút |

Đối với bài toán triển khai trực tiếp trên container với ngân sách bộ nhớ hạn chế, Fluent Bit phù hợp hơn Logstash và Fluentd. Về độ an toàn dữ liệu, Fluent Bit phân tách bộ đệm thành các khối kích thước trung bình 2 MB và hỗ trợ chế độ lưu đệm lai trên hệ thống tệp thông qua ánh xạ bộ nhớ hệ điều hành [7]. Khi kho lưu trữ đích hoạt động bình thường, các khối ở trạng thái `up` (đồng thời trên RAM và đĩa) rồi được giải phóng ngay sau khi gửi thành công. Nếu Elasticsearch tạm gián đoạn kết nối, các khối cũ chuyển sang trạng thái `down` nằm trên đĩa để giải phóng bộ nhớ, tránh tràn RAM tiến trình; ngay khi kết nối phục hồi, Fluent Bit nạp lại các khối `down` và gửi tiếp. Để tránh tạo bản ghi trùng lặp trong quá trình thử lại mạng, thành phần xuất Elasticsearch cung cấp tùy chọn `Generate_ID` tự động sinh ID document `_id` băm từ nội dung bản ghi thay cho chế độ tạo ngẫu nhiên [8].

Kibana hoàn thiện quy trình phân tích của ngăn xếp EFK bằng giao diện khám phá dữ liệu (`Discover`) dùng ngôn ngữ truy vấn `KQL` và trình dựng dashboard trực quan (`Lens`). Tuy nhiên, về tính năng thương mại, bảng cấp phép chính thức của Elastic quy định gói miễn phí (`Basic`) chỉ hỗ trợ các bộ kết nối cảnh báo nội bộ như ghi vào chỉ mục `Index` hay log máy chủ `ServerLog`, còn các kênh ra ngoài như Webhook, Email hay Slack yêu cầu gói trả phí (`Platinum` hoặc `Enterprise`) [4].

## 2.2. Kiến trúc Grafana Loki và collector Grafana Alloy

Khác với triết lý lập chỉ mục toàn văn của Elasticsearch, Grafana Loki áp dụng mô hình lưu trữ chi phí thấp lấy cảm hứng từ hệ thống giám sát Prometheus. Theo tài liệu kiến trúc của Grafana Labs, Loki chỉ lập chỉ mục cho tập nhãn siêu dữ liệu mô tả nguồn gốc luồng log và mốc thời gian, còn nội dung dòng log được nén thành các chunk lưu trên hệ thống tệp hoặc object storage như Amazon S3 hay GCS [9].

Từ phiên bản 2.8 và là chuẩn mặc định trên Loki 3.4, cơ chế chỉ mục TSDB với lược đồ `v13` thay thế mô hình `BoltDB-shipper` cũ [9]. Thay vì sinh ra hàng loạt tệp khóa–giá trị nhỏ lẻ, TSDB gom các bản ghi chỉ mục theo chu kỳ thời gian cố định (thường 24 giờ) và đồng bộ về kho lưu trữ chung, giúp giảm dung lượng chỉ mục và bộ nhớ tiêu thụ khi truy vấn. Điểm khác biệt cốt lõi giữa hai mô hình lưu trữ này được trực quan hóa trên Hình 2.1.

![Hình 2.1. Sơ đồ đối sánh cơ chế lưu trữ chỉ mục đảo của Elasticsearch và chỉ mục nhãn TSDB kèm khối nén của Grafana Loki](images/hinh-2-1-luu-tru-es-vs-loki.png)

Chính vì không lập chỉ mục nội dung dòng log, Loki đòi hỏi kỷ luật kiểm soát độ phân tán nhãn (*Cardinality Hygiene*). Tài liệu của Grafana Labs nêu rõ mỗi tổ hợp giá trị nhãn duy nhất tạo thành một luồng log độc lập [10]. Nếu đưa các giá trị có tập biến thiên lớn hoặc không giới hạn như `request_id`, địa chỉ IP khách hàng hay đường dẫn URI vào làm nhãn, số lượng luồng sẽ tăng nhanh, làm phình chỉ mục TSDB, chia vụn hàng nghìn chunk nhỏ gây quá tải bộ nhớ ingester và làm chậm truy vấn [10]. Do đó, bộ nhãn chỉ giữ ở nhóm thuộc tính tĩnh có miền giá trị nhỏ (mặc định giới hạn 15 nhãn mỗi luồng), còn các trường biến thiên cao giữ nguyên trong thân JSON để tách động lúc đọc bằng biểu thức LogQL (`|=`, `|~`, `| json`) [13].

Ở tầng thu thập cho Loki, `Promtail` từng là collector mặc định nhưng đã chính thức ngừng hỗ trợ từ ngày 02/03/2026 và không còn nhận bản vá bảo mật hay tính năng mới [12]. Collector thay thế được Grafana Labs khuyến nghị là Grafana Alloy, hỗ trợ thu thập logs, metrics và traces theo mô hình pipeline thành phần khai báo. Để xử lý tệp log cho Loki, Alloy ghép ba chặng chính gồm phát hiện tệp nguồn, đọc nối tiếp có lưu vị trí đã đọc, rồi chạy tuần tự các bước gộp multiline, trích xuất JSON, gắn nhãn và thay thế chuỗi trước khi đẩy sang Loki [12].

## 2.3. Bảo vệ dữ liệu nhạy cảm trên pipeline và cảnh báo tự động

Trong quy trình phòng vệ chiều sâu cho hạ tầng log, các chuỗi nhạy cảm như địa chỉ thư điện tử, số điện thoại, số thẻ thanh toán hay mã xác thực `Bearer` có thể vô tình lọt vào log gỡ lỗi hoặc stack trace của ứng dụng. Tài liệu OWASP Logging Cheat Sheet xếp các nhóm dữ liệu này vào danh sách cần loại bỏ, ẩn danh hoặc băm trước khi lưu xuống kho lưu trữ trung tâm để ngăn rò rỉ dữ liệu nếu kho log bị truy cập trái phép [16].

Khi che dữ liệu trực tiếp trên log pipeline, thứ tự xử lý quyết định tính toàn vẹn của bản ghi. Cả Fluent Bit và Grafana Alloy đều phải chạy bước phân tích cấu trúc JSON và gắn nhãn trước khi chạy bộ lọc thay thế chuỗi nhạy cảm. Cách bố trí này bảo đảm hai điều kiện: trường thời gian cùng các nhãn định tuyến luôn trích xuất đúng từ bản ghi gốc trước khi chuỗi biến đổi, và thao tác thay thế giá trị số trong JSON không làm hỏng cú pháp khiến bước phân tích phía sau thất bại hoặc làm mất toàn bộ nhãn luồng (trường hợp Loki từ chối nhận bản ghi thiếu nhãn).

Cùng với khâu làm sạch dữ liệu, khả năng phát hiện sự cố tự động từ dòng log giúp rút ngắn thời gian phản ứng vận hành. Bộ cảnh báo hợp nhất của Grafana hỗ trợ tính toán truy vấn thống kê LogQL theo chu kỳ ngắn (như đếm tổng yêu cầu `5xx` trên cửa sổ trượt 1 phút) và chuyển trạng thái quy tắc theo chu trình `Normal → Pending → Firing → Resolved`. Khi cảnh báo kích hoạt hoặc phục hồi, Grafana gửi bản tin JSON qua Webhook tích hợp sẵn trong bản mã nguồn mở `AGPLv3` tới dịch vụ tiếp nhận sự cố mà không chịu ràng buộc từ lớp giấy phép thương mại [13].

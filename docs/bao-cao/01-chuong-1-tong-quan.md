# CHƯƠNG 1. TỔNG QUAN VỀ QUẢN LÝ LOG TẬP TRUNG

## 1.1. Bài toán thu thập và quản lý log trong hệ thống phân tán

Khi ứng dụng chuyển từ mô hình đơn khối trên một máy chủ sang kiến trúc nhiều dịch vụ đóng gói trong container, nhật ký hoạt động không còn nằm tại một tệp duy nhất. Mỗi yêu cầu từ trình duyệt đi qua reverse proxy, phân phối xuống một trong các máy chủ web dự phòng rồi mới chuyển tiếp sang dịch vụ nghiệp vụ phía sau. Cách kiểm tra từng nút bằng lệnh xem log cục bộ bộc lộ sáu điểm nghẽn nối tiếp nhau ở tầng vận hành.

Trước hết, vòng đời ngắn của container khiến toàn bộ tệp log cục bộ bị xóa ngay khi tiến trình khởi tạo lại hoặc bị hủy sau sự cố tràn bộ nhớ, làm mất log đúng thời điểm cần điều tra nhất. Cùng lúc đó, một giao dịch lỗi `500` hoặc `502` phát sinh bản ghi ở cả reverse proxy lẫn dịch vụ backend; nếu thiếu kho tập trung và mã tương quan xuyên tầng, người vận hành phải đối chiếu thủ công mốc thời gian giữa nhiều máy khác nhau. Ở tầng định dạng, log văn bản thuần buộc bộ thu thập chạy biểu thức chính quy tách trường khi nạp hoặc khi đọc, dễ sai lệch khi URL chứa ký tự lạ, còn log lỗi nhiều dòng của ứng dụng sẽ bị xé thành nhiều bản ghi rời rạc nếu thiếu cơ chế gộp multiline.

Bên cạnh bài toán phân mảnh và định dạng, log cục bộ cũng không đáp ứng khả năng tổng hợp tỷ lệ phản hồi `2xx`/`4xx`/`5xx` theo thời gian thực hay gửi cảnh báo tự động khi lỗi tăng đột biến. Đồng thời, log gỡ lỗi hoặc stack trace thường chứa địa chỉ thư điện tử, số điện thoại, số thẻ thanh toán hay mã xác thực có nguy cơ rò rỉ nếu không được che trước khi lưu trữ, trong khi lượng bản ghi tăng liên tục dễ gây đầy đĩa nếu thiếu cơ chế nén chunk và dọn dẹp theo thời hạn.

Để giải quyết đồng bộ sáu điểm nghẽn trên, kiến trúc thu thập log hiện đại tách quy trình xử lý thành pipeline bốn tầng từ nguồn phát sinh đến lớp hiển thị cảnh báo, như minh họa ở Hình 1.1.

![Hình 1.1. Sơ đồ bài toán phân mảnh log đa tầng và mô hình pipeline xử lý tập trung 4 tầng](images/hinh-1-1-mo-hinh-4-tang.png)

Theo mô hình ở Hình 1.1, Tầng 1 chuẩn hóa định dạng phát sinh log ngay tại ứng dụng và máy chủ web, gắn kèm mã định danh yêu cầu `X-Request-ID`. Tầng 2 sử dụng collector chạy nền đọc liên tục tệp log, gộp các dòng stack trace thành một sự kiện duy nhất, ẩn dữ liệu nhạy cảm và lưu đệm an toàn khi mạng hoặc kho đích gián đoạn. Tầng 3 tiếp nhận, đánh chỉ mục và nén dữ liệu bền vững, còn Tầng 4 cung cấp giao diện truy vấn, dashboard thống kê và bộ đánh giá quy tắc cảnh báo tự động.

## 1.2. Chuẩn hóa cấp độ log, định dạng có cấu trúc và log đa dòng

Một hệ thống thu thập tập trung chỉ phát huy hiệu quả khi dữ liệu đầu vào tuân theo quy ước phân mức độ nghiêm trọng rõ ràng và giữ nguyên cấu trúc khóa giá trị. Tiêu chuẩn giao thức syslog `RFC 5424` quy định thang đo tám mức độ nghiêm trọng từ `0` (Emergency) đến `7` (Debug) [15], đồng thời tài liệu hướng dẫn ghi nhật ký bảo mật của OWASP khuyến nghị chuẩn hóa thống nhất thuộc tính cấp độ sự kiện trên toàn bộ ứng dụng để hỗ trợ lọc, tương quan và phát cảnh báo ổn định [16].

Trên thực tế phát triển dịch vụ nghiệp vụ, năm cấp độ phổ biến là `DEBUG`, `INFO`, `WARN`, `ERROR` và `CRITICAL` ánh xạ trực tiếp tới ngữ nghĩa của `RFC 5424` giúp tách bạch luồng gỡ lỗi chi tiết với các cảnh báo cần xử lý ngay. Bảng 1.1 trình bày quy ước sử dụng năm cấp độ này cho cả tầng dịch vụ ứng dụng và ánh xạ mã trạng thái HTTP tại tầng cổng web.

*Bảng 1.1. Phân cấp năm mức độ log và ánh xạ trạng thái trong hệ thống*

| Cấp độ chuẩn | Giá trị RFC 5424 tương ứng | Ngữ cảnh phát sinh tại dịch vụ ứng dụng | Ánh xạ từ mã HTTP tại Nginx |
| ------------ | ------------------------- | ----------------------------------------------------------------- | ---------------------------- |
| `DEBUG` | `7` (Debug) | Ghi chi tiết tham số đầu vào khi kiểm tra hợp lệ dữ liệu đơn hàng | Không áp dụng ở access log |
| `INFO` | `6` (Informational) | Ghi nhận luồng xử lý bình thường như khởi tạo dịch vụ, tạo đơn xong | Nhóm `2xx` và `3xx` |
| `WARN` | `4` (Warning) | Tình huống bất thường có thể phục hồi: truy cập chậm, sai dữ liệu, vượt ngưỡng | Nhóm `4xx` |
| `ERROR` | `3` (Error) | Lỗi xử lý một yêu cầu cụ thể kèm stack trace hoặc hỏng kết nối upstream | Nhóm `5xx` |
| `CRITICAL` | `2` (Critical) | Sự cố nghiêm trọng ảnh hưởng khả năng cung cấp dịch vụ như đứt kết nối CSDL | Mức cảnh báo khẩn cấp ở app |

Cùng với phân cấp mức độ, định dạng bản ghi quyết định trực tiếp đến tốc độ phân tích và độ ổn định của log pipeline. Tài liệu mô-đun `ngx_http_log_module` của Nginx cung cấp tham số `escape=json` (từ bản 1.11.8) để tự động thoát các ký tự đặc biệt theo chuẩn JSON RFC 8259 như ngoặc kép, dấu gạch chéo ngược hay ký tự xuống dòng [14]. Khi ứng dụng và máy chủ web xuất thẳng log dạng JSON Lines (mỗi dòng một đối tượng JSON hoàn chỉnh), bộ thu thập có thể đọc trực tiếp từng trường mà không cần viết biểu thức tách chuỗi phức tạp. Bảng 1.2 đối chiếu các khác biệt kỹ thuật chính giữa hai cách tiếp cận này.

*Bảng 1.2. Đối chiếu giữa log có cấu trúc JSON và log văn bản thuần*

| Tiêu chí so sánh | Log có cấu trúc (JSON Lines) | Log văn bản thuần cần tách trường |
| --------------------------- | --------------------------------------------------------- | ---------------------------------------------------------- |
| Cách trích xuất trường | Đọc trực tiếp khóa giá trị bằng bộ phân tích JSON gốc | Dùng biểu thức chính quy hoặc mẫu Grok theo vị trí ký tự |
| Độ bền khi đổi nội dung | Giữ nguyên cấu trúc nếu URI hoặc `User-Agent` chứa dấu ngoặc | Dễ lệch cột hoặc sai trường khi xuất hiện khoảng trắng lạ |
| Chi phí CPU trên pipeline | Thấp do phân tích tuần tự cú pháp JSON chuẩn | Cao do quay lui chuỗi trong biểu thức chính quy phức tạp |
| Khả năng kiểm định tự động | Kiểm tra kiểu dữ liệu và trường bắt buộc trực tiếp qua JSON Schema | Khó xác minh kiểu số nguyên, số thực và khóa bắt buộc |
| Kích thước tệp thô trên đĩa | Lớn hơn khoảng 25–35% do lặp tên khóa JSON trên từng dòng | Nhỏ gọn hơn nhưng đánh đổi chi phí xử lý ở tầng thu thập |

Tuy nhiên, không phải mọi bản ghi đều nằm gọn trên một dòng đơn. Các lỗi phát sinh khi chạy thực tế của Python, Java hay Go thường ghi kèm stack trace trải dài trên nhiều dòng liên tiếp, mở đầu bằng dòng tiêu đề chứa dấu thời gian và cấp độ rồi theo sau là các dòng `Traceback` thụt lề. Nếu collector xử lý từng dòng độc lập, thông tin ngữ cảnh đầu dòng và chi tiết dòng mã gây lỗi sẽ tách rời nhau. Do đó, pipeline thu thập bắt buộc trang bị bộ gom multiline nhận diện đúng mẫu mở đầu và cấu hình thời gian chờ flush hợp lý để không giữ kẹt bản ghi cuối cùng trong bộ đệm.

## 1.3. Phạm vi đề tài và bộ tiêu chí kiểm chứng

Đề tài hướng tới xây dựng một hệ thống thực nghiệm đối chứng hai ngăn xếp `EFK` và `Grafana Loki` trên cùng nguồn sinh log thực tế, chạy gọn và ổn định trên hạ tầng container đơn nút. Để tập trung chiều sâu vào cơ chế thu thập, làm sạch dữ liệu trên pipeline, khả năng chịu lỗi đệm đĩa, cảnh báo tự động và phép đo benchmark công bằng, phạm vi triển khai được phân định rõ giữa phần chạy thực nghiệm và phần phân tích kiến trúc cho môi trường sản xuất ở Bảng 1.3.

*Bảng 1.3. Phân định phạm vi triển khai thực nghiệm và hạng mục kiến trúc mở rộng*

| Nhóm hạng mục | Phạm vi triển khai thực nghiệm | Hạng mục phân tích kiến trúc sản xuất |
| ------------------------- | ------------------------------------------------------------------ | ----------------------------------------------------------------- |
| Tầng phát sinh log | 3 container Nginx (1 reverse proxy, 2 web tĩnh) và `order-service` | Tích hợp nhiều microservice kết nối CSDL thật và xuất `stdout` |
| Ngăn xếp thu thập & lưu trữ | Song song `EFK` (`Elasticsearch 8.17`, `Fluent Bit 3.2`, `Kibana`) và `Loki 3.4` (`Grafana Alloy`, `Grafana 11.6`, `alert-webhook`) | So sánh lý thuyết collector `Logstash` và `Fluentd`; cụm đa nút chịu lỗi HA; tầng đệm `Apache Kafka` trung gian |
| Vòng đời và bảo mật | Che dữ liệu PII trên pipeline; cấu hình phát triển đơn nút gắn cổng nội bộ `127.0.0.1` | Quản trị vòng đời `Elasticsearch ILM` và `Loki Compactor`; mã hóa truyền tải `TLS/mTLS` và phân quyền `RBAC` |
| Đo đạc đối chứng | Bộ dữ liệu chuẩn 20.000 dòng log JSON đo cô lập tài nguyên, dung lượng sau flush đĩa và độ trễ 4 truy vấn | Điều phối cụm trên `Kubernetes` và gom ba tín hiệu `OpenTelemetry` |

Từ phạm vi ở Bảng 1.3, hệ thống xác lập 11 yêu cầu chức năng (`FR-01` đến `FR-11`) và 7 yêu cầu phi chức năng (`NFR-01` đến `NFR-07`) làm chuẩn đầu ra cho giai đoạn thiết kế và kiểm chứng ở Chương 4 và Chương 5, được tổng hợp tại Bảng 1.4.

*Bảng 1.4. Danh mục yêu cầu chức năng và phi chức năng của hệ thống*

| Mã yêu cầu | Nội dung đặc tả cốt lõi | Tiêu chí nghiệm thu kiểm chứng |
| ---------- | --------------------------------------------------------------------------- | ------------------------------------------------------------ |
| `FR-01` | Gom log tập trung đồng thời từ 3 container Nginx và 1 dịch vụ ứng dụng | Đủ cả 4 định danh `instance` trên cả Elasticsearch và Loki |
| `FR-02` | Toàn bộ log truy cập và log ứng dụng JSON tuân thủ lược đồ JSON Schema | `0` lỗi phân tích cú pháp khi chạy kiểm định tự động |
| `FR-03` | Phân loại nhóm `2xx`/`4xx`/`5xx` và phát sinh đủ 5 cấp độ log ứng dụng | Lọc chính xác từng nhóm mã và từng mức log trên KQL và LogQL |
| `FR-04` | Ngăn xếp EFK lưu trữ dữ liệu có ánh xạ tường minh và bảng điều khiển Kibana | Truy vấn được dữ liệu và hiển thị đầy đủ trên Kibana Lens |
| `FR-05` | Ngăn xếp Loki thu thập qua Grafana Alloy và truy vấn qua Grafana Explore | Lọc theo nhãn thấp và phân tích trường JSON bằng LogQL |
| `FR-06` | Truy vết yêu cầu xuyên tầng bằng `X-Request-ID` và lọc yêu cầu chậm | Tìm đủ cặp log gateway và app cùng mã; lọc đúng ngưỡng `≥ 0,5s` |
| `FR-07` | Gộp log Python traceback nhiều dòng thành một sự kiện duy nhất trên cả 2 collector | 5 lần gọi lỗi sinh đúng `5` sự kiện nguyên vẹn trên ES và Loki |
| `FR-08` | Bảo toàn log nhờ bộ đệm đĩa Fluent Bit khi Elasticsearch ngừng tạm thời | Dừng ES 30 giây, bơm 200 yêu cầu và phục hồi đủ `400/400` bản ghi |
| `FR-09` | Ẩn email, số điện thoại, số thẻ và token ngay trên pipeline trước khi lưu | `0` bản ghi lộ chuỗi gốc trên cả 2 kho; hiển thị thẻ `[REDACTED_*]` |
| `FR-10` | Cung cấp bảng điều khiển tổng hợp và cảnh báo `5xx` tự động gửi Webhook | Đạt chu trình `Normal → Pending → Firing → Resolved` tại Webhook |
| `FR-11` | Thực thi benchmark 20.000 dòng đối chứng tài nguyên, dung lượng và độ trễ | Xuất số liệu đo cô lập sau flush đĩa và độ trễ `Q1`–`Q4` |
| `NFR-01` | Vận hành độc lập hệ điều hành qua Docker volume chia sẻ, không cần quyền `root` | Chạy đồng nhất trên Linux và Windows không gắn socket quản trị Docker daemon |
| `NFR-02` | Giới hạn ngân sách RAM: toàn cụm `≤ 4,8 GB`, EFK `≤ 3,6 GB`, Loki `≤ 1,6 GB` | Tổng `mem_limit` và mức tiêu thụ thực tế nằm dưới ngưỡng trần |
| `NFR-03` | Độ trễ hiển thị log ở tải thông thường giữ mức thấp | Bản ghi mới truy vấn được trên cả hai giao diện trong `≤ 5` giây |
| `NFR-04` | Dựng sạch toàn bộ cụm từ volume trống nhanh chóng | Khởi tạo và nạp sẵn cấu hình giao diện đạt trạng thái sẵn sàng `≤ 90` giây |
| `NFR-05` | Kiểm soát chặt độ phân tán nhãn Loki tránh bùng nổ chuỗi | Tối đa `6` nhãn tĩnh; không gắn `request_id` hay `uri` vào nhãn |
| `NFR-06` | Minh bạch nguồn gốc toàn bộ số liệu báo cáo | Toàn bộ thông số trích trực tiếp từ dữ liệu chạy thật trên hệ thống |
| `NFR-07` | Tuân thủ cấu trúc dữ liệu giữa tầng sinh log và tầng lưu trữ | `100%` mẫu kiểm định tự động đạt chuẩn Schema `v1` |

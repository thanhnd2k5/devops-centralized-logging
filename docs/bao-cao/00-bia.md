<!--PTIT_COVER_PAGE-->

# BẢNG PHÂN CÔNG NHIỆM VỤ NHÓM THỰC HIỆN

Bảng 0.1 tổng hợp vai trò chuyên môn và các hạng mục kỹ thuật, thực nghiệm cùng phần báo cáo do từng thành viên Nhóm 7 trực tiếp đảm nhiệm trong học phần Thực hành DevOps.

*Bảng 0.1. Phân công nhiệm vụ kỹ thuật và báo cáo của các thành viên*

| Thành viên | Mã sinh viên | Nhiệm vụ chuyên môn và báo cáo đã thực hiện |
| ------------------------ | --------------- | ------------------------------------------------------------------------------------------------------------- |
| Nguyễn Xuân Bắc | B23DCCC016 | **Nhóm trưởng.** Thiết kế kiến trúc tổng thể; xây dựng cấu hình Docker Compose ba chế độ (`efk`, `loki`, `all`); triển khai pipeline EFK gồm Fluent Bit (parser JSON, gộp log multiline, lọc Lua ẩn dữ liệu nhạy cảm, đệm đĩa), tác vụ khởi tạo Index Template Elasticsearch và tài nguyên Kibana (`Data View`, `Dashboard`); kiểm chứng chịu lỗi tạm thời và ẩn PII phía EFK; biên soạn mục 2.1 và phần EFK ở Chương 4. |
| Đặng Thành Công | B23DCCC024 | Triển khai ngăn xếp Grafana Loki (lược đồ TSDB v13, khóa sáu nhãn có cardinality thấp); cấu hình Grafana Alloy (luồng JSON, gộp multiline, che dữ liệu nhạy cảm bằng biểu thức Go RE2); thiết lập tự động nạp hai bảng điều khiển Grafana và quy tắc cảnh báo đột biến lỗi `5xx`; lập trình dịch vụ `alert-webhook`; kiểm chứng ẩn PII và chu trình cảnh báo phía Loki; biên soạn mục 2.2, 2.3 và phần Loki ở Chương 4. |
| Nguyễn Trung Dân | B23DCCC028 | Cấu hình cụm ba nút Nginx (reverse proxy gắn `X-Request-ID`, xử lý an toàn thời gian phản hồi upstream và hai nút web tĩnh); lập trình dịch vụ phụ trợ `order-service` (năm cấp độ log JSON, endpoint xử lý chậm, dữ liệu định danh người dùng và log Python traceback nhiều dòng); chuẩn hóa lược đồ JSON Schema và công cụ kiểm định cấu trúc; kiểm chứng gom log, lọc mã trạng thái và truy vết xuyên tầng; biên soạn Chương 1 và mục 4.2. |
| Phạm Xuân Kỳ | B23DCCC092 | Lập trình bộ công cụ sinh tải HTTP, kiểm định tự động và dọn môi trường sạch; xây dựng quy trình và mã nguồn đo benchmark 20.000 dòng log (đồng bộ mốc thời gian, nạp nguyên tử, tách luồng đo tài nguyên, flush đĩa và bốn truy vấn đối chứng); tổng hợp số liệu đối chứng, mô hình cấp phép và tình huống doanh nghiệp; biên soạn toàn bộ Chương 3 và Chương 5. |
| Nguyễn Đức Thành | B23DCCC152 | Xây dựng ứng dụng giao diện web trên React 19 và Vite gồm trang cửa hàng trực tuyến xử lý đặt đơn hàng và bảng điều hành theo dõi cân bằng tải, truy vết yêu cầu, kiểm tra Webhook; phát triển bộ kiểm thử tự động trên Pytest và luồng kiểm tra liên tục trên GitHub Actions; thiết kế bộ sơ đồ kỹ thuật và tổng hợp biên tập báo cáo; biên soạn phần mở đầu, phần giao diện ở Chương 4 và toàn bộ Chương 6. |

<!--PAGEBREAK-->

<!--PTIT_TOC_PLACEHOLDER-->

<!--PAGEBREAK-->

# DANH MỤC TỪ VIẾT TẮT

Bảng 0.2 liệt kê các ký hiệu và thuật ngữ chuyên ngành được sử dụng thống nhất xuyên suốt các chương của báo cáo.

*Bảng 0.2. Danh mục từ viết tắt và thuật ngữ kỹ thuật*

| Ký hiệu / Thuật ngữ | Tên đầy đủ tiếng Anh / Diễn giải | Ý nghĩa trong hệ thống |
| ------------------- | ------------------------------------- | --------------------------------------------------------------------------------------------- |
| `API` | *Application Programming Interface* | Giao diện lập trình ứng dụng trao đổi dữ liệu HTTP/JSON giữa các thành phần. |
| `CI` | *Continuous Integration* | Quy trình kiểm tra tự động mã nguồn, cấu hình và dựng ứng dụng khi cập nhật kho lưu trữ. |
| `EFK` | *Elasticsearch – Fluent Bit – Kibana* | Ngăn xếp thu thập, đánh chỉ mục toàn văn và trực quan hóa log. |
| `ELK` | *Elasticsearch – Logstash – Kibana* | Ngăn xếp quản lý log truyền thống sử dụng Logstash làm tầng thu thập và chuyển đổi. |
| `EOL` | *End of Life* | Mốc ngừng hỗ trợ kỹ thuật và vá lỗi bảo mật chính thức của nhà phát triển phần mềm. |
| `FR / NFR` | *Functional / Non-Functional Requirement* | Mã yêu cầu chức năng và phi chức năng dùng làm căn cứ kiểm chứng hệ thống. |
| `HLD` | *High-Level Design* | Mô hình kiến trúc tổng quan mô tả phân tầng dịch vụ và luồng dữ liệu chính. |
| `ILM` | *Index Lifecycle Management* | Cơ chế quản trị vòng đời chỉ mục theo các pha lưu trữ của Elasticsearch. |
| `JSON` | *JavaScript Object Notation* | Định dạng dữ liệu có cấu trúc dạng khóa và giá trị phục vụ chuẩn hóa log. |
| `JVM` | *Java Virtual Machine* | Máy ảo Java làm nền tảng thực thi cho Elasticsearch và Logstash. |
| `KQL` | *Kibana Query Language* | Ngôn ngữ lọc và truy vấn log trực quan trên giao diện Kibana. |
| `LogQL` | *Log Query Language* | Ngôn ngữ truy vấn luồng log và trích xuất chỉ số của Grafana Loki. |
| `OTel` | *OpenTelemetry* | Bộ chuẩn và công cụ thu thập hợp nhất ba tín hiệu logs, metrics và traces. |
| `PII` | *Personally Identifiable Information* | Thông tin định danh cá nhân và dữ liệu nhạy cảm cần ẩn trước khi lưu trữ. |
| `RBAC` | *Role-Based Access Control* | Mô hình phân quyền truy cập tài nguyên theo vai trò người dùng. |
| `RE2` | *Regular Expression 2* | Bộ máy biểu thức chính quy tuyến tính theo thời gian do Google phát triển, dùng trong Alloy. |
| `TLS` | *Transport Layer Security* | Giao thức mã hóa kênh truyền bảo vệ dữ liệu trên đường mạng. |
| `TSDB` | *Time Series Database* | Lược đồ chỉ mục chuỗi thời gian tối ưu bộ nhớ dùng trong Grafana Loki từ v2.8 trở lên. |
| `WAL` | *Write-Ahead Log* | Nhật ký ghi trước xuống đĩa bảo toàn dữ liệu tạm trên bộ nhớ của Loki khi khởi động lại. |

# LỜI MỞ ĐẦU

Trong kiến trúc ứng dụng triển khai trên nhiều container, mỗi yêu cầu từ người dùng thường đi qua lớp cân bằng tải biên trước khi tới dịch vụ xử lý nghiệp vụ phía sau. Khi sự cố phát sinh hoặc cần thống kê lưu lượng theo mã phản hồi, cách đọc log cục bộ trên từng container bằng lệnh đầu cuối bộc lộ ba trở ngại lớn: log mất ngay khi container khởi tạo lại, thông tin truy vết của cùng một giao dịch bị phân mảnh giữa nhiều tầng, và dữ liệu nhạy cảm hoặc log stack trace nhiều dòng dễ tách rời thành từng dòng rời rạc nếu thiếu bộ lọc chuẩn hóa.

Trong khuôn khổ học phần Thực hành DevOps (`RIPT1417-20261-01`), Nhóm 7 thực hiện đề tài xây dựng hệ thống quản lý log tập trung trên hai ngăn xếp đại diện cho hai trường phái lưu trữ phổ biến hiện nay là `EFK` và `Grafana Loki`. Hệ thống được tổ chức thành một cụm thống nhất gồm ba nút Nginx, dịch vụ xử lý đơn hàng bằng Python, ứng dụng web bán hàng trực tuyến kèm bảng điều hành theo dõi sự kiện, hai log pipeline thu thập dùng Fluent Bit và Grafana Alloy, cùng cơ chế tự động ẩn dữ liệu nhạy cảm, đệm đĩa chống mất log và cảnh báo đột biến lỗi `5xx` qua Webhook.

Nội dung báo cáo gồm sáu chương cùng danh mục tài liệu tham khảo. Chương 1 phân tích bối cảnh phân mảnh log trong môi trường container, chuẩn hóa định dạng có cấu trúc và xác lập bộ tiêu chí kiểm chứng. Chương 2 đi sâu vào nguyên lý lưu trữ chỉ mục đảo của Elasticsearch so với chỉ mục nhãn TSDB của Loki, cơ chế đệm dữ liệu và bảo vệ dữ liệu trên pipeline. Chương 3 đối chiếu kỹ thuật hai giải pháp, phân tích các rủi ro vận hành và đề xuất lựa chọn theo quy mô doanh nghiệp. Chương 4 đặc tả thiết kế hai tầng, chuẩn cấu trúc JSON Schema và cấu hình triển khai hệ thống. Chương 5 trình bày phương pháp đo, kết quả kiểm chứng chức năng và phân tích định lượng bộ dữ liệu benchmark 20.000 dòng giữa EFK và Loki. Chương 6 tổng hợp danh mục chuẩn hóa cho môi trường sản xuất, đối chiếu mức độ hoàn thành mục tiêu và hướng mở rộng theo chuẩn OpenTelemetry.

<!--PTIT_SECTION_MAIN-->

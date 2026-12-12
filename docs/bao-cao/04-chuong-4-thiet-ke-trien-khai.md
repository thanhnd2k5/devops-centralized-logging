# CHƯƠNG 4. THIẾT KẾ VÀ TRIỂN KHAI HỆ THỐNG THỰC NGHIỆM

## 4.1. Kiến trúc tổng thể và tổ chức hạ tầng Docker Compose

Hệ thống thực nghiệm được thiết kế theo kiến trúc hai tầng phát sinh log kết hợp hai log pipeline chạy song song trên cùng một tệp cấu hình điều phối Docker Compose [17]. Toàn bộ thành phần chia thành nhóm dịch vụ nền luôn chạy (ba máy chủ Nginx và một dịch vụ đơn hàng) và hai cấu hình đối chứng tách biệt thông qua cơ chế `profiles` của Docker Compose: cấu hình `efk` cho ngăn xếp Elastic, cấu hình `loki` cho ngăn xếp Grafana Loki và cấu hình `all` kích hoạt đồng thời cả 11 dịch vụ thường trực cùng một tác vụ khởi tạo chạy một lần `es-init`. Kiến trúc tổng quan và luồng dữ liệu hai chiều giữa các thành phần được thể hiện trên Hình 4.1.

![Hình 4.1. Kiến trúc tổng quan hệ thống thu thập log tập trung hai ngăn xếp EFK và Grafana Loki](images/hinh-4-1-kien-truc-2-tang.png)

Trên Hình 4.1, tất cả dịch vụ giao tiếp qua mạng Docker bridge nội bộ `logging-net`, còn các cổng ánh xạ ra máy chủ triển khai chỉ gắn trên địa chỉ loopback `127.0.0.1` để hạn chế phơi bày các giao diện quản trị ra mạng ngoài. Để các ngăn xếp chạy ổn định trong ngân sách bộ nhớ tầm trung (`NFR-02`), mỗi container khai báo trần bộ nhớ riêng (`mem_limit`). Bảng 4.1 tổng hợp cấu hình mặc định cùng thông số ánh xạ cổng và ngân sách RAM của từng dịch vụ.

*Bảng 4.1. Danh mục dịch vụ, vai trò, ánh xạ cổng thực nghiệm và giới hạn RAM*

| Dịch vụ | Vai trò kiến trúc | Profile | Cổng ánh xạ | Trần RAM (`mem_limit`) | Kiểm tra sức khỏe |
| --------------- | ------------------------------------------ | ----------------- | ----------------- | ---------------------- | --------------------------------- |
| `nginx-gateway` | Nginx reverse proxy, cân bằng tải & gắn mã ID | Mặc định | `127.0.0.1:8080` | `64 MiB` | HTTP `GET /health` |
| `nginx-web-1` | Nút phục vụ giao diện web tĩnh thứ nhất | Mặc định | Nội bộ `:80` | `48 MiB` | HTTP `GET /health` |
| `nginx-web-2` | Nút phục vụ giao diện web tĩnh thứ hai | Mặc định | Nội bộ `:80` | `48 MiB` | HTTP `GET /health` |
| `order-service` | Dịch vụ nghiệp vụ đơn hàng Python | Mặc định | Nội bộ `:8001` | `96 MiB` | HTTP `GET /health` |
| `elasticsearch` | Kho lưu trữ và chỉ mục đảo đơn nút | `efk`, `all` | `127.0.0.1:9200` | `1.536 MiB` (`JVM 512m`) | `_cluster/health` |
| `kibana` | Giao diện khám phá KQL và Lens | `efk`, `all` | `127.0.0.1:5601` | `1.536 MiB` (`Node 768m`) | HTTP `GET /api/status` |
| `es-init` | Nạp sẵn Index Template trước khi thu thập | `efk`, `all` | Chạy 1 lần | `64 MiB` | Hoàn tất với mã thoát `0` |
| `fluent-bit` | Thu thập, lọc Lua PII và đệm đĩa | `efk`, `all` | `127.0.0.1:2020` | `128 MiB` | HTTP `/api/v1/health` |
| `loki` | Kho lưu trữ TSDB `v13` và khối nén | `loki`, `all` | `127.0.0.1:3100` | `512 MiB` | HTTP `GET /ready` |
| `alloy` | Thu thập, lọc Go RE2 PII và gắn 6 nhãn | `loki`, `all` | `127.0.0.1:12345` | `256 MiB` | HTTP `GET /-/ready` |
| `grafana` | Bảng điều khiển và Unified Alerting | `loki`, `all` | `127.0.0.1:3000` | `384 MiB` | HTTP `GET /api/health` |
| `alert-webhook` | Tiếp nhận và lưu sự kiện cảnh báo JSON | `loki`, `all` | `127.0.0.1:9099` | `64 MiB` | HTTP `GET /health` |

Cộng dồn theo từng cấu hình tại Bảng 4.1, cấu hình nền tiêu thụ trần `256 MiB`, cấu hình `efk` (7 container thường trực) có tổng trần `3.456 MiB` (`~3,38 GiB`, dưới ngưỡng `3,6 GB`), cấu hình `loki` (8 container) có tổng trần `1.472 MiB` (`~1,44 GiB`, dưới ngưỡng `1,6 GB`), và cấu hình hợp nhất `all` (11 container) có tổng trần `4.672 MiB` (`~4,56 GiB`, đáp ứng giới hạn `≤ 4,8 GB` của `NFR-02`).

Thay vì gắn trực tiếp tệp nhật ký hệ thống của Docker Host vốn phụ thuộc quyền quản trị daemon trên máy chủ và khó đồng nhất giữa các hệ điều hành, toàn bộ bốn dịch vụ phát sinh log ghi ra một volume đặt tên dùng chung (`shared-logs`) với quyền đọc chia sẻ chuẩn. Hai bộ thu thập gắn volume này ở chế độ chỉ đọc (`:ro`) và lưu trạng thái đọc vào volume riêng, bảo đảm tính độc lập nền tảng (`NFR-01`) và bảo đảm cả EFK lẫn Loki đọc chính xác cùng một tập dữ liệu nguồn trong phép đo đối chứng. Bảng 4.2 liệt kê chức năng của bảy volume bền vững trong cụm.

*Bảng 4.2. Quy hoạch các Docker Named Volume và phân tách quyền truy cập*

| Tên volume | Container sử dụng và chế độ gắn | Vai trò lưu trữ dữ liệu |
| -------------- | ---------------------------------------------------- | ------------------------------------------------------------- |
| `shared-logs` | 4 dịch vụ nguồn (`:rw`); `fluent-bit` & `alloy` (`:ro`) | Chứa nhật ký Nginx (`nginx/`) và dịch vụ đơn hàng (`app/`) |
| `es-data` | `elasticsearch` (`/usr/share/elasticsearch/data`) | Dữ liệu chỉ mục Lucene và trạng thái cụm để đo dung lượng |
| `flb-state` | `fluent-bit` (`/var/log/flb-storage`) | Tệp SQLite lưu vị trí đọc từng nguồn và thư mục đệm khối đĩa |
| `loki-data` | `loki` (`/loki`) | Thư mục chỉ mục TSDB, các chunk nén và nhật ký ghi trước WAL |
| `alloy-state` | `alloy` (`/var/lib/alloy/data`) | Tệp lưu dấu vị trí đã đọc của bộ thu thập Alloy |
| `grafana-data` | `grafana` (`/var/lib/grafana`) | Cơ sở dữ liệu nội bộ lưu trạng thái cảnh báo và phiên hiển thị |
| `webhook-data` | `alert-webhook` (`/data`) | Tệp JSON Lines ghi lịch sử các cảnh báo `firing` và `resolved` |

## 4.2. Thiết kế tầng sinh log và lược đồ dữ liệu JSON Schema

Tầng phát sinh log gồm cụm ba container Nginx và dịch vụ backend `order-service` phối hợp với ứng dụng web xây dựng bằng React 19 và Vite. Tại lớp biên, `nginx-gateway` đóng vai trò reverse proxy tiếp nhận toàn bộ lưu lượng HTTP, tự sinh mã tương quan ngẫu nhiên `$request_id` hoặc giữ nguyên giá trị header `X-Request-ID` từ client nếu có, phân tải round-robin xuống nhóm web tĩnh `web_pool` (`nginx-web-1`, `nginx-web-2` cho nhóm đường dẫn `/web/*`) hoặc chuyển tiếp tới dịch vụ `order-service` (`/api/products`, `/api/orders`), đồng thời gắn trả lại `X-Request-ID` trong header phản hồi.

Để loại bỏ rủi ro vỡ cú pháp JSON khi một yêu cầu không đi qua upstream (khiến biến `$upstream_response_time` nhận giá trị `"-"` hoặc rỗng) hoặc khi Nginx tự thử lại qua nhiều nút (sinh chuỗi phân cách dấu phẩy), cấu hình `nginx-gateway` tắt cơ chế tự động thử lại nhiều upstream và áp dụng ánh xạ trích số thực hợp lệ đầu tiên, mặc định `0.000` nếu không có giá trị số. Các endpoint kiểm thử định tuyến và hành vi sinh log tương ứng được đặc tả ở Bảng 4.3.

*Bảng 4.3. Danh mục endpoint định tuyến và hành vi sinh log tại tầng Nginx và Backend*

| Endpoint HTTP qua `nginx-gateway` | Đích xử lý | Mã HTTP | Phân loại & cấp độ log | Hành vi kiểm chứng mục tiêu |
| ------------------------------ | ----------------- | ------- | ----------------------- | ---------------------------------------------------------- |
| `/health`, `/web/assets/*` | Gateway / Web Pool | `200` | Tắt ghi access log | Tránh làm nhiễu số đếm khi hệ thống chạy kiểm tra sức khỏe |
| `GET /web/`, `/web/products` | `web_pool` | `200` | `2xx` / `INFO` | Xác nhận cân bằng tải round-robin giữa `web-1` và `web-2` |
| `GET /web/not-found` | `web_pool` | `404` | `4xx` / `WARN` | Sinh lỗi thiếu tài nguyên ngay tại tầng web tĩnh |
| `POST /api/orders` | `order-service` | `201` | `2xx` / `DEBUG` & `INFO` | Ghi log chi tiết đơn kèm email, SĐT, số thẻ và token mẫu |
| `GET /api/orders/ok` | `order-service` | `200` | `2xx` / `INFO` | Ghi chính xác 1 bản ghi ở mỗi tầng phục vụ kiểm đếm bù đĩa |
| `GET /api/orders/bad-request`, `/unauthorized`, `/rate-limit` | `order-service` | `400`, `401`, `429` | `4xx` / `WARN` | Tạo nhóm lỗi phía client; endpoint `401` kèm chuỗi token mẫu |
| `GET /api/orders/slow` | `order-service` | `200` | `2xx` / `WARN` (app) | Giữ phản hồi ~0,8 giây kiểm chứng lọc yêu cầu xử lý chậm |
| `GET /api/orders/critical` | `order-service` | `500` | `5xx` / `CRITICAL` | Ghi nhận sự cố mất kết nối cơ sở dữ liệu xuyên hai tầng |
| `GET /api/orders/crash`, `/timeout` | `order-service` | `500`, `503` | `5xx` / `ERROR` | Ghi lỗi kèm log Python traceback ~10 dòng và dữ liệu thẻ |
| `GET /api/bad-gateway` | Upstream không phản hồi | `502` | `5xx` / `ERROR` | Phát sinh lỗi `502 Bad Gateway` tại tầng reverse proxy |

Ứng dụng web đi kèm cung cấp hai màn hình chính tại `/web/` và `/web/ops` để thực hiện các thao tác đặt hàng nghiệp vụ và theo dõi trực tiếp hoạt động thu thập log. Màn hình cửa hàng trực tuyến NovaTech tại `/web/` (Hình 4.2) cho phép duyệt danh mục sản phẩm, tra cứu đơn hàng, kiểm tra endpoint xử lý chậm tại kho đối tác và tạo đơn hàng phát sinh dữ liệu nhạy cảm cần ẩn trên pipeline.

![Hình 4.2. Giao diện cửa hàng trực tuyến xử lý đặt hàng và phát sinh log nghiệp vụ tại đường dẫn /web/](images/hinh-4-2-giao-dien-storefront.png)

Bên cạnh luồng mua hàng, màn hình điều hành và quan sát tại `/web/ops` (Hình 4.3) hiển thị nút web đang phục vụ (`nginx-web-1` và `nginx-web-2`), trạng thái `order-service`, bộ đếm sự kiện từ `alert-webhook`, các nút kích hoạt đợt lưu lượng hỗn hợp hoặc đột biến lỗi `5xx` và bảng truy vết từng yêu cầu kèm nút sao chép mã `X-Request-ID` cùng câu lệnh `KQL`/`LogQL` tương ứng.

![Hình 4.3. Giao diện điều hành kiểm tra cân bằng tải, cảnh báo Webhook và truy vết X-Request-ID tại đường dẫn /web/ops](images/hinh-4-3-giao-dien-ops-console.png)

Nhật ký đổ ra `shared-logs` tuân theo đúng ba định dạng nguồn, không trộn nhật ký lỗi thô của Nginx để giữ đồng nhất cấu trúc. Định dạng truy cập Nginx JSON và định dạng JSON của `order-service` đều đi kèm tệp JSON Schema kiểm định tự động kiểu dữ liệu, tập giá trị liệt kê và trường bắt buộc, như tóm tắt trong Bảng 4.4.

*Bảng 4.4. Đặc tả cấu trúc ba định dạng log nguồn trong hệ thống*

| Loại log (`log_type`) | Đường dẫn lưu trữ trong volume chia sẻ | Cấu trúc dữ liệu | Nhóm trường cốt lõi theo JSON Schema |
| ---------------------- | --------------------------------------------------- | -------------------- | ------------------------------------------------------------------------------------ |
| `nginx_access` | `nginx/<tên-nút>.access.json.log` | Bản ghi JSON có cấu trúc | `timestamp`, `app`, `service`, `instance`, `role`, `level`, `status`, `status_class`, `method`, `uri`, `request_id`, `remote_addr`, `upstream_addr`, `request_time`, `upstream_response_time`, `body_bytes_sent`, `http_user_agent` |
| `app_json` | `app/order-service.app.json.log` | Bản ghi JSON có cấu trúc | `timestamp`, `app`, `service`, `instance`, `level`, `status_class` (`"na"`), `request_id`, `event`, `duration_ms`, `message`, `context` |
| `app_multiline` | `app/order-service.multiline.log` | Văn bản traceback | Dòng mở đầu khớp mẫu thời gian, cấp độ và thẻ `[service=...]` `[instance=...]` `[request_id=...]`, theo sau là các dòng Python traceback |

## 4.3. Triển khai log pipeline EFK và Grafana Loki

Trên cả hai pipeline thu thập, ba cơ chế xử lý trọng tâm gồm gộp log multiline, ẩn dữ liệu nhạy cảm trước khi lưu trữ và kích hoạt cảnh báo lỗi `5xx` qua Webhook được thiết kế đối xứng về chức năng như minh họa ở Hình 4.4.

![Hình 4.4. Lưu đồ ba cơ chế xử lý gộp log multiline, ẩn PII trên pipeline và cảnh báo Webhook 5xx](images/hinh-4-4-xu-ly-multiline-pii-alert.png)

Ở ngăn xếp EFK, Fluent Bit 3.2 đọc liên tục ba luồng log từ đầu tệp nguồn, duy trì cơ sở dữ liệu SQLite đánh dấu vị trí đọc độc lập cho từng luồng và bật cơ chế đệm hệ thống tệp (`filesystem`) theo chu kỳ flush `1` giây (trần giãn cách thử lại tối đa `10` giây để phục hồi nhanh ngay khi kho lưu trữ hoạt động lại). Luồng stack trace ứng dụng qua bộ gộp multiline với thời gian chờ flush `2` giây rồi chuyển cả ba luồng qua tập lệnh Lua `pii_mask.lua`. Tập lệnh này duyệt đệ quy qua mọi khóa chuỗi và đối tượng lồng nhau (bao gồm `context`) để che sạch dữ liệu nhạy cảm mà không làm hỏng cú pháp JSON trước khi đẩy sang Elasticsearch ở chế độ thử lại liên tục kèm băm nội dung (`Generate_ID`) chống trùng lặp bản ghi.

Để tránh sai lệch kiểu ánh xạ động khi document đầu tiên tới trước lúc cấu hình sẵn sàng, tác vụ `es-init` tự động nạp hai mẫu chỉ mục `nginx-logs-*` và `app-logs-*` ngay khi Elasticsearch đạt trạng thái hoạt động, rồi mới cho phép bộ thu thập kết nối vào. Nhờ vậy, các trường định danh giữ đúng kiểu `keyword` và các trường đo độ trễ mang kiểu `float`, đồng thời mẫu ứng dụng bật tùy chọn bỏ qua lỗi ép kiểu để vẫn lưu an toàn các document có trường số thanh toán đã bị bộ lọc chuyển sang `"[REDACTED_CARD]"`. Ở lớp hiển thị, Kibana nạp tự động ba `Data View`, năm bộ lọc `Saved Search` và một bảng điều khiển Lens bảy biểu đồ.

Ở ngăn xếp Grafana Loki, Grafana Alloy triển khai hai nhánh riêng cho luồng JSON và luồng log multiline. Tuân thủ nguyên tắc phân tích cấu trúc trước và che dữ liệu sau trên Hình 4.4, nhánh JSON tách khóa, gắn mốc thời gian và trích xuất nhãn trước khi thực hiện chuỗi bước thay thế biểu thức, bảo đảm dữ liệu nhạy cảm không làm mất nhãn định tuyến. Để kiểm soát độ phân tán nhãn (`NFR-05`), Loki tắt tính năng tự thêm nhãn dịch vụ của bản Loki 3 và Alloy lược bỏ nhãn tên tệp mặc định, khóa cứng đúng 6 nhãn tĩnh (`app`, `log_type`, `service`, `instance`, `level`, `status_class`), giới hạn toàn cụm tối đa `22` luồng (`15` luồng Nginx, `5` luồng ứng dụng JSON và `2` luồng multiline).

Do hai bộ thu thập dùng hai bộ máy biểu thức khác nhau (LuaJIT dùng Lua Pattern không hỗ trợ ranh giới từ `\b`, ký tự số `\d` hay lượng từ lặp, còn Grafana Alloy dùng Go RE2 không hỗ trợ lookaround), bộ quy tắc ẩn dữ liệu phải biên soạn riêng nhưng cho cùng kết quả chuẩn hóa như trình bày trong Bảng 4.5.

*Bảng 4.5. Đối chiếu quy tắc ẩn dữ liệu nhạy cảm giữa Fluent Bit và Grafana Alloy*

| Loại dữ liệu nhạy cảm | Chuỗi thay thế chuẩn | Cơ chế trên Fluent Bit (Lua Pattern) | Cơ chế trên Grafana Alloy (Go RE2) |
| ------------------------ | ----------------------- | ----------------------------------------------------- | ---------------------------------------------------------- |
| Mã xác thực `Bearer`/JWT | `Bearer [REDACTED_TOKEN]` | Khớp tiền tố `Bearer` theo sau bởi chuỗi ký tự token liên tục | Bắt nhóm chuỗi xác thực ngay sau tiền tố `Bearer` và thay thế |
| Địa chỉ thư điện tử | `[REDACTED_EMAIL]` | Khớp mẫu phần tên, ký tự `@`, tên miền và đuôi tên miền | Bắt nhóm cấu trúc địa chỉ email có tên miền tối thiểu hai chữ cái |
| Số thẻ thanh toán 16 số | `[REDACTED_CARD]` | Biên không phải chữ số bao quanh bốn nhóm `4` chữ số (dấu `-` hoặc cách) | Biên không phải chữ số hai đầu nhóm `16` số, chạy hai lượt liên tiếp |
| Số điện thoại Việt Nam | `[REDACTED_PHONE]` | Đầu số `+84` hoặc `03/05/07/08/09` theo đủ định dạng `10` chữ số | Bắt nhóm số điện thoại di động hợp lệ giữa hai ký tự biên, chạy hai lượt |
| Giá trị số JSON trần 16 số | `"[REDACTED_CARD]"` | Kiểm tra giá trị số nguyên miền `16` chữ số trong hàm duyệt đệ quy | Khớp giá trị số trần theo sau dấu `:` để bọc nháy kép giữ JSON hợp lệ |

Lưu trữ phía Loki cấu hình lược đồ `TSDB v13` trên hệ thống tệp cục bộ với ngưỡng băng thông nạp `32 MB/s` (đủ rộng cho đợt tải 20.000 dòng không bị từ chối `429`) và mở giao diện HTTP flush chunk chủ động ra đĩa phục vụ đo dung lượng. Grafana 11.6 bật quyền xem ẩn danh chỉ đọc cho các bảng điều khiển đồng thời giữ xác thực quản trị khi chỉnh sửa, nạp sẵn hai bảng điều khiển giám sát cùng quy tắc cảnh báo lỗi `5xx` trên cổng Nginx. Quy tắc này đánh giá câu lệnh LogQL đếm tổng yêu cầu `5xx` trong `1` phút theo chu kỳ `10` giây; nếu vượt ngưỡng `10` lỗi liên tục trong `20` giây, trạng thái chuyển sang `Firing` và đẩy bản tin JSON qua Webhook về dịch vụ `alert-webhook`.

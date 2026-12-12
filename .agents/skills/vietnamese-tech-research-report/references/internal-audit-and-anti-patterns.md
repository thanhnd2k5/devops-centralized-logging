# Danh sách kiểm toán nội bộ và lằn ranh đỏ khi hoàn thiện báo cáo

Tài liệu này dùng cho Pha 5: chuẩn hóa cách viết câu chữ khách quan (khi dùng độc lập không kèm `vietnamese-tech-report-writing`) và thực hiện vòng tự phản biện nội bộ ở vai người chấm trước khi bàn giao.

## 1. Nguyên tắc viết giữ thế chủ động và không tự bới móc điểm yếu

Nếu môi trường đã cài sẵn `vietnamese-tech-report-writing`, đọc và áp dụng đầy đủ tài liệu của kỹ năng đó. Khi dùng độc lập, tuân thủ 5 quy tắc cốt lõi sau:

1. **Văn xuôi kỹ thuật khách quan:** Không dùng đại từ cá nhân (*tôi, chúng tôi, em, mình*). Dùng văn xuôi liền mạch, tránh lạm dụng chuỗi gạch đầu dòng `- **Tiêu đề in đậm:** ...`, không dùng gạch ngang dài `—` chêm giữa câu, bỏ cấu trúc *"không chỉ... mà còn..."*, khử lỗi dịch máy (*"một cách"*, *"việc..."* thừa đầu câu, *"được ... bởi"*).
2. **Định lượng bằng bằng chứng thật:** Không tự thêm tỷ lệ % ước đoán hoặc khẳng định tuyệt đối (*"an toàn tuyệt đối"*, *"tối ưu hoàn toàn"*). Mọi nhận định hiệu năng hoặc bảo mật phải gắn với con số đo thật hoặc mô tả cơ chế cụ thể.
3. **Chú thích chuẩn Pandoc/Word:** Tên bảng đặt **phía trên** bảng (`*Bảng X.Y. ...*`); tên hình đặt **phía dưới** hình (khi dùng Pandoc để alt text `![Hình X.Y. ...](...)` tự sinh caption); mọi bảng và hình đều phải được gọi tên trực tiếp trong đoạn văn liền kề.
4. **Không tự khai điểm yếu (thay bằng Phạm vi + Đánh đổi + Hướng phát triển):**
   - Tuyệt đối không viết mục hoặc đoạn kiểu *"Hạn chế còn tồn tại"*, *"Những thiếu sót của hệ thống"* rồi tự liệt kê những tính năng ngoài đề bài (như chưa có xác thực đa yếu tố, chưa triển khai Kubernetes, giao diện đơn giản) hoặc kể lại nhật ký các lỗi từng gặp lúc lập trình.
   - Thay vào đó: **(a)** khoanh rõ **Phạm vi triển khai** ngay ở phần mở đầu (những phần ngoài phạm vi là lựa chọn có chủ đích); **(b)** trình bày nhược điểm cố hữu của công nghệ đã chọn như một **Đánh đổi kiến trúc (*Trade-off*)** có tính toán; **(c)** chuyển các phần mở rộng sang mục **Hướng phát triển tiếp theo**.
5. **Khép vòng nhân quả đầu–cuối:** Mục tiêu đặt ra ở chương đầu phải được chỉ rõ đã giải quyết bằng cơ chế nào ở chương thiết kế/cài đặt và chứng minh bằng kết quả nào ở chương thực nghiệm (nên chốt bằng một bảng đối chiếu *Mục tiêu ↔ Cơ chế ↔ Bằng chứng thực nghiệm*).

## 2. Vòng phản biện nội bộ (đóng vai giảng viên / hội đồng)

Trước khi chốt bản cuối, tự rà toàn bộ báo cáo theo 4 câu hỏi phản biện dưới đây:

1. **Câu hỏi "Tại sao chọn giải pháp/công nghệ này?"**
   - Đã có đối chiếu với phương án thay thế và lý giải đánh đổi dựa trên ràng buộc bài toán chưa, hay chỉ liệt kê tên công nghệ như từ điển?
2. **Câu hỏi "Số liệu này có chứng thực được không?"**
   - Có con số nào không tìm thấy công cụ đo, tham số đầu vào, điều kiện phần cứng/lab hoặc tệp log/ảnh minh chứng đứng sau không?
   - Trong bảng khảo sát giải pháp/nghiên cứu, có ô nào suy diễn *"không hỗ trợ"* khi tài liệu gốc thực ra không công bố không?
3. **Câu hỏi "Mục lục và văn phong có dấu hiệu lạm dụng AI không?"**
   - Có tiểu mục nào chỉ dài vài dòng không? Có tiêu đề dạng câu hỏi (*"Tại sao...?"*, *"X là gì?"*) hoặc viết hoa `Title Case` không?
   - Có đoạn kết chương rập khuôn *"Mặc dù đạt nhiều kết quả... vẫn còn thách thức..."* hoặc tự bới khuyết điểm vô cớ không?
4. **Câu hỏi "Đầu và cuối bài có khớp nhau không?"**
   - Những tình huống gãy / mối đe dọa nêu ở phần mở đầu đã có phần phân tích cơ chế xử lý và ca kiểm thử chứng minh tương ứng chưa?
5. **Câu hỏi "Người ngoài đọc có hiểu mà không cần mở mã nguồn không?"**
   - Báo cáo có còn sót nhãn phân kỳ nội bộ, commit hash, tên script test phụ trợ, tên lớp nội bộ, biến kịch bản mẫu chưa giới thiệu hoặc khóa log thô của script đo không?
   - Phần Thiết kế đã tách bạch cấu hình mặc định (có thể tham số hóa) khỏi cổng ánh xạ và tên nút ví dụ của môi trường thực nghiệm chưa; phần Môi trường có tránh lộ thông số máy cá nhân hoặc dấu vết giả lập cục bộ khi đề bài không yêu cầu chưa; bảng Công cụ thực nghiệm đã lọc bỏ công cụ làm báo cáo (trình duyệt chụp ảnh màn hình, `Pandoc`) và thay nhãn hiển thị (`Light Mode 1440×900`) bằng đúng phiên bản phần mềm thật chưa?
   - Phần Đặt vấn đề, văn xuôi giải thích cơ chế và các sơ đồ kiến trúc/luồng (trừ ERD và biểu đồ số liệu) đã giữ ở mức khái niệm, thoáng chữ, không rải dày đặc cờ cấu hình, từ khóa SQL hay tên biến nội bộ và không bị sai chiều đường nối chưa?

## 3. Lằn ranh đỏ về đầu ra (nghiêm cấm rò vào báo cáo)

Khi phát hiện vấn đề trong bước phản biện ở Mục 2:
- **Nếu tự sửa được trực tiếp từ nguồn/dữ liệu đã có** (gộp tiểu mục vụn, đổi tiêu đề câu hỏi thành danh ngữ, sửa văn phong, chỉnh lại ô suy diễn thành *"Không công bố"*): sửa thẳng vào bản thảo báo cáo.
- **Nếu thiếu bằng chứng thực tế hoặc cần người dùng bổ sung** (ví dụ: thiếu ảnh chụp dashboard công cụ, thiếu bản log gốc, cần chạy lại đo kiểm trên môi trường sạch): **báo riêng cho người dùng ngay trong khung chat** kèm gợi ý cách lấy bằng chứng hoặc câu trả lời vấn đáp dự phòng.
- **NGHIÊM CẤM:** Không được chèn ghi chú bình luận của AI, lời tự đánh giá *"bài viết còn hạn chế ở..."*, danh sách câu hỏi phản biện thử, hay nhật ký rà soát lỗi vào bất kỳ tệp báo cáo nào.

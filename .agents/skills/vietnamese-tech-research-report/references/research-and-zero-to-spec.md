# Hướng dẫn phân tích từ trang trắng và research có dẫn hướng

Tài liệu này dùng cho Pha 1 và Pha 2: biến một đề bài chỉ có tên gọi hoặc mô tả ngắn (không có tài liệu mẫu hay mã nguồn sẵn) thành một bộ tham chiếu kỹ thuật chặt chẽ trước khi thực thi hoặc viết báo cáo.

## 1. Bóc đề tài từ con số 0 theo 4 trục

Khi chưa có tài liệu tham chiếu, không tìm kiếm lan man và không vội chọn thư viện. Bóc đề tài qua 4 câu hỏi sau để lộ ra chiều sâu bài toán:

1. **Đối tượng và biên hệ thống:** Thành phần nào tương tác với hệ thống? Cái gì nằm *trong* phạm vi xử lý và cái gì cố tình đặt *ngoài* phạm vi?
2. **Các tình huống gãy, tranh chấp hoặc mối đe dọa (quan trọng nhất):**
   - *Với Hệ thống / Phần mềm:* Chuyện gì xảy ra khi mất mạng giữa chừng, gửi trùng thông điệp, hai người dùng sửa hoặc giữ cùng một tài nguyên song song, tiến trình sập trước khi xác nhận, hoặc dữ liệu đồng bộ bị trễ?
   - *Với An toàn thông tin (ATTT):* Bề mặt tấn công nằm ở đâu? Kẻ tấn công ở vị trí nào (ẩn danh, đã xác thực, đứng giữa đường truyền, nội bộ)? Nếu vượt qua lớp kiểm soát A thì lớp B chặn thế nào, dấu vết nằm ở log nào?
   - *Với Nghiên cứu / AI–ML:* Rủi ro lệch phân phối dữ liệu, rò rỉ dữ liệu giữa tập huấn luyện và tập kiểm thử (*data leakage*), độ trễ suy luận hay mất cân bằng nhãn nằm ở đâu?
3. **Môi trường và điều kiện thực nghiệm khả thi:** Chạy cục bộ bằng Docker/máy ảo, mạng lab giả lập, hay tập dữ liệu chuẩn công khai nào?
4. **Thước đo kiểm chứng:** Tiêu chí định lượng nào chứng minh bài làm đạt yêu cầu (tỷ lệ lỗi, độ trễ, bất biến dữ liệu, tỷ lệ phát hiện, mã phản hồi HTTP, dấu vết log)?

## 2. Xử lý "Điểm mở" — Dừng hỏi, cấm tự đoán

Bất kỳ chi tiết nghiệp vụ hoặc kỹ thuật nào đề bài gốc im lặng đều phải tách riêng thành một mục **Điểm mở cần chốt** thay vì để AI tự chọn ngầm rồi viết tiếp.

**Cách trình bày Điểm mở cho người dùng chốt:**
- Nêu rõ câu hỏi cần quyết định (ví dụ: *Kênh bán hàng có cho phép đặt món khi mất kết nối tới kho trung tâm không?* hoặc *Mô hình lab tấn công đặt máy chủ đích sau WAF hay kiểm thử trực tiếp trên ứng dụng?*).
- Đưa 2–3 phương án khả dĩ kèm **hệ quả kỹ thuật** của từng phương án (độ phức tạp cài đặt, rủi ro, cách kiểm chứng).
- Ghi lại phương án đã chốt thành quy tắc cứng để toàn bộ phần sau bám theo.

## 3. Research dẫn hướng theo tiêu chí (Criteria-Driven Research)

Thay vì tìm kiếm chung chung kiểu *"X là gì?"*, mang chính các **tình huống gãy** ở Mục 1 làm cột cho một **ma trận khảo sát**.

### Quy tắc tìm và đọc nguồn thật
1. **Ưu tiên nguồn sơ cấp:** tài liệu kỹ thuật chính thức của sản phẩm/framework, chuẩn RFC, OWASP, MITRE ATT&CK, NIST, NVD/CVE, hoặc bài báo gốc có số liệu thực nghiệm; hạn chế trích lại blog tổng hợp thứ cấp không rõ tác giả.
2. **Đọc trực tiếp trước khi trích dẫn:** Chỉ đưa vào danh mục tài liệu tham khảo những nguồn đã mở đọc thực tế. Ghi rõ tên tổ chức/tác giả, tiêu đề, đường dẫn gốc và ngày truy cập; tuyệt đối không tự ghép tên bài báo, số trang, năm xuất bản hay URL theo trí nhớ.
3. **Luật "Không thấy thì ghi Không công bố":**
   - Khi đối chiếu các giải pháp thương mại hoặc nghiên cứu liên quan, nếu tài liệu công khai của một giải pháp không nhắc tới cơ chế cần tìm, **ghi thẳng "Không nêu trong tài liệu công khai" hoặc "Không công bố"**.
   - Tuyệt đối không tự suy luận *"Không hỗ trợ"* khi thiếu bằng chứng xác nhận từ tài liệu hãng.

### Mẫu ma trận đối chiếu rút ra khoảng trống (Gap)

| Đối tượng khảo sát / Nghiên cứu | Nguồn | Tiêu chí 1 (tình huống gãy A) | Tiêu chí 2 (tình huống gãy B) | Khoảng trống còn hở |
| --- | --- | --- | --- | --- |
| Giải pháp / Nghiên cứu 1 | `[1]` | Cơ chế đã nêu rõ trong tài liệu | Không nêu trong tài liệu công khai | Chưa giải quyết đồng thời A và B |
| Giải pháp / Nghiên cứu 2 | `[2]` | Chỉ áp dụng trong mạng cục bộ | Có cơ chế X kèm điều kiện Y | Phụ thuộc điều kiện Y |

Từ cột cuối cùng mới suy ra **Mục tiêu đề tài** một cách tự nhiên: bài làm tồn tại để lấp đúng khoảng trống nào, trên phạm vi giả định nào.

## 4. Khóa "Bản tự đặc tả" (Master Spec) trước khi làm hoặc viết

Khi đề bài ban đầu chưa có đặc tả chi tiết, tổng hợp Pha 1 và Pha 2 thành một tài liệu neo ngắn gọn (hoặc một phần chốt rõ trong bản kế hoạch) gồm ba thứ:

1. **Danh sách quy tắc hoặc yêu cầu đánh mã số** (`BR-01`, `FR-01`, `SEC-01`, `EXP-01`...) — ngắn gọn, mỗi mã một hành vi kiểm chứng được, không viết khẩu hiệu chung chung kiểu *"hệ thống bảo mật cao"*.
2. **Bảng kịch bản kiểm chứng mục tiêu (`S01..Sn`)**: mỗi dòng gồm *Mã kịch bản → Tình huống/Tác nhân gây lỗi → Đầu vào/Thao tác → Kết quả bắt buộc quan sát được*.
3. **Kiểm tra mâu thuẫn nội bộ:** rà lại xem có hai quy tắc nào triệt tiêu lẫn nhau không, và mọi kịch bản `S01..Sn` có chạy đo được bằng công cụ thật trong môi trường sẵn có không.

# Hướng dẫn thiết kế dàn ý và tiêu đề chuẩn báo cáo Word

Tài liệu này dùng cho Pha 3: dựng `OUTLINE.md` mạch lạc, cân đối tỷ trọng, tránh triệt để các dấu hiệu chia mục vụn và đặt tiêu đề kiểu blog thường thấy ở văn bản do AI tự sinh.

## 1. Đối chiếu mẫu (nếu có) hoặc chọn nhánh phù hợp

- **Trường hợp có đề cương / mẫu báo cáo của giảng viên:** Lập bảng rà soát 1–1 từng mục trong mẫu (`Bắt buộc` / `Tùy chọn` ↔ `Tư liệu đang có` ↔ `Cần bổ sung gì`). Không bỏ sót mục bắt buộc, nhưng cũng không tự đẻ thêm tiểu mục rườm rà ngoài yêu cầu.
- **Trường hợp không có mẫu sẵn:** Chọn một trong 3 khung chuẩn theo bản chất đề tài (tùy biến tên chương theo ngôn ngữ chuyên ngành, tương thích linh hoạt với chuẩn `PHẦN I–IV` hoặc `CHƯƠNG 1–4`):

### Nhánh A — Xây dựng hệ thống / Phát triển phần mềm
1. **Tổng quan và khảo sát yêu cầu:** Bối cảnh bài toán và các điểm nghẽn thực tế, đối chiếu giải pháp hiện có (ma trận + nguồn), yêu cầu chức năng/phi chức năng, phạm vi và mục tiêu.
2. **Phân tích và thiết kế:** Kiến trúc tổng quan (`HLD`), tác nhân và danh sách chức năng trọng tâm, đặc tả các luồng xử lý cốt lõi (kèm sơ đồ hoạt động/tuần tự), thiết kế dữ liệu hoặc lược đồ CSDL.
3. **Xây dựng và triển khai:** Ngăn xếp công nghệ kèm **bảng đối chiếu lựa chọn & đánh đổi**, cơ chế cài đặt trọng tâm trong mã nguồn, mô tả giao diện vận hành kèm ảnh chụp thật.
4. **Kiểm thử và đánh giá:** Kịch bản kiểm thử tiêu biểu, công cụ và môi trường đo, bảng kết quả chức năng và hiệu năng có chứng thực, bảng đối chiếu kết quả với mục tiêu Chương 1 và hướng phát triển.

### Nhánh B — An toàn thông tin (ATTT) / Lab tấn công–phòng thủ
1. **Tổng quan và mô hình bài toán an ninh:** Bối cảnh kỹ thuật, tài sản cần bảo vệ, giả định mô hình mối đe dọa (*Threat Model*) và phạm vi môi trường thử nghiệm.
2. **Cơ sở kỹ thuật và phân tích bề mặt tấn công:** Bản chất giao thức, chuẩn đối chiếu (`OWASP`, `MITRE ATT&CK`, `NIST`, `CVE`, `CWE`), cơ chế lỗ hổng hoặc cơ chế phòng thủ áp dụng.
3. **Thiết lập môi trường và triển khai thực nghiệm:** Kiến trúc mạng lab (kèm sơ đồ topology và bảng thông số máy/dịch vụ), quy trình khai thác PoC hoặc cấu hình luật phát hiện/ngăn chặn kèm tham số và log thực tế.
4. **Đánh giá mức độ ảnh hưởng và kết quả khắc phục:** Đo lường/đối chiếu trạng thái trước và sau khi vá/tăng cường cấu hình, bảng tổng hợp kiểm chứng và khuyến nghị mở rộng.

### Nhánh C — Nghiên cứu / Thực nghiệm thuật toán & AI–ML
1. **Đặt vấn đề và tổng quan nghiên cứu:** Bài toán cần giải quyết, câu hỏi nghiên cứu, tổng hợp và đối chiếu các công trình liên quan (*Related Work*) theo ma trận tiêu chí để chỉ ra khoảng trống.
2. **Cơ sở lý thuyết và phương pháp đề xuất:** Mô hình toán/kiến trúc giải pháp, quy trình tiền xử lý dữ liệu và lý do chọn phương pháp/đặc trưng.
3. **Thiết lập thực nghiệm:** Đặc tả tập dữ liệu thật, phương pháp chia tập tránh rò rỉ dữ liệu, mô hình đối chứng (*Baseline*), chỉ số đánh giá và cấu hình phần cứng chạy thử.
4. **Kết quả thực nghiệm và thảo luận:** Bảng so sánh định lượng với Baseline, phân tích tình huống sai số theo số liệu đo được, kết luận theo mục tiêu nghiên cứu và hướng phát triển.

## 2. Năm luật chống "Mục lục kiểu AI"

Trước khi cho phép viết nội dung từng chương, kiểm tra toàn bộ cây đề mục theo 5 luật sau:

1. **Giới hạn tối đa 3 cấp trong thân bài:** Chỉ dùng `Chương/Phần` → `Mục lớn` → `Tiểu mục` (ví dụ `2.1`, `2.1.1`). Không chia xuống cấp 4 (`2.1.1.1`), và với báo cáo 25–50 trang, tổng số đề mục xuất hiện ở Mục lục thường chỉ nên gọn trong khoảng **15–30 mục**.
2. **Luật ngưỡng dung lượng tối thiểu (No Micro-Headings):** Mỗi tiểu mục tách tiêu đề riêng phải có đủ nội dung kỹ thuật phía dưới (tối thiểu 1–2 đoạn văn hoàn chỉnh, khoảng **150 chữ trở lên**, hoặc có đoạn phân tích đi kèm bảng/sơ đồ). Ý nào chỉ dài 2–4 dòng **cấm tách tiêu đề riêng** — phải gộp vào đoạn văn của mục cha hoặc đưa thành một dòng trong bảng.
3. **Gom nhóm đối tượng đồng dạng, không liệt kê 1–1:**
   - Có 20 API, 30 ca kiểm thử hay 15 lỗ hổng nhỏ không tạo 20–30 tiểu mục lặp khuôn giống hệt nhau.
   - **Chỉ tách tiểu mục riêng cho luồng xử lý cốt lõi / phức tạp** (cần giải thích khóa, tranh chấp, phân nhánh bảo mật hoặc biểu đồ riêng). Toàn bộ danh mục tra cứu, CRUD đơn giản hay bảng tham số đồng dạng phải **gom gọn vào một bảng tổng hợp** kèm đoạn phân tích chung.
4. **Phân bổ tỷ trọng và Ngân sách Bảng/Hình ngay trên Outline:**
   - Gắn tỷ trọng ước lượng cho từng chương để tránh đầu voi đuôi chuột (ví dụ: Phần mở đầu & lý thuyết khoảng 15–20%, phần trọng tâm thiết kế/cài đặt hoặc thực nghiệm khoảng 50–60%, phần kiểm thử & đánh giá khoảng 20–30%).
   - Ghi sẵn bên cạnh mỗi mục lớn xem sẽ dùng **Bảng nào**, **Sơ đồ nào**, **Ảnh chụp nào** để thay thế cho việc đẻ thêm tiểu mục dài dòng.
5. **Luật đặt tên tiêu đề — Danh ngữ kỹ thuật, không câu hỏi:**
   - **Cấm tiêu đề dạng câu hỏi** (*"Tại sao cần chọn X?"*, *"Làm thế nào để chống Y?"*, *"Z là gì?"*). Đổi toàn bộ sang cụm danh từ kỹ thuật (*"Cơ sở lựa chọn X"*, *"Cơ chế phòng chống Y"*, *"Tổng quan kiến trúc Z"*).
   - **Cấm tiêu đề giật tít báo chí / hai vế (`:` hoặc `—`)** kiểu *"Từ thực trạng đến giải pháp: Hành trình tối ưu..."* và tránh động từ kiểu giáo trình/vlog (*"Tìm hiểu về..."*, *"Khám phá..."*).
   - **Viết hoa kiểu Sentence case:** Tiêu đề cấp chương/phần có thể viết hoa toàn bộ (`CHƯƠNG 1. ...`), nhưng từ cấp 2 trở xuống chỉ viết hoa chữ cái đầu câu, danh từ riêng và ký hiệu viết tắt; không đặt dấu chấm ở cuối tiêu đề.

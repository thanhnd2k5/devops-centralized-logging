# Hướng dẫn tổ chức dàn bài linh hoạt cho báo cáo CNTT và ATTT

Bộ công cụ xuất Word không khóa cứng số lượng chương hay tên đề mục. Khi bắt đầu một báo cáo mới, luôn ưu tiên bố cục theo đúng đề cương của môn học hoặc mẫu giảng viên cung cấp.

## 1. Quy ước ghép tệp và ngắt trang

- **Đặt tên theo thứ tự số:** Mọi tệp Markdown có tiền tố hai chữ số (`00-`, `01-`, `02-`...) trong thư mục `report/` sẽ được `build.ps1` / `build.sh` tự động ghép theo thứ tự bảng chữ cái:
  - `00-bia.md`: Trang bìa (`<!--PTIT_COVER_PAGE-->`), bảng phân công (nếu có), mục lục tự động (`<!--PTIT_TOC_PLACEHOLDER-->`) và các mục đầu báo cáo (danh mục từ viết tắt, lời mở đầu — bỏ qua nếu môn học không yêu cầu).
  - `01-*.md`, `02-*.md`, ...: Các chương/phần nội dung chính, đặt tên tệp tự do theo đề bài (ví dụ `01-co-so-ly-thuyet.md`, `02-mo-hinh-tan-cong.md`, `03-thuc-nghiem.md`...).
- **Tự ngắt trang:** `polish_docx.ps1` tự động ngắt trang mới trước các tiêu đề `#` bắt đầu bằng `CHƯƠNG <số>`, `PHẦN ...`, `LỜI MỞ ĐẦU`, `MỞ ĐẦU`, `LỜI CẢM ƠN`, `KẾT LUẬN`, `DANH MỤC ...`, `TÀI LIỆU THAM KHẢO`, `PHỤ LỤC`. Với các tiêu đề `#` đặt tên khác muốn sang trang mới, đặt `<!--PAGEBREAK-->` trên dòng riêng ngay phía trên tiêu đề đó.

## 2. Ba dàn bài tham khảo tùy chọn (khi môn học không có mẫu sẵn)

Chỉ dùng các khung gợi ý dưới đây làm điểm xuất phát khi đề bài không quy định sẵn cấu trúc chương; có thể thêm, bớt hoặc đổi tên chương cho sát thực tế.

### Mẫu A. Đồ án phát triển phần mềm / Phân tích thiết kế hệ thống
1. **Phần I / Chương 1 — Khảo sát và bài toán:** Hiện trạng, bài toán và điểm nghẽn kỹ thuật, đối chiếu giải pháp liên quan, phạm vi và mục tiêu đề tài.
2. **Phần II / Chương 2 — Phân tích và thiết kế:** Kiến trúc tổng quan (`HLD`), danh sách chức năng / Use Case, đặc tả luồng xử lý chính kèm Activity Diagram, thiết kế cơ sở dữ liệu và sơ đồ ERD.
3. **Phần III / Chương 3 — Xây dựng và triển khai:** Công nghệ lựa chọn, cấu trúc mô-đun hoặc API chính, giao diện vận hành thực tế kèm ảnh chụp.
4. **Phần IV / Chương 4 — Kiểm thử và đánh giá:** Kịch bản kiểm thử chức năng và phi chức năng (chịu lỗi, đồng thời, hiệu năng), công cụ, môi trường, bảng tổng hợp kết quả và kết luận.

### Mẫu B. Báo cáo thực hành Lab / Kiểm thử An toàn thông tin (ATTT)
1. **Chương 1 — Mục tiêu và mô hình thử nghiệm:** Phạm vi bài lab/đánh giá, giả định mô hình mối đe dọa (*Threat Model*) hoặc cấu trúc mạng lab kèm sơ đồ topology và bảng thông số máy/dịch vụ.
2. **Chương 2 — Cơ sở kỹ thuật và phân tích lỗ hổng / cơ chế bảo vệ:** Bản chất giao thức, lỗ hổng (`CVE`, `CWE`, `OWASP`) hoặc cơ chế mật mã/phòng thủ (`IDS/IPS`, tường lửa, xác thực) áp dụng trong bài.
3. **Chương 3 — Quy trình thực nghiệm:** Các bước cấu hình, kịch bản khai thác hoặc phòng thủ kèm tham số lệnh, dòng log kiểm chứng và ảnh chụp kết quả chạy thật.
4. **Chương 4 — Đánh giá và khuyến nghị khắc phục:** Mức độ ảnh hưởng (`CVSS` hoặc tiêu chí đo đạc), kết quả kiểm chứng sau vá/tăng cường cấu hình và kết luận.

### Mẫu C. Tiểu luận / Báo cáo khảo sát & nghiên cứu công nghệ
1. **Chương 1 — Đặt vấn đề:** Bối cảnh kỹ thuật, câu hỏi nghiên cứu và phạm vi khảo sát.
2. **Chương 2 — Cơ sở lý thuyết và công nghệ liên quan:** Khái niệm nền tảng, mô hình kiến trúc hoặc thuật toán cốt lõi.
3. **Chương 3 — Phân tích, so sánh hoặc thử nghiệm đối chứng:** Thiết kế kịch bản so sánh theo bộ tiêu chí định lượng, bảng đối chiếu kết quả và nhận xét kỹ thuật.
4. **Kết luận và tài liệu tham khảo:** Tổng kết phát hiện chính và danh mục tài liệu trích dẫn.

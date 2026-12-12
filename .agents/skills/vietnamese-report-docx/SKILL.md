---
name: vietnamese-report-docx
description: >-
  Guides end-to-end generation of Vietnamese IT and information security (ATTT)
  technical reports from Markdown chapters, crisp HTML/SVG PNG diagrams (no
  Mermaid), and Pandoc Word (.docx) post-processing. Use when scaffolding a
  `report/` directory, adapting an outline to a course or lecturer template,
  rendering UML/ERD/architecture PNG diagrams, or exporting clean A4 Times New
  Roman `.docx` reports without header/footer divider borders.
license: MIT
---

# Quy trình tạo báo cáo kỹ thuật và xuất Word chuẩn

Kỹ năng này hướng dẫn quy trình hoàn chỉnh để tạo báo cáo môn học, bài tập lớn, báo cáo thực hành lab hoặc khóa luận trong lĩnh vực Công nghệ thông tin (CNTT) và An toàn thông tin (ATTT): từ khởi tạo khung `report/`, dựng dàn bài linh hoạt theo yêu cầu từng giảng viên, vẽ sơ đồ HTML/SVG ra PNG đến đóng gói tệp Word (`.docx`) chuẩn học thuật Việt Nam.

Kết hợp kỹ năng này với `vietnamese-tech-report-writing`: `vietnamese-tech-report-writing` chuẩn hóa câu chữ và chống văn phong AI, còn `vietnamese-report-docx` phụ trách cấu trúc tệp, sinh sơ đồ và xuất `.docx`.

## 1. Nguyên tắc về cấu trúc báo cáo

- **Không áp đặt một khuôn chương cố định:** Mỗi môn học và từng giảng viên có yêu cầu bố cục khác nhau (có môn dùng `PHẦN I–IV`, có môn chia `CHƯƠNG 1–3`, có môn là báo cáo lab/pentest theo từng bài thực nghiệm).
- Luôn hỏi hoặc kiểm tra mẫu đề cương / yêu cầu giảng viên trước; nếu chưa có mẫu sẵn thì mới tham khảo các dàn bài gợi ý trong [Hướng dẫn tổ chức dàn bài linh hoạt](./references/report-structure.md) để đề xuất cấu trúc phù hợp nhất với đề tài.
- Quy ước kỹ thuật duy nhất để bộ build nhận diện là **đặt tiền tố hai chữ số ở tên tệp** (`00-bia.md`, `01-*.md`, `02-*.md`...); số lượng tệp và tên chương hoàn toàn tự do.

## 2. Quy trình 5 bước tạo báo cáo

### Bước 1: Khởi tạo thư mục `report/`
Chạy tập lệnh khởi tạo để sao chép khung tối giản từ [resources/report-template/](./resources/report-template/) và các tập lệnh từ [scripts/](./scripts/) vào dự án đích (không ghi đè chương `.md` hay `cover.json` đã có):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill-dir>/scripts/init_report.ps1" -TargetDir "<project>/report"
```

Khung khởi tạo chỉ gồm `00-bia.md`, một tệp mẫu `01-noi-dung.md` và `cover.json`. Từ đó tạo thêm hoặc đổi tên các tệp `01-*.md`, `02-*.md`... theo đúng dàn bài của môn học.

### Bước 2: Cấu hình trang bìa trong `cover.json`
Mở `report/cover.json` và điền thông tin thật (`school`, `faculty`, `docType`, `courseTitleLines`, `topicTitle`, `lecturer`, `courseCode`, `group`, `members`, `locationYear`). Không sửa trực tiếp chuỗi thông tin cá nhân vào mã nguồn PowerShell.
- Nếu làm bài cá nhân (không chia nhóm), đặt `"group": ""` để tự ẩn dòng nhóm trên trang bìa.
- Nếu chỉ dùng một logo, đặt `"facultyLogo": ""` để trang bìa tự căn giữa logo chính; nếu dùng mẫu bìa trơn không khung/logo, đặt `"showCoverBorder": false`, `"primaryLogo": ""`, `"facultyLogo": ""`.

### Bước 3: Chốt dàn bài và vẽ sơ đồ PNG (không dùng Mermaid)
- Chốt danh sách chương/mục theo đề bài hoặc giảng viên (tham khảo thêm các mẫu gợi ý trong [references/report-structure.md](./references/report-structure.md) nếu cần).
- Không nhúng khối mã `mermaid` vào tệp Markdown báo cáo. Thiết kế sơ đồ bằng HTML/SVG qua `scripts/render_diagrams.mjs` (hỗ trợ sẵn `activity_svg.mjs` cho biểu đồ hoạt động UML, `erd_svg.mjs` cho sơ đồ ERD, và `svg_helpers.mjs` với các hàm `drawActor`, `drawUseCase`, `drawPackage`, `drawFlowRect`, `drawDiamond`, `polyline`, `drawEdgeLabel` có lớp `.halo` để vẽ Use Case, lưu đồ, cây quyết định, sơ đồ mạng/kiến trúc) để xuất ảnh PNG `@2x` vào `report/images/`.
- **Giữ sơ đồ ở mức khái niệm, dễ đọc khi in A4:** Không nhồi tên hàm, cờ cấu hình, từ khóa SQL hay đoạn mô tả dài 3–4 dòng vào các sơ đồ đặt vấn đề, HLD, topology hay lưu đồ xử lý (chỉ ERD dùng tên bảng/cột và biểu đồ số liệu dùng tên đối tượng đo); với luồng nhiều tác nhân nên dùng Sequence/Swimlane và mở kiểm tra trực quan từng PNG sau khi render theo [references/diagram-and-word-rules.md](./references/diagram-and-word-rules.md).
- Nếu cần chụp ảnh giao diện hoặc minh chứng web tự động, dùng `scripts/capture_ui.mjs` kèm tệp cấu hình JSON riêng.

### Bước 4: Biên soạn các tệp Markdown theo quy chuẩn
Đọc [Quy chuẩn Markdown, sơ đồ và xuất Word](./references/diagram-and-word-rules.md) trước khi viết. Các điểm bắt buộc:
- Đặt chú thích bảng **phía trên** bảng (`*Bảng X.Y. Tên bảng*` ngay trước bảng).
- Đặt chú thích hình ngay trong alt text (`![Hình X.Y. Tên hình](images/ten-anh.png)`), không thêm dòng `*Hình X.Y.*` thứ hai bên dưới vì Pandoc tự sinh `ImageCaption` từ alt text.
- Dùng `<!--PTIT_COVER_PAGE-->`, `<!--PTIT_TOC_PLACEHOLDER-->`, `<!--PAGEBREAK-->` và `<!-- include: path/to/file.md -->` đúng vị trí.
- Không chèn đường kẻ ngang `---` giữa các mục trong nội dung (tránh Pandoc chuyển thành vạch ngang thừa trong Word).
- Rà soát toàn bộ câu chữ theo `vietnamese-tech-report-writing` (khách quan, không đại từ cá nhân, không gạch ngang dài `—`, không danh sách in đậm vụn, không dịch máy).

### Bước 5: Xuất file `.docx` và kiểm tra đầu ra
Chạy từ thư mục `report/` của dự án:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ".\build.ps1"
```

(Hoặc `bash ./build.sh` trên môi trường Git Bash / Linux có Docker và Pandoc.)

Kiểm tra nhanh tệp `report/build/bao-cao.docx` sau khi build:
1. Trang bìa hiển thị đúng thông tin trong `cover.json`, không sót placeholder mẫu và dòng địa danh–năm (`locationYear`) nằm gọn sát cạnh dưới khung bìa.
2. Mục lục đã cập nhật số trang; ngắt trang đúng đầu mỗi Chương/Phần lớn; không có trang trắng thừa ở cuối tài liệu.
3. **Header và Footer sạch:** không có đường kẻ ngang phân cách (`w:pBdr` hoặc `Shape`) ở đầu trang hay chân trang; phần nội dung chính chỉ đánh số trang gọn ở Footer.
4. Mọi chú thích bảng đều nằm **phía trên** và gắn liền với bảng tương ứng; bảng dùng kiểu `TableGrid` đen–trắng nền trơn (không tô màu nền header), không có hàng bảng bị cắt đôi qua trang; ảnh sơ đồ nền trắng thuần sắc nét (tránh các khung/hộp nền xám lồng nhau), chữ đủ lớn dễ đọc, thoáng khái niệm (không nhồi code hay mô tả dài), đường nối không cắt chữ hay sai chiều, và không bị cắt mép A4.

## 3. Yêu cầu môi trường build Word

- **Docker** với image `pandoc/core:3.8` (dùng trong `build.ps1` / `build.sh`).
- **PowerShell** (Windows) để chạy `scripts/polish_docx.ps1` hậu xử lý XML OpenXML.
- **Microsoft Word** (tùy chọn trên Windows): `scripts/update_toc_word.ps1` cập nhật số trang Mục lục tự động; nếu máy không cài Word Desktop, bước này tự bỏ qua mà file `.docx` vẫn mở bình thường.
- **Node.js (>= 18) + Chrome/Chromium/Edge**: chỉ cần khi chạy `scripts/render_diagrams.mjs` hoặc `scripts/capture_ui.mjs` để xuất ảnh PNG.

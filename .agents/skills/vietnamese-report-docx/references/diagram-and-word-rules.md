# Quy chuẩn Markdown, vẽ sơ đồ và xuất Word sạch

Tài liệu này liệt kê các quy tắc kỹ thuật khi soạn thảo `.md` và viết kịch bản dựng `.docx` để tránh các lỗi trình bày phổ biến của AI khi xuất Microsoft Word.

## 1. Quy ước đánh dấu trong Markdown

| Cú pháp / Quy ước | Cách dùng đúng | Lưu ý khi Pandoc xử lý |
| --- | --- | --- |
| `<!--PTIT_COVER_PAGE-->` | Đặt trên một dòng riêng ở đầu `00-bia.md` | `ptit-layout.lua` đổi thành marker để `polish_docx.ps1` chèn trang bìa từ `cover.json` |
| `<!--PTIT_TOC_PLACEHOLDER-->` | Đặt trên một dòng riêng ở vị trí muốn chèn Mục lục | `polish_docx.ps1` thay bằng trường `TOC \o "1-3"` của Word |
| `<!--PAGEBREAK-->` | Đặt trên một dòng riêng tại điểm cần sang trang | `fit-images.lua` đổi thành `<w:br w:type="page"/>` trong Word và ẩn khi xem trên GitHub |
| `<!-- include: generated/csdl.md -->` | Đặt trên một dòng riêng để nhúng tệp Markdown sinh tự động | `build.ps1` / `build.sh` gộp nội dung tệp đó trước khi gọi Pandoc |
| Chú thích bảng (**phía trên**) | Đặt `*Bảng X.Y. Tên bảng*` ở dòng ngay trước bảng Markdown (cách 1 dòng trống phía trên bảng nếu cần, không đặt thêm chữ khác chen giữa) | `ptit-layout.lua` gắn style `Table Caption`, `polish_docx.ps1` gắn `keepNext` để tiêu đề bảng luôn đi cùng bảng ở bên dưới |
| Chú thích hình (**phía dưới**) | Viết `![Hình X.Y. Tên hình](images/ten-anh.png)` đứng thành một đoạn riêng | Pandoc tự tạo đoạn `ImageCaption` nằm dưới ảnh từ phần alt text. Không viết thêm dòng `*Hình X.Y.*` thứ hai bên dưới ảnh |

## 2. Các lỗi trình bày Word cần chặn ngay từ đầu

### 2.1. Tuyệt đối không tạo gạch chia ở Header và Footer
Khi sinh `.docx` bằng code hoặc AI, mô hình rất hay tự thêm đường viền dưới cho Header (`<w:pBdr><w:bottom .../></w:pBdr>`) hoặc đường viền trên cho Footer (`<w:pBdr><w:top .../></w:pBdr>`), hoặc gắn viền vào style `Header`/`Footer` trong `styles.xml`. Người dùng Word thông thường bấm `Delete` trong Header/Footer không xóa được đường kẻ này.

**Quy chuẩn bắt buộc cho script xuất Word:**
- Header các trang nội dung dùng XML trống hoàn toàn (`<w:hdr><w:p><w:pPr><w:pStyle w:val="Header"/></w:pPr></w:p></w:hdr>`), không `w:pBdr`, không `Shape`/`Horizontal Line`.
- Footer chỉ chứa trường số trang (`PAGE`), căn giữa, không `w:pBdr` phía trên.
- Trong `styles.xml`, không gán `w:pBdr` cho style `Header` hoặc `Footer`.

### 2.2. Không dùng `---` làm đường chia mục trong Markdown
Trong Markdown chuẩn Pandoc, một dòng chỉ gồm `---` (ngăn cách đoạn văn) được chuyển thành đường kẻ ngang (`Horizontal Rule`) trong Word. Trong báo cáo kỹ thuật, **không đặt `---` giữa các phần hoặc chương**; dùng tiêu đề cấp mục và `<!--PAGEBREAK-->` (hoặc `pageBreakBefore` trên `Heading1`) để phân tách rõ ràng.

### 2.3. Bảng dùng `TableGrid` đen–trắng nền trơn, chống vỡ hàng và trôi tiêu đề
- Dùng style `TableGrid` (`Table Grid` mặc định của Word) với viền đơn đen `#000000`, nền trắng, hàng tiêu đề chữ đen in đậm — **không tự ý tô màu nền header (xanh, xám) hay kẻ sọc xen kẽ** trừ khi mẫu biểu quy định riêng.
- Mọi hàng bảng gắn `<w:cantSplit/>` để một hàng không bị xé đôi sang trang sau.
- Hàng tiêu đề đầu tiên (`ri = 0`) gắn `<w:tblHeader/>` (tự lặp lại khi bảng dài sang trang mới) và `<w:keepNext/>`.
- Chú thích bảng đặt **phía trên** bảng luôn giữ `<w:keepNext/>` để không bị kẹt đơn độc ở cuối trang trong khi bảng nhảy sang trang kế tiếp.
- Nếu cuối tài liệu kết thúc ngay bằng một bảng (trước `<w:sectPr>`), chèn một đoạn trống cỡ `1pt` (`line="20" lineRule="exact"`, `sz="2"`) để Word không tự sinh thêm một trang trắng thừa ở cuối báo cáo.

### 2.4. Tự co kích thước hình ảnh theo vùng in A4
- `fit-images.lua` tự đặt chiều cao tối đa `21cm` cho ảnh dọc (`height > 1.3 * width`).
- `polish_docx.ps1` giới hạn kích thước hiển thị ảnh inline trong vùng in A4 (chiều rộng tối đa `5544000 EMU` ≈ `15,4 cm`, chiều cao tối đa `7200000 EMU` ≈ `20,0 cm`) và gắn `keepNext` để hình luôn đi cùng dòng chú thích bên dưới.

## 3. Quy tắc vẽ sơ đồ bằng HTML/SVG thay cho Mermaid

- Không đặt khối ` ```mermaid ` trong các tệp chương báo cáo (Pandoc không tự render Mermaid ra ảnh khi build `.docx` ngoại tuyến, và khối Mermaid dễ vỡ bố cục khi dài).
- Định nghĩa sơ đồ trong `diagrams_spec.mjs` bằng HTML/SVG (hoặc dùng các bộ dựng trắng–đen có sẵn trong `scripts/`):
  - `buildActivityDiagram(...)` trong `scripts/activity_svg.mjs` cho biểu đồ hoạt động UML.
  - `buildErdDiagram(...)` trong `scripts/erd_svg.mjs` cho sơ đồ thực thể liên kết ERD.
  - `svg_helpers.mjs` (`buildSvgDiagram`, `drawActor`, `drawUseCase`, `drawPackage`, `drawFlowRect`, `drawDiamond`, `polyline`, `drawEdgeLabel`) cho sơ đồ Use Case, lưu đồ, cây quyết định, phân rã chức năng hoặc sơ đồ kiến trúc/mạng. Dùng sẵn lớp `.halo` (`paint-order: stroke; stroke: #FFFFFF`) trên chữ nhãn đè lên đường nối để giữ nét rõ mà không che đứt dây.
  - Với sơ đồ bố cục bằng HTML/CSS Grid hoặc Flex nhiều hộp phức tạp, có thể dựng khối bằng HTML/CSS rồi dùng `<script>` đo `getBoundingClientRect()` trước khi vẽ đường `<path>` SVG nối chính xác vào cạnh từng hộp, giúp tránh lệch mũi tên khi đổi nội dung chữ.
- Chạy `node report/scripts/render_diagrams.mjs` để Chromium kết xuất ra tệp `.png` độ phân giải `@2x` vào `report/images/`.
- Quy ước màu sơ đồ học thuật: **ưu tiên nền trắng thuần `#ffffff`, nét đen `#000000`, biểu diễn rõ khối dữ liệu (hình trụ cho CSDL) và phân tầng bằng khung viền đứt nét mảnh kèm nhãn `.halo` không nền xám**. Tuyệt đối tránh lạm dụng nhiều hộp hoặc khung nền xám lồng nhau (*"hộp xám trong hộp xám"*) khiến sơ đồ rối và khó đọc khi in đen trắng.
- **Mức trừu tượng nội dung (không nhồi code vào sơ đồ khái niệm):** Các sơ đồ đặt vấn đề, kiến trúc tổng quan (`HLD`), triển khai (`Topology`) và lưu đồ xử lý phải trình bày tên thành phần, vai trò và luồng tương tác bằng tiếng Việt rõ nghĩa; **không** đưa hàm SQL, cờ cấu hình (`YAML`, pragma, biến boolean), tên struct nội bộ, đường dẫn thư mục tạm hay danh sách dài mã trạng thái/tên hàm vào hộp hoặc nhãn đường nối (chỉ sơ đồ `ERD` mới ghi tên bảng/cột cùng `PK`/`FK`, còn biểu đồ số liệu dùng tên đối tượng đo).
- **Cô đọng chữ và bảo đảm cỡ chữ khi thu vào A4:** Mỗi khối chỉ nên có **1 tiêu đề + tối đa 1–2 dòng vai trò ngắn** (tránh nhồi đoạn văn 3–4 dòng biến sơ đồ thành bảng chữ); dùng cỡ chữ SVG tối thiểu `12px` cho nội dung trên khung rộng khoảng `1000–1100px` để khi co vừa bề rộng vùng in A4 (`15,4 cm`) chữ vẫn rõ nét, và dùng ký hiệu chuẩn (`→`, `≤`) thay cho ASCII thô (`->`, `<=`).
- **Đúng loại sơ đồ và kiểm tra trực quan PNG:** Với luồng tương tác giữa nhiều thành phần hoặc có nhánh rẽ khôi phục, ưu tiên dạng tuần tự hoặc phân làn (*Sequence / Swimlane*) thay vì xếp hộp chữ nối chuỗi. Sau khi chạy `render_diagrams.mjs`, mở kiểm tra trực tiếp từng tệp `.png` để xác nhận đường nối không cắt ngang chữ hoặc đâm xuyên hộp, không có nhánh rẽ thiếu mũi tên đi vào, và các nhãn mũi tên đúng chiều ngữ nghĩa (ví dụ phân biệt mũi tên định tuyến truy vấn tới cụm CSDL với mũi tên đồng bộ giữa các nút CSDL).

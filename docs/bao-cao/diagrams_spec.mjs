import {
  PALETTE,
  buildSvgDiagram,
  drawEdgeLabel,
  drawFlowRect,
  esc,
  polyline,
  textLines,
} from "./scripts/svg_helpers.mjs";

function drawDashedGroup(x, y, w, h, title, titleX = null) {
  const tx = titleX ?? x + w / 2;
  return `
  <g>
    <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="#FFFFFF" stroke="${PALETTE.stroke}" stroke-width="1.35" stroke-dasharray="6 4"/>
    ${textLines(tx, y, title, { size: 13.5, weight: 700, fill: PALETTE.ink, cls: "halo" })}
  </g>`;
}

function drawCylinder(cx, cy, w, h, lines, { fontSize = 12.5, fill = "#FFFFFF", strokeWidth = 1.6 } = {}) {
  const x = cx - w / 2;
  const y = cy - h / 2;
  const ry = Math.min(11, Math.max(7, Math.round(h * 0.16)));
  const topY = y + ry;
  const botY = y + h - ry;
  return `
  <g>
    <path d="M ${x} ${topY} L ${x} ${botY} A ${w / 2} ${ry} 0 0 0 ${x + w} ${botY} L ${x + w} ${topY} Z" fill="${fill}" stroke="${PALETTE.stroke}" stroke-width="${strokeWidth}"/>
    <ellipse cx="${cx}" cy="${topY}" rx="${w / 2}" ry="${ry}" fill="${fill}" stroke="${PALETTE.stroke}" stroke-width="${strokeWidth}"/>
    ${textLines(cx, cy + ry * 0.35, lines, { size: fontSize, weight: 600, fill: PALETTE.ink, lineHeight: 1.28 })}
  </g>`;
}

function drawBoxHeaderBody(cx, cy, w, h, title, bodyLines, { titleSize = 13, bodySize = 12, rx = 5 } = {}) {
  const x = cx - w / 2;
  const y = cy - h / 2;
  const hdrH = 26;
  return `
  <g>
    <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="#FFFFFF" stroke="${PALETTE.stroke}" stroke-width="1.5"/>
    <line x1="${x}" y1="${y + hdrH}" x2="${x + w}" y2="${y + hdrH}" stroke="${PALETTE.stroke}" stroke-width="1.1"/>
    ${textLines(cx, y + hdrH / 2, title, { size: titleSize, weight: 700, fill: PALETTE.ink })}
    ${textLines(cx, y + hdrH + (h - hdrH) / 2, bodyLines, { size: bodySize, weight: 400, fill: PALETTE.textMuted, lineHeight: 1.3 })}
  </g>`;
}

// Hình 1.1: Bài toán phân mảnh log và mô hình đường ống 4 tầng (phong cách 3 cột nền trắng thuần)
const hinh11 = buildSvgDiagram({
  name: "hinh-1-1-mo-hinh-4-tang",
  width: 1120,
  height: 490,
  body: `
    ${textLines(560, 22, "BÀI TOÁN PHÂN MẢNH LOG ĐA TẦNG VÀ MÔ HÌNH LOG PIPELINE TẬP TRUNG", { size: 15, weight: 700 })}
    ${textLines(155, 56, "1. TẦNG PHÁT SINH LOG", { size: 13, weight: 700 })}
    ${textLines(515, 56, "2. SÁU ĐIỂM NGHẼN VẬN HÀNH RỜI RẠC", { size: 13, weight: 700 })}
    ${textLines(920, 56, "3. LOG PIPELINE 4 TẦNG", { size: 13, weight: 700 })}

    ${drawBoxHeaderBody(155, 145, 250, 110, "Lớp biên và cân bằng tải", ["Reverse proxy tiếp nhận yêu cầu", "Hai nút web tĩnh chạy round-robin", "Ghi access log có cấu trúc"])}
    ${drawBoxHeaderBody(155, 315, 250, 110, "Lớp dịch vụ ứng dụng", ["Dịch vụ xử lý nghiệp vụ đơn hàng", "Phát sinh 5 mức log và X-Request-ID", "Ghi log Python traceback nhiều dòng"])}

    ${drawDashedGroup(345, 82, 340, 365, "")}
    ${drawFlowRect(515, 122, 308, 52, ["1. Mất log khi container khởi tạo lại", "Vòng đời ngắn làm mất dữ liệu cục bộ"], { fontSize: 12.2, fontWeight: 500 })}
    ${drawFlowRect(515, 184, 308, 52, ["2. Phân mảnh log qua nhiều nút", "Khó nối lỗi giữa proxy và dịch vụ đích"], { fontSize: 12.2, fontWeight: 500 })}
    ${drawFlowRect(515, 246, 308, 52, ["3. Vỡ log multiline và log phi cấu trúc", "Cắt rời stack trace, tốn CPU tách trường"], { fontSize: 12.2, fontWeight: 500 })}
    ${drawFlowRect(515, 308, 308, 52, ["4. Thiếu cảnh báo và thống kê thời gian thực", "Phát hiện chậm khi lỗi 5xx tăng đột biến"], { fontSize: 12.2, fontWeight: 500 })}
    ${drawFlowRect(515, 370, 308, 52, ["5–6. Rò rỉ dữ liệu nhạy cảm & phình ổ đĩa", "Lộ PII trong bản ghi, thiếu quản trị vòng đời"], { fontSize: 12.2, fontWeight: 500 })}

    ${drawBoxHeaderBody(920, 120, 290, 68, "Tầng 1 · Nguồn phát sinh", ["Xuất JSON chuẩn và mã X-Request-ID"])}
    ${drawBoxHeaderBody(920, 206, 290, 68, "Tầng 2 · Thu thập và làm sạch", ["Gộp đa dòng, che PII, đệm đĩa an toàn"])}
    ${drawBoxHeaderBody(920, 292, 290, 68, "Tầng 3 · Lưu trữ và đánh chỉ mục", ["Chỉ mục toàn văn hoặc chỉ mục nhãn nén"])}
    ${drawBoxHeaderBody(920, 378, 290, 68, "Tầng 4 · Trực quan và cảnh báo", ["Dashboard thời gian thực, Webhook tự động"])}

    ${polyline([[280, 145], [345, 145]], { markerEnd: "arrow" })}
    ${polyline([[280, 315], [345, 315]], { markerEnd: "arrow" })}
    ${polyline([[685, 260], [775, 260]], { markerEnd: "arrow" })}
    ${polyline([[920, 154], [920, 172]], { markerEnd: "arrow" })}
    ${polyline([[920, 240], [920, 258]], { markerEnd: "arrow" })}
    ${polyline([[920, 326], [920, 344]], { markerEnd: "arrow" })}

    ${textLines(560, 466, "Chuẩn hóa từ nguồn phát sinh tới cảnh báo giúp bảo toàn dữ liệu và rút ngắn thời gian điều tra sự cố", { size: 12.5, weight: 600, fill: PALETTE.textMuted })}
  `,
});

// Hình 2.1: Đối sánh cơ chế lưu trữ Elasticsearch vs Grafana Loki
const hinh21 = buildSvgDiagram({
  name: "hinh-2-1-luu-tru-es-vs-loki",
  width: 1120,
  height: 495,
  body: `
    ${textLines(560, 22, "ĐỐI SÁNH CƠ CHẾ LƯU TRỮ: ELASTICSEARCH (CHỈ MỤC ĐẢO) VÀ GRAFANA LOKI (TSDB + CHUNKS)", { size: 14.5, weight: 700 })}

    ${drawDashedGroup(26, 52, 1068, 192, "NGĂN XẾP EFK · ELASTICSEARCH (FULL-TEXT INVERTED INDEX)")}
    ${drawBoxHeaderBody(155, 148, 210, 92, "1. Tách từ và ánh xạ", ["Áp dụng kiểu text và keyword", "theo mẫu Index Template"])}
    ${drawCylinder(435, 148, 220, 112, ["2. Chỉ mục đảo toàn văn", "Bản đồ từ khóa → danh sách", "tài liệu và Doc Values"])}
    ${drawCylinder(705, 148, 190, 112, ["3. Lưu bản ghi gốc", "Nén trường _source để", "trả về đầy đủ tài liệu"])}
    ${drawBoxHeaderBody(955, 148, 210, 92, "4. Truy vấn KQL / DSL", ["Tìm kiếm toàn văn nhanh,", "tiêu tốn RAM Heap và đĩa"])}

    ${polyline([[260, 148], [325, 148]], { markerEnd: "arrow" })}
    ${polyline([[545, 148], [610, 148]], { markerEnd: "arrow" })}
    ${polyline([[800, 148], [850, 148]], { markerEnd: "arrow" })}

    ${drawDashedGroup(26, 276, 1068, 192, "NGĂN XẾP LOKI · GRAFANA LOKI (LABEL-ONLY TSDB v13 + COMPRESSED CHUNKS)")}
    ${drawBoxHeaderBody(155, 372, 210, 92, "1. Phân luồng theo nhãn", ["Chỉ khóa 6 nhãn tĩnh có", "độ phân tán thấp (≤ 22 luồng)"])}
    ${drawCylinder(435, 372, 220, 112, ["2. Chỉ mục nhãn TSDB v13", "Chỉ đánh chỉ mục bộ nhãn và", "mốc thời gian theo khối 24 giờ"])}
    ${drawCylinder(705, 372, 190, 112, ["3. Khối dữ liệu nén", "Gom từng dòng vào Chunk nén,", "không tách từ nội dung log"])}
    ${drawBoxHeaderBody(955, 372, 210, 92, "4. Truy vấn LogQL", ["Chọn luồng qua nhãn rồi quét", "song song nội dung khi đọc"])}

    ${polyline([[260, 372], [325, 372]], { markerEnd: "arrow" })}
    ${polyline([[545, 372], [610, 372]], { markerEnd: "arrow" })}
    ${polyline([[800, 372], [850, 372]], { markerEnd: "arrow" })}
  `,
});

// Hình 4.1: Kiến trúc tổng quan HLD 2 tầng & 2 stack EFK vs Loki
const hinh41 = buildSvgDiagram({
  name: "hinh-4-1-kien-truc-2-tang",
  width: 1120,
  height: 675,
  body: `
    ${textLines(560, 22, "KIẾN TRÚC TỔNG QUAN HỆ THỐNG THU THẬP LOG TẬP TRUNG HAI NGĂN XẾP", { size: 15, weight: 700 })}

    ${drawDashedGroup(26, 48, 1068, 178, "TẦNG 1 · NGUỒN PHÁT SINH LƯU LƯỢNG VÀ NHẬT KÝ HOẠT ĐỘNG")}
    ${drawFlowRect(150, 134, 195, 76, ["Client / Trình duyệt", "Tạo đơn hàng, kiểm tra", "và gửi tải thử nghiệm"], { fontSize: 12.2, fontWeight: 600 })}
    ${drawBoxHeaderBody(445, 134, 235, 92, "Reverse proxy Nginx", ["Tiếp nhận và gắn X-Request-ID", "Phân luồng /web và /api", "Ghi access log JSON chuẩn hóa"])}
    ${drawBoxHeaderBody(865, 98, 280, 62, "Cụm Web tĩnh (2 nút)", ["Phục vụ giao diện React và JSON", "Ghi log truy cập theo nút"])}
    ${drawBoxHeaderBody(865, 176, 280, 66, "Dịch vụ đơn hàng (Backend)", ["5 cấp độ log JSON, endpoint chậm", "và log Python traceback nhiều dòng"])}

    ${polyline([[248, 134], [327, 134]], { markerEnd: "arrow" })}
    ${polyline([[563, 118], [635, 118], [635, 98], [725, 98]], { markerEnd: "arrow" })}
    ${polyline([[563, 152], [635, 152], [635, 176], [725, 176]], { markerEnd: "arrow" })}
    ${drawEdgeLabel(635, 84, "/web/*", { size: 11.5 })}
    ${drawEdgeLabel(635, 193, "/api/orders/*", { size: 11.5 })}

    ${drawCylinder(560, 294, 460, 74, ["Vùng lưu trữ log chia sẻ (ghi :rw · đọc :ro)", "Tệp access log JSON (3 nút Nginx) · app log JSON · multiline log"], { fontSize: 12.3 })}
    ${polyline([[445, 180], [445, 257]], { markerEnd: "arrow" })}
    ${polyline([[865, 209], [865, 240], [690, 240], [690, 257]], { markerEnd: "arrow" })}
    ${drawEdgeLabel(555, 242, "Ghi nhật ký chuẩn hóa (:rw)", { size: 11.5 })}

    ${drawDashedGroup(26, 360, 520, 258, "NGĂN XẾP A · EFK (PROFILE EFK / ALL)")}
    ${drawBoxHeaderBody(155, 456, 205, 86, "Bộ thu thập Fluent Bit", ["Parser JSON & đa dòng", "Lọc Lua ẩn PII · Đệm đĩa"])}
    ${drawCylinder(410, 456, 205, 92, ["Elasticsearch", "Khởi tạo Template trước,", "Chỉ mục đảo & Generate_ID"])}
    ${drawFlowRect(285, 566, 330, 52, ["Kibana (Discover & Lens Dashboard)", "Tìm kiếm KQL, truy vết và trực quan hóa"], { fontSize: 12.2, fontWeight: 600 })}

    ${polyline([[430, 331], [430, 385], [155, 385], [155, 413]], { markerEnd: "arrow" })}
    ${drawEdgeLabel(265, 385, "Đọc tệp (:ro)", { size: 11.5 })}
    ${polyline([[258, 456], [307, 456]], { markerEnd: "arrow" })}
    ${polyline([[410, 502], [410, 540]], { markerStart: "arrow-muted", markerEnd: "arrow-muted", dashed: true })}

    ${drawDashedGroup(574, 360, 520, 258, "NGĂN XẾP B · GRAFANA LOKI (PROFILE LOKI / ALL)")}
    ${drawBoxHeaderBody(705, 456, 205, 86, "Bộ thu thập Grafana Alloy", ["Gộp đa dòng & 6 nhãn tĩnh", "Che PII bằng biểu thức Go RE2"])}
    ${drawCylinder(960, 456, 205, 92, ["Grafana Loki", "Chỉ mục nhãn TSDB v13", "và khối dữ liệu nén"])}
    ${drawFlowRect(745, 566, 255, 52, ["Grafana (Explore & Alerting)", "2 Dashboard & luật lỗi 5xx"], { fontSize: 12.2, fontWeight: 600 })}
    ${drawFlowRect(1002, 566, 150, 52, ["Webhook nhận cảnh báo", "Lưu lịch sử sự kiện"], { fontSize: 12, fontWeight: 600 })}

    ${polyline([[690, 331], [690, 392], [705, 392], [705, 413]], { markerEnd: "arrow" })}
    ${drawEdgeLabel(768, 392, "Đọc tệp (:ro)", { size: 11.5 })}
    ${polyline([[808, 456], [857, 456]], { markerEnd: "arrow" })}
    ${polyline([[960, 502], [960, 528], [745, 528], [745, 540]], { markerStart: "arrow-muted", markerEnd: "arrow-muted", dashed: true })}
    ${polyline([[873, 566], [927, 566]], { markerEnd: "arrow", dashed: true })}
    ${drawEdgeLabel(900, 550, "POST", { size: 11 })}

    ${polyline([[245, 650], [315, 650]], { markerEnd: "arrow" })}
    ${textLines(425, 650, "Luồng thu thập và ghi log tuần tự", { size: 12, anchor: "middle", fill: PALETTE.textMuted })}
    ${polyline([[575, 650], [645, 650]], { markerEnd: "arrow-muted", dashed: true })}
    ${textLines(785, 650, "Truy vấn trực quan và gửi Webhook cảnh báo", { size: 12, anchor: "middle", fill: PALETTE.textMuted })}
  `,
});

// Hình 4.4: Lưu đồ xử lý Multiline, PII Masking và Alerting 5xx
const hinh44 = buildSvgDiagram({
  name: "hinh-4-4-xu-ly-multiline-pii-alert",
  width: 1120,
  height: 555,
  body: `
    ${textLines(560, 22, "BA CƠ CHẾ XỬ LÝ TRỌNG TÂM TRÊN LOG PIPELINE VÀ CẢNH BÁO TỰ ĐỘNG", { size: 14.5, weight: 700 })}

    ${drawDashedGroup(26, 54, 1068, 128, "LUỒNG A · GỘP LOG MULTILINE (STACK TRACE)")}
    ${drawFlowRect(150, 122, 200, 62, ["Tệp log thô (~10 dòng/lỗi)", "Dòng mở đầu kèm các dòng", "Traceback thụt lề phía sau"], { fontSize: 12 })}
    ${drawFlowRect(435, 122, 235, 62, ["Nhận diện mẫu dòng đầu", "Khớp nhãn thời gian và cấp độ", "Gom dòng nối tiếp vào bộ đệm"], { fontSize: 12 })}
    ${drawFlowRect(725, 122, 215, 62, ["Flush sự kiện khi hết lỗi", "Hoặc hết thời gian chờ 2 giây", "khi không có dòng mới"], { fontSize: 12 })}
    ${drawFlowRect(975, 122, 180, 62, ["1 bản ghi duy nhất", "Lưu nguyên vẹn cả khối", "trên ES và Loki"], { fontSize: 12, fontWeight: 600 })}
    ${polyline([[250, 122], [317, 122]], { markerEnd: "arrow" })}
    ${polyline([[553, 122], [617, 122]], { markerEnd: "arrow" })}
    ${polyline([[833, 122], [885, 122]], { markerEnd: "arrow" })}

    ${drawDashedGroup(26, 204, 1068, 128, "LUỒNG B · ẨN DỮ LIỆU NHẠY CẢM TRƯỚC KHI LƯU TRỮ (PII MASKING IN-FLIGHT)")}
    ${drawFlowRect(150, 272, 200, 62, ["Bản ghi thô từ ứng dụng", "Chứa email, SĐT, số thẻ 16 số,", "Bearer token và số JSON trần"], { fontSize: 12 })}
    ${drawFlowRect(435, 272, 235, 62, ["Phân tích cấu trúc trước", "Trích nhãn và trường thời gian", "trên dữ liệu gốc ổn định"], { fontSize: 12 })}
    ${drawFlowRect(725, 272, 215, 62, ["Bộ lọc che PII theo engine", "Lua đệ quy (Fluent Bit) hoặc", "Go RE2 thay thế (Alloy)"], { fontSize: 12 })}
    ${drawFlowRect(975, 272, 180, 62, ["Dữ liệu sạch khi lưu", "Thay bằng [REDACTED_*],", "0 bản ghi lộ chuỗi gốc"], { fontSize: 12, fontWeight: 600 })}
    ${polyline([[250, 272], [317, 272]], { markerEnd: "arrow" })}
    ${polyline([[553, 272], [617, 272]], { markerEnd: "arrow" })}
    ${polyline([[833, 272], [885, 272]], { markerEnd: "arrow" })}

    ${drawDashedGroup(26, 354, 1068, 182, "LUỒNG C · CẢNH BÁO TỰ ĐỘNG ĐỘT BIẾN LỖI 5XX QUA WEBHOOK")}
    ${drawFlowRect(150, 418, 200, 58, ["Đột biến lỗi 5xx", "Cụm Nginx ghi nhận > 10 lỗi", "trong cửa sổ 1 phút"], { fontSize: 12 })}
    ${drawFlowRect(425, 418, 205, 58, ["Trạng thái Pending", "Đánh giá mỗi 10s, duy trì", "vượt ngưỡng tối thiểu 20s"], { fontSize: 12 })}
    ${drawFlowRect(705, 418, 205, 58, ["Trạng thái Firing", "Kích hoạt cảnh báo đột biến", "và phát thông báo nhóm"], { fontSize: 12, fontWeight: 600 })}
    ${drawFlowRect(975, 418, 180, 58, ["Trạng thái Resolved", "Tự phục hồi khi lỗi giảm", "dưới ngưỡng kích hoạt"], { fontSize: 12 })}
    ${drawFlowRect(705, 496, 360, 46, ["Dịch vụ Alert Webhook · Nhận HTTP POST JSON (firing / resolved)", "Lưu trữ lịch sử phục vụ tra cứu và đối chiếu sự cố"], { fontSize: 11.8 })}

    ${polyline([[250, 418], [322, 418]], { markerEnd: "arrow" })}
    ${polyline([[528, 418], [602, 418]], { markerEnd: "arrow" })}
    ${polyline([[808, 418], [885, 418]], { markerEnd: "arrow", dashed: true })}
    ${drawEdgeLabel(846, 402, "hết lỗi", { size: 11.2 })}
    ${polyline([[705, 447], [705, 473]], { markerEnd: "arrow" })}
    ${polyline([[975, 447], [975, 496], [885, 496]], { markerEnd: "arrow", dashed: true })}
    ${drawEdgeLabel(932, 484, "POST resolved", { size: 11 })}
  `,
});

// Hình 5.1: Mô hình kiểm chứng và benchmark đối chứng (phong cách 3 cột kiểu Hình 4.1 của báo cáo phân tán)
const hinh51 = buildSvgDiagram({
  name: "hinh-5-1-mo-hinh-kiem-chung",
  width: 1120,
  height: 495,
  body: `
    ${textLines(560, 22, "MÔ HÌNH KIỂM CHỨNG CHỨC NĂNG, ĐỘ TIN CẬY VÀ ĐO ĐẠC ĐỐI CHỨNG 20.000 LOG", { size: 14.8, weight: 700 })}
    ${textLines(165, 56, "CÔNG CỤ KIỂM THỬ & ĐO", { size: 13, weight: 700 })}
    ${textLines(555, 56, "CỤM HỆ THỐNG CONTAINER", { size: 13, weight: 700 })}
    ${textLines(945, 56, "NHÓM TIÊU CHÍ KIỂM CHỨNG", { size: 13, weight: 700 })}

    ${drawBoxHeaderBody(165, 132, 260, 92, "Kiểm thử tự động & Schema", ["Bộ kiểm thử Pytest đơn vị & cấu hình", "Kiểm định JSON Schema nguồn log", "Khởi tạo sạch trong thời gian mục tiêu"])}
    ${drawBoxHeaderBody(165, 254, 260, 92, "Sinh tải & Tiêm lỗi hạ tầng", ["Gửi lưu lượng 2xx, 4xx, 5xx và PII", "Kích hoạt truy vấn chậm và traceback đa dòng", "Dừng kho lưu trữ ES 30 giây kiểm đệm"])}
    ${drawBoxHeaderBody(165, 376, 260, 92, "Bộ đo Benchmark 20.000 log", ["Đồng bộ mốc thời gian và nạp nguyên tử", "Lấy mẫu tài nguyên tách luồng đo đếm", "Flush đĩa và đo 4 truy vấn (1 cold, 5 warm)"])}

    ${drawDashedGroup(360, 82, 390, 366, "")}
    ${drawFlowRect(555, 128, 340, 62, ["Tầng phát sinh log (4 container)", "3 nút Nginx + 1 dịch vụ Order Service"], { fontSize: 12.2, fontWeight: 600 })}
    ${drawFlowRect(555, 214, 340, 72, ["Cấu hình EFK cô lập (3 container + job init)", "Fluent Bit → Elasticsearch ↔ Kibana", "Điểm tiêm lỗi: Dừng ES 30s kiểm Disk Buffer"], { fontSize: 12 })}
    ${drawFlowRect(555, 304, 340, 72, ["Cấu hình Loki cô lập (4 container)", "Grafana Alloy → Loki → Grafana → Webhook", "Khóa 6 nhãn tĩnh và luật cảnh báo 5xx"], { fontSize: 12 })}
    ${drawFlowRect(555, 396, 340, 60, ["Cấu hình hợp nhất (11 container)", "Chạy song song đọc chung volume log"], { fontSize: 12, fontWeight: 600 })}

    ${drawFlowRect(945, 128, 265, 72, ["1. Tập trung, lọc & truy vết", "Đủ 4 nguồn, 5 mức log, 2xx/4xx/5xx", "Truy vết xuyên tầng qua X-Request-ID"], { fontSize: 12 })}
    ${drawFlowRect(945, 216, 265, 72, ["2. Multiline & chịu lỗi đệm đĩa", "Gộp nguyên 5/5 Python traceback", "Phục hồi 400/400 bản ghi khi ES tắt"], { fontSize: 12 })}
    ${drawFlowRect(945, 304, 265, 72, ["3. Bảo mật PII & Cảnh báo", "0 bản ghi lộ chuỗi gốc trên cả 2 kho", "Chu trình Firing → Resolved tới Webhook"], { fontSize: 12 })}
    ${drawFlowRect(945, 392, 265, 72, ["4. Đối chứng định lượng 20.000 log", "RAM Idle/Peak, thời điểm sẵn sàng,", "dung lượng sau flush và độ trễ Q1–Q4"], { fontSize: 12 })}

    ${polyline([[295, 132], [360, 132]], { markerEnd: "arrow" })}
    ${polyline([[295, 254], [360, 254]], { markerEnd: "arrow" })}
    ${polyline([[295, 376], [360, 376]], { markerEnd: "arrow" })}
    ${polyline([[750, 128], [812, 128]], { markerEnd: "arrow" })}
    ${polyline([[750, 216], [812, 216]], { markerEnd: "arrow" })}
    ${polyline([[750, 304], [812, 304]], { markerEnd: "arrow" })}
    ${polyline([[750, 392], [812, 392]], { markerEnd: "arrow" })}
  `,
});

export const DIAGRAMS = [hinh11, hinh21, hinh41, hinh44, hinh51];

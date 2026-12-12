---
name: vietnamese-tech-research-report
description: >-
  Guides end-to-end reasoning, zero-to-spec problem framing, criteria-driven
  technical research, human-grade Word outline engineering, evidence grounding,
  and internal adversarial auditing for Vietnamese IT, software engineering,
  data/ML, and information security (ATTT) reports. Use when starting from only
  a topic title or brief description, researching without fabricating citations
  or metrics, preventing micro-fragmented or question-style outlines, aligning
  tools and raw evidence with report tables, or preparing thorough technical
  reports before prose polishing and DOCX export.
license: MIT
---

# Quy trình suy luận, research và xây dựng báo cáo kỹ thuật có kiểm chứng

Kỹ năng này chuẩn hóa toàn bộ chuỗi tư duy từ lúc mới nhận tên đề tài đến khi hoàn chỉnh nội dung báo cáo kỹ thuật bằng tiếng Việt (CNTT, Kỹ thuật phần mềm, Hệ thống phân tán, AI/ML và An toàn thông tin). Trọng tâm là buộc quy trình đi qua từng bước suy luận có kiểm chứng: tự dựng tham chiếu khi không có tài liệu mẫu, thiết kế dàn ý tự nhiên như kỹ sư viết thật, neo mọi số liệu vào công cụ và bằng chứng gốc, và rà soát phản biện nội bộ mà không làm rò lời bình luận hay "tự khai điểm yếu" vào bài nộp.

Kỹ năng này bổ sung cho hai kỹ năng cùng bộ:
- Dùng chung với `vietnamese-tech-report-writing` ở Pha 5 để chuẩn hóa câu chữ, khử dịch máy và loại bỏ dấu hiệu văn AI.
- Dùng chung với `vietnamese-report-docx` khi cần khởi tạo thư mục báo cáo, vẽ sơ đồ HTML/SVG ra PNG và xuất tệp `.docx`.

## 1. Xác định chế độ làm việc và nhánh đề tài trước khi bắt đầu

Không nhảy thẳng vào viết chữ hoặc sinh mã nguồn. Ngay ở lượt đầu tiên, chốt nhanh hai trục sau (hỏi người dùng nếu đề bài chưa nêu rõ):

| Trục phân loại | Lựa chọn | Khi nào áp dụng |
| --- | --- | --- |
| **Mức độ nghiêm ngặt** | **Chế độ Gọn** | Bài thực hành lab ngắn, tiểu luận 5–15 trang, báo cáo tiến độ nhanh. Gộp Pha 1–2 vào một lượt chốt giả định và nguồn, dàn bài gọn 6–12 đầu mục, vẫn giữ nguyên luật chống bịa và bằng chứng thật. |
| | **Chế độ Đầy đủ** | Đồ án môn học, khóa luận, đề tài nghiên cứu hoặc bài khởi đầu từ trang trắng không có tài liệu tham chiếu. Bắt buộc dừng qua từng **Cổng giai đoạn**: duyệt giả định và điểm mở → duyệt dàn bài → đối chiếu bằng chứng → kiểm toán nội bộ. |
| **Nhánh đề tài** | **Hệ thống / Phần mềm** | Thiết kế và cài đặt ứng dụng web, backend, microservices, hệ thống phân tán, CSDL. |
| | **An toàn thông tin (ATTT)** | Phân tích lỗ hổng, pentest, lab tấn công–phòng thủ, cấu hình WAF/IDS/SIEM, mật mã học. |
| | **Nghiên cứu / AI–ML** | So sánh thuật toán, đánh giá mô hình học máy, khảo sát công nghệ, thực nghiệm đối chứng. |

## 2. Quy trình 5 pha có cổng kiểm soát

Thực hiện tuần tự từ Pha 1 đến Pha 5; chỉ nạp tệp tham chiếu của pha đang làm để giữ ngữ cảnh tập trung.

### Pha 1. Khoanh bài toán và tự dựng tài liệu Neo (`Zero-to-Spec`)
Đọc [Hướng dẫn phân tích từ trang trắng và research có dẫn hướng](./references/research-and-zero-to-spec.md) (Mục 1 và 2).
- Khi đề bài chỉ có tên hoặc mô tả ngắn, bóc ngay 4 khía cạnh: đối tượng và biên hệ thống, **các tình huống gãy / mối đe dọa / ca biên**, ràng buộc môi trường, và phần chủ đích loại **ngoài phạm vi**.
- Mọi điểm đề bài im lặng (chính sách xác thực, mô hình lab, ngưỡng xử lý lỗi, dữ liệu thử nghiệm) phải gom thành danh sách **Điểm mở cần chốt** kèm 2–3 phương án và hệ quả để người dùng chọn; không tự đoán ngầm để viết tiếp.

### Pha 2. Research có dẫn hướng và khóa tham chiếu chuẩn
Đọc tiếp [Hướng dẫn phân tích từ trang trắng và research có dẫn hướng](./references/research-and-zero-to-spec.md) (Mục 3 và 4).
- Mang đúng tập tình huống gãy và câu hỏi ở Pha 1 đi đọc tài liệu gốc (tài liệu hãng, chuẩn OWASP/NIST/MITRE/RFC/CVE, bài báo khoa học, tập dữ liệu công khai).
- Lập bảng đối chiếu theo tiêu chí của bài toán kèm nguồn `[n]` thật và ngày truy cập. Ô nào tài liệu công khai không nêu thì ghi thẳng **"Không nêu trong tài liệu công khai"** hoặc **"Không công bố"**, tuyệt đối không suy diễn lấp chỗ trống.
- Chốt **khoảng trống thực tế (Gap)** và khóa bộ quy tắc / kịch bản kiểm chứng (`S01..Sn`) làm tài liệu tham chiếu gốc trước khi thực thi hoặc viết báo cáo.

### Pha 3. Thiết kế dàn ý báo cáo chuẩn (`Outline Engineering`)
Đọc [Hướng dẫn thiết kế dàn ý và tiêu đề chuẩn báo cáo Word](./references/outline-engineering.md).
- Nếu có mẫu giảng viên: lập ma trận phủ mục bắt buộc và tùy chọn trước khi chia chương. Nếu không có mẫu: chọn khung theo **Nhánh đề tài** phù hợp.
- Chặn 4 lỗi kinh niên của AI trên Mục lục Word: không chia tiểu mục siêu vụn dưới ngưỡng dung lượng, không tách 1–1 từng API/bảng/ca test thành tiêu đề rời (phải gom vào bảng), phân bổ rõ tỷ trọng từng phần kèm ngân sách bảng/hình, và **cấm đặt tiêu đề dạng câu hỏi, giật tít hai vế hay Title Case**.
- Với **Chế độ Đầy đủ**, trình dàn ý kèm dự kiến bảng/sơ đồ/ảnh cho người dùng duyệt xong mới viết nội dung.

### Pha 4. Thu thập bằng chứng và đối chiếu chéo (`Evidence Grounding`)
Đọc [Quy tắc chứng thực công cụ, số liệu và đối chiếu chéo](./references/evidence-and-cross-check.md).
- Áp dụng luật **"Không có số liệu mồ côi"** theo đúng vai trò trình bày: mọi con số trong bài đều phải truy được về bộ ba **Công cụ chuẩn (tên + phiên bản) + Điều kiện/Môi trường chạy + Minh chứng thô (log, JSON/JTL, PCAP, ảnh chụp)**. Việc đối chiếu mã nguồn hay log thô là để bảo đảm tính trung thực của cơ chế và số liệu đo, không phải để chép nguyên định danh hậu trường dev hay hoàn cảnh máy cá nhân vào văn bản báo cáo.
- Dùng đúng công cụ chuẩn của bài toán (JMeter/k6 cho đo tải HTTP, Pytest/Vitest cho kiểm thử tự động, Nmap/OWASP ZAP/Burp/Wireshark cho ATTT, tập test tách biệt cho ML); không dùng script tự chế thay thế cho công cụ đo tải hay quét bảo mật chuyên dụng rồi gọi là đánh giá chuẩn.
- Ảnh chụp giao diện và ảnh chụp kết quả công cụ phải chụp **sau lần sửa mã nguồn/cấu hình cuối cùng**, trên dữ liệu kịch bản rõ ràng. Không chèn ảnh CI hoặc log màn hình làm lộ nhãn nhánh/phân kỳ nội bộ, tên tài khoản cá nhân đơn lẻ hay cảnh báo nhiễu khi bảng kết quả đã tóm tắt đủ; không tự đưa thông số máy cá nhân hoặc dấu vết giả lập cục bộ khi đề bài không yêu cầu. Thực hiện đối chiếu chéo để bảng số liệu, sơ đồ, chữ viết và hiện trường thật khớp nhau 100%.

### Pha 5. Viết chuẩn kỹ thuật và kiểm toán phản biện nội bộ
Đọc [Danh sách kiểm toán nội bộ và lằn ranh đỏ](./references/internal-audit-and-anti-patterns.md).
- Khi viết và biên tập câu chữ tiếng Việt: ưu tiên áp dụng `vietnamese-tech-report-writing` (nếu có sẵn trong môi trường); nếu dùng độc lập kỹ năng này, vẫn tuân thủ đầy đủ bộ quy tắc viết đoạn văn xuôi khách quan, bỏ đại từ cá nhân, bỏ gạch ngang dài `—`, khử dịch máy, đặt tên bảng ở **trên** bảng và tên hình ở **dưới** hình, và **không tự khai điểm yếu** (chuyển phần ngoài mục tiêu thành *Phạm vi*, *Đánh đổi thiết kế* và *Hướng phát triển tiếp theo*).
- Chạy một lượt đóng vai giảng viên phản biện để soi lỗ hổng lập luận, câu thiếu nguồn, hoặc chỗ lệch số liệu.

> **Lằn ranh đỏ tuyệt đối:** Toàn bộ lời tự phê bình, cảnh báo thiếu nguồn, ghi chú rà soát của trợ lý hoặc danh sách câu hỏi phản biện thử **chỉ được trao đổi trong khung chat để sửa bài và chuẩn bị vấn đáp** — nghiêm cấm ghi vào tệp báo cáo nộp.

## 3. Cổng kiểm tra trước khi bàn giao

Trước khi kết thúc, tự xác nhận đủ 5 điều kiện:
1. Mục lục gọn, không có tiêu đề dạng câu hỏi và không có tiểu mục vụn chỉ dài vài dòng.
2. Mọi nhận định định lượng và bảng kết quả đều khớp tên công cụ, phiên bản thật, điều kiện môi trường và tệp/ảnh minh chứng; bảng công cụ chỉ liệt kê công cụ kiểm thử/đo đạc (không đưa công cụ chụp ảnh làm báo cáo hay thông số màn hình vào cột phiên bản), đồng thời văn bản sạch nhãn phân kỳ nội bộ, commit hash, biến kịch bản test chưa giải thích và tách bạch tham số mẫu ở Phần Thiết kế.
3. Các phần ngoài phạm vi được rào rõ thành giả định hoặc hướng mở rộng, không tự bới móc khuyết điểm vô cớ và không chép nhật ký sửa lỗi vào thân bài.
4. Mọi trích dẫn `[n]` đều có nguồn thật đã đọc qua và nội dung bảng so sánh không suy diễn vượt tài liệu gốc.
5. Không còn bất kỳ dòng ghi chú phản biện nội bộ nào của AI lọt vào nội dung báo cáo.

# Quy tắc chứng thực công cụ, số liệu và đối chiếu chéo

Tài liệu này dùng cho Pha 4: bảo đảm mọi con số, bảng cấu hình, sơ đồ và hình ảnh trong báo cáo đều chứng thực được trên hệ thống hoặc lab thật, tránh tuyệt đối tình trạng số liệu "vô chủ" hoặc bị lệch với mã nguồn khi sửa phút chót.

## 1. Luật "Không có số liệu mồ côi" (Bộ ba chứng thực)

Bất kỳ con số định lượng hoặc bảng kết quả kiểm chứng nào đưa vào báo cáo đều phải truy xuất được đủ 3 thành phần:

| Thành phần bắt buộc | Yêu cầu cụ thể | Ví dụ đúng (CNTT & ATTT) |
| --- | --- | --- |
| **1. Công cụ chuẩn & phiên bản** | Khai báo đích danh trong mục/bảng Công cụ (tên phần mềm, nhà cung cấp hoặc cộng đồng, **đúng số phiên bản thật**). Chỉ liệt kê công cụ trực tiếp chạy kiểm thử, đo tải, quét bảo mật, giám sát hoặc xử lý số liệu; **không** đưa công cụ làm tài liệu (trình duyệt `Chrome/CDP` chụp ảnh minh họa, `Pandoc/Word`, script xuất hình) vào bảng công cụ thực nghiệm (chỉ giữ `Playwright`/`Cypress` khi chạy ca kiểm thử E2E của hệ thống) và **không** điền chế độ giao diện hay độ phân giải (`Light Mode 1440×900`) vào cột phiên bản. | `Apache JMeter 5.6.3`, `Pytest 9.1.1`, `Vitest 5.1.0`, `OWASP ZAP 2.15`, `Nmap 7.95`, `Wireshark 4.4`. |
| **2. Điều kiện & môi trường đo** | Ghi rõ môi trường thực thi (OS/runtime/mô hình nút) và tham số kịch bản (số luồng, kích thước dữ liệu, cấu hình lab). Tránh tự đưa thông số máy cá nhân (mẫu CPU tiêu dùng, dung lượng RAM lẻ) hoặc chi tiết lộ cách dựng giả lập đơn máy khi đề bài không yêu cầu benchmark phần cứng. | `250` người dùng đồng thời trong `1` giây (`1.500` HTTP requests) trên cụm thử nghiệm Linux 64-bit; quét trên mạng lab cô lập `10.10.0.0/24`. |
| **3. Bằng chứng thô & ảnh chụp** | Lưu tệp log gốc và chụp ảnh giao diện/kết quả công cụ để sẵn sàng đối chiếu khi bảo vệ. | Tệp `results.jtl`, `statistics.json`, JUnit XML, tệp `.pcap`, báo cáo HTML của ZAP/JMeter và ảnh chụp màn hình tương ứng. |

### Nguyên tắc chọn công cụ đo thay cho script tự chế
- **Khi bài toán đã có công cụ chuẩn ngành** (load test HTTP dùng JMeter/k6/Locust; unit/integration test dùng Pytest/JUnit/Vitest; quét lỗ hổng/mạng dùng Nmap/OWASP ZAP/Burp/Wireshark): **dùng đúng công cụ chuẩn đó**. Không tự viết một đoạn script Python/Bash ngắn bắn vòng lặp rồi báo cáo như một phép đo tải hoặc đánh giá bảo mật hoàn chỉnh.
- **Khi cần phép đo đặc thù không có sẵn trong công cụ chuẩn** (ví dụ: script đo độ trễ bất đồng bộ trọn vòng qua hàng đợi thông điệp, hoặc script đánh giá mô hình ML trên tập test): được phép dùng script riêng, nhưng phải khai báo rõ phương pháp đo (chu kỳ lấy mẫu, ngưỡng timeout, công thức tính) ngay trước bảng kết quả và lưu tệp JSON/CSV đầu ra gốc.

## 2. Hai nhóm ảnh chụp chứng thực bắt buộc

Không chỉ chụp giao diện ứng dụng, một báo cáo kỹ thuật chắc chắn cần đủ cả hai nhóm ảnh chụp trên dữ liệu thật:

1. **Ảnh giao diện / hiện trạng vận hành (cài đặt):**
   - Chuẩn bị dữ liệu kịch bản đủ đại diện (các trạng thái chính, cảnh báo, biểu đồ) trước khi chụp — tránh chụp màn hình trống dữ liệu hoặc dính thông báo lỗi thử nghiệm.
   - Với báo cáo hệ thống web, ưu tiên chụp cố định kích thước khung hình sạch (hoặc qua kịch bản tự động như `capture_ui.mjs`) để hình nét khi chèn vào Word.
2. **Ảnh chụp màn hình công cụ kiểm thử / thực nghiệm (chứng thực số liệu):**
   - Lưu ảnh chụp bảng điều khiển kết quả của công cụ đo (ví dụ: ảnh JMeter HTML Dashboard, ảnh terminal chạy đủ bộ kiểm thử đạt 100%, ảnh kết quả quét OWASP ZAP / Nmap / log SIEM / Wireshark sau khi vá lỗ hổng).
   - Ảnh chụp công cụ là bằng chứng trực quan mạnh nhất để khẳng định số liệu chạy từ thực nghiệm thật chứ không phải tự nhập bảng. Tuy nhiên, cần kiểm tra nội dung trước khi chèn: nếu ảnh chụp CI/log làm lộ nhãn phân kỳ nội bộ, commit hash, tài khoản cá nhân đơn lẻ hoặc chứa nhiều cảnh báo nhiễu, nên cắt gọn hoặc chỉ trình bày bảng tổng hợp thay vì đưa nguyên ảnh vào báo cáo.

## 3. Kỹ thuật kéo dữ liệu tự động và chặn sai lệch phút chót (`Cross-Check`)

### Kéo dữ liệu từ nguồn thật thay vì gõ tay
- **Cấu trúc CSDL:** Xuất danh sách bảng, kiểu dữ liệu, khóa chính/ngoại trực tiếp từ schema cơ sở dữ liệu đang chạy.
- **Kết quả kiểm thử & hiệu năng:** Trích xuất từ báo cáo JUnit XML, tệp `statistics.json` của JMeter, hoặc log đầu ra của công cụ đánh giá để tránh lỗi gõ nhầm số.
- **Môi trường đo sạch:** Trước khi chạy đo tài nguyên (`RSS` qua `/proc/<pid>/statm`, Prometheus hoặc giám sát hệ điều hành) hay đo hiệu năng, tắt các tiến trình nặng không liên quan để log thô không bị nhiễu.

### Bảng đối chiếu chéo trước khi đóng báo cáo (`Final Cross-Check`)
Thực hiện rà soát nhanh sau lần chỉnh sửa mã nguồn hoặc cấu hình lab cuối cùng:

| Điểm đối chiếu | Điều cần kiểm tra khớp 100% |
| --- | --- |
| **Mã nguồn / Lab ↔ Văn bản & Sơ đồ** | Tên dịch vụ, endpoint API, tên bảng/cột, mã trạng thái, luật tường lửa/WAF trong bài viết và sơ đồ khớp hoàn toàn với phiên bản cuối cùng đang chạy; phần Thiết kế tách bạch giá trị mặc định/tham số hóa khỏi cổng và tên nút mẫu. |
| **Bảng công cụ ↔ Bảng kết quả** | Mọi bảng số liệu kiểm thử, hiệu năng hoặc quét bảo mật đều có dòng khai báo công cụ + phiên bản tương ứng trong mục Công cụ kiểm thử. |
| **Log thô ↔ Bảng số liệu** | Tổng số ca đạt/trượt, thời gian trung bình, trung vị, `p95`, tỷ lệ lỗi hoặc điểm `CVSS` trong bảng khớp từng con số với tệp log gốc mới nhất. |
| **Hiện trạng cuối ↔ Ảnh chụp** | Không dùng ảnh chụp giao diện cũ hoặc ảnh đo từ lần chạy trước khi sửa lỗi nghiêm trọng; ảnh chụp không dính nhãn nội bộ gây mâu thuẫn với văn bản. |
| **Người đọc ngoài dự án ↔ Thuật ngữ & Kịch bản** | Không để sót mã phân kỳ phát triển, commit hash, tên lớp/biến nội bộ chưa giới thiệu, khóa JSON thô của script test hay tên thực thể thử nghiệm giả lập mà người đọc bên ngoài không hiểu. |

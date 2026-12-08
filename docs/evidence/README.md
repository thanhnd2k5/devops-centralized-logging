# Quy chuẩn Lưu trữ Bằng chứng Thực nghiệm (`docs/evidence/` — v3.0)

Thư mục này lưu toàn bộ **dữ liệu đầu ra thật** (CLI output, REST API JSON, kết quả `docker stats`, tệp CSV/Markdown benchmark 20.000 log và ảnh chụp màn hình Kibana/Grafana) làm nguồn xác thực bắt buộc cho Báo cáo và Slide (`NFR-06`).

---

## 1. Cấu trúc thư mục con

```text
docs/evidence/
├── README.md
├── D00-env/                     # Thông số máy đo (CPU/RAM/OS), Docker version, image digests, Git commit
├── D01-D03-core/                # Gom log 4 container, lọc 2xx/4xx/5xx, 5 log levels, trace X-Request-ID & slow
├── D04-D05-multiline-buffer/    # Gộp Multiline Traceback (count == 5) & dừng ES 30s không mất log (400/400)
├── D06-pii-masking/             # Đối chứng PII Masking trên Fluent Bit & Alloy (0 hits chuỗi gốc)
├── D07-dashboards-alerting/     # Ảnh Kibana & 2 Grafana Dashboards + trạng thái Firing/Resolved & alerts-payload.json
├── D08-benchmark/               # Benchmark 20.000 log EFK vs Loki (CSV, Markdown, biểu đồ PNG)
└── D09-contracts-verify/        # Đầu ra validate_contracts.py & verify-stack.ps1 (PASS sạch từ volume trống)
```

---

## 2. Quy tắc thu thập bằng chứng

1. **Trung thực tuyệt đối:** Không sửa tay số liệu đầu ra từ script/API. Nếu lượt thử có nhiễu hoặc lỗi trạng thái cũ, dọn sạch bằng `scripts/reset-env.ps1 -PurgeVolumes` rồi chạy lại.
2. **Metadata đi kèm:** Mỗi thư mục `D0x-*` có tệp `run-info.txt` ghi rõ ngày giờ chạy, profile Compose (`efk`/`loki`/`all`), commit hash và lệnh thực thi.
3. **Chuẩn ảnh chụp UI:** Độ phân giải `1440 × 900`, zoom `100%`, ưu tiên **Light Mode** để khi in tài liệu đen–trắng vẫn rõ chữ; đặt tên không dấu nối bằng gạch ngang (vd: `d02-kibana-5xx.png`, `d06-pii-redacted.png`, `d07-alert-firing.png`).
4. **Truy vết ngược:** Mọi bảng số liệu và hình ảnh trong `docs/bao-cao/` phải dẫn rõ tên tệp nguồn tương ứng tại `docs/evidence/`.

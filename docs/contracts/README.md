# Hợp đồng Dữ liệu Log (Log Schema Contracts — v1)

Thư mục này chứa các tệp **JSON Schema (Draft 2020-12)** chuẩn hóa cấu trúc cho toàn bộ log có cấu trúc phát sinh trong hệ thống. Mọi thay đổi định dạng ở `infra/nginx/` hoặc `services/order-service/` đều phải cập nhật tương ứng tại đây và vượt qua bước kiểm tra tự động `scripts/validate_contracts.py` trong kịch bản `D09`.

| Tệp Schema | Áp dụng cho | Nguồn phát sinh |
|---|---|---|
| [nginx-access-log.v1.json](nginx-access-log.v1.json) | `log_type == "nginx_access"` (19 trường) | `nginx-gateway`, `nginx-web-1`, `nginx-web-2` |
| [app-log.v1.json](app-log.v1.json) | `log_type == "app_json"` (13 trường) | `order-service` |

> **Ghi chú đối với `app_multiline`:** Tệp `order-service.multiline.log` cố ý dùng định dạng plain-text traceback nhiều dòng để mô phỏng exception thực tế và kiểm chứng bộ gộp Multiline Parser (`D04`), nên không áp dụng JSON Schema dòng đơn mà kiểm chứng bằng Regex đầu dòng chuẩn hóa ở Mục 4.3 của [02-ARCHITECTURE_AND_DESIGN.md](../02-ARCHITECTURE_AND_DESIGN.md).

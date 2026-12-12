# CHƯƠNG 6. VẬN HÀNH THỰC TẾ, KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 6.1. Chuẩn hóa vận hành trên môi trường sản xuất

Hệ thống thực nghiệm tại Chương 4 và Chương 5 tập trung tái hiện chính xác cơ chế thu thập, làm sạch, chịu lỗi và đo đạc trên một nút Docker cô lập. Để đưa kiến trúc quản lý log này vào môi trường sản xuất phục vụ tải lớn và đáp ứng các tiêu chuẩn an ninh thông tin, cấu hình vận hành cần chuyển đổi theo sáu hạng mục nâng cấp tại Bảng 6.1.

*Bảng 6.1. Đối chiếu cấu hình thử nghiệm và yêu cầu chuẩn hóa cho môi trường sản xuất*

| Hạng mục kiến trúc | Cấu hình môi trường thử nghiệm | Chuẩn hóa bắt buộc cho môi trường sản xuất |
| ----------------------------- | ---------------------------------------------------- | ------------------------------------------------------------------------------- |
| Kiến trúc nút & sẵn sàng cao | Đơn nút, số bản sao `replica = 0` | Cụm Elasticsearch đa nút (tối thiểu 3 master-eligible + data nodes, `replica ≥ 1`); Loki chế độ Simple Scalable hoặc Microservices gắn object storage S3/MinIO |
| Bảo mật kênh truyền & xác thực | Tắt xác thực `X-Pack` và Loki, cổng gắn `127.0.0.1` | Bật `TLS/mTLS` mã hóa kênh đẩy log giữa collector và kho lưu trữ [16]; bật xác thực `RBAC`, phân tách quyền đọc theo nhóm dịch vụ và tắt truy cập ẩn danh Grafana |
| Phương thức thu thập log | Ghi tệp ra Docker volume chia sẻ `shared-logs` | Theo chuẩn 12-Factor: ứng dụng ghi ra `stdout/stderr`, triển khai Fluent Bit hoặc Grafana Alloy dạng `DaemonSet` thu thập trên từng nút Kubernetes |
| Lớp đệm hấp thụ tải đỉnh | Đệm đĩa cục bộ tại `Fluent Bit` | Bổ sung cụm hàng đợi `Apache Kafka` trung gian giữa bộ thu thập biên và tầng tổng hợp để hấp thụ lưu lượng đột biến và tách rời bảo trì kho lưu trữ |
| Quản trị vòng đời dữ liệu | Không bật tự động xóa trong phiên đo ngắn | Bật chính sách `Elasticsearch ILM` chuyển pha `Hot → Warm → Cold → Delete` [2] và bật `Loki Compactor` xóa chunk quá hạn `retention_period` [11] |
| Kiểm định cấu trúc & cảnh báo | Kiểm định schema theo đợt qua kịch bản kiểm thử | Ép kiểm định JSON Schema trong quy trình `CI` và đấu nối Webhook cảnh báo vào kênh trực sự cố chính thức (`Slack`, `PagerDuty`, `Email`) |

Đặc biệt trong khâu quản trị vòng đời dữ liệu dài hạn, phía Elasticsearch nên cấu hình `Data Stream` gắn chính sách `ILM` tự động tách chỉ mục mới theo ngưỡng dung lượng (ví dụ `50 GB`) hoặc chu kỳ ngày, thực hiện `forcemerge` và `shrink` ở pha `Warm` để giảm tải bộ nhớ Heap trước khi chuyển sang pha `Cold` và `Delete` [2]. Phía Grafana Loki bắt buộc vận hành thành phần `Compactor` chạy một thực thể duy nhất để gộp chỉ mục TSDB 24 giờ và xóa chunk quá hạn an toàn, tránh cấu hình quy tắc tự xóa toàn bucket trực tiếp trên S3 vì có thể làm hỏng cấu trúc chỉ mục nội tại của Loki [11].

## 6.2. Kết luận và hướng phát triển

Đối chiếu giữa các mục tiêu cùng tập yêu cầu `FR-01`–`FR-11` và `NFR-01`–`NFR-07` đặt ra ở Chương 1 với thiết kế tại Chương 4 và kết quả đo kiểm thực nghiệm tại Chương 5, hệ thống đã hoàn thành trọn vẹn các bài toán cốt lõi như tổng hợp trong Bảng 6.2.

*Bảng 6.2. Tổng hợp mức độ đáp ứng yêu cầu đề tài theo cơ chế cài đặt và bằng chứng thực nghiệm*

| Nhóm mục tiêu trọng tâm (Chương 1) | Cơ chế thiết kế và cài đặt áp dụng (Chương 4) | Bằng chứng kiểm chứng thực tế (Chương 5) |
| ---------------------------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------------- |
| Gom log đa nút, chuẩn cấu trúc và truy vết (`FR-01`–`FR-06`) | Cụm 3 Nginx xuất JSON 19 trường (`escape=json`), `order-service` 5 mức log, chuẩn hóa `X-Request-ID` và lược đồ JSON Schema `v1` | `KB-01`–`KB-03`, `KB-09`: lọc đúng `50`/`30`/`20` (`2xx`/`4xx`/`5xx`), đủ 5 mức log, nối chuỗi lỗi 2 tầng, `0` lỗi schema, `9/9` ca `pytest` đạt |
| Độ tin cậy pipeline, bảo mật PII và cảnh báo (`FR-07`–`FR-10`) | Bộ phân tích đa dòng 2s; đệm đĩa `filesystem` + `Generate_ID`; che PII Lua đệ quy và Go RE2 (parse trước, che sau); `Unified Alerting` | `KB-04`–`KB-07`: gộp `5/5` traceback, phục hồi `400/400` dòng khi ES tắt 30s (`22,41s`), `0` bản ghi lộ PII gốc, hoàn thành chu trình `Firing → Resolved` |
| Đối chứng định lượng công bằng (`FR-11`, `NFR-01`–`NFR-07`) | 3 profiles Compose (`efk`, `loki`, `all`) dùng chung `shared-logs` `:ro`, khóa cứng 6 nhãn Loki (`≤ 22` luồng), benchmark đồng bộ mốc thời gian và flush đĩa | Dựng sạch đạt `39,66s` (`≤ 90s`), tổng trần RAM đúng ngưỡng; ở 20.000 log, Loki tiết kiệm RAM `7,62×` (toàn cấu hình) và đĩa `7,66×`, còn EFK nhanh gấp ~4 lần ở truy vấn ID (`10,52 ms` vs `41,26 ms`) |

Trong giai đoạn phát triển tiếp theo, kiến trúc có thể mở rộng theo chuẩn OpenTelemetry (`OTel`) để hợp nhất ba tín hiệu quan sát gồm `Logs`, `Metrics` và `Traces` trên cùng một pipeline [18]. Thay vì chỉ gắn mã `X-Request-ID` ở tầng HTTP như hiện tại, ứng dụng sẽ sử dụng SDK OpenTelemetry để tự động nhúng cặp định danh `TraceID` và `SpanID` vào mọi bản ghi log phát sinh, đồng thời sử dụng Grafana Alloy hoặc `OpenTelemetry Collector` chuyển tiếp song song log về Loki/Elasticsearch và distributed trace về Tempo/Jaeger, liên kết trực tiếp từ biểu đồ độ trễ tới dòng log và đoạn mã gây lỗi.

# TÀI LIỆU THAM KHẢO

1. Elastic, *Keyword type family | Elasticsearch Reference*, https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword (ngày truy cập: 12/12/2026).
2. Elastic, *Index lifecycle management (ILM) in Elasticsearch*, https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management (ngày truy cập: 12/12/2026).
3. Elastic, *Persistent queues (PQ) | Logstash*, https://www.elastic.co/docs/reference/logstash/persistent-queues (ngày truy cập: 12/12/2026).
4. Elastic, *Kibana connectors & Elastic self-managed subscriptions*, https://www.elastic.co/docs/reference/kibana/connectors-kibana và https://www.elastic.co/pdf/subscriptions-2026-12-07.pdf (ngày truy cập: 12/12/2026).
5. Elastic, *FAQ on Software Licensing*, https://www.elastic.co/pricing/faq/licensing (ngày truy cập: 12/12/2026).
6. CNCF / Fluent Bit, *Fluentd and Fluent Bit | Fluent Bit: Official Manual*, https://docs.fluentbit.io/manual/about/fluentd-and-fluent-bit (ngày truy cập: 12/12/2026).
7. CNCF / Fluent Bit, *Buffering | Fluent Bit: Official Manual*, https://docs.fluentbit.io/manual/data-pipeline/buffering (ngày truy cập: 12/12/2026).
8. CNCF / Fluent Bit, *Elasticsearch Output (`Generate_ID`), Multiline Parsing & Lua Filter | Fluent Bit: Official Manual*, https://docs.fluentbit.io/manual/data-pipeline/outputs/elasticsearch (ngày truy cập: 12/12/2026).
9. Grafana Labs, *Loki architecture & Single Store TSDB (tsdb)*, https://grafana.com/docs/loki/latest/fundamentals/architecture và https://grafana.com/docs/loki/latest/operations/storage/tsdb (ngày truy cập: 12/12/2026).
10. Grafana Labs, *Cardinality | Grafana Loki documentation*, https://grafana.com/docs/loki/latest/get-started/labels/cardinality/ (ngày truy cập: 12/12/2026).
11. Grafana Labs, *Log retention (Compactor) & Loki HTTP API (`POST /flush`)*, https://grafana.com/docs/loki/latest/operations/storage/retention/ và https://grafana.com/docs/loki/latest/api (ngày truy cập: 12/12/2026).
12. Grafana Labs, *Migrate from Promtail to Grafana Alloy & `loki.process`*, https://grafana.com/docs/alloy/latest/set-up/migrate/from-promtail và https://grafana.com/docs/alloy/latest/reference/components/loki/loki.process (ngày truy cập: 12/12/2026).
13. Grafana Labs, *Query Loki (LogQL), Webhook Notifier & Licensing*, https://grafana.com/docs/loki/latest/logql, https://grafana.com/docs/grafana/latest/alerting/contact-points/notifiers/webhook-notifier và https://grafana.com/licensing/ (ngày truy cập: 12/12/2026).
14. NGINX, *Module `ngx_http_log_module`*, https://nginx.org/en/docs/http/ngx_http_log_module.html (ngày truy cập: 12/12/2026).
15. IETF (R. Gerhards), *RFC 5424: The Syslog Protocol*, https://datatracker.ietf.org/doc/rfc5424 (ngày truy cập: 12/12/2026).
16. OWASP Foundation, *Logging Cheat Sheet*, https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html (ngày truy cập: 12/12/2026).
17. Docker Inc., *Using profiles with Compose*, https://docs.docker.com/compose/how-tos/profiles (ngày truy cập: 12/12/2026).
18. OpenTelemetry, *OpenTelemetry Logs & Logs API Specification*, https://opentelemetry.io/docs/concepts/signals/logs (ngày truy cập: 12/12/2026).

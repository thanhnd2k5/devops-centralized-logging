# D08 — Kết quả Benchmark 20.000 dòng log: EFK vs Grafana Loki

- **Dataset:** `20.000` dòng Nginx JSON tổng hợp (`16.000` `2xx`, `2.800` `4xx`, `1.200` `5xx`), **9.141 MiB** thô (EFK) / **9.141 MiB** (Loki).
- **Quy trình:** mỗi profile chạy cô lập từ volume sạch, nạp bằng atomic `mv`; số đếm được poll mỗi ~0.216s (EFK) / ~0.242s (Loki); RAM/CPU lấy từ luồng `docker stats` (~1 Hz) chạy nền; ES `_refresh` + `_forcemerge(1)`, Loki `POST /flush` chờ tới khi hàng đợi rỗng và `chunks/` ổn định.

## 1. Tài nguyên (RAM/CPU)

| Chỉ số | EFK | Loki | Tỷ lệ EFK/Loki |
|---|---|---|---|
| **RAM idle — pipeline** (storage + collector) | `1121.05` MiB | `85.15` MiB | 13.17x |
| RAM idle — giao diện (Kibana / Grafana) | `581.3` MiB | `80.72` MiB | 7.20x |
| RAM idle — toàn profile | `1751.13` MiB | `229.67` MiB | 7.62x |
| **RAM peak khi ingest — pipeline** | `1168.92` MiB | `165.73` MiB | 7.05x |
| RAM peak — toàn profile | `1800.58` MiB | `309.95` MiB | 5.81x |
| CPU avg / peak (tổng các container) | `143.6%` / `519.42%` | `123.1%` / `311.12%` | — |
| Số mẫu `docker stats` trong cửa sổ đo | `6` | `8` | — |

## 2. Thời gian đến khi truy vấn được (time-to-queryable)

| Chỉ số | EFK | Loki |
|---|---|---|
| Bản ghi đầu tiên truy vấn được | `2.813s` | `1.066s` |
| Đủ `20.000/20.000` | `2.813s` | `4.835s` |
| Quy đổi (dòng/giây) | `7109.3` | `4136.1` |
| Độ phân giải phép đo | `±0.216s` | `±0.242s` |

## 3. Dung lượng lưu trữ

| Chỉ số | EFK | Loki |
|---|---|---|
| **Dữ liệu so sánh được** | `3.126` MiB (`0.342x` thô) | `0.408` MiB (`0.045x` thô) |
| Định nghĩa | `store.size` của `nginx-logs-*` sau forcemerge (index + doc values + `_source`) | `loki-data` trừ `wal/` (chunks nén + index TSDB) |
| Toàn bộ volume | `8.686` MiB | `10.081` MiB (trong đó WAL `9.674` MiB) |

- **Chi phí `Generate_ID`:** cùng 20.000 document nếu dùng `_id` tự sinh của ES chỉ chiếm `2.556` MiB; `_id` dạng băm nội dung (để retry không tạo bản trùng) làm index lớn hơn **22.3%**. Đây là đánh đổi có chủ đích (độ tin cậy > dung lượng).
- **WAL của Loki** là bản ghi chưa nén để phục hồi khi restart, không phải dữ liệu lưu trữ lâu dài, nên không tính vào cột so sánh.

## 4. Độ trễ truy vấn (ms) — 6 lượt/query: 1 lượt cold + 5 lượt warm

> Elasticsearch báo tổng số khớp (`hits.total`); Loki `query_range` báo số dòng trả về, bị chặn bởi `limit` (`Q1`, `Q3`).

| Query | Mô tả | EFK cold | EFK warm (trung vị) | Hits EFK | Loki cold | Loki warm (trung vị) | Returned Loki |
|---|---|---|---|---|---|---|---|
| `Q1` | 100 lỗi `5xx` mới nhất | `33.34` | `19.7` | `1200` | `28.14` | `24.28` | `100` |
| `Q2` | Tổng hợp theo `instance` | `26.48` | `14.74` | `20000` | `51.79` | `51.82` | `20000` |
| `Q3` | Tìm URI `/api/orders/crash` | `22.31` | `17.6` | `146` | `38.81` | `34.34` | `100` |
| `Q4` | Tìm `request_id=bench-target-0001` | `10.42` | `10.52` | `1` | `34.63` | `41.26` | `1` |

## 5. Giới hạn khi diễn giải (bắt buộc nêu trong báo cáo)

1. **Quy mô 20.000 dòng là nhỏ.** Thời gian đến khi truy vấn được bao gồm các độ trễ cố định của pipeline (Fluent Bit `Flush 1`, ES `refresh_interval 1s`, Alloy gom batch ~1s), nên con số dòng/giây **không phải năng lực ingest tối đa** của từng stack.
2. **Dữ liệu tổng hợp có độ lặp cao** (ít URI, user-agent, IP lặp vòng) nên tỷ lệ nén của **cả hai** stack tốt hơn log thực tế.
3. **CPU/RAM lấy mẫu ~1 Hz**; với cửa sổ đo vài giây, CPU trung bình chỉ mang tính định hướng.
4. **Độ trễ truy vấn** ở quy mô này chỉ vài chục ms và bị chi phối bởi overhead HTTP; lượt warm được hưởng cache. Không nên suy ra tỷ lệ tốc độ cho dữ liệu lớn.
5. Môi trường single-node Docker Desktop; xem cấu hình máy đo tại `docs/evidence/D00-env/`.

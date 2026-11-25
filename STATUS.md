# Tiến độ dự án

| Module | Phụ trách | Trạng thái |
|---|---|---|
| DES core | Dev 1 | Đã có core, kiểm thử và ví dụ hồi quy |
| Source, Job, M/M/1, M/M/1/K | Dev 2 | Đã tích hợp với Station dùng chung |
| M/M/∞, M/M/n/n, M/M/c, M/M/c/K, Sink | Dev 3 | Đã tích hợp Source → Station → Sink và CLI JSON |
| CLI, replication, CI 95% | Dev 4 + Dev 3 | Hỗ trợ cả sáu loại mô hình; giữ cấu hình single-server cũ |
| Async Future/deadline | Dev 4 | Đã nối Future với Station trong kịch bản Client–Station; có hoàn tất, timeout, hủy, lỗi và từ chối |
| Warm-up, báo cáo thí nghiệm | Dev 4 + Test 3 | Đã chạy K=6/9 và kiểm tra ba mốc warm-up; bảng và biểu đồ trong docs/DEV4.md |
| Mạng I/O–CPU–Printer–Disk | Dev 3 | Đã có routing, trace hồi quy và [baseline chạy độc lập](docs/DEV3_ROUTING.md) |

## Phối hợp còn lại

- Kịch bản coroutine dùng adapter Station; CLI thí nghiệm dùng Station theo dispatcher đã chọn.
- CLI nhận warmup_time để loại giai đoạn khởi tạo khỏi thống kê.
- CI dùng các replication có số liệu, summary_notes báo số replication thiếu.
- Dev 4 có thể dùng StationRouter để cấu hình mạng qua CLI. Xác nhận yêu cầu dispatcher song song với giảng viên.

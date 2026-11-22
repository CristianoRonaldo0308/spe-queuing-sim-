# Tiến độ dự án

| Module | Phụ trách | Trạng thái |
|---|---|---|
| DES core | Dev 1 | Đã có core, kiểm thử và ví dụ hồi quy |
| Source, Job, M/M/1, M/M/1/K | Dev 2 | Đã tích hợp với Station dùng chung |
| M/M/∞, M/M/n/n, M/M/c, M/M/c/K, Sink | Dev 3 | Đã tích hợp Source → Station → Sink và CLI JSON |
| CLI, replication, CI 95% | Dev 4 + Dev 3 | Hỗ trợ cả sáu loại mô hình; giữ cấu hình single-server cũ |
| Async Future/deadline | Dev 4 | Có demo độc lập; chưa nối Future với completion của Station |
| Warm-up, báo cáo thí nghiệm | Dev 4 + Test 3 | Còn cần hoàn thiện |
| Network tổng quát | Nhóm | Chờ xác nhận phạm vi; hiện có next_station cố định |

## Phối hợp còn lại

- Station là LP đồng bộ; adapter async cần thống nhất với Dev 4.
- Thống kê hiện tính từ thời gian 0; chưa loại warm-up.
- CI dùng các replication có số liệu, summary_notes báo số replication thiếu.
- Xác nhận phạm vi network và yêu cầu dispatcher song song với giảng viên.

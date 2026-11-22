# Tiến độ dự án (cập nhật: 22/11/2026)

| Module | Phụ trách | FR | Trạng thái |
|---|---|---|---|
| DES core = bkitevsim (sửa lỗi + bổ sung) | Dev 1 | FR-01–05, 13, 18, 20 | ✅ Xong – 21 thay đổi (docs/CORE_CHANGES.md), 122 test pass |
| Interface core + queue models | Dev 1, Design 2, Dev 2/3/4 | FR-01–09, 14 | 🟡 Đã cập nhật v0.3 theo API đang có; cần Dev 3/4 xác nhận Job/payload, event, record network và warm-up (docs/INTERFACE.md mục 7) |
| models: Source, M/M/1, M/M/1/K | Dev 2 | FR-06–08, 14 | ✅ Xong phần single-server – có Job, record/thống kê, 2 ví dụ đối chiếu lý thuyết và 6 test mô hình |
| models: Sink + multi-server presets | Dev 3 (phối hợp Dev 2) | FR-07–09, 14 | ⬜ Chưa bắt đầu; thống nhất interface với Dev 2/4 trước khi tích hợp |
| models: queuing network | Dev 3 | FR-19 | ⬜ Chờ giảng viên xác nhận phạm vi |
| async_layer | Dev 4 | FR-10–12 | Có demo Future, deadline ảo và xử lý phản hồi trùng hoặc muộn. |
| analysis: lý thuyết, replication, CI 95%, báo cáo | Dev 4 + Test 3 | FR-15, 17 | Đã nối chạy lặp và đối chiếu lý thuyết cho M/M/1, M/M/1/K. Warm-up và báo cáo thí nghiệm còn chờ. |
| CLI + configs | Dev 4 | FR-16, NFR-6 | CLI JSON chạy được các model single-server của Dev 2. |
| Test plan tổng thể, test cases liên nhóm | Test 1, 2, 3 | – | ⬜ Chưa bắt đầu (Dev 2 đã bổ sung 6 test riêng cho single-server; tham khảo docs/TRACEABILITY_CORE.md) |
| Architecture & Class Diagram | Design 2 | – | 🟡 Có bản nháp phần core (docs/ARCHITECTURE.md) |

## Câu hỏi chờ giảng viên
- Nhóm có được sửa framework bkitevsim không? (đề xuất gửi kèm docs/CORE_CHANGES.md – đã phát hiện lỗi LadderQueue làm clock tụt lùi)
- Phạm vi Queuing Network
- Có bắt buộc dispatcher thật sự song song không
- Mức độ yêu cầu dùng asyncio / LP coroutine cho mô hình

Mỗi người cập nhật dòng của mình khi hoàn thành task.

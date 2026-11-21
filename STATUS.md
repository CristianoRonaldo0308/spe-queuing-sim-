# Tiến độ dự án (cập nhật: 21/11/2026)

| Module | Phụ trách | FR | Trạng thái |
|---|---|---|---|
| DES core = bkitevsim (sửa lỗi + bổ sung) | Dev 1 | FR-01–05, 13, 18, 20 | ✅ Xong – 21 thay đổi (docs/CORE_CHANGES.md), 116 test pass |
| Interface core | Dev 1 + Design 2 | – | 🟡 Đề xuất v0.2, chờ họp chốt (docs/INTERFACE.md mục 6) |
| models: Source, Sink, Station(c,K), 6 preset | Dev 2, Dev 3 | FR-06–09, 14 | ⬜ Chưa bắt đầu (tham khảo examples/mm1_smoke.py) |
| models: queuing network | Dev 3 | FR-19 | ⬜ Chờ giảng viên xác nhận phạm vi |
| async_layer | Dev 4 | FR-10–12 | ⬜ Chưa bắt đầu (nền: BkSysCoEventLoop đã sửa, timeout theo thời gian ảo) |
| analysis: lý thuyết, replication, CI 95%, báo cáo | Dev 4 + Test 3 | FR-15, 17 | ⬜ Chưa bắt đầu |
| CLI + configs | Dev 4 | FR-16, NFR-6 | ⬜ Chưa bắt đầu |
| Test plan, test cases | Test 1, 2, 3 | – | ⬜ Chưa bắt đầu (tham khảo docs/TRACEABILITY_CORE.md) |
| Architecture & Class Diagram | Design 2 | – | 🟡 Có bản nháp phần core (docs/ARCHITECTURE.md) |

## Câu hỏi chờ giảng viên
- Nhóm có được sửa framework bkitevsim không? (đề xuất gửi kèm docs/CORE_CHANGES.md – đã phát hiện lỗi LadderQueue làm clock tụt lùi)
- Phạm vi Queuing Network
- Có bắt buộc dispatcher thật sự song song không
- Mức độ yêu cầu dùng asyncio / LP coroutine cho mô hình

Mỗi người cập nhật dòng của mình khi hoàn thành task.

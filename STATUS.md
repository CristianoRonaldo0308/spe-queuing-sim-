# Tiến độ dự án (cập nhật: 22/11/2026)

| Module | Phụ trách | FR | Trạng thái |
|---|---|---|---|
| DES core = bkitevsim | Dev 1 | FR-01–05, 13, 18, 20 | ✅ Hoàn thành thay đổi core |
| Interface core + queue models | Dev 1, Design 2, Dev 2/3/4 | FR-01–09, 14 | 🟡 v0.3; Dev 3 đã xác nhận Job/payload, event và record per-visit |
| Source, M/M/1, M/M/1/K | Dev 2 | FR-06–08, 14 | ✅ Đã tích hợp: Job, Source, record/thống kê và test single-server |
| M/M/∞, M/M/n/n, M/M/c, M/M/c/K | Dev 3 | FR-07–09, 14 | ✅ Đã tích hợp với Source/Job; test Dev 2+3 và full suite pass |
| Queuing network mở rộng | Dev 3 | FR-19 | ⬜ Chờ xác nhận phạm vi từ giảng viên |
| async_layer | Dev 4 | FR-10–12 | ⬜ Chưa tích hợp |
| Analysis, replication, CI, báo cáo | Dev 4 + Test 3 | FR-15, 17 | ⬜ Chưa tích hợp |
| CLI + configs | Dev 4 | FR-16, NFR-6 | ⬜ Chưa tích hợp |

## Câu hỏi chờ giảng viên

- Phạm vi queuing network.
- Có bắt buộc dispatcher thực sự song song không.
- Mức độ dùng asyncio/LP coroutine trong mô hình.

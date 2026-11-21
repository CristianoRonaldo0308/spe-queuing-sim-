# Thay đổi trong DES core (bkitevsim) – Dev 1

Nhóm dùng framework **BkiTevSim** do giảng viên cung cấp (`hk261_spe_BKsyspeEvsim`) làm DES core.
Giấy phép trong framework cho phép *sử dụng và sửa đổi để học tập trong môn CO3007*.
Tài liệu này liệt kê mọi chỗ Dev 1 đã sửa, lý do, bằng chứng và test tương ứng.

- Mọi dòng sửa trong mã đều có ghi chú `[SPE-Dev1]` và mã thay đổi (C1, C2…).
- Bản diff đầy đủ so với framework gốc: `docs/patches/bkitevsim-core-fixes.diff`.
- API công khai giữ nguyên: mọi lời gọi cũ vẫn chạy. 3 ví dụ mẫu của giảng viên cho cùng kết quả
  (`tests/test_samples_regression.py`).

## 1. Tóm tắt mức độ

| Mức | Mã | Vấn đề | Ảnh hưởng nếu không sửa |
|---|---|---|---|
| 🔴 Nghiêm trọng | C1 | LadderQueue "quay vòng" sau `1024 × bucket_width` | Đồng hồ mô phỏng tụt lùi, metric sai hoàn toàn (W âm) |
| 🔴 Nghiêm trọng | C16 | `timeout` của coroutine tính theo **giây thật**; khi hết hạn crash `NameError` | Vi phạm yêu cầu tách virtual time khỏi wall-clock (mục 5.1 đề) |
| 🟠 Cao | C17, C18 | Coroutine `wait_for` lỡ event tới trước; một event được giao 2 lần | Logic async sai, khó phát hiện |
| 🟠 Cao | C5 | Không phát hiện event lập lịch vào quá khứ | Lỗi mô hình chạy "im lặng" |
| 🟠 Cao | C19 | Lỗi trong `handle_event`/task của LP coroutine bị nuốt | Bug mô hình bị che |
| 🟡 Trung bình | C6, C7, C8, C10, C13, C14 | Bỏ event lặng lẽ, clock cuối sai, tie-break không thống nhất, ghi đè LP… | Thống kê lệch, khó tái lập |
| 🟢 Bổ sung | C2, C4, C9, C11, C12, C15 | priority, HeapEventQueue, tùy chọn queue/strict/trace/seed, `schedule()`, RNG | Đáp ứng FR-01, FR-18, FR-20, NFR-2 |

## 2. Bằng chứng chính

### C1 – LadderQueue quay vòng

Bản gốc: `bucket = int(timestamp / bucket_width) % num_buckets` (mặc định 1024 bucket).

```text
push t = 5.0, 1025.0, 1023.9   →   pop ra: 1025.0, 5.0, 1023.9      (đúng: 5.0, 1023.9, 1025.0)
```

M/M/1 (λ = 9, μ = 10, W lý thuyết = 1,0) viết trực tiếp trên framework gốc, `end_time = 5000`:

| bucket_width | Số lần clock tụt (bản gốc) | W đo (bản gốc) | Số lần clock tụt (đã sửa) | W đo (đã sửa) |
|---|---|---|---|---|
| 1.0 | 7 | **−24,28** | 0 | 0,889 |
| 0.1 | 42 | **−5,64** | 0 | 0,889 |
| 0.001 (giá trị dùng trong `coroutine_network_sim`) | 424 | **−13,99** | 0 | 0,889 |

Sau khi sửa, kết quả **không phụ thuộc bucket_width** (đúng như phải thế). 0,889 là một lần chạy ngắn
ở ρ = 0,9 (phương sai lớn). Trung bình 5 replication dài nằm trong ±5% của 1,0
(`test_mm1_heavy_load_replications_contain_theory`). Một lần chạy 50 000 đơn vị thời gian cho W = 1,0134.

**Sửa:** bucket khóa theo chỉ số tuyệt đối `floor(t / w)` (đã lưu trong dict nên không cần vòng tròn).

### C16–C18 – vòng lặp coroutine

| Kịch bản | Bản gốc | Đã sửa |
|---|---|---|
| `wait_for("NEVER", timeout=0.5)` khi một LP khác chạy đồng hồ ảo | Hết hạn sau **0,5 s thật** (lúc thời gian ảo đã là 3,27), rồi `NameError: EVENT_TIMEOUT_ERROR` | `TimeoutError` đúng tại **thời gian ảo 0,5** |
| Event PING tới lúc LP chưa chờ, sau đó `wait_for("PING")` | Không bao giờ nhận được (event kẹt trong `_pending_events`) | Nhận ngay event đã tới |
| 1 event PING, LP chờ 2 lần | Nhận **2 lần** cùng một event | Nhận 1 lần; lần 2 chờ event mới |

## 3. Danh sách đầy đủ

| Mã | File | Trước | Sau | Test |
|---|---|---|---|---|
| C1 | `queues/ladder_queue.py` | bucket `% 1024` → sai thứ tự sau 1024·w | bucket tuyệt đối `floor(t/w)` | `test_queues.py::test_regression_C1_*`, `::test_ladder_matches_reference_*` (20 cấu hình), `test_validation.py::test_regression_C1_*` |
| C2 | `core/event.py`, `ladder_queue.py` | Event không có priority; trùng timestamp chỉ theo thứ tự chèn | Thêm `Event.priority` (mặc định 0, không đổi API cũ); thứ tự (timestamp, priority, thứ tự chèn); chấp nhận `+inf`; chặn NaN | `test_event.py`, `test_queues.py::test_tie_break_*`, `::test_zero_and_infinity` |
| C3 | `ladder_queue.py` | `if idx not in list` O(B); `peek_timestamp` có code chết; `pop_events_after` khó đọc | Kiểm tra dict O(1), insort O(log B); viết lại gọn | `test_queues.py::test_pop_events_after`, `::test_clear` |
| C4 | `queues/heap_queue.py` (mới) | – | `HeapEventQueue` cùng API, `make_event_queue("ladder"/"heap")` | `test_queues.py` (chạy mọi test cho cả 2 queue), `test_simulation.py::test_options_select_*` |
| C5 | `dispatchers/sequential_eventdispatcher.py` | Event lập lịch vào quá khứ vẫn được xử lý | `CausalityError` ngay lúc `send_event` (có stack trace chỉ đúng LP gây lỗi) + kiểm tra bất biến khi pop | `test_dispatchers.py::test_causality_violation_raises` |
| C6 | dispatcher | Event gửi tới LP không tồn tại bị bỏ, chỉ log warning | `strict=True` (mặc định): `UnknownReceiverError`; `strict=False`: giữ hành vi cũ + đếm `stats["events_dropped"]` | `::test_unknown_receiver_*` |
| C7 | dispatcher | Event vượt `end_time` bị pop rồi bỏ; `current_time` dừng ở event cuối | Peek trước khi pop; khi dừng vì `end_time`, `current_time = end_time`; thêm `stats["final_time"]` | `::test_end_time_stops_and_clock_equals_end_time` |
| C8 | dispatcher | Lúc `finalize()`, LVT của LP là thời điểm event cuối của *LP đó* | Đặt LVT mọi LP = thời điểm kết thúc trước `finalize()` → đóng thống kê theo thời gian (utilization, L) đúng | `::test_end_time_stops_*`, `::test_messages_between_lps_and_lvt` |
| C9 | dispatcher, `simulation.py` | – | Tùy chọn `queue`, `strict`, `tracer` / `trace_file` | `test_simulation.py` |
| C10 | `DistributedEventDispatcher` | Trùng timestamp giữa các LP: chọn LP đăng ký trước → khác thứ tự với Sequential | Khóa toàn cục (timestamp, priority, thứ tự lập lịch); dùng chung một vòng `run()` với Sequential | `test_dispatchers.py::test_sequential_and_distributed_same_order_*`, `test_validation.py::test_all_dispatcher_queue_combinations_identical` |
| C11 | `core/trace.py` (mới) | – | `CsvEventTracer` (FR-18) | `test_dispatchers.py::test_tracer_*`, `test_validation.py::test_dd1_trace_file` |
| C12 | `core/logical_process.py` | Mô hình phải tự tạo `Event(...)` | Thêm `now` và `schedule(delay, type, receiver_id, payload, priority)`; chặn delay âm/NaN | `test_dispatchers.py::test_negative_delay_rejected` |
| C13 | `core/simulation.py` | `create_lp` trùng id ghi đè LP cũ im lặng | `ValueError` | `test_simulation.py::test_unregistered_model_and_duplicate_id` |
| C14 | `simulation.py`, dispatcher | Gọi `run()` lần 2 báo lỗi khó hiểu ("LP already registered") | `RuntimeError` rõ ràng: mỗi Simulation = một replication | `::test_run_twice_rejected` |
| C15 | `core/rng.py` (mới), `simulation.py` | – | `SimulationOptions(seed=…)`, `sim.rng("arrival")`: stream độc lập, tái lập | `test_simulation.py::test_rng_streams_*` |
| C16 | `core/logical_coProcess.py` | `timeout` theo giây thật (`asyncio.wait_for`); nhánh timeout gọi tên chưa định nghĩa `EVENT_TIMEOUT_ERROR` | Timer do scheduler giải quyết tại `current_time + timeout` (thời gian ảo); ném `TIMEOUT_ERROR` | `test_coroutine.py::test_C16_*`, `::test_wait_for_with_timeout_*` |
| C17 | `logical_coProcess.py` | `wait_for` không xem `_pending_events` → lỡ event | Xem buffer trước khi chờ | `::test_C17_*` |
| C18 | `logical_coProcess.py` | Event vừa đánh thức waiter vừa nằm trong buffer → giao 2 lần | Chỉ đánh thức 1 waiter và gỡ event khỏi buffer | `::test_C18_*` |
| C19 | `logical_coProcess.py` | Exception trong `handle_event` / task LP chỉ được log | Log rồi ném lại | `::test_C19_*` |
| C20 | `logical_coProcess.py` | Không kiểm tra causality | `CausalityError` khi lập lịch vào quá khứ | `::test_C20_*` |
| C21 | `logical_coProcess.py` | Điều kiện log kết thúc bị đảo ("All LPs terminated" khi còn LP sống) | Sửa điều kiện | (log) |
| – | `Makefile` | `@cho` (gõ nhầm) làm `make help` lỗi; README nhắc target `make examples` không tồn tại | Sửa `@echo`; thêm target `test`, `lint`, `mm1`, `trace`, `bench`; README mới | – |
| – | type hints | Dùng tên `LogicalProcess` chưa định nghĩa | Đổi thành `BkSysLogicalProcess` | `ruff` (F821) |

## 4. Hành vi thay đổi mà người dùng framework cần biết

1. `wait_for(..., timeout=x)` / `wait_for_multiple(..., timeout=x)`: `x` giờ là **đơn vị thời gian ảo**.
2. Gửi event tới LP không tồn tại → lỗi (trước: bỏ qua). Muốn hành vi cũ: `SimulationOptions(strict=False)`.
3. `stats` có thêm `events_dropped`, `final_time`. `current_time` khi dừng vì `end_time` = `end_time`.
4. Lỗi trong mô hình (exception) giờ làm dừng mô phỏng thay vì bị bỏ qua.

## 5. Những gì chưa sửa

Xem `docs/KNOWN_ISSUES.md`.

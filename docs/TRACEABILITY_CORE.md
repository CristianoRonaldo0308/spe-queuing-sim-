# Truy vết FR/NFR → code → test (phần DES core)

Dùng để đối chiếu với Test Plan và làm bằng chứng cho Examination Report (Phase 3).
FR/NFR theo Project Specification của Design 1.

| ID | Yêu cầu | Hiện thực (bkitevsim) | Test |
|---|---|---|---|
| FR-01 | Event có timestamp, priority, LP nguồn/đích, loại, payload | `core/event.py` (+`priority`, C2) | `test_event.py` (6) |
| FR-02 | Thứ tự timestamp → priority → thứ tự chèn | `queues/ladder_queue.py` (C1–C3), `queues/heap_queue.py` (C4) | `test_queues.py` (51): thứ tự, tie-break, rỗng, 0/∞, `pop_events_after`, hồi quy C1, 20 cấu hình ngẫu nhiên so thứ tự chuẩn |
| FR-03 | Dispatcher pop, kiểm `end_time`, đặt LVT, gọi `handle_event`, đếm event | `dispatchers/sequential_eventdispatcher.py` (C5–C10) | `test_dispatchers.py` (26) |
| FR-04 | Simulation: đăng ký model, tạo LP, `run()` trả stats | `core/simulation.py` (C9, C13–C15) | `test_simulation.py` (11) |
| FR-05 | Clock chỉ dùng virtual time | dispatcher; coroutine timeout theo thời gian ảo (C16) | `test_validation.py::test_regression_C1_long_run_clock_never_decreases`, `test_coroutine.py::test_C16_*` |
| FR-13 | Causality | `CausalityError` ở dispatcher (C5) và coroutine loop (C20) | `test_dispatchers.py::test_causality_violation_raises`, `test_coroutine.py::test_C20_*` |
| FR-18 | Trace log | `core/trace.py` – `CsvEventTracer`, `SimulationOptions(trace_file=…)` (C11) | `test_dispatchers.py::test_tracer_*`, `test_simulation.py::test_trace_file_written`, `test_validation.py::test_dd1_trace_file` |
| FR-20 | LadderQueue | `queues/ladder_queue.py` (đã sửa) + `benchmarks/bench_queue.py` | `test_queues.py`, `test_validation.py::test_all_dispatcher_queue_combinations_identical` |
| NFR-1 | Độ chính xác | – | `test_validation.py::test_mm1_light_load_close_to_theory` (< 5%), `::test_mm1_heavy_load_replications_contain_theory` |
| NFR-2 | Tái lập | `core/rng.py`, tie-break toàn cục (C10, C15) | `test_validation.py::test_same_seed_same_result_*`, `::test_all_dispatcher_queue_combinations_identical` (6 tổ hợp) |
| NFR-3 | 10^5 departures < 30 s | – | `test_validation.py::test_mm1_light_load_close_to_theory` (~2 s) |
| NFR-5 | Core không import mô hình | `bkitevsim/` không import `models/`, `examples/` | kiểm bằng `grep -rnE "^\s*(from|import) (models|examples|async_layer|analysis)" bkitevsim` → rỗng |
| NFR-7 | Kiểm thử + CI | `.github/workflows/ci.yml` | 116 test |
| – | Không làm hỏng ví dụ của giảng viên | – | `test_samples_regression.py` (3) |
| – | Coroutine loop đúng (nền cho async) | `core/logical_coProcess.py` (C16–C21) | `test_coroutine.py` (6) |

## Bằng chứng (21/11/2026, Python 3.13)

- 116 test pass, `ruff check .` sạch.
- M/M/1 λ=5, μ=10, 10^5 departures: W = 0,1997 (lý thuyết 0,2; sai số 0,14%), U = 0,5014; 2,2 s.
- M/M/1 λ=9, μ=10 (ρ=0,9), end_time=50 000: W = 1,0134 (lý thuyết 1,0; sai số 1,34%), U = 0,9027.
  Sequential+Ladder và Distributed+Heap cho kết quả **giống hệt** từng chữ số.
- Framework gốc, cùng mô hình ρ=0,9: W = −24,28 (bw=1), −5,64 (bw=0,1), −13,99 (bw=0,001) – xem `CORE_CHANGES.md` C1.
- D/D/1 (đến mỗi 1, phục vụ 1,5): 5/5 job khớp bảng tính tay, ở cả 2 dispatcher.
- Benchmark hold model (µs / cặp pop+push, gồm cả chi phí tạo Event):

| queue | N=100 | N=1 000 | N=10 000 | N=100 000 |
|---|---|---|---|---|
| heap | 3,16 | 3,42 | 3,88 | 5,23 |
| ladder bw=0,01 | 4,00 | 3,88 | 5,03 | 6,17 |
| ladder bw=0,1 | 3,80 | 4,07 | 4,72 | 8,71 |
| ladder bw=1 | 3,81 | 4,26 | 5,59 | 17,37 |

Nhận xét: trong CPython, `heapq` (viết bằng C) nhanh hơn LadderQueue thuần Python ở mọi kích thước thử.
LadderQueue nhạy với `bucket_width`: bucket quá rộng làm chi phí chèn tăng mạnh khi N lớn.
Framework mặc định dùng LadderQueue. Cả hai đều cho kết quả mô phỏng giống hệt nhau, nên có thể chọn
`queue="heap"` cho thí nghiệm lớn.

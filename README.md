# SPE Queuing Simulation – BTL System Performance Evaluation (CO3007)

Mô phỏng sự kiện rời rạc (DES) để đánh giá hiệu năng hệ thống hàng đợi
(M/M/1, M/M/1/K, M/M/∞, M/M/n/n, M/M/c, M/M/c/K và queuing network), có cơ chế bất đồng bộ.

DES core là framework **BkiTevSim** do giảng viên cung cấp (thư mục `bkitevsim/`), đã được sửa lỗi
và bổ sung cho đủ đặc tả. Toàn bộ thay đổi được liệt kê trong `docs/CORE_CHANGES.md`.
README gốc của framework: `docs/bkitevsim_original_README.md`.

> ⚠️ `LICENSE` chỉ cho phép dùng framework để học trong môn CO3007 → giữ repo ở chế độ **private**.

## Cấu trúc

```
bkitevsim/            DES core (framework của GV, đã sửa)                         [Dev 1]
  core/                 Event, BkSysLogicalProcess, BkSysCoLogicalProcess, BkSysCoEventLoop,
                        Simulation, SimulationOptions, errors, trace, rng
  dispatchers/          SequentialEventDispatcher, DistributedEventDispatcher
  queues/               LadderQueue, HeapEventQueue, PriorityQueue
apps/, scenarios/     Ví dụ mẫu của giảng viên (giữ nguyên)
models/               Job, Source, Sink, Station; 6 mô hình single/multi-server (Dev 2/3)
async_layer/          Client chờ Future và nhận phản hồi của Station
analysis/             CLI JSON, dựng mô hình, điều phối replication và tính CI 95% cho mô hình một trạm
configs/              Cấu hình thí nghiệm
examples/             mm1_smoke (tích hợp M/M/1 chính thức), trace_dd1 (trace kiểm core)
benchmarks/           bench_queue: LadderQueue vs heap
tests/                Test core, single/multi-server, Sink và tích hợp CLI (pytest)
docs/                 CORE_CHANGES, INTERFACE, ARCHITECTURE, TRACEABILITY_CORE,
                      USER_MANUAL_CORE, KNOWN_ISSUES, patches/
```

## Chạy nhanh (từ thư mục gốc repo)

```bash
pip install pytest ruff scipy
python -m pytest                              # toàn bộ test
python -m examples.mm1_smoke                  # M/M/1: W≈0.2, U≈0.5
python -m examples.mm1k_smoke --capacity 20 --lam 18 --mu 10  # M/M/1/K
python -m examples.trace_dd1                  # trace D/D/1 so với tính tay
python -m analysis configs/mm_c_k.json         # Source → M/M/3/6 → Sink
python -m analysis configs/mm_inf.json         # M/M/∞
python -m analysis configs/mm_n_n.json          # M/M/3/3
python -m analysis configs/mm_c.json            # M/M/3
python -m apps.synchronous_sequential_app     # ví dụ của giảng viên
```
Có `make` (Linux/macOS/Git Bash): `make help`.

CLI giữ cấu hình `mm1_smoke`, `mm1`, `mm1k` (`capacity`) và thêm `mm_inf`,
`mm_n_n` (`n`), `mm_c` (`c`), `mm_c_k` (`c`, `K`). `mu` là tốc độ mỗi server;
`K` tính cả job đang phục vụ. M/M/c vô hạn hàng chờ cần `lam < c*mu` để đối chiếu
lý thuyết dừng. Mô hình hữu hạn cho phép quá tải. Cài `scipy` khi dùng nhiều seed
để tính CI 95%; đặt `workers > 1` để điều phối replication qua thread.

Với sáu mô hình một trạm, mỗi lần chạy xuất `metrics` tại station và `sink_metrics` end-to-end.
`U` của M/M/∞ là `null`. `summary_notes` báo chỉ số không xác định hoặc thiếu mẫu;
summary dùng những replication có dữ liệu theo API Dev 4. Xem
[hướng dẫn CLI và thí nghiệm warm-up](docs/DEV4.md).
Chạy `python -m async_layer.completion_demo` để xem Client chờ phản hồi từ Station
theo thời gian mô phỏng.

Chạy mạng bốn trạm bằng `python -m analysis configs/four_node_network.json`.
Kết quả từng seed có `station_metrics`, `sink_metrics` và `measurement_window`.
Xem [bản kiểm toán Dev 4](docs/DEV4_SUMMARY.md) để đối chiếu mã, commit và kết quả chạy.

## Tài liệu
- Viết mô hình mới: `docs/INTERFACE.md`, `docs/USER_MANUAL_CORE.md`
- Kiến trúc và sơ đồ: `docs/ARCHITECTURE.md`
- Lỗi đã sửa trong framework: `docs/CORE_CHANGES.md`; giới hạn còn lại: `docs/KNOWN_ISSUES.md`
- Truy vết yêu cầu → test: `docs/TRACEABILITY_CORE.md`
- Quy ước nhóm: `CONTRIBUTING.md`. Tiến độ: `STATUS.md`

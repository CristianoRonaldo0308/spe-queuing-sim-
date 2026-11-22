# Interface mô hình hàng đợi (v0.3)

Tài liệu này mô tả API đang được hiện thực trong `models/` và phần ghép nối với
DES core `bkitevsim`. Event, queue, dispatcher và clock thuộc core; mô hình chỉ
kế thừa LP và gửi/nhận event qua API của framework.

> **Trạng thái phối hợp:** Source, Job và các mô hình single/multi-server đã
> được tích hợp. Async completion, warm-up và mạng định tuyến tổng quát vẫn
> cần Dev 4 và nhóm thống nhất thêm.

## 1. Các lớp mô hình đã có

```python
from models import Job, MM1, MM1K, MMInfinity, MMNN, MMC, MMCK, Source, Sink
```

| Thành phần | Vai trò |
|---|---|
| `Job` | Record bất biến: `job_id: str`, `created_at: float`, `data: Any`. |
| `Source` | Sinh interarrival mũ theo `lam`, phát `ARRIVAL` tới LP đích. |
| `Sink` | Nhận `ARRIVAL(Job)`, lưu completion và response time tính từ `Job.created_at`. |
| `MM1` | Một server FIFO, sức chứa không giới hạn (`K = inf`). |
| `MM1K` | Một server FIFO, sức chứa tổng hữu hạn `K`. `K` gồm job đang phục vụ. |
| `Station` / `Server` | Logic FIFO dùng chung với `c` server và tổng sức chứa `K`. |
| `MMInfinity`, `MMNN`, `MMC`, `MMCK` | Preset lần lượt cho M/M/∞, M/M/n/n, M/M/c, M/M/c/K. |

`K` luôn gồm cả job đang phục vụ. Station có thể gửi Job đã hoàn tất sang
`next_station` bằng event `ARRIVAL` cùng timestamp, phục vụ network tuyến tính.

## 2. Job, payload và event của Dev 2

`Source` tạo job với mã duy nhất theo source và bộ đếm, ví dụ `"0:12"`:

```python
Job(job_id="0:12", created_at=2.5, data=None)
```

`data` giữ metadata tùy chọn của request. `Source` có thể tạo metadata bằng
`job_data(sequence_number)`. Payload của event `ARRIVAL` là object `Job`.
Single-server vẫn nhận payload là một job id không-None để tương thích với
ví dụ cũ; trong trường hợp đó LP tạo `Job` tại thời điểm đến.

| Event | Nguồn → đích | Payload | Priority |
|---|---|---|---:|
| `GENERATE` | Source → chính Source | Không dùng | 0 |
| `ARRIVAL` | Source → Server | `Job` | 1 |
| `DEPARTURE` | Server → chính Server | `Job` | 0 |

`GENERATE` lấy mẫu interarrival tiếp theo, tạo job và gửi `ARRIVAL` tại cùng
thời điểm ảo. Server bắt đầu service trực tiếp trong handler của `ARRIVAL` hoặc
khi một job chờ được lấy khỏi FIFO sau `DEPARTURE`; server lập lịch `DEPARTURE`
sau một service time mũ. Mã hiện tại **không phát event `START_SERVICE` riêng**.

Event được sắp theo `(timestamp, priority, thứ tự lập lịch)`. Vì vậy `DEPARTURE`
priority 0 được xử lý trước `ARRIVAL` priority 1 nếu cùng timestamp.

## 3. Record và thống kê của Server

Mỗi job đến tạo một record trong `Station.records`. Các trường:

| Trường | Ý nghĩa |
|---|---|
| `job_id`, `data` | Định danh và metadata của job. |
| `created_at` | Thời điểm Source tạo job. |
| `arrival_time` | Thời điểm job đến server này. |
| `start_time` | Bắt đầu service; `None` nếu còn chờ hoặc bị block. |
| `departure_time` | Hoàn tất/rời server; `None` nếu chưa rời hoặc bị block. |
| `waiting_time` | `start_time - arrival_time`; được điền khi departure. |
| `response_time` | `departure_time - arrival_time`; được điền khi departure. |
| `outcome` | `in_system`, `departed` hoặc `blocked`. |

Record được cập nhật từ `in_system` sang `departed` khi job hoàn tất. Job đến
khi tổng số job trong hệ thống đã bằng `K` được ghi ngay với `outcome="blocked"`.

`get_statistics()` trả về:

| Key | Định nghĩa |
|---|---|
| `arrivals`, `accepted`, `blocked`, `departures`, `in_system` | Bộ đếm luồng job. |
| `P_block` | `blocked / arrivals`; bằng 0 nếu chưa có arrival. |
| `W`, `Wq` | Trung bình response/wait của các job đã departure. `None` nếu chưa có job hoàn tất. |
| `L`, `Lq` | Số job trung bình theo thời gian trong hệ thống/hàng chờ. |
| `busy_server_area` | Tích phân số server bận theo thời gian; bằng busy-time với single-server. |
| `mean_busy_servers` | Busy-server area chia cho thời gian mô phỏng. |
| `U` / `utilization` | Busy-server area / (c × duration); `None` nếu c vô hạn hoặc duration bằng 0. |
| `records` | Bản sao các record theo job. |

Các tích phân `L`, `Lq`, busy-server area tính từ thời điểm 0 đến `self.now`
khi mô phỏng kết thúc. Nếu event queue cạn trước `end_time`, core có thể kết
thúc tại thời điểm event cuối; muốn đo tới `end_time`, cần còn event tương lai
để dispatcher tiến clock tới horizon. Warm-up/reset thống kê hiện chưa được
tích hợp vào LP này.

## 4. Cấu hình và chạy bằng Simulation

Mỗi replication tạo một `Simulation` mới và các RNG stream riêng theo tên:

```python
from bkitevsim.core import Simulation, SimulationOptions
from models import MM1, MM1K, Source

options = SimulationOptions(end_time=10_000.0, seed=1, queue="heap")
sim = Simulation(options, models={"Source": Source, "MM1": MM1})
sim.create_lp(0, "Source", lam=5.0, target=1, rng=sim.rng("arrival"))
sim.create_lp(1, "MM1", mu=10.0, rng=sim.rng("service"))
run_stats = sim.run()
per_lp = sim.get_statistics()["lp_statistics"]
mm1_stats = per_lp[1]
```

Với M/M/1/K, đăng ký `MM1K` và truyền `K`:

```python
sim = Simulation(options, models={"Source": Source, "MM1K": MM1K})
sim.create_lp(0, "Source", lam=18.0, target=1, rng=sim.rng("arrival"))
sim.create_lp(1, "MM1K", K=20, mu=10.0, rng=sim.rng("service"))
```

`Source` nhận `max_jobs` tùy chọn để dừng sinh sau số job đã định; mặc định
nguồn tiếp tục sinh đến khi dispatcher chạm điều kiện kết thúc mô phỏng. Để tạo
trace xác định, có thể truyền `interarrival(rng)` cho `Source` và `service(rng)`
cho server. Các sampler này thay phân phối mặc định, chỉ dùng cho kiểm thử/trace.

## 5. API LP và quy tắc dùng core

- LP kế thừa `BkSysLogicalProcess`, cài `initialize()` và `handle_event(event)`.
- `self.now` là virtual time tại event hiện tại; dùng `self.schedule(delay, ...)`
  để lập lịch, không tăng clock bằng wall time.
- RNG mô hình lấy từ `Simulation.rng(name)`; không dùng RNG global.
- Không lập lịch event vào quá khứ, không dùng `asyncio.sleep(service_time)`.
- `Simulation.run()` một lần cho mỗi replication. Lấy thống kê LP qua
  `sim.get_statistics()["lp_statistics"][lp_id]` sau khi chạy.
- `trace_file` trong `SimulationOptions` bật CSV trace event của core.

## 6. Async và network

LP hàng đợi Dev 2 hiện là LP đồng bộ. Async scheduler/Future và lifecycle thuộc
Dev 4; network/routing thuộc Dev 3. Khi nối nhiều server, payload `Job` có thể
giữ `created_at` gốc trong khi mỗi station ghi `arrival_time` cục bộ.

## 7. Cần Dev 3/4 xác nhận

Bản hiện thực Dev 3: `models.Station` sử dụng interface LP đồng bộ ở mục 2.
Contract payload, thống kê, 4 preset và lệnh kiểm thử độc lập được mô tả tại
[`DEV3_MULTISERVER.md`](DEV3_MULTISERVER.md). Payload `Job` được giữ nguyên khi
chuyển sang LP tiếp theo; payload cũ không phải Job được bọc thành Job trước khi
chuyển tiếp. Thời gian của từng lượt qua station được lưu riêng.
Đây là contract của bản hiện thực hiện tại; các quyết định chung bên dưới vẫn cần nhóm thống nhất.

1. Mô hình hàng đợi viết bằng LP **đồng bộ** (đề xuất, đơn giản và nhanh) hay LP coroutine?
   Phần "asynchronous" của đề thể hiện ở đâu: (a) mô hình message service dùng LP coroutine với
   Future/timeout, và/hoặc (b) điều phối replication bằng asyncio.
2. Đã xác nhận Dev 2/3: dùng `Job(job_id, created_at, data)` xuyên suốt các station;
   Dev 4 cần xác nhận cách gắn Job với Future/completion notification.
3. Warm-up: LP tự bỏ record có `t_arrive < warmup_time`, hay event `WARMUP_END`?
4. Có cần thêm dispatcher thật sự song song không (câu Q2 hỏi giảng viên)?
5. Giảng viên có đồng ý cho nhóm sửa framework không (đề xuất gửi kèm `CORE_CHANGES.md`)?

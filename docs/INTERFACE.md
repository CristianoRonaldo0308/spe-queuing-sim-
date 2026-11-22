# Hợp đồng interface DES core (đề xuất v0.2 – cần Design 2 và Dev 2/3/4 chốt)

DES core là framework **bkitevsim** của giảng viên (đã sửa lỗi, xem `CORE_CHANGES.md`).
Mọi mô hình kế thừa lớp của framework; **không** viết lại Event/Queue/Dispatcher.
Thay đổi interface phải thống nhất trước (quy định mục 5 của bản phân công).

## 1. Event (FR-01)

```python
from bkitevsim.core import Event
Event(timestamp, sender_id, receiver_id, event_type, payload=None, priority=0)
```

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `timestamp` | float | ≥ 0, không NaN; `inf` hợp lệ |
| `sender_id`, `receiver_id` | int ≥ 0 | id LP; receiver phải tồn tại (mặc định `strict=True`) |
| `event_type` | str | quy ước tên ở mục 4 |
| `payload` | bất kỳ | đề xuất: job id (int) hoặc object `Job` |
| `priority` | int | số nhỏ xử lý trước khi trùng timestamp |
| `event_id` | str | uuid tự sinh |

Thứ tự xử lý: **(timestamp, priority, thứ tự lập lịch)**, giống nhau ở mọi dispatcher và queue.

## 2. LP đồng bộ – thứ Dev 2/3 dùng cho mô hình hàng đợi

```python
from bkitevsim.core import BkSysLogicalProcess

class Station(BkSysLogicalProcess):
    def __init__(self, lp_id, c, K, mu, rng, **kw):   # nhận tham số qua Simulation.create_lp
        super().__init__(lp_id)
        ...
    def initialize(self): ...                          # BẮT BUỘC (abstract) – có thể để trống
    def handle_event(self, event): ...                 # BẮT BUỘC
    def finalize(self): ...                            # tùy chọn – self.now = thời điểm kết thúc
    def get_statistics(self) -> dict: ...              # tùy chọn – Simulation.get_statistics() gom lại
```

Tiện ích có sẵn:
- `self.now`: thời gian ảo hiện tại (dispatcher đặt trước mỗi `handle_event`).
- `self.schedule(delay, event_type, receiver_id=None, payload=None, priority=0)`: tạo và gửi event
  tại `now + delay`, mặc định gửi cho chính mình. Nên dùng thay vì tự tạo `Event(...)`.
- `self.send_event(event)`: gửi event tự tạo.

### Được làm
- Lấy RNG từ `Simulation.rng(name)` rồi truyền vào LP qua tham số khởi tạo:
  `sim.create_lp(1, "Station", ..., rng=sim.rng("service"))`.
  Mỗi tên là một stream độc lập, xác định từ `(seed, tên)`. Trong network: `"service:<lp_id>"`, `"routing"`.

### Không được làm
- `import random` toàn cục, `random.seed()`, `time.time()`, `asyncio.sleep(service_time)`.
- Tự sửa `local_virt_time` (trừ `elapse_virt_time` theo cách framework cho phép).
- Lập lịch vào quá khứ (→ `CausalityError`).
- Import code mô hình từ trong `bkitevsim/` (NFR-5).

## 3. Chạy mô phỏng – thứ Dev 4 dùng

```python
from bkitevsim.core import Simulation, SimulationOptions

opts = SimulationOptions(
    end_time=10_000.0,
    dispatcher="sequential",         # hoặc "distributed_sequential"
    queue="ladder",                  # hoặc "heap"
    bucket_width=0.1,
    seed=1,                          # replication r -> seed=r
    strict=True,
    trace_file=None,                 # "trace.csv" để ghi trace (FR-18)
)
sim = Simulation(opts, models={"Source": Source, "Station": Station, "Sink": Sink})
sim.create_lp(0, "Source", lam=9.0, target=1, rng=sim.rng("arrival"))
sim.create_lp(1, "Station", c=2, K=20, mu=10.0, rng=sim.rng("service"))
stats = sim.run()                    # mỗi Simulation chỉ run() một lần = 1 replication
per_lp = sim.get_statistics()["lp_statistics"]
```

`stats` gồm: `events_processed`, `events_dropped`, `final_time`, `wall_time`.

## 4. Quy ước tên event (đề xuất)

| event_type | Gửi từ → tới | priority |
|---|---|---|
| `GENERATE` | Source → chính nó | 0 |
| `ARRIVAL` | Source/Station → Station | 1 |
| `DEPARTURE` | Station → chính nó (hết phục vụ) | 0 |
| `ROUTE` / `ARRIVAL` | Station → Station kế (network) | 1 |
| `WARMUP_END` | Dev 4 → mọi LP (nếu chọn reset thống kê bằng event) | -1 |

DEPARTURE có priority nhỏ hơn ARRIVAL → khi trùng thời điểm, job rời trước, job đến thấy server rảnh.

## 5. LP coroutine – cho phần async của Dev 4

`BkSysCoLogicalProcess` + `BkSysCoEventLoop` (tự chọn khi có LP coroutine):
`await self.advance_time(dt)`, `await self.wait_until(t)`, `await self.wait_for(type, timeout=vt)`,
`await self.wait_for_multiple([...], timeout=vt)`. **Timeout là thời gian ảo.**
Mọi thời gian chờ do scheduler điều khiển; không dùng `asyncio.sleep(x>0)` trong LP.

Gợi ý cho Dev 4: replication chạy song song bằng `asyncio.TaskGroup` / `asyncio.gather` ở tầng ngoài
(mỗi task tạo `Simulation` riêng với seed riêng, chạy trong `asyncio.to_thread` hoặc process pool),
còn Future/completion notification dùng `BkSysCoEventLoop.create_future()` bên trong mô hình.

## 6. Điểm cần chốt trong buổi họp

Bản hiện thực Dev 3: `models.Station` sử dụng interface LP đồng bộ ở mục 2.
Contract payload, thống kê, 4 preset và lệnh kiểm thử độc lập được mô tả tại
[`DEV3_MULTISERVER.md`](DEV3_MULTISERVER.md). Payload ARRIVAL được giữ nguyên khi
chuyển sang LP tiếp theo; thời gian của từng lượt qua station được lưu riêng.
Đây là contract của bản hiện thực hiện tại; các quyết định chung bên dưới vẫn cần nhóm thống nhất.

1. Mô hình hàng đợi viết bằng LP **đồng bộ** (đề xuất, đơn giản và nhanh) hay LP coroutine?
   Phần "asynchronous" của đề thể hiện ở đâu: (a) mô hình message service dùng LP coroutine với
   Future/timeout, và/hoặc (b) điều phối replication bằng asyncio.
2. Payload: chỉ job id hay object `Job(id, t_arrive, ...)` (Dev 2 định nghĩa trong `models/`)?
3. Warm-up: LP tự bỏ record có `t_arrive < warmup_time`, hay event `WARMUP_END`?
4. Có cần thêm dispatcher thật sự song song không (câu Q2 hỏi giảng viên)?
5. Giảng viên có đồng ý cho nhóm sửa framework không (đề xuất gửi kèm `CORE_CHANGES.md`)?

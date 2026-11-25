# User Manual – phần DES core (bkitevsim)

Phần hướng dẫn sử dụng DES core, thuộc User Manual chung của dự án.

## 1. Yêu cầu
- Python 3.10 trở lên. Core chỉ dùng thư viện chuẩn.
- Pytest chạy các test core. Bộ test chung dùng thêm SciPy để kiểm tra CI 95% và Ruff để lint.

## 2. Cài đặt

```bash
git clone <repo-url>
cd spe-queuing-sim
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install pytest ruff scipy
```

**Mọi lệnh chạy từ thư mục gốc repo** (để Python tìm thấy `bkitevsim`, `examples`…).

## 3. Kiểm tra nhanh

| Mục đích | Lệnh (Windows/macOS/Linux) | Có `make` |
|---|---|---|
| Toàn bộ test | `python -m pytest` | `make test` |
| Ví dụ mẫu của giảng viên | `python -m apps.synchronous_sequential_app`<br>`python -m apps.distributed_sequential_app`<br>`python -m scenarios.coroutine_network_sim` | `make samples` |
| M/M/1 so với lý thuyết | `python -m examples.mm1_smoke` (thêm `--lam 9 --end 50000`, `--dispatcher distributed_sequential`, `--queue heap`) | `make mm1` |
| M/M/1/K so với lý thuyết | `python -m examples.mm1k_smoke --capacity 20 --lam 18 --mu 10` | – |
| Trace D/D/1 so tính tay | `python -m examples.trace_dd1` → `trace_dd1.csv` | `make trace` |
| Benchmark queue | `python -m benchmarks.bench_queue` | `make bench` |

## 4. Viết một mô hình

```python
from bkitevsim.core import BkSysLogicalProcess, Simulation, SimulationOptions

class Pinger(BkSysLogicalProcess):
    def __init__(self, lp_id, rate, rng, **kw):
        super().__init__(lp_id)
        self.rate, self.rng, self.count = rate, rng, 0

    def initialize(self):
        self.schedule(self.rng.expovariate(self.rate), "PING")

    def handle_event(self, event):
        self.count += 1
        self.schedule(self.rng.expovariate(self.rate), "PING")

    def get_statistics(self):
        return {"pings": self.count}

sim = Simulation(SimulationOptions(end_time=100.0, seed=1), models={"Pinger": Pinger})
sim.create_lp(0, "Pinger", rate=1.0, rng=sim.rng("ping"))
print(sim.run())
print(sim.get_statistics()["lp_statistics"])
```

Ví dụ đầy đủ hai LP (Source → Server): `examples/mm1_smoke.py`.

## 5. Tùy chọn `SimulationOptions`

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `end_time` | 100.0 | Dừng khi event kế tiếp có timestamp > end_time |
| `dispatcher` | `"sequential"` | hoặc `"distributed_sequential"` (mỗi LP một queue). Nếu có LP coroutine, tự dùng `BkSysCoEventLoop` |
| `queue` | `"ladder"` | hoặc `"heap"` |
| `bucket_width` | 1.0 | Độ rộng bucket của LadderQueue; nên ≈ khoảng cách trung bình giữa hai event |
| `seed` | 0 | Hạt giống cho `sim.rng(name)` |
| `strict` | True | Lỗi khi gửi event tới LP không tồn tại (False: bỏ qua và đếm `events_dropped`) |
| `trace_file` | None | Đường dẫn CSV để ghi trace |

## 6. Đọc trace

```
seq,time,event_type,sender_id,receiver_id,priority,payload
1,1.0,GENERATE,0,0,0,
2,1.0,ARRIVAL,0,1,1,1
```
`seq` là thứ tự xử lý; cột `time` không bao giờ giảm.

## 7. Lỗi thường gặp

| Thông báo | Nguyên nhân | Cách sửa |
|---|---|---|
| `ModuleNotFoundError: bkitevsim` / `examples` | Chạy lệnh ngoài thư mục gốc repo | `cd` về thư mục gốc, dùng `python -m ...` |
| `CausalityError` | Lập lịch event về quá khứ | Chỉ dùng `schedule(delay >= 0)` hoặc timestamp ≥ `self.now` |
| `UnknownReceiverError` | Sai `receiver_id` hoặc quên `create_lp` | Kiểm tra id |
| `ValueError: LP id … already exists` | Trùng id khi `create_lp` | Dùng id khác |
| `RuntimeError: … run() can be called only once` | Gọi `run()` 2 lần | Tạo `Simulation` mới cho mỗi replication |
| Cùng seed mà kết quả khác | Dùng `random` toàn cục | Dùng `sim.rng(...)` truyền vào LP |

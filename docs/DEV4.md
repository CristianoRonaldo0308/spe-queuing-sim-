# Chạy và đọc phần Dev 4

Chạy các lệnh sau từ thư mục gốc repo bằng Python 3.10 trở lên. Trên Windows có thể thay `python` bằng `.\.venv\Scripts\python.exe` nếu đã tạo môi trường riêng.

```powershell
python -m async_layer.completion_demo
python -m analysis configs/mm1_smoke.json
python -m analysis configs/mm1k.json
python -m analysis configs/mm1_smoke.json --output results.json
python -m pytest tests/test_dev4.py -v
```

## Demo bất đồng bộ (FR-10–12)

1. `run_demo()` tạo bộ lập lịch BkiTevSim và đăng ký hai thành phần mô phỏng, Client và Worker.
2. `Client.coroutine_run()` tạo một Future cho mỗi yêu cầu, đặt lịch `REQUEST` cho Worker và `DEADLINE` cho chính Client. Client tạm dừng qua `wait_until(6.0)` để bộ lập lịch có thể giao các sự kiện trong ví dụ.
3. `Worker.handle_event()` nhận yêu cầu và đặt lịch gửi `DONE` kèm mã yêu cầu. Việc đặt lịch này mô phỏng thời gian xử lý.
4. `Client.handle_event()` lấy Future theo mã yêu cầu. `DONE` điền kết quả qua `set_result()`; `DEADLINE` ghi lỗi qua `set_exception()`. Xóa mục khỏi bảng chờ ngay khi xử lý để phản hồi trùng hoặc muộn được bỏ qua. Nếu hai sự kiện trùng mốc ảo, demo ưu tiên deadline.
5. Khi đến cuối ví dụ, Client đọc hai Future đã hoàn tất. Tại `t=2` B thành công, tại `t=4` A hết hạn và tại `t=5` phản hồi muộn của A bị bỏ qua.

## CLI, chạy lặp và thống kê (FR-15–17)

`analysis/__main__.py` đọc cấu hình JSON, tạo một `Simulation` mới cho mỗi seed với model M/M/1 hoặc M/M/1/K của Dev 2, rồi xuất kết quả mô phỏng và lý thuyết cho `W`, `Wq`, `L`, `Lq`, `U` và `P_block`. `analysis/replications.py` có hàm điều phối nhiều lần chạy độc lập và hàm tổng hợp mean, CI 95% Student t. Dùng `model: "mm1"` (hoặc tên cũ `"mm1_smoke"`) với `lam < mu`. Với `model: "mm1k"`, đặt `capacity` bằng sức chứa toàn hệ thống, tính cả job đang phục vụ.

Config mặc định chạy một seed để kiểm tra từ cấu hình tới kết quả. Để chạy nhiều lần, thêm các seed khác nhau vào `seeds`; ví dụ `[42, 43, 44]`. Cài SciPy để tính CI bằng `python -m pip install scipy`. Nếu muốn điều phối đồng thời qua các thread, đặt `workers` lớn hơn 1. `workers` mặc định là 1.

`summary.<metric>.n` là số lần chạy có đủ dữ liệu cho chỉ số đó. CI cần ít nhất hai giá trị. CLI trả `null` cho CI nếu chỉ có một giá trị. Kết quả M/M/1 dựa trên các job đã hoàn thành và số liệu ví dụ không có giai đoạn warm-up, vì vậy đây là bài kiểm tra luồng tích hợp.

Dev 3 đã mở rộng CLI với `mm_inf`, `mm_n_n` (n), `mm_c` (c), `mm_c_k` (c, K),
có config mẫu cùng tên trong configs/. Mọi cấu hình chạy Source → Station → Sink;
`runs[].metrics` là thống kê station, `runs[].sink_metrics` là thống kê end-to-end.
U của M/M/∞ không xác định và xuất null. `summary_notes` ghi số replication thiếu
dữ liệu; summary giữ cách dùng các mẫu có dữ liệu của Dev 4.

Phần còn lại gồm warm-up, báo cáo thí nghiệm và adapter nối Future với completion
của Station. Demo async ở trên vẫn chạy độc lập với các mô hình hàng đợi.

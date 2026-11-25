# Báo cáo Dev 3 — Định tuyến mạng bốn trạm

Mô hình theo Hình 1 trang 3 của đề và slide 4 trong bài giảng *Queuing network*.
Nguồn Poisson sinh 4 job/s đến I/O. Bốn trạm dùng một server, FCFS, hàng chờ vô hạn,
thời gian phục vụ mũ và thời gian chuyển giữa hai trạm bằng 0.

| Trạm (LP) | Thời gian phục vụ trung bình (s) | Đích sau mỗi lượt hoàn tất |
|---|---:|---|
| CPU (1) | 0,04 | Printer 50%, Disk 50% |
| Printer (2) | 0,03 | CPU 100% |
| Disk (3) | 0,06 | CPU 60%, Sink 40% |
| I/O (4) | 0,05 | CPU 100% |

## Trước và sau khi sửa

Trước commit `8a3b9b0`, mỗi Station chỉ chuyển job tới một `next_station` cố định hoặc
kết thúc job tại trạm. Có thể nối các trạm theo tuyến, nhưng CPU và Disk chưa chọn được
đích theo xác suất sau mỗi lượt phục vụ.

Từ commit `8a3b9b0`, CPU và Disk dùng `StationRouter` để rẽ nhánh theo bảng trên.
I/O và Printer dùng đích cố định là CPU. Dev 4 có thể chạy mạng hoàn chỉnh từ gốc repo
bằng `python -m examples.four_node_network`. [Ví dụ dựng mạng](../examples/four_node_network.py)

## API của Station

Dev 4 có thể truyền `router=StationRouter({2: 0.5, 3: 0.5}, sim.rng("route:cpu"))` khi tạo CPU.
Khóa là ID nguyên của LP đích đã đăng ký trong mô phỏng. Router kiểm tra miền xác suất
và tổng mỗi hàng bằng 1 (dung sai tuyệt đối 1e-12). Ví dụ dùng stream riêng cho định tuyến
và phục vụ tại mỗi trạm. Trạm một đích dùng `next_station`. Mỗi DEPARTURE chỉ phát
một ARRIVAL tới đích đã chọn, giữ nguyên Job. Mỗi lần quay lại CPU tạo record lượt ghé
mới. Đếm trường `routed_to` trên các record hoàn tất để kiểm tra tỉ lệ rẽ nhánh.
Job bị từ chối ở mô hình hữu hạn không được chuyển tiếp.

## Bàn giao cho Dev 4 — tích hợp CLI JSON

- [x] **Đọc cấu hình mạng.** Nhận λ đầu vào, μ của từng trạm, xác suất nhánh, seed,
  warm-up và thời điểm dừng. Bảng trên ghi thời gian phục vụ trung bình bằng giây;
  tham số `mu` truyền vào Station bằng nghịch đảo của giá trị đó.
- [x] **Dựng mạng cho từng replication.** Tạo Source, bốn Station và Sink theo ví dụ,
  ánh xạ tên trạm trong JSON sang ID nguyên, kiểm tra mọi đích đều tồn tại và cấp
  stream RNG riêng cho từng router. Giữ các cấu hình một trạm đang dùng.
- [x] **Xuất kết quả cho Test 3.** Với mỗi seed, xuất throughput và U theo trạm,
  throughput và W đầu cuối của Sink cùng cửa sổ đo. Kiểm tra tích hợp bằng cách
  chạy CLI với cùng seed, stream RNG và tham số như ví dụ, rồi đối chiếu các
  chỉ số với bảng kết quả bên dưới.

Chạy `python -m analysis configs/four_node_network.json --output results/four_node_network.json`.
Xem cấu trúc cấu hình và kết quả trong [hướng dẫn Dev 4](DEV4.md#mạng-bốn-trạm).

## Verification

Chạy `python -m pytest tests/test_station_routing.py` từ gốc repo. Trace một job có
thời gian phục vụ 1 s tại mỗi lượt, sinh lúc t=1. Job qua
I/O → CPU → Printer → CPU → Disk → CPU → Disk → Sink.
Ba lượt CPU diễn ra ở [2,3], [4,5], [6,7]; Sink nhận đúng một job tại t=8, W=7 s.
Test còn kiểm tra giá trị ngay tại ranh giới xác suất, nhánh xác suất 0, seed,
cấu hình xác suất sai và xung đột giữa router và đích cố định.

## Đối chiếu thí nghiệm

Chạy `python -m examples.four_node_network`. Seed 42, warm-up 250 s, dừng ở 2500 s.
Trong baseline ổn định, cân bằng luồng cho x_CPU = 4 + x_Printer + 0,6 x_Disk,
x_Printer = x_Disk = 0,5 x_CPU. Mức sử dụng bằng tốc độ lượt ghé nhân thời gian
phục vụ trung bình. Kết quả lần chạy:

| Trạm | Lượt hoàn tất/s lý thuyết | Mô phỏng | U lý thuyết | U mô phỏng |
|---|---:|---:|---:|---:|
| CPU | 20 | 19,6871 | 0,80 | 0,7916 |
| Printer | 10 | 9,8387 | 0,30 | 0,2942 |
| Disk | 10 | 9,8484 | 0,60 | 0,5910 |
| I/O | 4 | 3,9618 | 0,20 | 0,2017 |

Sink nhận 3,9636 job/s (lý thuyết 4), W đầu cuối quan sát 1,4492 s.
Đây là một replication. Test 3 có thể dùng ví dụ làm baseline để khảo sát
warm-up, chạy nhiều seed độc lập và lập khoảng tin cậy cho từng chỉ số.
CLI JSON chạy mạng bốn trạm và xuất số liệu theo seed để dùng trong bước này.

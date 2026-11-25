# Cập nhật của Dev 3 cho nhóm — từ sáu hàng đợi đến mạng bốn trạm

**Team có thể chạy mạng của thầy ngay trên `main`.** Theo phân công ban đầu, mình phụ trách bốn mô hình M/M/∞, M/M/n/n, M/M/c và M/M/c/K, dùng chung Station với hai mô hình của Dev 2. Sau khi đối chiếu mã nguồn với sơ đồ của thầy, mình đã bổ sung cách chuyển job giữa các trạm và chạy thử toàn mạng. Phần routing nằm trong commit `8a3b9b0`, đã vào `main` qua [PR #5](https://github.com/CristianoRonaldo0308/spe-queuing-sim-/pull/5).

**Việc cần nhóm chốt:** mình đã tự thực hiện phần bổ sung và kiểm thử ban đầu. Mình đề xuất Design xác nhận cấu hình dưới đây, Dev 4 tích hợp vào CLI JSON, còn Test 3 đối chiếu mô phỏng với lý thuyết qua nhiều lần chạy. Đây là đề xuất phân công để mọi người cùng review.

Từ thư mục gốc của bản `main` có PR #5, chạy:

```bash
python -m examples.four_node_network
python -m pytest tests/test_station_routing.py
```

Lệnh đầu in throughput và mức sử dụng từng trạm, cùng throughput và thời gian phản hồi đầu cuối tại Sink. Lệnh sau kiểm tra đường đi của job. Ở lần kiểm tra commit routing, cả 277 test của repo đạt và Ruff báo sạch.

## Vì sao mình bổ sung routing

Trong bản `fc0ca3c`, mỗi Station có một `next_station` cố định. Cách này đủ để nối I/O với CPU. Tuy nhiên, sau mỗi lượt phục vụ ở CPU, sơ đồ của thầy cho phép cùng một job đi đến Printer ở lượt này và Disk ở lượt khác. Chỉ một đích cố định thì không thể tái hiện hành vi đó.

Mình đối chiếu ba tài liệu nhóm đã có:

- **Đề `hk261_dasyn_asspe.pdf`, mục 2.2, Hình 1 trang 3** minh họa đường đi Source → I/O → CPU, các nhánh Printer/Disk và đường quay về CPU hoặc ra Sink.
- **Slide `pe5-queueing-network.pdf`, trang 4** cho tốc độ đến, thời gian phục vụ và xác suất trên từng nhánh. Trang 14–17 trình bày mạng Jackson mở và phương trình cân bằng luồng dùng để tính kết quả kỳ vọng.
- **Thiết kế nhóm `Design2_diagrams_prototype_Hai (1)/diagrams/class_diagram.mmd`** đã vẽ quan hệ Station → Router. Phần mình hiện thực cho phép mỗi trạm rẽ nhánh giữ một hàng xác suất chuyển đích.

## Cấu hình đã chạy và cách đọc thông số

Nguồn Poisson sinh 4 job/s đến I/O. Bốn trạm dùng một server, FCFS, hàng chờ vô hạn,
thời gian phục vụ mũ và thời gian chuyển giữa hai trạm bằng 0.

| Trạm (LP) | Thời gian phục vụ trung bình (s) | Đích sau mỗi lượt hoàn tất |
|---|---:|---|
| CPU (1) | 0,04 | Printer 50%, Disk 50% |
| Printer (2) | 0,03 | CPU 100% |
| Disk (3) | 0,06 | CPU 60%, Sink 40% |
| I/O (4) | 0,05 | CPU 100% |

Trong bản đã chạy, CPU và Disk dùng `StationRouter`; I/O và Printer dùng đích cố định.
Nếu nhóm dùng ký hiệu ngắn trong Test Plan, mình đề xuất ghi rõ `p = P(CPU → Printer) = 0,5`
và `q = P(Disk → Sink) = 0,4`. Hai xác suất thuộc hai trạm khác nhau.
[Ví dụ dựng mạng](../examples/four_node_network.py)

## API của Station

Dev 4 có thể truyền `router=StationRouter({2: 0.5, 3: 0.5}, sim.rng("route:cpu"))` khi tạo CPU.
Khóa là ID nguyên của LP đích đã đăng ký trong mô phỏng. Router kiểm tra miền xác suất
và tổng mỗi hàng bằng 1 (dung sai tuyệt đối 1e-12). Ví dụ dùng stream riêng cho định tuyến
và phục vụ tại mỗi trạm. Trạm một đích dùng `next_station`. Mỗi DEPARTURE chỉ phát
một ARRIVAL tới đích đã chọn, giữ nguyên Job. Mỗi lần quay lại CPU tạo record lượt ghé
mới. Đếm trường `routed_to` trên các record hoàn tất để kiểm tra tỉ lệ rẽ nhánh.
Job bị từ chối ở mô hình hữu hạn không được chuyển tiếp.

## Việc tiếp theo đề xuất cho Dev 4 — tích hợp CLI JSON

- [ ] **Đọc cấu hình mạng.** Nhận λ đầu vào, μ của từng trạm, xác suất nhánh, seed,
  warm-up và thời điểm dừng. Bảng trên ghi thời gian phục vụ trung bình bằng giây;
  tham số `mu` truyền vào Station bằng nghịch đảo của giá trị đó.
- [ ] **Dựng mạng cho từng replication.** Tạo Source, bốn Station và Sink theo ví dụ,
  ánh xạ tên trạm trong JSON sang ID nguyên, kiểm tra mọi đích đều tồn tại và cấp
  stream RNG riêng cho từng router. Giữ các cấu hình một trạm đang dùng.
- [ ] **Xuất kết quả cho Test 3.** Với mỗi seed, xuất throughput và U theo trạm,
  throughput và W đầu cuối của Sink cùng cửa sổ đo. Kiểm tra tích hợp bằng cách
  chạy CLI với cùng seed, stream RNG và tham số như ví dụ, rồi đối chiếu các
  chỉ số với bảng kết quả bên dưới.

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
CLI JSON chung của Dev 4 hiện phục vụ các mô hình một trạm.

## Đề xuất cho Design và Test 3

- **Design** đối chiếu bảng trạm và chiều các nhánh với Hình 1, xác nhận bộ số trang 4 là cấu hình chuẩn để cả nhóm cùng dùng. Nếu thay tham số cho thí nghiệm, ghi rõ cấu hình nào đã thay.
- **Test 3** có thể chạy ví dụ ngay trên `main`. Mốc đầu tiên là 4 job mới/s nhưng khoảng 20 lượt CPU/s vì một job có thể quay lại CPU nhiều lần. Sau đó khảo sát warm-up, chạy nhiều seed độc lập và báo cáo trung bình cùng khoảng tin cậy 95% từ các lần chạy. Bảng một seed ở trên là bằng chứng chạy thử ban đầu.
- **Dev 3 (mình)** đã cung cấp router, ví dụ và trace kiểm thử. Nếu kết quả tích hợp lệch, có thể dùng cùng seed và cấu hình để đối chiếu từng trạm với ví dụ trước khi kiểm tra phần tổng hợp thống kê.

# Giới hạn còn lại của framework (chưa sửa)

Các điểm dưới đây đã biết nhưng chưa sửa: hoặc không ảnh hưởng tới mô hình hàng đợi, hoặc thuộc
phần việc của người khác. Ghi lại để Test 2 và Dev 4 nắm, và để đưa vào báo cáo cho trung thực.

| # | Vị trí | Mô tả | Ảnh hưởng | Ai xử lý |
|---|---|---|---|---|
| K1 | `BkSysCoEventLoop._run_async` | Dùng `await asyncio.sleep(0)` ×3 sau mỗi bước để "cho coroutine chạy". Một coroutine cần nhiều hơn 3 lần nhường trước khi tới điểm chờ có thể bị bỏ lỡ lượt ở thời điểm đó. | Mô hình coroutine phức tạp | Dev 4 (nếu dùng LP coroutine) |
| K2 | `BkSysCoEventLoop` | Luôn dùng LadderQueue qua `PriorityQueue`; chưa nhận tùy chọn `queue="heap"`. | Chỉ ảnh hưởng benchmark | Dev 1 (nếu cần) |
| K3 | `BkSysCoEventLoop` | Khi event và timeout cùng đúng một thời điểm ảo, timeout thắng. | Quy ước – cần ghi trong đặc tả | Design 2 |
| K4 | `SimulationOptions` | `log_level`, `log_file`, `stats_file`, `verbose`, `model_params` được lưu nhưng framework không dùng. | Dev 4 tự cấu hình logging/xuất file | Dev 4 |
| K5 | `Simulation.create_lps` | Luôn đánh id 0..n−1; gọi 2 lần sẽ trùng id (giờ báo lỗi thay vì ghi đè). | Dùng `create_lp` với id tự chọn | – |
| K6 | `DistributedEventDispatcher` | Chọn event kế tiếp bằng cách duyệt mọi LP: O(số LP) mỗi event. | Chậm khi có hàng trăm LP; với mô hình của nhóm (≤ 10 LP) không đáng kể | – |
| K7 | `LadderQueue` | Hiệu năng phụ thuộc `bucket_width`: bucket quá rộng → chèn O(k) trong bucket. Benchmark: N=10^5, bw=1 chậm gấp ~3 lần heap. | Chọn `bucket_width` ≈ khoảng cách trung bình giữa 2 event, hoặc `queue="heap"` | Test 3 (ghi vào thí nghiệm) |
| K8 | `Event` | `@dataclass(order=True)` so sánh theo (timestamp, sender_id, receiver_id, event_type), **không** theo priority. Queue không dùng phép so sánh này nên không ảnh hưởng; chỉ đừng `sorted(events)` rồi coi đó là thứ tự xử lý. | Nhỏ | – |
| K9 | `LICENSE` | Chỉ cho phép dùng/sửa để học trong môn CO3007 → giữ repo **private**. | Pháp lý | Cả nhóm |

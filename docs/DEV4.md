# Hướng dẫn chạy mô phỏng và thí nghiệm

## Hướng dẫn sử dụng

Chạy từ thư mục gốc repo với Python 3.10 trở lên. Cài SciPy để tính khoảng tin cậy và pytest để chạy kiểm thử.

```powershell
python -m pip install scipy pytest
python -m analysis configs/mm_c_k.json --output results/demo.json
python -m pytest tests/test_queue_integration.py tests/test_dev4.py -v
```

Bỏ `--output` để in JSON ra terminal. Chọn một trong sáu cấu hình mẫu. `lam` là tốc độ đến, `mu` là tốc độ phục vụ của mỗi server. Chúng dùng cùng một đơn vị thời gian.

| Mô hình | Config mẫu | Tham số riêng |
|---|---|---|
| M/M/1 | `mm1_smoke.json` | — |
| M/M/1/K | `mm1k.json` | `capacity` |
| M/M/∞ | `mm_inf.json` | — |
| M/M/n/n | `mm_n_n.json` | `n` |
| M/M/c | `mm_c.json` | `c` |
| M/M/c/K | `mm_c_k.json` | `c`, `K` |

`K` tính cả job đang được phục vụ. Với hàng đợi vô hạn có số server hữu hạn, phép đối chiếu trạng thái ổn định yêu cầu `lam < c * mu`.

- `runs[].metrics` ghi số liệu Station của từng seed. `runs[].sink_metrics` ghi số job hoàn thành và thời gian đầu cuối tại Sink.
- `theory` chứa giá trị tham chiếu ở trạng thái ổn định. `summary` chứa số lần chạy có dữ liệu, trung bình và CI 95% Student t. Một seed cho CI bằng `null`. M/M/∞ có `U` bằng `null` vì không có tổng số server hữu hạn.
- Chạy `python -m async_layer.completion_demo` để xem năm Client gửi job đồng thời vào một Station. Mỗi Client chờ một Future do event loop tạo qua `wait_for`. Adapter gửi phản hồi khi Station hoàn tất hoặc từ chối job. Nhật ký cho thấy coroutine tiếp tục tại đúng thời điểm phản hồi hoặc deadline.

| Job | Kết quả quan sát theo thời gian mô phỏng |
|---|---|
| A | Hết hạn tại t=4. Phản hồi hoàn tất tại t=5 bị bỏ qua. |
| B | Station hoàn tất và Client tiếp tục tại t=2. Deadline tại t=3 bị bỏ qua. |
| C | Yêu cầu chờ bị hủy tại t=1. Phản hồi hoàn tất tại t=3 bị bỏ qua. |
| D | Lỗi giao tiếp giả lập được báo tại t=1. Phản hồi hoàn tất tại t=3 bị bỏ qua. |
| E | Bị từ chối tại t=0 vì cả bốn server bận và hệ thống không có chỗ chờ. |

Hủy và lỗi trong kịch bản kết thúc việc chờ của Client. Station vẫn xử lý job đã nhận. Deadline có ưu tiên cao hơn phản hồi nếu trùng thời điểm. Kịch bản này chạy trên event loop coroutine của BkiTevSim. CLI thí nghiệm dùng các mô hình hàng đợi và bộ điều phối được chọn trong JSON.

### Mạng bốn trạm

```powershell
python -m analysis configs/four_node_network.json --output results/four_node_network.json
python -m examples.four_node_network
```

Cấu hình mẫu dùng seed 42, warm-up 250 s và kết thúc tại 2500 s để so với
[baseline Dev 3](DEV3_ROUTING.md). Source đến `IO` với tốc độ `lam`.
`station_mu` khai báo tốc độ phục vụ của từng trạm (job/s), bằng nghịch đảo
thời gian phục vụ trung bình. Ví dụ CPU có thời gian trung bình 0,04 s nên
`station_mu.CPU = 25`. Dùng tên `CPU`, `Printer`, `Disk`, `IO` và
`Sink` trong `routes`. Mỗi hàng xác suất phải cộng thành 1.

Thêm seed khác nhau vào `seeds` để chạy nhiều replication. Mỗi phần tử
`runs` chứa `measurement_window` (mốc bắt đầu và độ dài cửa sổ đo),
`station_metrics` (throughput và `U` từng trạm) và `sink_metrics`
(throughput, `W` đầu cuối tính từ lúc Source tạo job và số job hoàn tất).
Nếu chưa có mẫu hợp lệ để tính `W`, JSON ghi `null`. Test 3 có thể dùng
số liệu theo seed này để tính khoảng tin cậy của mạng.

### Kiến trúc luồng bất đồng bộ

```mermaid
classDiagram
    BkSysCoLogicalProcess <|-- Client
    BkSysCoLogicalProcess <|-- ReplyStation
    Station <|-- ReplyStation
    BkSysCoEventLoop o-- BkSysCoLogicalProcess : quản lý LP
    Client ..> ReplyStation : ARRIVAL chứa Job
    ReplyStation ..> Client : REPLY
```

Client gửi `ARRIVAL` rồi nhường quyền điều khiển tại `await`. Khi Station xử lý
`DEPARTURE` hoặc hàng đợi đầy, adapter lập lịch `REPLY` cho Client tương ứng.
Bộ lập lịch giao sự kiện và giải quyết Future ở timestamp của sự kiện đầu tiên
đến Client. Client tiếp tục ngay tại mốc thời gian mô phỏng đó.

| Hạng mục | Bằng chứng kiểm tra |
|---|---|
| Hoàn tất, timeout, hủy, lỗi liên lạc và từ chối khi đầy | `test_virtual_completion_deadline_and_ignored_replies` |
| Deadline trùng thời điểm với completion | `test_deadline_wins_over_station_completion_at_the_same_time` |
| Giữ job qua mốc warm-up và cắt đúng cửa sổ đo | `test_warmup_keeps_pending_jobs_and_clips_observation_window` |
| Replication có nhiều worker tái lập kết quả theo seed | `test_threaded_replications_match_sequential` |
| Khoảng tin cậy Student t | `test_student_t_interval` |

## Mô tả thí nghiệm

**Câu hỏi.** Với ba server, tăng sức chứa từ 6 lên 9 làm thay đổi tỉ lệ từ chối và thời gian chờ bao nhiêu?

Giữ `lam=12`, `mu=5` trên mỗi server, `c=3` và cùng 10 seed cho mỗi cấu hình. Tải chào trên tổng công suất là 0,8. Mỗi lần chạy khởi tạo hàng đợi rỗng, bỏ 500 đơn vị đầu và đo đến thời điểm 5.500.

```powershell
python -m analysis configs/mm_c_k_experiment.json --output results/mmck_k6.json
python -m analysis configs/mm_c_k_experiment_k9.json --output results/mmck_k9.json
```

So sánh `P_block`, `Wq` và throughput giữa hai cấu hình. Với từng chỉ số, ghi trung bình, CI 95% và giá trị lý thuyết để Test 3 đối chiếu. Hai cấu hình dùng cùng seed để so sánh theo cặp. CI của từng cấu hình dành cho trung bình của cấu hình đó.

| K | Chỉ số | Trung bình | CI 95% | Lý thuyết |
|---:|---|---:|---:|---:|
| 6 | Tỉ lệ từ chối | 9,00% | [8,89%; 9,10%] | 9,02% |
| 9 | Tỉ lệ từ chối | 3,91% | [3,79%; 4,02%] | 3,93% |
| 6 | Thời gian chờ | 0,05818 | [0,05760; 0,05875] | 0,05833 |
| 9 | Thời gian chờ | 0,10957 | [0,10805; 0,11109] | 0,10997 |
| 6 | Throughput | 10,91474 | [10,90044; 10,92904] | 10,91787 |
| 9 | Throughput | 11,52540 | [11,51633; 11,53447] | 11,52888 |

Trong thí nghiệm này, tăng sức chứa giảm từ chối khoảng 5,09 điểm phần trăm, đồng thời thời gian chờ tăng khoảng 0,0514 đơn vị thời gian.
Giá trị lý thuyết nằm trong cả sáu khoảng tin cậy ở bảng. Đây là đối chiếu
định lượng với mô hình M/M/c/K ở trạng thái ổn định cho workload sinh theo
phân phối mũ. Các khoảng tin cậy trong bảng ước lượng trung bình riêng của
từng cấu hình. Chênh lệch nêu trên là hiệu hai trung bình quan sát.

![So sánh ba chỉ số giữa hai mức sức chứa](mmck-capacity.svg)

### Kiểm tra độ nhạy warm-up

Giữ nguyên 10 seed và cửa sổ đo 5.000 đơn vị. Trong mỗi cấu hình, thử
`(warmup_time, end_time)` bằng `(250, 5250)`, `(500, 5500)` và `(1000, 6000)`.
Lệnh chạy giữ nguyên. Trong file JSON dùng để kiểm tra, chỉ đổi hai trường này.

| K | Warm-up | Tỉ lệ từ chối | Thời gian chờ | Throughput |
|---:|---:|---:|---:|---:|
| 6 | 250 | 8,975% | 0,05812 | 10,91348 |
| 6 | 500 | 8,998% | 0,05818 | 10,91474 |
| 6 | 1000 | 9,019% | 0,05831 | 10,90932 |
| 9 | 250 | 3,886% | 0,10907 | 11,52366 |
| 9 | 500 | 3,907% | 0,10957 | 11,52540 |
| 9 | 1000 | 3,915% | 0,10989 | 11,52148 |

Trong mỗi cấu hình, trải rộng của tỉ lệ từ chối nhỏ hơn 0,05 điểm phần trăm
và trải rộng của thời gian chờ nhỏ hơn 0,001 đơn vị. Cả ba mốc giữ cùng kết luận
về sức chứa trong workload này, nên dùng mốc 500 cho bảng chính.

### Quy tắc warm-up

- `warmup_time` mặc định bằng 0. Khi bật, trạng thái hàng đợi tiếp tục qua mốc warm-up.
- `L`, `Lq` và `U` dùng thời gian quan sát sau warm-up. `P_block` tính trên lượt đến trong cửa sổ đo. Throughput tính các lượt hoàn tất trong cửa sổ, kể cả job đã đến trước warm-up.
- `W` và `Wq` của Station chỉ dùng job đến từ mốc warm-up trở đi và hoàn tất trước hoặc tại `end_time`. Sink dùng mốc tạo job cho `W` đầu cuối. Job còn trong hệ thống tại horizon có mặt trong số đếm cuối kỳ. Các trace nội bộ giữ đủ lịch sử để phục vụ kiểm tra.

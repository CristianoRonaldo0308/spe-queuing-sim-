# Kiến trúc DES core (bkitevsim) – đầu vào cho Design 2

Sơ đồ viết bằng Mermaid (GitHub hiển thị trực tiếp; hoặc dán vào https://mermaid.live để xuất PNG/SVG).
Hai sequence diagram bám đúng Hình 4 và Hình 5 trong đề bài.

## 1. Class diagram

```mermaid
classDiagram
    direction LR

    class Event {
        +float timestamp
        +int sender_id
        +int receiver_id
        +str event_type
        +Any payload
        +int priority
        +str event_id
    }

    class BkSysLogicalProcessState {
        +float timestamp
        +dict data
        +clone()
    }

    class BkSysLogicalProcess {
        <<abstract>>
        +int lp_id
        +float local_virt_time
        +state
        +initialize()*
        +handle_event(Event)*
        +finalize()
        +send_event(Event)
        +schedule(delay, type, receiver_id, payload, priority) Event
        +now float
        +set_local_virt_time(t)
        +elapse_virt_time(dt)
    }

    class BkSysCoLogicalProcess {
        +coroutine_run()*
        +advance_time(dt)
        +wait_until(t)
        +wait_for(type, timeout)
        +wait_for_multiple(types, timeout)
    }

    class SimulationOptions {
        +float end_time
        +str dispatcher
        +str queue
        +float bucket_width
        +int seed
        +bool strict
        +str trace_file
    }

    class Simulation {
        +create_lp(id, model, **params)
        +create_lps(model, n)
        +run() dict
        +rng(name) Random
        +get_statistics() dict
        -_create_dispatcher()
    }

    class SequentialEventDispatcher {
        +float current_time
        +float end_time
        +dict stats
        +register_lp(lp)
        +schedule_event(Event)
        +run() dict
        -_admit(Event)
        -_peek_next() Event
        -_pop_next() Event
    }
    class DistributedEventDispatcher {
        -dict _lp_queues
        -_find_min_event()
    }
    class BkSysCoEventLoop {
        +float current_time
        +schedule_event(Event)
        +wait_for_event()
        +wait_until_time()
        +run()
    }

    class LadderQueue {
        +push(Event)
        +pop() Event
        +peek() Event
        +peek_timestamp()
        +pop_events_after(t)
    }
    class HeapEventQueue
    class PriorityQueue
    class CsvEventTracer
    class CausalityError
    class UnknownReceiverError

    BkSysLogicalProcess <|-- BkSysCoLogicalProcess
    BkSysLogicalProcess o-- BkSysLogicalProcessState
    Simulation o-- SimulationOptions
    Simulation o-- BkSysLogicalProcess
    Simulation ..> SequentialEventDispatcher : creates
    Simulation ..> BkSysCoEventLoop : creates (coroutine LPs)
    SequentialEventDispatcher <|-- DistributedEventDispatcher
    SequentialEventDispatcher *-- LadderQueue
    SequentialEventDispatcher ..> HeapEventQueue : queue="heap"
    SequentialEventDispatcher ..> CsvEventTracer : tracer
    SequentialEventDispatcher ..> CausalityError
    SequentialEventDispatcher ..> UnknownReceiverError
    BkSysCoEventLoop *-- PriorityQueue
    PriorityQueue *-- LadderQueue
    LadderQueue o-- Event
    BkSysLogicalProcess ..> Event : sends

    %% Phần của Dev 2/3 (để Design 2 thấy chỗ cắm)
    class Source
    class Station {
        +int c
        +int K
        +float mu
    }
    class Sink
    BkSysLogicalProcess <|-- Source
    BkSysLogicalProcess <|-- Station
    BkSysLogicalProcess <|-- Sink
```

## 2. Sequence diagram – tạo và chạy mô phỏng (Hình 4 trong đề)

```mermaid
sequenceDiagram
    actor U as User / Dev 4
    participant S as Simulation
    participant D as Sequential/Distributed Dispatcher
    participant Q as EventQueue (Ladder/Heap)
    participant LP as LogicalProcess

    U->>S: Simulation(options, models)
    U->>S: create_lp(id, model, **params)
    U->>S: run()
    S->>D: _create_dispatcher()
    D->>Q: make_event_queue(kind, bucket_width)
    loop mỗi LP
        S->>D: register_lp(LP)
    end
    D->>LP: initialize()
    LP->>D: send_event(Event) = schedule_event
    D-->>D: _admit: causality, receiver tồn tại, gán thứ tự
    D->>Q: push(Event)
    D->>D: run()
    loop còn event và t ≤ end_time
        D->>Q: peek()/pop()
        D-->>D: events_processed++
    end
    D->>LP: set_local_virt_time(final_time); finalize()
    D-->>S: stats
    S-->>U: stats
```

## 3. Sequence diagram – vòng lặp event (Hình 5 trong đề)

```mermaid
sequenceDiagram
    participant LP as LogicalProcess
    participant D as Dispatcher
    participant Q as EventQueue

    loop còn event
        D->>Q: peek()
        alt timestamp > end_time
            D-->>D: current_time = end_time, dừng
        else
            D->>Q: pop()
            Q-->>D: Event
            D-->>D: kiểm tra t ≥ current_time; current_time = t
            D->>LP: set_local_virt_time(t)
            D-->>D: tracer(event) nếu bật
            D->>LP: handle_event(event)
            opt LP lập lịch event mới
                LP->>D: send_event(newEvent)
                D->>Q: push(newEvent)
            end
            opt Gửi message cho LP khác
                LP->>D: send_event(messageEvent)
                D->>Q: push(messageEvent)
            end
            D-->>D: events_processed++
        end
    end
```

## 4. Nguyên tắc thiết kế (ghi vào báo cáo)

| Nguyên tắc | Hiện thực | Liên kết |
|---|---|---|
| Virtual time tách khỏi wall-clock | Chỉ dispatcher/event loop tăng clock; timeout coroutine theo thời gian ảo | FR-05, mục 5.1 đề, C16 |
| Thứ tự xác định | (timestamp, priority, thứ tự lập lịch) ở mọi queue/dispatcher | FR-02, NFR-2, C2, C10 |
| Phát hiện lỗi sớm | CausalityError, UnknownReceiverError, không nuốt exception | FR-13, C5, C6, C19 |
| Core độc lập mô hình | Mô hình kế thừa `BkSysLogicalProcess`, nằm ngoài `bkitevsim/` | NFR-5 |
| Queue thay thế được | `make_event_queue("ladder"/"heap")` | FR-20, C4 |
| Tái lập | `seed` + stream RNG theo tên | NFR-2, C15 |

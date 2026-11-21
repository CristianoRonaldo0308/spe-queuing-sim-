"""M/M/1 tối giản trên bkitevsim – CHỈ để kiểm DES core (Dev 2 sẽ viết bản chính thức).

Hai LP: Source (id 0) sinh job, gửi ARRIVAL sang Server (id 1); Server FIFO 1 kênh.
Lý thuyết M/M/1: W = 1/(mu - lam), U = lam/mu.

Chạy (từ thư mục gốc repo):
    python -m examples.mm1_smoke
    python -m examples.mm1_smoke --lam 9 --mu 10 --end 50000 --dispatcher distributed_sequential
"""
from __future__ import annotations

import argparse
import logging
from collections import deque

from bkitevsim.core import BkSysLogicalProcess, Simulation, SimulationOptions

SOURCE_ID, SERVER_ID = 0, 1


class Source(BkSysLogicalProcess):
    def __init__(self, lp_id: int, lam: float, target: int, rng, max_jobs=None,
                 interarrival=None, **kw):
        super().__init__(lp_id)
        self.lam, self.target, self.rng, self.max_jobs = lam, target, rng, max_jobs
        self.interarrival = interarrival or (lambda r: r.expovariate(self.lam))
        self.generated = 0

    def initialize(self):
        self.schedule(self.interarrival(self.rng), "GENERATE")

    def handle_event(self, event):
        self.generated += 1
        self.schedule(0.0, "ARRIVAL", receiver_id=self.target, payload=self.generated, priority=1)
        if self.max_jobs is None or self.generated < self.max_jobs:
            self.schedule(self.interarrival(self.rng), "GENERATE")

    def get_statistics(self):
        return {"generated": self.generated}


class Server(BkSysLogicalProcess):
    def __init__(self, lp_id: int, mu: float, rng, service=None, **kw):
        super().__init__(lp_id)
        self.mu, self.rng = mu, rng
        self.service = service or (lambda r: r.expovariate(self.mu))
        self.queue: deque = deque()
        self.busy = False
        self.arrive, self.start = {}, {}
        self.records = []                     # (job, arrive, start, depart)
        self.busy_since = 0.0
        self.busy_time = 0.0

    def initialize(self):
        pass

    def handle_event(self, event):
        if event.event_type == "ARRIVAL":
            job = event.payload
            self.arrive[job] = self.now
            if self.busy:
                self.queue.append(job)
            else:
                self._begin(job)
        elif event.event_type == "DEPARTURE":
            job = event.payload
            self.records.append((job, self.arrive.pop(job), self.start.pop(job), self.now))
            if self.queue:
                self._begin(self.queue.popleft())
            else:
                self.busy = False
                self.busy_time += self.now - self.busy_since

    def _begin(self, job):
        if not self.busy:
            self.busy, self.busy_since = True, self.now
        self.start[job] = self.now
        self.schedule(self.service(self.rng), "DEPARTURE", payload=job, priority=0)

    def finalize(self):
        if self.busy:  # đóng khoảng bận tới thời điểm kết thúc
            self.busy_time += self.now - self.busy_since
            self.busy_since = self.now

    def get_statistics(self):
        n = len(self.records)
        if n == 0:
            return {"departures": 0}
        return {
            "departures": n,
            "W": sum(d - a for _, a, _, d in self.records) / n,
            "Wq": sum(s - a for _, a, s, _ in self.records) / n,
            "U": self.busy_time / self.now if self.now > 0 else 0.0,
        }


def build(lam=5.0, mu=10.0, end_time=20_000.0, seed=42, dispatcher="sequential",
          queue="ladder", bucket_width=1.0, trace_file=None, max_jobs=None,
          interarrival=None, service=None) -> Simulation:
    opts = SimulationOptions(end_time=end_time, dispatcher=dispatcher, queue=queue,
                             bucket_width=bucket_width, seed=seed, trace_file=trace_file)
    sim = Simulation(opts, models={"Source": Source, "Server": Server})
    sim.create_lp(SOURCE_ID, "Source", lam=lam, target=SERVER_ID, rng=sim.rng("arrival"),
                  max_jobs=max_jobs, interarrival=interarrival)
    sim.create_lp(SERVER_ID, "Server", mu=mu, rng=sim.rng("service"), service=service)
    return sim


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lam", type=float, default=5.0)
    ap.add_argument("--mu", type=float, default=10.0)
    ap.add_argument("--end", type=float, default=20_000.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--dispatcher", default="sequential", choices=["sequential", "distributed_sequential"])
    ap.add_argument("--queue", default="ladder", choices=["ladder", "heap"])
    ap.add_argument("--bucket-width", type=float, default=1.0)
    a = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)

    sim = build(a.lam, a.mu, a.end, a.seed, a.dispatcher, a.queue, a.bucket_width)
    stats = sim.run()
    s = sim.get_lp(SERVER_ID).get_statistics()
    W_th, U_th = 1 / (a.mu - a.lam), a.lam / a.mu
    print(f"events={stats['events_processed']}  departures={s['departures']}  "
          f"wall={stats['wall_time']:.2f}s  dispatcher={a.dispatcher}  queue={a.queue}")
    print(f"W  = {s['W']:.4f}  (lý thuyết {W_th:.4f}, sai số {abs(s['W'] - W_th) / W_th:.2%})")
    print(f"Wq = {s['Wq']:.4f}  (lý thuyết {W_th - 1 / a.mu:.4f})")
    print(f"U  = {s['U']:.4f}  (lý thuyết {U_th:.4f})")


if __name__ == "__main__":
    main()

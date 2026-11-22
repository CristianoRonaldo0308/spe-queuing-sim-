"""Trace tất định để verification bằng tính tay (FR-18).

D/D/1: job đến mỗi 1.0, phục vụ 1.5, 5 job.
  job | đến | bắt đầu | rời | Wq
   1  | 1.0 |   1.0   | 2.5 | 0.0
   2  | 2.0 |   2.5   | 4.0 | 0.5
   3  | 3.0 |   4.0   | 5.5 | 1.0
   4  | 4.0 |   5.5   | 7.0 | 1.5
   5  | 5.0 |   7.0   | 8.5 | 2.0
=> Wq trung bình = 1.0, W = 2.5

Chạy:  python -m examples.trace_dd1   -> in bảng đối chiếu và ghi trace_dd1.csv
"""
from __future__ import annotations

import os

from examples.mm1_smoke import SERVER_ID, build

EXPECTED = [(1, 1.0, 1.0, 2.5), (2, 2.0, 2.5, 4.0), (3, 3.0, 4.0, 5.5),
            (4, 4.0, 5.5, 7.0), (5, 5.0, 7.0, 8.5)]


def run(trace_file=None, dispatcher="sequential"):
    sim = build(end_time=float("inf"), dispatcher=dispatcher, trace_file=trace_file, max_jobs=5,
                interarrival=lambda r: 1.0, service=lambda r: 1.5)
    sim.run()
    # Preserve this example's public tuple format while the production model
    # stores richer per-job dictionaries for the queueing statistics.
    return [
        (
            int(record["job_id"].rsplit(":", 1)[1]),
            record["arrival_time"],
            record["start_time"],
            record["departure_time"],
        )
        for record in sim.get_lp(SERVER_ID).records
    ]


if __name__ == "__main__":
    path = os.path.join(os.getcwd(), "trace_dd1.csv")
    recs = run(trace_file=path)
    print("job | đến | bắt đầu | rời | khớp tính tay?")
    for got, exp in zip(recs, EXPECTED, strict=True):
        print(f"{got[0]:>3} | {got[1]:.1f} | {got[2]:.1f}     | {got[3]:.1f} | {'OK' if got == exp else 'SAI'}")
    print(f"Trace đầy đủ: {path}")

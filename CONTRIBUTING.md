# Quy ước làm việc

## Phân chia thư mục

| Thư mục | Phụ trách | Ghi chú |
|---|---|---|
| `bkitevsim/` | Dev 1 | Framework của GV. Chỉ sửa khi cần; mỗi chỗ sửa ghi `[SPE-Dev1]` + mã C* và cập nhật `docs/CORE_CHANGES.md` |
| `apps/`, `scenarios/` | – | Ví dụ gốc của GV, **không sửa** (test hồi quy dựa vào chúng) |
| `models/` | Dev 2, Dev 3 | Kế thừa `BkSysLogicalProcess` theo `docs/INTERFACE.md` |
| `async_layer/`, `analysis/`, `configs/` | Dev 4 (+ Test 3) | |
| `tests/` | mọi người | Mỗi FR ít nhất một test (NFR-7) |
| `docs/` | Design + người phụ trách module | |

## Code style
- Python ≥ 3.10, type hints cho hàm public, docstring ngắn.
- `ruff check .` phải sạch trước khi mở PR (`ruff check . --fix` tự sửa phần lớn; mã gốc của GV được miễn lỗi style).
- Ký hiệu toán giữ tên ngắn: `lam`, `mu`, `c`, `K`, `rho`.
- Không dùng `random` toàn cục; lấy RNG qua `sim.rng(name)` và truyền vào LP.
- Không `asyncio.sleep(x)` hay `time.time()` để mô hình thời gian.

## Git
- Nhánh: `main` (ổn định, nộp bài) ← `develop` ← `feature/<tên-ngắn>` (vd `feature/mmck-station`).
- Commit: `<loại>(<phạm vi>): <mô tả>`; loại ∈ `feat, fix, test, docs, refactor, chore`.
  Vd: `feat(models): add Station with c, K (FR-07)`, `fix(core): ... (C22)`.
- Ghi FR ID trong commit/PR để truy vết cho Phase 3.
- PR vào `develop` cần 1 người review và CI xanh. Không push thẳng lên `main`.

## Definition of Done
1. Code + test, `python -m pytest` và `ruff check .` pass.
2. Ví dụ của GV vẫn chạy (`tests/test_samples_regression.py`).
3. Cập nhật tài liệu liên quan (INTERFACE, TRACEABILITY, CORE_CHANGES nếu sửa core).
4. Báo tiến độ lên nhóm và cập nhật `STATUS.md`.

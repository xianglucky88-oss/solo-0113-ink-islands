"""独立暴力对照与性能测试：python3 -I test_bruteforce.py"""

from __future__ import annotations

import itertools
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import stencil  # noqa: E402


def brute_force(order: stencil.Order):
    """完全不依赖 Solver 的独立枚举：直接割格 + 四邻域泛洪核对。"""
    w, h = order.width, order.height
    n = len(order.bridges)
    best = None
    for r in range(min(n, order.max_bridges) + 1):
        for combo in itertools.combinations(range(n), r):
            cut = 0
            for i in combo:
                cut |= order.bridges[i].black_mask
            # 让墨按岛核算下限。
            ok = True
            for isl in order.islands:
                if (isl.cell_mask & ~cut).bit_count() < isl.min_spray:
                    ok = False
                    break
            if not ok:
                continue
            # 割后白区泛洪：所有白格（含桥格）都要从图幅外沿到达。
            grid = stencil.mask_to_grid(order.ink_mask & ~cut, w, h)
            seen = [[False] * w for _ in range(h)]
            queue = []
            for x in range(w):
                for y in (0, h - 1):
                    if not grid[y][x] and not seen[y][x]:
                        seen[y][x] = True
                        queue.append((x, y))
            for y in range(h):
                for x in (0, w - 1):
                    if not grid[y][x] and not seen[y][x]:
                        seen[y][x] = True
                        queue.append((x, y))
            head = 0
            while head < len(queue):
                x, y = queue[head]
                head += 1
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and not grid[ny][nx]:
                        seen[ny][nx] = True
                        queue.append((nx, ny))
            for y in range(h):
                for x in range(w):
                    if not grid[y][x] and not seen[y][x]:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                continue
            key = (cut.bit_count(), len(combo), list(combo))
            if best is None or key < best:
                best = key
    return None if best is None else best[2]


def random_order(seed, w=9, h=9, bridges=12):
    rng = random.Random(seed)
    grid = [["."] * w for _ in range(h)]
    # 随机撒几个带洞墨块。
    for _ in range(rng.randint(1, 3)):
        x0, y0 = rng.randint(1, w - 4), rng.randint(1, h - 4)
        x1, y1 = rng.randint(x0 + 2, w - 2), rng.randint(y0 + 2, h - 2)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                grid[y][x] = "#"
        # 挖内孔。
        hx0, hy0 = rng.randint(x0 + 1, x1 - 1), rng.randint(y0 + 1, y1 - 1)
        hx1 = rng.randint(hx0, min(x1 - 1, hx0 + 1))
        hy1 = rng.randint(hy0, min(y1 - 1, hy0 + 1))
        for y in range(hy0, hy1 + 1):
            for x in range(hx0, hx1 + 1):
                grid[y][x] = "."
    rows = ["".join(r) for r in grid]
    cand = []
    for i in range(bridges):
        horizontal = rng.random() < 0.5
        x = rng.randint(1, w - 2)
        y = rng.randint(1, h - 2)
        length = rng.randint(1, 3)
        if horizontal:
            cand.append({"id": f"b{i}", "x0": x, "y0": y,
                         "x1": min(w - 2, x + length - 1), "y1": y})
        else:
            cand.append({"id": f"b{i}", "x0": x, "y0": y,
                         "x1": x, "y1": min(h - 2, y + length - 1)})
    payload = {
        "threshold": 0, "minArea": 1, "maxBridges": 20,
        "rows": rows, "bridges": cand,
    }
    tmp = Path(__file__).resolve().parent / "cases" / "_brute.json"
    tmp.write_text(__import__("json").dumps(payload, ensure_ascii=False), encoding="utf-8")
    order = stencil.load_order(str(tmp))
    for isl in order.islands:
        isl.min_spray = rng.randint(1, max(1, len(isl.cells) // 2))
    tmp.unlink(missing_ok=True)
    return order


def main():
    failures = 0
    for seed in range(40):
        order = random_order(seed)
        expected = brute_force(order)
        got = stencil.Solver(order).solve()
        match = (expected or []) == (got or [])
        if not match:
            failures += 1
            print(f"[FAIL] seed={seed} brute={expected} solver={got}")
        else:
            print(f"[PASS] seed={seed} picked={got}")
    print("-" * 60)
    # 性能：20 桥满配的较大工单。
    big = random_order(99, w=12, h=12, bridges=20)
    t0 = time.perf_counter()
    picked = stencil.Solver(big).solve()
    dt = time.perf_counter() - t0
    print(f"20 桥工单求解 {dt*1000:.1f} ms，结果 {picked}")
    if dt > 5.0:
        failures += 1
        print("[FAIL] 性能超限")
    print("全部一致" if failures == 0 else f"{failures} 项失败")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

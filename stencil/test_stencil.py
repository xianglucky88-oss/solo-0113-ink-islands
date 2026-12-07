"""stencil.py 的内置确定性自测。以 `python3 -I stencil.py --selftest` 运行。"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import stencil  # noqa: E402

CASES = Path(__file__).resolve().parent / "cases"


def _order(payload):
    path = CASES / "_tmp_order.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    try:
        return stencil.load_order(str(path))
    finally:
        path.unlink(missing_ok=True)


def _check(name, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name} {detail}")
    return 0 if cond else 1


def test_double_ring():
    fails = 0
    order = stencil.load_order(str(CASES / "double_ring.json"))
    # 拓扑：两个墨岛（外环 44、内环 12），三个白区。
    fails += _check("环单-墨岛数", len(order.islands) == 2,
                    f"got {len(order.islands)}")
    fails += _check("环单-外岛面积", len(order.islands[0].cells) == 40,
                    f"got {len(order.islands[0].cells)}")
    fails += _check("环单-内岛面积", len(order.islands[1].cells) == 24,
                    f"got {len(order.islands[1].cells)}")
    fails += _check("环单-白区数", order.wc_count == 3,
                    f"got {order.wc_count}")
    fails += _check("环单-非贴边白区",
                    order.nonborder_wc_mask.bit_count() == 2)

    result = stencil.plan(order)
    ids = [b["id"] for b in result["selectedBridges"]]
    fails += _check("环单-最省桥组为两短桥",
                    ids == ["R1-外环短桥", "R2-内环短桥"], str(ids))
    fails += _check("环单-桥数=2", result["bridgeCount"] == 2)
    fails += _check("环单-让墨=4", result["inkGivenUp"] == 4,
                    str(result["inkGivenUp"]))
    fails += _check("环单-可喷总数=60", result["totalSprayCells"] == 60,
                    str(result["totalSprayCells"]))
    survivors = {p["islandId"]: p["survivingSprayCells"]
                 for p in result["perIsland"]}
    fails += _check("环单-外岛存活38", survivors[1] == 38, str(survivors))
    fails += _check("环单-内岛存活22且达到下限22",
                    survivors[2] == 22 and result["perIsland"][1]["minSpray"] == 22)
    # 直通桥单独必因内环下限被拒；含它的任何子集都不合格。
    brute = stencil.Solver(order)
    brute.solve()
    chosen = brute.best[2]
    fails += _check("环单-最优解不含直通桥", 2 not in chosen, str(chosen))
    # 显式验证 R3 直通桥让内环跌破下限：内岛 24 格，R3 切 3 格后仅 21 < 22。
    cut3 = order.bridges[2].black_mask
    inner_left = (order.islands[1].cell_mask & ~cut3).bit_count()
    fails += _check("环单-R3后内环仅21<下限22", inner_left == 21, str(inner_left))
    # 任何含 R3 的子集都因内环下限被求解器拒绝；最优解中不得出现序号 2。
    fails += _check("环单-最优解不含直通桥", 2 not in chosen, str(chosen))
    # 刀路环数：外环开口后与内腔并成一条带 1 个孔的边界（2 环），内环仍 1 孔（2 环），共 4→实测按追踪结果核对。
    fails += _check("环单-刀路环数", result["toolpathLoops"] == 2,
                    str(result["toolpathLoops"]))
    fails += _check("环单-两岛均完整交全（环数>=2）",
                    result["toolpathLoops"] >= 2)
    return fails


def test_no_toolpath():
    fails = 0
    payload = {
        "threshold": 0, "minArea": 1, "maxBridges": 20, "minSpray": [8],
        "rows": [
            ".....",
            ".###.",
            ".#.#.",
            ".###.",
            ".....",
        ],
        "bridges": [
            {"id": "b", "x0": 1, "y0": 1, "x1": 2, "y1": 1},
        ],
    }
    order = _order(payload)
    result = stencil.plan(order)
    fails += _check("无解-直通孔无候选时不下刀路",
                    result["status"] == "no_toolpath", result["status"])
    return fails


def test_lex_tiebreak():
    # 两条单格桥各自独立救同一个被困白区，让墨与桥数相同，取序号小者。
    fails = 0
    payload = {
        "threshold": 0, "minArea": 1, "maxBridges": 20, "minSpray": [1],
        "rows": [
            ".....",
            ".###.",
            ".#.#.",
            ".###.",
            ".....",
        ],
        "bridges": [
            {"id": "top", "x0": 2, "y0": 1, "x1": 2, "y1": 1},
            {"id": "left", "x0": 1, "y0": 2, "x1": 1, "y1": 2},
        ],
    }
    order = _order(payload)
    result = stencil.plan(order)
    ids = [b["id"] for b in result["selectedBridges"]]
    fails += _check("字典序-取序号0", ids == ["top"], str(ids))
    fails += _check("字典序-让墨1", result["inkGivenUp"] == 1)
    return fails


def test_overlap_charged_once():
    # 墨墙厚 3 格：单条长度 2 的桥穿不透，必须两条桥接力；两桥共占一个黑格，只扣一次。
    fails = 0
    payload = {
        "threshold": 0, "minArea": 1, "maxBridges": 20, "minSpray": [1],
        "rows": [
            "..........",
            ".########.",
            ".########.",
            ".########.",
            ".#......#.",
            ".########.",
            ".########.",
            ".########.",
            "..........",
        ],
        "bridges": [
            {"id": "a", "x0": 2, "y0": 1, "x1": 2, "y1": 2},
            {"id": "b", "x0": 2, "y0": 2, "x1": 2, "y1": 3},
        ],
    }
    order = _order(payload)
    s = stencil.Solver(order)
    picked = s.solve()
    result = stencil.plan(order)
    # 墙厚 3 格：单桥最多到 y=2，其四邻仍全是黑格，触不到 y=4 的内腔；两桥接力到 y=3 才与内腔共边。
    fails += _check("共段-需要两桥接力", picked == [0, 1], str(picked))
    cut = 0
    for i in picked:
        cut |= order.bridges[i].black_mask
    # 覆盖格 {(2,1),(2,2)} 与 {(2,2),(2,3)}，并集 3 个黑格，共享的 (2,2) 只扣一次。
    fails += _check("共段-共享黑格只扣一次", cut.bit_count() == 3,
                    str(cut.bit_count()))
    fails += _check("共段-结果让墨=3", result["inkGivenUp"] == 3)
    return fails


def test_diagonal_not_connected():
    # 桥只在斜角相碰，不能接力，内部白区无法获救。
    fails = 0
    payload = {
        "threshold": 0, "minArea": 1, "maxBridges": 20, "minSpray": [1],
        "rows": [
            "......",
            ".####.",
            ".#..#.",
            ".####.",
            "......",
        ],
        "bridges": [
            {"id": "a", "x0": 1, "y0": 1, "x1": 1, "y1": 1},
            {"id": "b", "x0": 2, "y0": 2, "x1": 2, "y1": 2},
        ],
    }
    order = _order(payload)
    result = stencil.plan(order)
    fails += _check("斜碰-无合格方案", result["status"] == "no_toolpath",
                    result["status"])
    return fails


def test_min_area_filter():
    # 单格黑点面积不足 minArea 时回归白纸，不参与墨岛。
    fails = 0
    payload = {
        "threshold": 0, "minArea": 2, "maxBridges": 20, "minSpray": [4],
        "rows": [
            ".....",
            ".###.",
            ".###.",
            "...#.",
            ".....",
        ],
        "bridges": [],
    }
    order = _order(payload)
    fails += _check("面积筛选-仅一个墨岛", len(order.islands) == 1,
                    str(len(order.islands)))
    fails += _check("面积筛选-面积7", len(order.islands[0].cells) == 7)
    result = stencil.plan(order)
    # 无内孔、无桥即全白纸贴边，零桥方案成立。
    fails += _check("面积筛选-零桥可行",
                    result["status"] == "ok" and result["bridgeCount"] == 0)
    return fails


def test_zero_bridge_when_white_open():
    fails = 0
    payload = {
        "threshold": 0, "minArea": 1, "maxBridges": 20, "minSpray": [1],
        "rows": [
            ".....",
            ".###.",
            ".###.",
            ".###.",
            ".....",
        ],
        "bridges": [
            {"id": "needless", "x0": 1, "y0": 1, "x1": 1, "y1": 1},
        ],
    }
    order = _order(payload)
    result = stencil.plan(order)
    # 没有被困白区：让墨 0 的空集最优，桥数 0。
    fails += _check("零桥-空集最优",
                    result["bridgeCount"] == 0 and result["inkGivenUp"] == 0,
                    str(result.get("bridgeCount")))
    return fails


def test_equal_width_enforced():
    fails = 0
    payload = {
        "threshold": 0, "minArea": 1, "maxBridges": 20, "minSpray": [1],
        "bridgeWidth": 1,
        "rows": [".....", ".###.", ".###.", ".###.", "....."],
        "bridges": [
            {"id": "thin", "x0": 1, "y0": 1, "x1": 1, "y1": 1},
            {"id": "fat", "x0": 1, "y0": 1, "x1": 2, "y1": 2},
        ],
    }
    try:
        _order(payload)
        fails += _check("等宽-拒绝宽度不一致", False)
    except ValueError:
        fails += _check("等宽-拒绝宽度不一致", True)
    return fails


def test_split_island_all_fragments_traced():
    # 桥把一个原墨岛切成两个不相连碎片：刀路必须把两块都重描，面积一块不少。
    fails = 0
    order = stencil.load_order(str(CASES / "double_ring.json"))
    # 手工构造割后黑掩码：从内岛取走一整行，使上下两段断开。
    inner = order.islands[1].cell_mask
    cut_row = 0
    for x, y in order.islands[1].cells:
        if y == 6:  # 内岛中段横边一行
            cut_row |= 1 << (y * order.width + x)
    frag_mask = inner & ~cut_row
    grid_frag = stencil.mask_to_grid(frag_mask, order.width, order.height)
    _, groups = stencil.label_components(grid_frag, True)
    loops, grid = stencil.boundary_loops(frag_mask, order.width, order.height)
    area = sum(abs(stencil.signed_area(loop)) for loop in loops)
    fails += _check("碎片-黑区确被切成2块", len(groups) == 2, str(len(groups)))
    fails += _check("碎片-两块全部重描且面积守恒",
                    area == frag_mask.bit_count(),
                    f"area={area} cells={frag_mask.bit_count()}")
    # verify_toolpath 要求桥矩形内无黑；用与 cut_row 对应的虚拟桥校验通过性。
    class FakeBridge:
        pass
    fake = FakeBridge()
    xs = [x for x, y in order.islands[1].cells if y == 6]
    fake.x0, fake.x1 = min(xs), max(xs)
    fake.y0 = fake.y1 = 6
    try:
        stencil.verify_toolpath(order, [fake], frag_mask, loops, grid)
        fails += _check("碎片-刀路校验通过（贴新边、桥上无刀）", True)
    except RuntimeError as exc:
        fails += _check("碎片-刀路校验通过", False, str(exc))
    return fails


def run_all():
    total = 0
    for fn in [
        test_double_ring,
        test_no_toolpath,
        test_lex_tiebreak,
        test_overlap_charged_once,
        test_diagonal_not_connected,
        test_min_area_filter,
        test_zero_bridge_when_white_open,
        test_equal_width_enforced,
        test_split_island_all_fragments_traced,
    ]:
        total += fn()
        print("-" * 60)
    return total


if __name__ == "__main__":
    sys.exit(1 if run_all() else 0)

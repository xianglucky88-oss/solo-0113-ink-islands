#!/usr/bin/env python3
"""漏版纸桥选组求解器（stencil bridge planner）。

领域规则
--------
- 黑格（墨）按阈值与最小面积筛选后形成原墨岛，四邻域连通，斜碰不相连。
- 每张候选纸桥是沿格边的等宽矩形（格坐标，含端点）；桥把矩形内的黑格变白，
  与原白区重叠的部分不计算让墨；多桥共用一段黑格只扣一次墨。
- 合格方案：割后每块白纸都经共边（四邻域）连到图幅外沿；每个原墨岛存活黑格
  数不少于工单规定的最小可喷格数；桥数不超过上限。
- 择优次序：实际让掉黑格总数最少 → 桥数最少 → 按工单序号的有序列表字典序最小。
- 没有合格方案时返回 no_toolpath，不下发刀路。
- 刀路矢量由留桥后的黑区重描：墨岛被桥切成多块也要全部交付；切口贴新边，
  矢量路径不得在桥（已变白）上走刀。

只依赖 Python 标准库。
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #

INK_CHARS = {"#", "x", "X", "1"}
WHITE_CHARS = {".", " ", "0", ""}


def parse_grid(raw):
    """把工单里的 rows 解析为 (灰度二维表, 是否字符串模式)。"""
    if not raw or not isinstance(raw, list):
        raise ValueError("rows 必须是非空数组")
    string_mode = any(isinstance(r, str) for r in raw)
    rows = []
    for r in raw:
        if string_mode:
            if not isinstance(r, str):
                raise ValueError("rows 不能混用字符串与数值行")
            row = []
            for ch in r:
                if ch in INK_CHARS:
                    row.append(0)
                elif ch in WHITE_CHARS:
                    row.append(255)
                else:
                    raise ValueError(f"无法识别的格字符: {ch!r}")
        else:
            if not isinstance(r, list):
                raise ValueError("rows 行必须是数组或字符串")
            row = []
            for v in r:
                if not isinstance(v, int) or v < 0 or v > 255:
                    raise ValueError("灰度值必须是 0..255 的整数")
                row.append(v)
        rows.append(row)
    width = len(rows[0])
    if width < 3 or any(len(r) != width for r in rows):
        raise ValueError("格行宽度不一致或宽度小于 3")
    return rows, string_mode


def binarize(gray, threshold, invert):
    h, w = len(gray), len(gray[0])
    m = [[False] * w for _ in range(h)]
    for y in range(h):
        for x, v in enumerate(gray[y]):
            if invert:
                v = 255 - v
            m[y][x] = v <= threshold
    return m


def label_components(mask_2d, want):
    """四邻域连通域标注。返回 (标注表, 组件格点表)；斜碰不相连。"""
    h, w = len(mask_2d), len(mask_2d[0])
    lab = [[-1] * w for _ in range(h)]
    groups = []
    for y in range(h):
        for x in range(w):
            if mask_2d[y][x] != want or lab[y][x] != -1:
                continue
            cid = len(groups)
            lab[y][x] = cid
            queue = [(x, y)]
            cells = []
            head = 0
            while head < len(queue):
                cx, cy = queue[head]
                head += 1
                cells.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if (
                        0 <= nx < w
                        and 0 <= ny < h
                        and lab[ny][nx] == -1
                        and mask_2d[ny][nx] == want
                    ):
                        lab[ny][nx] = cid
                        queue.append((nx, ny))
            groups.append(cells)
    return lab, groups


# --------------------------------------------------------------------------- #
# 工单与领域对象
# --------------------------------------------------------------------------- #


@dataclass
class Island:
    island_id: int
    cells: list[tuple[int, int]]
    cell_mask: int
    min_spray: int


@dataclass
class Bridge:
    order_index: int
    ident: str
    x0: int
    y0: int
    x1: int
    y1: int
    width: int
    cell_mask: int          # 矩形覆盖的全部格
    black_mask: int         # 其中属于墨岛的黑格（让墨来源）
    wc_mask: int = 0        # 桥变白后直接接触到的白区标注位
    grounded: bool = False  # 是否直接接触图幅外沿白区


@dataclass
class Order:
    name: str
    width: int
    height: int
    ink_mask: int                       # 面积筛选后的黑格总位集
    islands: list[Island]
    wc_label: list[list[int]]           # 白区标注，黑格处为 -1
    wc_count: int
    border_wc_mask: int                 # 贴边白区位集
    nonborder_wc_mask: int
    bridges: list[Bridge]
    max_bridges: int
    bridge_width: int


def load_order(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    gray, string_mode = parse_grid(data["rows"])
    h, w = len(gray), len(gray[0])
    threshold = int(data.get("threshold", 0 if string_mode else 127))
    min_area = int(data.get("minArea", 1))
    invert = bool(data.get("invert", False))
    if not 0 <= threshold <= 255:
        raise ValueError("threshold 必须在 0..255")
    if min_area < 1:
        raise ValueError("minArea 必须 >= 1")

    raw_black = binarize(gray, threshold, invert)
    _, black_groups = label_components(raw_black, True)
    # 面积筛选：小组件弃用，其格回归白纸。
    kept = [g for g in black_groups if len(g) >= min_area]
    kept.sort(key=lambda g: (g[0][1], g[0][0]))  # 行优先稳定编号

    ink = [[False] * w for _ in range(h)]
    islands = []
    ink_mask = 0
    min_spray = data.get("minSpray")
    if min_spray is None:
        min_spray = [0] * len(kept)
    if not isinstance(min_spray, list) or len(min_spray) != len(kept):
        raise ValueError("minSpray 数量必须与筛选后的墨岛数一致")
    for i, cells in enumerate(kept):
        cm = 0
        for x, y in cells:
            ink[y][x] = True
            cm |= 1 << (y * w + x)
            ink_mask |= 1 << (y * w + x)
        ms = int(min_spray[i])
        if ms < 0 or ms > len(cells):
            raise ValueError(f"墨岛 {i + 1} 的最小可喷格数越界")
        islands.append(Island(i + 1, cells, cm, ms))

    # 白区（含被面积筛选弃掉的小黑块）四邻域标注。
    white_2d = [[not ink[y][x] for x in range(w)] for y in range(h)]
    wc_label, wc_groups = label_components(white_2d, True)
    wc_count = len(wc_groups)
    border_wc = set()
    for cid, cells in enumerate(wc_groups):
        if any(x == 0 or y == 0 or x == w - 1 or y == h - 1 for x, y in cells):
            border_wc.add(cid)
    border_wc_mask = sum(1 << c for c in border_wc)
    nonborder_wc_mask = ((1 << wc_count) - 1) & ~border_wc_mask

    raw_bridges = data.get("bridges", [])
    if len(raw_bridges) > 20:
        raise ValueError("候选纸桥至多 20 条")
    declared_width = data.get("bridgeWidth")
    bridge_width = int(declared_width) if declared_width is not None else None
    bridges = []
    for idx, b in enumerate(raw_bridges):
        x0, y0 = int(b["x0"]), int(b["y0"])
        x1, y1 = int(b["x1"]), int(b["y1"])
        if x1 < x0 or y1 < y0:
            raise ValueError(f"桥 {idx} 矩形端点顺序错误")
        if not (0 <= x0 <= x1 < w and 0 <= y0 <= y1 < h):
            raise ValueError(f"桥 {idx} 越出图幅")
        span_x, span_y = x1 - x0 + 1, y1 - y0 + 1
        this_width = min(span_x, span_y)
        if bridge_width is None:
            bridge_width = this_width
        elif this_width != bridge_width:
            raise ValueError(f"桥 {idx} 宽度 {this_width} 与等宽要求 {bridge_width} 不符")
        if max(span_x, span_y) < bridge_width:
            raise ValueError(f"桥 {idx} 退化")
        cm = 0
        bm = 0
        for yy in range(y0, y1 + 1):
            for xx in range(x0, x1 + 1):
                bit = 1 << (yy * w + xx)
                cm |= bit
                if ink[yy][xx]:
                    bm |= bit
        bridges.append(
            Bridge(idx, str(b.get("id", idx + 1)), x0, y0, x1, y1,
                   bridge_width, cm, bm)
        )
    if bridge_width is None:
        bridge_width = 1

    # 每条桥变白后经矩形自身格接触到的白区，以及是否贴外沿白区。
    # 只统计矩形内本来就是白格的区域；相邻白格会由四邻域在并查集里自然并入。
    for br in bridges:
        touched = set()
        for yy in range(br.y0, br.y1 + 1):
            for xx in range(br.x0, br.x1 + 1):
                if wc_label[yy][xx] != -1:
                    touched.add(wc_label[yy][xx])
        br.wc_mask = sum(1 << c for c in touched)
        br.grounded = bool(touched & border_wc)

    max_bridges = int(data.get("maxBridges", 20))
    if not 0 <= max_bridges <= 20:
        raise ValueError("maxBridges 必须在 0..20")

    return Order(
        name=str(data.get("name", path)),
        width=w,
        height=h,
        ink_mask=ink_mask,
        islands=islands,
        wc_label=wc_label,
        wc_count=wc_count,
        border_wc_mask=border_wc_mask,
        nonborder_wc_mask=nonborder_wc_mask,
        bridges=bridges,
        max_bridges=max_bridges,
        bridge_width=bridge_width,
    )


# --------------------------------------------------------------------------- #
# 桥间连通图：矩形膨胀一格后相交即共边/重叠连通
# --------------------------------------------------------------------------- #


def column_masks(w, h):
    col0 = col_last = 0
    for y in range(h):
        col0 |= 1 << (y * w)
        col_last |= 1 << (y * w + w - 1)
    return col0, col_last


def dilate4(m, w, h, col0, col_last):
    return (
        m
        | ((m << 1) & ~col0)
        | ((m >> 1) & ~col_last)
        | (m << w)
        | (m >> w)
    )


def bridge_adjacency(order: Order):
    n = len(order.bridges)
    col0, col_last = column_masks(order.width, order.height)
    adj = [[] for _ in range(n)]
    dilated = [
        dilate4(b.cell_mask, order.width, order.height, col0, col_last)
        for b in order.bridges
    ]
    for i in range(n):
        for j in range(i + 1, n):
            if dilated[i] & order.bridges[j].cell_mask:
                adj[i].append(j)
                adj[j].append(i)
    return adj


# --------------------------------------------------------------------------- #
# 带回滚的并查集（仅对已选桥激活）+ 增量让墨核算
# --------------------------------------------------------------------------- #


class Solver:
    def __init__(self, order: Order):
        self.o = order
        self.n = len(order.bridges)
        self.wc = order.wc_count
        # 节点 0..n-1 为桥，n..n+wc-1 为白区。
        self.total = self.n + self.wc
        self.adj = bridge_adjacency(order)
        self.parent = [-1] * self.total
        self.size = [0] * self.total
        self.root_border = [False] * self.total
        self.stack = []
        # 白区节点始终激活；贴边白区自带接地标记。
        for c in range(self.wc):
            node = self.n + c
            self.parent[node] = node
            self.size[node] = 1
            self.root_border[node] = bool((order.border_wc_mask >> c) & 1)
        self.cut_mask = 0
        self.cut_per_island = [0] * len(order.islands)
        self.limits = [
            len(isl.cells) - isl.min_spray for isl in order.islands
        ]  # 每岛最多可让黑格
        self.selected = []
        self.best = None  # (cost, count, tuple)

    # --- 并查集 ---
    def _find(self, i):
        while self.parent[i] != i:
            i = self.parent[i]
        return i

    def _activate_bridge(self, i):
        self.parent[i] = i
        self.size[i] = 1
        self.root_border[i] = False

    def _union(self, a, b):
        ra, rb = self._find(a), self._find(b)
        if ra == rb:
            return
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.stack.append((rb, ra, self.size[ra], self.root_border[ra]))
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        self.root_border[ra] = self.root_border[ra] or self.root_border[rb]

    def _rollback(self, mark):
        while len(self.stack) > mark:
            rb, ra, old_size, old_border = self.stack.pop()
            self.parent[rb] = rb
            self.size[ra] = old_size
            self.root_border[ra] = old_border

    # --- 让墨核算（共用段只扣一次）---
    def _add_bridge_ink(self, i):
        br = self.o.bridges[i]
        new_cells = br.black_mask & ~self.cut_mask
        if new_cells == 0:
            self.cut_mask |= br.black_mask
            return True
        for j, isl in enumerate(self.o.islands):
            add = (new_cells & isl.cell_mask).bit_count()
            if add and self.cut_per_island[j] + add > self.limits[j]:
                return False
        for j, isl in enumerate(self.o.islands):
            self.cut_per_island[j] += (new_cells & isl.cell_mask).bit_count()
        self.cut_mask |= br.black_mask
        return True

    def _white_feasible(self):
        # 每个非贴边白区都要并到某个贴边白区。
        for c in range(self.wc):
            if (self.o.nonborder_wc_mask >> c) & 1:
                if not self.root_border[self._find(self.n + c)]:
                    return False
        return True

    def _better(self, cost, count, picked):
        if self.best is None:
            return True
        bc, bn, bl = self.best
        if cost != bc:
            return cost < bc
        if count != bn:
            return count < bn
        return list(picked) < list(bl)

    def solve(self):
        if any(isl.min_spray > len(isl.cells) for isl in self.o.islands):
            return None
        self._dfs(0, 0)
        return None if self.best is None else list(self.best[2])

    def _dfs(self, i, count):
        o = self.o
        if self.best is not None:
            cur_cost = self.cut_mask.bit_count()
            bc, bn, _ = self.best
            if cur_cost > bc or (cur_cost == bc and count >= bn):
                return
        if i == self.n:
            if self._white_feasible() and self._better(
                self.cut_mask.bit_count(), count, self.selected
            ):
                self.best = (
                    self.cut_mask.bit_count(),
                    count,
                    tuple(self.selected),
                )
            return
        # 分支一：选第 i 条桥（先选，尽早拿到可行界）。
        if count < o.max_bridges:
            br = o.bridges[i]
            mark = len(self.stack)
            saved_mask = self.cut_mask
            saved_counts = self.cut_per_island[:]
            self._activate_bridge(i)
            # 矩形变白后的每个新白格，经四邻域并入相邻原白区（斜碰不算）。
            touched = br.wc_mask
            for yy in range(br.y0, br.y1 + 1):
                for xx in range(br.x0, br.x1 + 1):
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = xx + dx, yy + dy
                        if 0 <= nx < o.width and 0 <= ny < o.height:
                            cid = o.wc_label[ny][nx]
                            if cid != -1:
                                touched |= 1 << cid
            c = 0
            while touched:
                if touched & 1:
                    self._union(i, self.n + c)
                touched >>= 1
                c += 1
            # 桥体几何共边/重叠的已选桥也相连。
            for j in self.adj[i]:
                if self.parent[j] != -1:
                    self._union(i, j)
            ink_ok = self._add_bridge_ink(i)
            if ink_ok:
                self.selected.append(i)
                self._dfs(i + 1, count + 1)
                self.selected.pop()
            # 回滚。
            self._rollback(mark)
            self.parent[i] = -1
            self.cut_mask = saved_mask
            self.cut_per_island = saved_counts
        # 分支二：不选。
        self._dfs(i + 1, count)


# --------------------------------------------------------------------------- #
# 留桥后的黑区重描与校验
# --------------------------------------------------------------------------- #


def remaining_black(order: Order, picked):
    cut = 0
    for i in picked:
        cut |= order.bridges[i].black_mask
    return order.ink_mask & ~cut, cut


def mask_to_grid(m, w, h):
    return [[bool((m >> (y * w + x)) & 1) for x in range(w)] for y in range(h)]


def boundary_loops(m, w, h):
    """追踪黑格位集的全部边界环；每条边黑白各居一侧，绝不在白区内部走刀。"""
    grid = mask_to_grid(m, w, h)

    def black(x, y):
        return 0 <= x < w and 0 <= y < h and grid[y][x]

    # 有向边：黑格在边的右侧（顺时针外轮廓、逆时针内孔）。
    edges = []
    edge_set = set()
    for y in range(h):
        for x in range(w):
            if not grid[y][x]:
                continue
            sides = [
                ((x, y), (x + 1, y), (0, -1)),       # 上边，黑在南(右)
                ((x + 1, y), (x + 1, y + 1), (1, 0)),  # 右边，黑在西(右)
                ((x + 1, y + 1), (x, y + 1), (0, 1)),  # 下边，黑在北(右)
                ((x, y + 1), (x, y), (-1, 0)),         # 左边，黑在东(右)
            ]
            for a, b, inward in sides:
                nx, ny = x + inward[0], y + inward[1]
                if not black(nx, ny):
                    if (a, b) not in edge_set:
                        edge_set.add((a, b))
                        edges.append((a, b))

    nexts = {}
    for idx, (a, b) in enumerate(edges):
        nexts.setdefault(a, []).append(idx)

    def turn_priority(prev, nxt):
        v = (prev[1][0] - prev[0][0], prev[1][1] - prev[0][1])
        wv = (nxt[1][0] - nxt[0][0], nxt[1][1] - nxt[0][1])
        cross = v[0] * wv[1] - v[1] * wv[0]
        dot = v[0] * wv[0] + v[1] * wv[1]
        if cross > 0:
            return 0
        if dot > 0:
            return 1
        if cross < 0:
            return 2
        return 3

    visited = [False] * len(edges)
    loops = []
    for start in range(len(edges)):
        if visited[start]:
            continue
        cur = start
        first_a = edges[start][0]
        path = [first_a]
        while True:
            a, b = edges[cur]
            visited[cur] = True
            if b == first_a:
                break
            path.append(b)
            best, prio = -1, 99
            for idx in nexts.get(b, ()):
                if not visited[idx]:
                    p = turn_priority(edges[cur], edges[idx])
                    if p < prio:
                        best, prio = idx, p
            if best < 0:
                raise RuntimeError("边界未闭合，刀路无法生成")
            cur = best
        if len(path) < 4:
            raise RuntimeError("出现退化环")
        loops.append(path)
    return loops, grid


def signed_area(loop):
    s = 0
    for (x1, y1), (x2, y2) in zip(loop, loop[1:] + loop[:1]):
        s += x1 * y2 - x2 * y1
    return s / 2.0


def verify_toolpath(order: Order, bridge_objs, black_mask, loops, grid):
    w, h = order.width, order.height
    # 1. 每条边必须一侧黑一侧非黑，且黑侧属于留桥后黑区。
    for loop in loops:
        for a, b in zip(loop, loop[1:] + loop[:1]):
            mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
            if a[1] == b[1]:  # 水平边：检查南北两格
                x = int(mx)
                y_above = int(my - 0.5)
                y_below = int(my + 0.5)
                above = 0 <= y_above < h and grid[y_above][x]
                below = 0 <= y_below < h and grid[y_below][x]
                if above == below:
                    raise RuntimeError("刀路边两侧颜色相同")
            else:  # 竖直边：检查东西两格
                y = int(my)
                x_left = int(mx - 0.5)
                x_right = int(mx + 0.5)
                left = 0 <= x_left < w and grid[y][x_left]
                right = 0 <= x_right < w and grid[y][x_right]
                if left == right:
                    raise RuntimeError("刀路边两侧颜色相同")
    # 2. 环有向面积绝对值之和 == 留后黑格数（面积守恒，桥上无残留黑）。
    area = sum(abs(signed_area(loop)) for loop in loops)
    if abs(area - black_mask.bit_count()) > 1e-9:
        raise RuntimeError(f"刀路面积 {area} 与存活黑格 {black_mask.bit_count()} 不符")
    # 3. 留后白纸全部四邻域连通到图幅外沿。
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
            if (
                0 <= nx < w
                and 0 <= ny < h
                and not seen[ny][nx]
                and not grid[ny][nx]
            ):
                seen[ny][nx] = True
                queue.append((nx, ny))
    for y in range(h):
        for x in range(w):
            if not grid[y][x] and not seen[y][x]:
                raise RuntimeError("仍有白纸未连到图幅外沿")
    # 4. 每座桥的矩形内不得残留黑格（不能在桥上走刀的前提）。
    for br in bridge_objs:
        for yy in range(br.y0, br.y1 + 1):
            for xx in range(br.x0, br.x1 + 1):
                if grid[yy][xx]:
                    raise RuntimeError(f"桥 {br.ident} 内残留黑格")


def svg_toolpath(order: Order, loops):
    w, h = order.width, order.height
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'width="{w * 20}" height="{h * 20}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    for k, loop in enumerate(loops):
        d = "M " + " L ".join(f"{x} {y}" for x, y in loop) + " Z"
        parts.append(
            f'<path id="cut-loop-{k + 1}" d="{d}" fill="#1a1a1a" '
            f'fill-rule="evenodd" stroke="#c0392b" stroke-width="0.08"/>'
        )
    parts.append("</svg>")
    return "".join(parts)


def svg_preview(order: Order, picked, black_mask, cut_mask):
    w, h = order.width, order.height
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'width="{w * 20}" height="{h * 20}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    for y in range(h):
        for x in range(w):
            bit = 1 << (y * w + x)
            if black_mask & bit:
                parts.append(
                    f'<rect x="{x}" y="{y}" width="1" height="1" fill="#1a1a1a"/>'
                )
            elif cut_mask & bit:
                parts.append(
                    f'<rect x="{x}" y="{y}" width="1" height="1" fill="#f1c40f"/>'
                )
    for i in picked:
        br = order.bridges[i]
        parts.append(
            f'<rect x="{br.x0}" y="{br.y0}" width="{br.x1 - br.x0 + 1}" '
            f'height="{br.y1 - br.y0 + 1}" fill="none" stroke="#2980b9" '
            f'stroke-width="0.12" stroke-dasharray="0.3 0.2"/>'
        )
    parts.append("</svg>")
    return "".join(parts)


# --------------------------------------------------------------------------- #
# 方案汇总
# --------------------------------------------------------------------------- #


def plan(order: Order):
    solver = Solver(order)
    picked = solver.solve()
    if picked is None:
        return {
            "status": "no_toolpath",
            "order": order.name,
            "reason": "在桥条数与各墨岛最小可喷格数约束下不存在合格方案",
        }
    black_mask, cut_mask = remaining_black(order, picked)
    loops, grid = boundary_loops(black_mask, order.width, order.height)
    verify_toolpath(order, [order.bridges[i] for i in picked], black_mask, loops, grid)

    per_island = []
    for isl in order.islands:
        survivors = [
            [x, y] for (x, y) in isl.cells
            if (black_mask >> (y * order.width + x)) & 1
        ]
        per_island.append({
            "islandId": isl.island_id,
            "originalCells": len(isl.cells),
            "minSpray": isl.min_spray,
            "survivingSprayCells": len(survivors),
            "cells": survivors,
        })
    selected = [
        {
            "orderIndex": i,
            "id": order.bridges[i].ident,
            "rect": {
                "x0": order.bridges[i].x0, "y0": order.bridges[i].y0,
                "x1": order.bridges[i].x1, "y1": order.bridges[i].y1,
            },
        }
        for i in picked
    ]
    return {
        "status": "ok",
        "order": order.name,
        "selectedBridges": selected,
        "bridgeCount": len(picked),
        "inkGivenUp": cut_mask.bit_count(),
        "totalSprayCells": black_mask.bit_count(),
        "perIsland": per_island,
        "toolpathLoops": len(loops),
        "svgToolpath": svg_toolpath(order, loops),
        "svgPreview": svg_preview(order, picked, black_mask, cut_mask),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="漏版纸桥选组求解器")
    ap.add_argument("order", nargs="?", help="工单 JSON 路径")
    ap.add_argument("--outdir", help="产物目录（默认与工单同目录）")
    ap.add_argument("--selftest", action="store_true", help="运行内置测试")
    args = ap.parse_args(argv)

    if args.selftest:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_stencil import run_all
        failures = run_all()
        if failures:
            print(f"selftest 失败 {failures} 项", file=sys.stderr)
            return 1
        print("selftest 全部通过")
        return 0

    if not args.order:
        ap.error("缺少工单路径")
    order = load_order(args.order)
    result = plan(order)
    outdir = Path(args.outdir) if args.outdir else Path(args.order).parent
    outdir.mkdir(parents=True, exist_ok=True)
    stem = Path(args.order).stem
    (outdir / f"{stem}.result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if result["status"] == "ok":
        (outdir / f"{stem}.toolpath.svg").write_text(
            result["svgToolpath"], encoding="utf-8"
        )
        (outdir / f"{stem}.preview.svg").write_text(
            result["svgPreview"], encoding="utf-8"
        )
        print(json.dumps({
            "status": "ok",
            "selected": [b["id"] for b in result["selectedBridges"]],
            "inkGivenUp": result["inkGivenUp"],
            "totalSprayCells": result["totalSprayCells"],
            "perIsland": [
                {"islandId": p["islandId"], "surviving": p["survivingSprayCells"]}
                for p in result["perIsland"]
            ],
        }, ensure_ascii=False, indent=2))
    else:
        print("NO TOOLPATH:", result["reason"], file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

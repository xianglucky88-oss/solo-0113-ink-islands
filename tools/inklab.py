#!/usr/bin/env python3
"""Reference lab for the ink-island constrained path planner.

This is an independent (Python) implementation of:
  * the original collinear-flatten workflow (mask -> 4-connected components
    -> boundary edges -> turn-priority loop trace -> collinear flatten),
  * exact center fill evaluation (pixel centers scaled x2, center-on-edge = ink,
    SVG nonzero fill rule),
  * exact ring geometry predicates (intersection / tangency / containment),
  * exhaustive deletion-subset optimization with per-island vertex and flip
    budgets, circled corner anchors and circled hole-pixel groups,
  * the singleton-vs-combo trap diagnostics and cap-relaxation verdicts.

It is a design / cross-check tool.  The shipped product implementation is the
Go code in /workspace; the SVG auditor is audit_svg.py.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from itertools import combinations
from typing import List, Tuple, Dict, Any, Optional

P = Tuple[int, int]

# ---------------------------------------------------------------------------
# Original workflow (ports of the Go pipeline)
# ---------------------------------------------------------------------------

NEIGHBORS = [(1, 0), (0, 1), (-1, 0), (0, -1)]


def mask_of(pixels: List[List[int]], threshold: int, invert: bool = False) -> List[List[bool]]:
    out = []
    for row in pixels:
        r = []
        for v in row:
            if invert:
                v = 255 - v
            r.append(v <= threshold)
        out.append(r)
    return out


def components(m: List[List[bool]]) -> List[Dict[str, Any]]:
    h, w = len(m), len(m[0])
    seen = [[False] * w for _ in range(h)]
    comps = []
    for y in range(h):
        for x in range(w):
            if not m[y][x] or seen[y][x]:
                continue
            cells = []
            stack = [(x, y)]
            seen[y][x] = True
            while stack:
                cx, cy = stack.pop()
                cells.append((cx, cy))
                for dx, dy in NEIGHBORS:
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and m[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        stack.append((nx, ny))
            comps.append({"id": len(comps) + 1, "cells": cells})
    return comps


def boundary_edges(cells: List[P]) -> List[Tuple[P, P]]:
    s = set(cells)
    edges = []
    for x, y in cells:
        a, b, d, e = (x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)
        for i, n in enumerate([(0, -1), (1, 0), (0, 1), (-1, 0)]):
            if (x + n[0], y + n[1]) not in s:
                edges.append([(a, b), (b, d), (d, e), (e, a)][i])
    return edges


def turn_priority(prev: Tuple[P, P], nxt: Tuple[P, P]) -> int:
    vx = prev[1][0] - prev[0][0]
    vy = prev[1][1] - prev[0][1]
    wx = nxt[1][0] - nxt[0][0]
    wy = nxt[1][1] - nxt[0][1]
    cross = vx * wy - vy * wx
    dot = vx * wx + vy * wy
    if cross > 0:
        return 0
    if dot > 0:
        return 1
    if cross < 0:
        return 2
    return 3


def trace_loops(edges: List[Tuple[P, P]]) -> List[List[P]]:
    es = sorted(edges, key=lambda e: (e[0][1], e[0][0], e[1][1], e[1][0]))
    nxt: Dict[P, List[int]] = {}
    for i, e in enumerate(es):
        nxt.setdefault(e[0], []).append(i)
    visited = [False] * len(es)
    loops = []
    for start, e0 in enumerate(es):
        if visited[start]:
            continue
        cur = start
        path = [e0[0]]
        while True:
            e = es[cur]
            visited[cur] = True
            if e[1] == e0[0]:
                break
            path.append(e[1])
            best, prio = -1, 4
            for i in nxt.get(e[1], []):
                if not visited[i]:
                    p = turn_priority(e, es[i])
                    if p < prio:
                        best, prio = i, p
            if best < 0:
                raise RuntimeError("open boundary")
            cur = best
        if len(path) < 4:
            raise RuntimeError("degenerate loop")
        loops.append(path)
    return loops


def simplify_collinear(points: List[P]) -> List[P]:
    out = []
    n = len(points)
    for i, p in enumerate(points):
        a = (p[0] - points[(i - 1) % n][0], p[1] - points[(i - 1) % n][1])
        b = (points[(i + 1) % n][0] - p[0], points[(i + 1) % n][1] - p[1])
        cross = a[0] * b[1] - a[1] * b[0]
        dot = a[0] * b[0] + a[1] * b[1]
        if cross != 0 or dot <= 0:
            out.append(p)
    return out


def signed_area(poly: List[P]) -> float:
    s = 0
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        s += a[0] * b[1] - a[1] * b[0]
    return s / 2.0


def trace_island(cells: List[P], do_simplify: bool = True) -> List[Dict[str, Any]]:
    loops = trace_loops(boundary_edges(cells))
    out = []
    for lp in loops:
        if do_simplify:
            lp = simplify_collinear(lp)
        out.append({"points": lp, "area": signed_area(lp)})
    # outer first (positive shoelace area in this coordinate convention)
    out.sort(key=lambda l: -l["area"])
    return out


# ---------------------------------------------------------------------------
# Exact geometry (doubled integer coordinates for half-integer centers)
# ---------------------------------------------------------------------------

def d2(p: P) -> P:
    return (2 * p[0], 2 * p[1])


def center2(cx: int, cy: int) -> P:
    return (2 * cx + 1, 2 * cy + 1)


def cross2(a: P, b: P, c: P) -> int:
    """(b-a) x (c-a) in doubled coords."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def on_segment2(p: P, a: P, b: P) -> bool:
    return cross2(a, b, p) == 0 and min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])


def seg_relation(a: P, b: P, c: P, d: P) -> str:
    """Return 'none' | 'touch' | 'cross' for two closed segments (integer coords).

    'touch' covers endpoint contact and collinear overlap; 'cross' is a proper
    interior crossing.
    """
    o1 = cross2(a, b, c)
    o2 = cross2(a, b, d)
    o3 = cross2(c, d, a)
    o4 = cross2(c, d, b)
    if o1 == 0 and on_segment2(c, a, b):
        return "touch"
    if o2 == 0 and on_segment2(d, a, b):
        return "touch"
    if o3 == 0 and on_segment2(a, c, d):
        return "touch"
    if o4 == 0 and on_segment2(b, c, d):
        return "touch"
    if ((o1 > 0 and o2 < 0) or (o1 < 0 and o2 > 0)) and ((o3 > 0 and o4 < 0) or (o3 < 0 and o4 > 0)):
        return "cross"
    return "none"


def point_in_ring(p: P, ring: List[P]) -> int:
    """0 outside, 1 inside, 2 boundary (ray cast, exact). p in any int scale."""
    n = len(ring)
    for i in range(n):
        if on_segment2(p, ring[i], ring[(i + 1) % n]):
            return 2
    inside = False
    px, py = p
    for i in range(n):
        a = ring[i]
        b = ring[(i + 1) % n]
        # ray to +x
        if (a[1] > py) != (b[1] > py):
            # x intersection = a.x + (py-a.y)*(b.x-a.x)/(b.y-a.y); compare px
            num = (b[0] - a[0]) * (py - a[1])
            den = b[1] - a[1]
            # compare px < xint  <=>  px*den < num with sign handling
            if den > 0:
                if px * den < a[0] * den + num:
                    inside = not inside
            else:
                if px * den > a[0] * den + num:
                    inside = not inside
    return 1 if inside else 0


def ring_self_contact(ring: List[P]) -> bool:
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        for j in range(i + 1, n):
            c, d = ring[j], ring[(j + 1) % n]
            # skip edges sharing a ring vertex (cyclic adjacency)
            if (i + 1) % n == j or (j + 1) % n == i:
                continue
            if seg_relation(a, b, c, d) != "none":
                return True
    return False


def rings_contact(r1: List[P], r2: List[P]) -> bool:
    n1, n2 = len(r1), len(r2)
    for i in range(n1):
        a, b = r1[i], r1[(i + 1) % n1]
        for j in range(n2):
            c, d = r2[j], r2[(j + 1) % n2]
            if seg_relation(a, b, c, d) != "none":
                return True
    return False


def ring_inside_ring(inner: List[P], outer: List[P]) -> bool:
    """Every vertex strictly inside outer and no edge touches/crosses outer."""
    for p in inner:
        if point_in_ring(p, outer) != 1:
            return False
    n = len(inner)
    for i in range(n):
        a, b = inner[i], inner[(i + 1) % n]
        for j in range(len(outer)):
            c, d = outer[j], outer[(j + 1) % len(outer)]
            if seg_relation(a, b, c, d) != "none":
                return False
    return True


def path_filled(loops: List[List[P]], cx: int, cy: int, rule: str = "nonzero") -> bool:
    """Whether pixel center (cx+0.5, cy+0.5) gets ink under the path fill rule.

    Boundary (center exactly on an edge) counts as ink per the task rule.
    Loops retain their traced orientation; nonzero winding composes outer and
    hole subpaths exactly like SVG fill-rule="nonzero".
    """
    p = center2(cx, cy)
    # boundary inclusion first
    winding = 0
    for ring in loops:
        n = len(ring)
        for i in range(n):
            a = d2(ring[i])
            b = d2(ring[(i + 1) % n])
            if on_segment2(p, a, b):
                return True
            # winding number contribution of directed edge a->b around p
            if a[1] <= p[1]:
                if b[1] > p[1] and cross2(a, b, p) > 0:
                    winding += 1
            else:
                if b[1] <= p[1] and cross2(a, b, p) < 0:
                    winding -= 1
    if rule == "evenodd":
        # recompute parity via ray cast across loops
        parity = 0
        for ring in loops:
            parity ^= point_in_ring(p, [d2(q) for q in ring]) == 1
        return parity == 1
    return winding != 0


def fill_grid(loops: List[List[P]], W: int, H: int) -> List[List[bool]]:
    """Fast exact center classification for ALL pixel centers.

    Scanline sweep at each center row y=2cy+1 in doubled coordinates.
    Returns ink[cy][cx]; a center exactly on an edge is ink (boundary rule).
    Nonzero winding with the loops' traced orientations.
    """
    from functools import cmp_to_key

    def cmp_ev(e1, e2):
        # compare xnum1/den1 vs xnum2/den2, den>0
        left = e1[0] * e2[1]
        right = e2[0] * e1[1]
        return -1 if left < right else (1 if left > right else 0)

    grid = [[False] * W for _ in range(H)]
    for cy in range(H):
        y = 2 * cy + 1
        events = []  # (xnum, den>0, delta)
        for ring in loops:
            n = len(ring)
            for i in range(n):
                ax, ay = 2 * ring[i][0], 2 * ring[i][1]
                bx, by = 2 * ring[(i + 1) % n][0], 2 * ring[(i + 1) % n][1]
                if ay < y < by:  # algebraically upward crossing
                    den = by - ay
                    xnum = ax * den + (y - ay) * (bx - ax)
                    events.append((xnum, den, +1))
                elif by < y < ay:  # downward crossing
                    den = ay - by
                    xnum = ax * den + (ay - y) * (bx - ax)
                    events.append((xnum, den, -1))
        events.sort(key=cmp_to_key(cmp_ev))
        # merge equal-x groups
        groups = []  # (xnum, den, delta_sum)
        for e in events:
            if groups and e[0] * groups[-1][1] == groups[-1][0] * e[1]:
                g = groups[-1]
                groups[-1] = (g[0], g[1], g[2] + e[2])
            else:
                groups.append(e)
        total = sum(g[2] for g in groups)
        gi = 0
        left = 0
        for cx in range(W):
            px = 2 * cx + 1
            boundary = False
            while gi < len(groups):
                xnum, den, delta = groups[gi]
                cmpv = xnum - px * den  # >0 means intersection right of center
                if cmpv < 0:
                    left += delta
                    gi += 1
                elif cmpv == 0:
                    boundary = True
                    break
                else:
                    break
            if boundary:
                grid[cy][cx] = True
            else:
                # winding at point = crossings strictly to the right
                grid[cy][cx] = (total - left) != 0
    return grid


# ---------------------------------------------------------------------------
# Planner
# ---------------------------------------------------------------------------

@dataclass
class Candidate:
    island_id: int
    del_slots: Tuple[Tuple[int, int, P], ...]  # (loop_idx, vertex_idx, point)
    loops: List[List[P]]
    points: int
    flips: int
    black_lost: int
    white_gained: int
    valid: bool
    reasons: List[str] = field(default_factory=list)


def build_candidate(island: Dict[str, Any], del_mask: int, deletable: List[List[int]],
                    req: Dict[str, Any], grid_w: int, grid_h: int,
                    ref_mask: List[List[bool]], other_cells: List[List[P]]) -> Candidate:
    """del_mask bit k selects deletion of deletable[loop][idx] slot order."""
    orig_loops = island["loops"]
    spec = req["islands"][island["spec_index"]]
    loops: List[List[P]] = []
    del_slots = []
    bit = 0
    for li, ring in enumerate(orig_loops):
        del_indices = set()
        for vi in deletable[li]:
            if (del_mask >> bit) & 1:
                del_indices.add(vi)
                del_slots.append((li, vi, ring[vi]))
            bit += 1
        new_ring = [p for vi, p in enumerate(ring) if vi not in del_indices]
        loops.append(new_ring)
    reasons = []
    total_points = sum(len(r) for r in loops)

    # ring structural validity
    for li, r in enumerate(loops):
        if len(r) < 3:
            reasons.append(f"loop{li} degenerate({len(r)})")
            continue
        if ring_self_contact(r):
            reasons.append(f"loop{li} self-contact")
        want_sign = 1 if li == 0 else -1
        if (signed_area(r) > 0) != (want_sign > 0) or signed_area(r) == 0:
            reasons.append(f"loop{li} orientation lost")
    if not any("degenerate" in x or "self-contact" in x or "orientation" in x for x in reasons):
        # same-island ring contacts
        for i in range(len(loops)):
            for j in range(i + 1, len(loops)):
                if rings_contact(loops[i], loops[j]):
                    reasons.append(f"rings {i},{j} contact")
        # hole rings inside original outer ring
        orig_outer = orig_loops[0]
        for li in range(1, len(loops)):
            if not ring_inside_ring(loops[li], orig_outer):
                reasons.append(f"hole{li} escapes original outer")
        # circled hole mark groups
        for g in spec.get("holeGroups", []):
            hi = g["hole"]
            for (cx, cy) in g["pixels"]:
                p2 = center2(cx, cy)
                if point_in_ring(p2, [d2(q) for q in loops[hi]]) != 1:
                    reasons.append(f"mark {cx},{cy} leaves hole{hi}")
                if path_filled(loops, cx, cy):
                    reasons.append(f"mark {cx},{cy} becomes ink")
        # cross-island ring contacts with every other island candidate? handled
        # at joint combination; here check against OTHER ORIGINAL rings as an
        # early hard guard is NOT required (candidate-vs-candidate only), so
        # skip.  Neighbour original black cells must not be covered:
        for oc in other_cells:
            for (cx, cy) in oc:
                if path_filled(loops, cx, cy):
                    reasons.append(f"covers neighbour black {cx},{cy}")
                    break
    # pixel flip accounting vs this island's own reference component mask
    fg = fill_grid(loops, grid_w, grid_h)
    flips = black_lost = white_gained = 0
    for y in range(grid_h):
        for x in range(grid_w):
            ink = fg[y][x]
            ref = ref_mask[y][x]
            if ink != ref:
                flips += 1
                if ref and not ink:
                    black_lost += 1
                elif not ref and ink:
                    white_gained += 1
    if not req.get("relaxFlips") and flips > spec["maxFlips"]:
        reasons.append(f"flips {flips} > cap {spec['maxFlips']}")
    if not req.get("relaxVertices") and total_points > spec["maxVertices"]:
        reasons.append(f"vertices {total_points} > cap {spec['maxVertices']}")
    return Candidate(island["id"], tuple(del_slots), loops, total_points, flips,
                     black_lost, white_gained, len(reasons) == 0, reasons)


def prepare_island(spec_index: int, spec: Dict[str, Any], traced: Dict[str, Any],
                   comp: Dict[str, Any]) -> Dict[str, Any]:
    loops = traced["loops"]
    anchor_pts = set(map(tuple, spec.get("anchors", [])))
    outer = loops[0]["points"]
    anchor_idx = []
    for ap in anchor_pts:
        hits = [i for i, p in enumerate(outer) if p == ap]
        if len(hits) != 1:
            raise RuntimeError(f"anchor {ap} not a unique outer vertex: {hits}")
        anchor_idx.append(hits[0])
    anchor_set = set(anchor_idx)
    deletable = []
    for li, lp in enumerate(loops):
        idxs = [vi for vi in range(len(lp["points"])) if not (li == 0 and vi in anchor_set)]
        deletable.append(idxs)
    return {"id": comp["id"], "spec_index": spec_index, "loops": [lp["points"] for lp in loops],
            "loop_areas": [lp["area"] for lp in loops], "deletable": deletable,
            "n_slots": sum(len(x) for x in deletable), "anchor_idx": sorted(anchor_idx)}


def enumerate_island(prepared: Dict[str, Any], req: Dict[str, Any], grid: Dict[str, int],
                     ref_mask: List[List[bool]], other_cells: List[List[P]]) -> List[Candidate]:
    n = prepared["n_slots"]
    cands = []
    for mask in range(1 << n):
        c = build_candidate(prepared, mask, prepared["deletable"], req,
                             grid["w"], grid["h"], ref_mask, other_cells)
        cands.append(c)
    return cands


def joint_solve(req: Dict[str, Any], prep: List[Dict[str, Any]],
                cand_lists: List[List[Candidate]]) -> Optional[Dict[str, Any]]:
    """Exhaustive DFS over per-island candidates with cross ring checks."""
    best = None
    chosen = [None] * len(prep)

    def cross_ok(i: int, c: Candidate) -> bool:
        for j in range(i):
            cj = chosen[j]
            if cj is None:
                continue
            for ri, r1 in enumerate(c.loops):
                for r2 in cj.loops:
                    if rings_contact(r1, r2):
                        return False
        return True

    def dfs(i: int, total_flips: int, total_points: int):
        nonlocal best
        if best is not None:
            bf, bp = best["flips"], best["points"]
            if total_flips > bf or (total_flips == bf and total_points >= bp):
                return
        if i == len(prep):
            best = {"flips": total_flips, "points": total_points,
                    "cands": list(chosen)}
            return
        for c in sorted(cand_lists[i], key=lambda c: (c.flips, c.points,
                                                      tuple(sorted(s[2] for s in c.del_slots)))):
            if not c.valid:
                continue
            if not cross_ok(i, c):
                continue
            chosen[i] = c
            dfs(i + 1, total_flips + c.flips, total_points + c.points)
            chosen[i] = None

    # order islands by candidate count ascending for pruning
    order = sorted(range(len(prep)), key=lambda i: len(cand_lists[i]))
    # remap chosen indexing: simplest recursive over `order`
    chosen_map: Dict[int, Candidate] = {}

    def dfs2(k: int, total_flips: int, total_points: int):
        nonlocal best
        if best is not None:
            bf, bp = best["flips"], best["points"]
            if total_flips > bf or (total_flips == bf and total_points >= bp):
                return
        if k == len(order):
            best = {"flips": total_flips, "points": total_points,
                    "cands": [chosen_map[i] for i in range(len(prep))]}
            return
        i = order[k]
        for c in sorted(cand_lists[i], key=lambda c: (c.flips, c.points,
                                                      tuple(sorted(s[2] for s in c.del_slots)))):
            if not c.valid:
                continue
            ok = True
            for j, cj in chosen_map.items():
                for r1 in c.loops:
                    for r2 in cj.loops:
                        if rings_contact(r1, r2):
                            ok = False
                            break
                    if not ok:
                        break
                if not ok:
                    break
            if not ok:
                continue
            chosen_map[i] = c
            dfs2(k + 1, total_flips + c.flips, total_points + c.points)
            del chosen_map[i]

    dfs2(0, 0, 0)
    return best


# ---------------------------------------------------------------------------
# Fixture (draft) -- mirrors plan_fixture.go which is the shipped source
# ---------------------------------------------------------------------------

def build_fixture() -> Dict[str, Any]:
    W, H = 26, 16
    pixels = [[235] * W for _ in range(H)]

    def put_cells(cells, v=20):
        for x, y in cells:
            pixels[y][x] = v

    # Island A: left blob with a diagonal staircase on its upper-right face
    # (facing the one-cell gap column x=13).
    a_rows = {
        2: range(4, 9),     # x 4..8
        3: range(3, 10),    # x 3..9
        4: range(3, 11),    # x 3..10
        5: range(3, 12),    # x 3..11
        6: range(3, 13),    # x 3..12
        7: range(3, 13),
        8: range(3, 13),
        9: range(3, 12),    # x 3..11
        10: range(3, 11),   # x 3..10
        11: range(4, 10),   # x 4..9
        12: range(5, 9),    # x 5..8
    }
    a_cells = [(x, y) for y, xs in a_rows.items() for x in xs]
    # small stepped hole H_A (9 white cells)
    hole_a = {(5, 8), (6, 8), (7, 8),
              (5, 9), (6, 9), (7, 9), (8, 9),
              (6, 10), (7, 10)}
    a_cells = [c for c in a_cells if c not in hole_a]
    put_cells(a_cells)

    # Island B: right blob, mirror staircase on upper-LEFT face; its leftmost
    # cell column is x=14 -> exactly one empty column (x=13) between islands.
    b_rows = {
        2: range(17, 22),   # x 17..21
        3: range(16, 22),   # x 16..21
        4: range(15, 22),   # x 15..21
        5: range(14, 22),   # x 14..21
        6: range(14, 22),
        7: range(14, 22),
        8: range(14, 22),
        9: range(15, 22),
        10: range(16, 22),
        11: range(17, 22),
        12: range(18, 21),  # x 18..20
    }
    b_cells = [(x, y) for y, xs in b_rows.items() for x in xs]
    hole_b = {(18, 8), (19, 8), (20, 8),
              (17, 9), (18, 9), (19, 9), (20, 9),
              (18, 10), (19, 10)}
    b_cells = [c for c in b_cells if c not in hole_b]
    put_cells(b_cells)

    req = {
        "name": "acceptance",
        "pixels": pixels,
        "threshold": 100,
        "minArea": 3,
        "islands": [
            {
                "id": 1,
                # circled outer corners: the convex tips of the facing stair
                # plus the extreme silhouette corners (all real flattened verts)
                "anchors": [(4, 2), (9, 2), (10, 3), (11, 4), (12, 5), (13, 6),
                            (13, 9), (12, 9), (12, 10), (11, 10), (11, 11),
                            (10, 11), (10, 12), (9, 12), (9, 13), (5, 13),
                            (5, 12), (4, 12), (4, 11), (3, 11), (3, 3), (4, 3)],
                "holeGroups": [{"hole": 1, "pixels": [(6, 9), (7, 9)]}],
                "maxVertices": 30,
                "maxFlips": 8,
            },
            {
                "id": 2,
                "anchors": [(17, 2), (22, 2), (22, 12), (21, 12), (21, 13),
                            (18, 13), (18, 12), (17, 12), (17, 11), (16, 11),
                            (16, 10), (15, 10), (15, 9), (14, 9), (14, 5),
                            (15, 4), (16, 3)],
                "holeGroups": [{"hole": 1, "pixels": [(18, 9), (19, 9)]}],
                "maxVertices": 26,
                "maxFlips": 8,
            },
        ],
    }
    return {"w": W, "h": H, "request": req, "a_cells": a_cells, "b_cells": b_cells,
            "hole_a": sorted(hole_a), "hole_b": sorted(hole_b)}


def analyze(req: Dict[str, Any], verbose: bool = True) -> Dict[str, Any]:
    pix = req["pixels"]
    m = mask_of(pix, req.get("threshold", 100), req.get("invert", False))
    comps = components(m)
    if verbose:
        print("components:", [(c["id"], len(c["cells"])) for c in comps])
    comp_by_id = {c["id"]: c for c in comps}
    traced_by_id = {}
    prep = []
    cand_lists = []
    for si, spec in enumerate(req["islands"]):
        c = comp_by_id[spec["id"]]
        tr = trace_island(c["cells"], True)
        traced_by_id[spec["id"]] = tr
        if verbose:
            print(f"--- island {spec['id']}: {len(c['cells'])} cells, {len(tr)} loops")
            for li, lp in enumerate(tr):
                print(f"  loop{li} area={lp['area']:.0f} n={len(lp['points'])} pts={lp['points']}")
        p = prepare_island(si, spec, {"loops": tr}, c)
        prep.append(p)
        ref = [[False] * req["_w"] for _ in range(req["_h"])] if "_w" in req else None
    # build per-island reference masks and neighbour cell lists
    W = len(pix[0]); H = len(pix)
    ref_masks = {}
    other_cells_list = {}
    for spec in req["islands"]:
        c = comp_by_id[spec["id"]]
        rm = [[False] * W for _ in range(H)]
        for (x, y) in c["cells"]:
            rm[y][x] = True
        ref_masks[spec["id"]] = rm
        others = [comp_by_id[s["id"]]["cells"] for s in req["islands"] if s["id"] != spec["id"]]
        other_cells_list[spec["id"]] = others
    for p in prep:
        spec = req["islands"][p["spec_index"]]
        cl = enumerate_island(p, req, {"w": W, "h": H}, ref_masks[spec["id"]],
                              other_cells_list[spec["id"]])
        cand_lists.append(cl)
        if verbose:
            valid = [c for c in cl if c.valid]
            print(f"island {spec['id']}: subsets={len(cl)} valid={len(valid)} "
                  f"slots={p['n_slots']}")
            best = sorted(valid, key=lambda c: (c.flips, c.points,
                                                tuple(sorted(s[2] for s in c.del_slots))))[:5]
            for c in best:
                print(f"  BEST flips={c.flips}(lost {c.black_lost}/gain {c.white_gained}) "
                      f"pts={c.points} del={[s[2] for s in c.del_slots]}")
    best = joint_solve(req, prep, cand_lists)
    if verbose:
        if best:
            print("JOINT BEST:", best["flips"], "flips", best["points"], "points")
            for c in best["cands"]:
                print(f"  island {c.island_id}: del={[s[2] for s in c.del_slots]} "
                      f"flips={c.flips} pts={c.points}")
        else:
            print("JOINT BEST: INFEASIBLE")
    return {"prep": prep, "cand_lists": cand_lists, "best": best, "traced": traced_by_id,
            "comps": comps}


def main():
    fx = build_fixture()
    req = fx["request"]
    req["_w"] = fx["w"]; req["_h"] = fx["h"]
    print(f"grid {fx['w']}x{fx['h']}; hole A cells {fx['hole_a']}")
    analyze(req)


if __name__ == "__main__":
    main()

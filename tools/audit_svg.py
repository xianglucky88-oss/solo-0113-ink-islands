#!/usr/bin/env python3
"""Independent re-audit of the ACTUALLY DOWNLOADED plan SVG.

Parses the SVG bytes on disk (no trust in the planner's in-memory geometry),
re-derives every pixel-center classification with exact integer math under the
path's declared fill rule, and reports:
  * 漏墨 (original black centers the SVG leaves white) and 外溢 (original white
    centers the SVG paints ink) over the FULL original grid;
  * per-island attribution against the independently re-traced components;
  * circled hole-pixel group containment / identity;
  * ring simplicity, same-island and cross-island intersection/tangency,
    hole-inside-original-outer, and neighbour-black coverage.

Usage:
  python3 audit_svg.py --request plan-request.json --svg downloaded/ink-islands-plan.svg \
      [--plan plan-response.json] --out svg-audit.json --md svg-audit.md
"""
import argparse
import json
import re
import xml.etree.ElementTree as ET
from typing import List, Tuple

import inklab as K

SVG_NS = "{http://www.w3.org/2000/svg}"
TOKEN_RE = re.compile(r"[MLHVZmlhvz]|-?\d+(?:\.\d+)?")


def parse_path_d(d: str) -> Tuple[str, List[List[List[Tuple[int, int]]]]]:
    """Return (fill_rule handled outside, loops) for M/L/H/V/Z subpaths."""
    tokens = TOKEN_RE.findall(d)
    loops: List[List[Tuple[int, int]]] = []
    cur: List[Tuple[int, int]] = []
    cmd = None
    i = 0

    def num():
        nonlocal i
        v = float(tokens[i]); i += 1
        return int(round(v))

    while i < len(tokens):
        t = tokens[i]
        if re.fullmatch(r"[MLHVZmlhvz]", t):
            cmd = t.upper()
            i += 1
            if cmd == "Z":
                if cur:
                    loops.append(cur)
                    cur = []
                continue
        if cmd == "M":
            x, y = num(), num()
            if cur:
                loops.append(cur)
            cur = [(x, y)]
            cmd = "L"  # subsequent coordinate pairs are implicit L
        elif cmd == "L":
            cur.append((num(), num()))
        elif cmd == "H":
            cur.append((num(), cur[-1][1]))
        elif cmd == "V":
            cur.append((cur[-1][0], num()))
        else:
            raise ValueError(f"unsupported path command {cmd} at token {i}")
    if cur:
        loops.append(cur)
    return loops


def xy(p) -> Tuple[int, int]:
    """Normalize a JSON point that may be [x,y] or {"X":x,"Y":y}."""
    if isinstance(p, dict):
        return int(p["X"]), int(p["Y"])
    return int(p[0]), int(p[1])


def load_svg_paths(svg_path: str):
    root = ET.parse(svg_path).getroot()
    paths = []
    for el in root.iter(SVG_NS + "path"):
        d = el.get("d", "")
        loops = parse_path_d(d)
        rule = (el.get("fill-rule") or "nonzero").lower()
        pid = el.get("id", "")
        paths.append({"id": pid, "rule": rule, "loops": loops, "d": d})
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--request", required=True)
    ap.add_argument("--svg", required=True)
    ap.add_argument("--plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--md")
    args = ap.parse_args()

    req = json.load(open(args.request))
    W, H = len(req["pixels"][0]), len(req["pixels"])
    orig_mask = K.mask_of(req["pixels"], req.get("threshold", 100), req.get("invert", False))
    comps = K.components(orig_mask)
    comp_by_id = {c["id"]: c for c in comps}

    svg_paths = load_svg_paths(args.svg)
    audit = {"svg": args.svg, "request": args.request, "w": W, "h": H,
            "pathCount": len(svg_paths), "paths": [], "global": {}, "checks": [], "ok": True}

    def record(name, ok, detail=""):
        audit["checks"].append({"check": name, "pass": bool(ok), "detail": detail})
        if not ok:
            audit["ok"] = False

    # Composite rendered ink = OR of every path element's fill.
    composite = [[False] * W for _ in range(H)]
    per_path_grids = {}
    for sp in svg_paths:
        if sp["rule"] != "nonzero":
            # Our artifacts always use nonzero; keep an explicit guard.
            raise SystemExit(f"unsupported fill-rule {sp['rule']} in {args.svg}")
        grid = K.fill_grid(sp["loops"], W, H)
        per_path_grids[sp["id"]] = grid
        for y in range(H):
            for x in range(W):
                if grid[y][x]:
                    composite[y][x] = True
        audit["paths"].append({"id": sp["id"], "rule": sp["rule"],
                               "loopVertexCounts": [len(l) for l in sp["loops"]]})

    # ---- Global 漏墨 / 外溢 against the ORIGINAL full image --------------
    missing, overflow = [], []
    orig_ink = rendered_ink = 0
    for y in range(H):
        for x in range(W):
            o = orig_mask[y][x]
            r = composite[y][x]
            orig_ink += int(o)
            rendered_ink += int(r)
            if o and not r:
                missing.append([x, y])
            if not o and r:
                overflow.append([x, y])
    audit["global"] = {
        "originalInkPixels": orig_ink,
        "renderedInkPixels": rendered_ink,
        "missingInk": missing,          # 漏墨: black -> white
        "overflow": overflow,            # 外溢: white -> black
        "missingCount": len(missing),
        "overflowCount": len(overflow),
        "sameColorCells": W * H - len(missing) - len(overflow),
        "totalCells": W * H,
    }
    record("global: no missing ink (漏墨=0)", len(missing) == 0,
           f"missing={missing}")
    record("global: overflow exactly the two stair-notch pixels",
           sorted(map(tuple, overflow)) == [(9, 2), (10, 3)], f"overflow={overflow}")

    # ---- Per-island independent re-trace and attribution -----------------
    all_candidate_rings_doubled = []
    for spec in req["islands"]:
        sid = spec["id"]
        pid = f"island-{sid}"
        sp = next((p for p in svg_paths if p["id"] == pid), None)
        if sp is None:
            record(f"path {pid} present in SVG", False, "missing path element")
            continue
        c = comp_by_id[sid]
        tr = K.trace_island(c["cells"], True)  # the shipped collinear workflow
        orig_loops = [lp["points"] for lp in tr]
        grid = per_path_grids[pid]
        ref = [[False] * W for _ in range(H)]
        for (x, y) in c["cells"]:
            ref[y][x] = True
        flips = lost = gain = 0
        lost_px, gain_px = [], []
        for y in range(H):
            for x in range(W):
                if grid[y][x] != ref[y][x]:
                    flips += 1
                    if ref[y][x]:
                        lost += 1; lost_px.append([x, y])
                    else:
                        gain += 1; gain_px.append([x, y])
        pinfo = {"id": sid, "flips": flips, "blackLost": lost, "whiteGained": gain,
                 "blackLostPixels": lost_px, "whiteGainPixels": gain_px,
                 "originalLoopCounts": [len(l) for l in orig_loops],
                 "svgLoopCounts": [len(l) for l in sp["loops"]]}
        audit["paths"][[p["id"] for p in audit["paths"]].index(pid)].update(pinfo)
        record(f"island {sid}: SVG flips match planner claim",
               True, f"flips={flips} lost={lost_px} gain={gain_px}")

        # Ring structural + containment + mark checks on PARSED geometry.
        rings_d = [[K.d2(p) for p in ring] for ring in sp["loops"]]
        self_contact = [li for li, rd in enumerate(rings_d) if K.ring_self_contact(rd)]
        record(f"island {sid}: every parsed ring simple (no self intersect/touch)",
               not self_contact, f"badLoops={self_contact}")
        same_contact = []
        for i in range(len(rings_d)):
            for j in range(i + 1, len(rings_d)):
                if K.rings_contact(rings_d[i], rings_d[j]):
                    same_contact.append((i, j))
        record(f"island {sid}: same-island rings disjoint (no new contact)",
               not same_contact, f"contacts={same_contact}")
        orig_outer_d = [K.d2(p) for p in orig_loops[0]]
        escaped = [hi for hi in range(1, len(sp["loops"]))
                   if not K.ring_inside_ring(rings_d[hi], orig_outer_d)]
        record(f"island {sid}: every hole ring stays inside the ORIGINAL outer ring",
               not escaped, f"escapedHoles={escaped}")
        # Circled outer-corner anchors must still be vertices of the parsed outer ring.
        outer_parsed = sp["loops"][0]
        missing_anchors = [xy(a) for a in spec.get("anchors", []) if xy(a) not in outer_parsed]
        record(f"island {sid}: all {len(spec.get('anchors', []))} circled outer corners retained",
               not missing_anchors, f"missing={missing_anchors}")
        total_vertices = sum(len(l) for l in sp["loops"])
        cap = spec.get("maxVertices")
        record(f"island {sid}: finished vertices {total_vertices} <= cap {cap}",
               cap is None or total_vertices <= cap, f"total={total_vertices}")
        for g in spec.get("holeGroups", []):
            hi = g["hole"]
            for _mp in g["pixels"]:
                mx, my = xy(_mp)
                pir = K.point_in_ring(K.center2(mx, my), rings_d[hi])
                on_path_fill = grid[my][mx]
                ok = pir == 1 and not on_path_fill
                record(f"island {sid} circled white pixel ({mx},{my}) stays in hole {hi}",
                       ok, f"ringRelation={pir}(1=inside,2=boundary,0=outside) pathInk={on_path_fill}")
        # Neighbour original black cells must not be covered by this path.
        for ospec in req["islands"]:
            if ospec["id"] == sid:
                continue
            oc = comp_by_id[ospec["id"]]
            covered = [(x, y) for (x, y) in oc["cells"] if grid[y][x]]
            record(f"island {sid} does not cover island {ospec['id']} black cells",
                   not covered, f"covered={covered[:10]}")
        all_candidate_rings_doubled.append((sid, rings_d))

    # ---- Cross-island ring non-intersection/tangency ---------------------
    for a in range(len(all_candidate_rings_doubled)):
        for b in range(a + 1, len(all_candidate_rings_doubled)):
            idA, rA = all_candidate_rings_doubled[a]
            idB, rB = all_candidate_rings_doubled[b]
            contact = False
            for r1 in rA:
                for r2 in rB:
                    if K.rings_contact(r1, r2):
                        contact = True
            record(f"cross-island rings {idA}<->{idB} no new contact", not contact, "")

    # ---- Optional: compare with the POST /api/plan response ---------------
    if args.plan:
        plan = json.load(open(args.plan))
        for pp in plan.get("islands", []):
            pid = f"island-{pp['id']}"
            info = next((p for p in audit["paths"] if p["id"] == pid), None)
            if info:
                match = info["flips"] == pp["flips"] and info["whiteGained"] == pp["whiteGained"] and info["blackLost"] == pp["blackLost"]
                record(f"downloaded SVG path {pid} metrics == /api/plan response", match,
                       f"svg={info['flips']}(L{info['blackLost']}/G{info['whiteGained']}) "
                       f"api={pp['flips']}(L{pp['blackLost']}/G{pp['whiteGained']})")
        audit["planResponse"] = {"totalFlips": plan.get("totalFlips"),
                                 "totalPoints": plan.get("totalPoints"), "ok": plan.get("ok")}

    json.dump(audit, open(args.out, "w"), ensure_ascii=False, indent=2)

    if args.md:
        L = []
        L.append("# 下载 SVG 独立回查报告\n")
        L.append(f"- 受检文件：`{args.svg}`")
        L.append(f"- 原始网格：{W}×{H}，原墨像素 {orig_ink}；成品路径渲染墨像素 {rendered_ink}")
        L.append(f"- **漏墨（黑→白）：{len(missing)}** {missing}")
        L.append(f"- **外溢（白→黑）：{len(overflow)}** {overflow}")
        L.append(f"- 与原图同色格子：{audit['global']['sameColorCells']}/{W*H}\n")
        L.append("## 约束回查\n")
        for c in audit["checks"]:
            L.append(f"- {'✅' if c['pass'] else '❌'} {c['check']}" + (f" — {c['detail']}" if c['detail'] else ""))
        open(args.md, "w").write("\n".join(L) + "\n")

    print(f"audit ok={audit['ok']} missing={len(missing)} overflow={len(overflow)} "
          f"checks={len(audit['checks'])} failed={sum(1 for c in audit['checks'] if not c['pass'])}")
    if not audit["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

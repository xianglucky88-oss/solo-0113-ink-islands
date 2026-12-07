#!/usr/bin/env python3
"""Generate annotated SVG evidence figures for the acceptance run.

Figure 1: the downloaded S1 plan over the original grid, with anchors,
circled hole pixels, deleted vertices and the two overflow cells marked.
Figure 2: the two trap combos (stair budget overrun; hole closure).
"""
import json
import sys

import inklab as K

DELIV = "/workspace/deliverables"
CELL = 26
OX, OY = 46, 44


def X(x): return OX + x * CELL
def Y(y): return OY + y * CELL


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;")


def path_d(loops, dx=0, dy=0):
    parts = []
    for ring in loops:
        for i, (x, y) in enumerate(ring):
            parts.append(("M" if i == 0 else "L") + f"{X(x)+dx:.1f} {Y(y)+dy:.1f}")
        parts.append("Z")
    return " ".join(parts)


def grid_cells(pixels, color="#e6e0d2", stroke="#cfc7b4"):
    out = []
    H, W = len(pixels), len(pixels[0])
    for y in range(H):
        for x in range(W):
            if pixels[y][x] <= 100:
                out.append(f'<rect x="{X(x)}" y="{Y(y)}" width="{CELL}" height="{CELL}" fill="{color}" stroke="{stroke}" stroke-width="0.6"/>')
    return "\n".join(out)


def grid_lines(W, H):
    out = [f'<rect x="{OX}" y="{OY}" width="{W*CELL}" height="{H*CELL}" fill="none" stroke="#b9b0a0" stroke-width="1"/>']
    for x in range(W + 1):
        out.append(f'<line x1="{X(x)}" y1="{OY}" x2="{X(x)}" y2="{OY+H*CELL}" stroke="#e3ddcf" stroke-width="0.5"/>')
    for y in range(H + 1):
        out.append(f'<line x1="{OX}" y1="{Y(y)}" x2="{OX+W*CELL}" y2="{Y(y)}" stroke="#e3ddcf" stroke-width="0.5"/>')
    return "\n".join(out)


def markers(anchors, deleted, marks, overflow):
    out = []
    for (x, y) in anchors:
        out.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="4.2" fill="none" stroke="#2b5fb0" stroke-width="1.6"/>')
    for (x, y) in deleted:
        cx, cy = X(x), Y(y)
        out.append(f'<g stroke="#c0392b" stroke-width="2.2"><line x1="{cx-5}" y1="{cy-5}" x2="{cx+5}" y2="{cy+5}"/><line x1="{cx+5}" y1="{cy-5}" x2="{cx-5}" y2="{cy+5}"/></g>')
    for (x, y) in marks:  # pixel cells -> center marker
        cx, cy = X(x) + CELL / 2, Y(y) + CELL / 2
        out.append(f'<rect x="{cx-5}" y="{cy-5}" width="10" height="10" fill="#2e8b57" stroke="#14532d" stroke-width="1.2" rx="2"/>')
    for (x, y) in overflow:
        out.append(f'<rect x="{X(x)+1.5}" y="{Y(y)+1.5}" width="{CELL-3}" height="{CELL-3}" fill="#f39c12" fill-opacity="0.55" stroke="#b9530a" stroke-width="2"/>')
    return "\n".join(out)


def legend(items, x, y):
    out = [f'<g font-family="sans-serif" font-size="13" fill="#32312e">']
    for i, (swatch, label) in enumerate(items):
        yy = y + i * 22
        out.append(swatch(x, yy))
        out.append(f'<text x="{x+26}" y="{yy+11}">{esc(label)}</text>')
    out.append("</g>")
    return "\n".join(out)


def fig_s1():
    req = json.load(open(f"{DELIV}/plan-request.json"))
    pr = json.load(open(f"{DELIV}/plan-response.json"))
    audit = json.load(open(f"{DELIV}/svg-audit.json"))
    W, H = req["w"] if "w" in req else len(req["pixels"][0]), len(req["pixels"])
    W, H = len(req["pixels"][0]), len(req["pixels"])
    deleted = [(d["point"][0], d["point"][1]) for isl in pr["islands"] for d in isl["deleted"]]
    anchors = [(p[0], p[1]) for s in req["islands"] for p in s["anchors"]]
    marks = [(p[0], p[1]) for s in req["islands"] for g in s["holeGroups"] for p in g["pixels"]]
    overflow = [tuple(p) for p in audit["global"]["overflow"]]
    svg_loops = []
    for p in pr["islands"]:
        svg_loops.extend(p["loops"])
    # width/height
    FW, FH = OX + W * CELL + 30, OY + H * CELL + 220
    body = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{FW}" height="{FH}" viewBox="0 0 {FW} {FH}" font-family="sans-serif">',
            f'<rect width="{FW}" height="{FH}" fill="#fbf7ec"/>',
            f'<text x="{OX}" y="28" font-size="19" font-weight="700" fill="#32312e">验收 S1：两个相距一格墨岛的最优短路径（实际下载 SVG 回查）</text>',
            grid_cells(req["pixels"]), grid_lines(W, H),
            f'<rect x="{X(13)}" y="{OY}" width="{CELL}" height="{H*CELL}" fill="#f2d96b" fill-opacity="0.35"/>',
            f'<path d="{path_d(svg_loops)}" fill="#222222" fill-opacity="0.16" stroke="#1f3b2d" stroke-width="2.2" stroke-linejoin="round"/>',
            markers(anchors, deleted, marks, overflow)]
    ly = OY + H * CELL + 26
    body.append(legend([
        (lambda x, y: f'<rect x="{x}" y="{y}" width="16" height="12" fill="#e6e0d2" stroke="#cfc7b4"/>', "原图黑格（阈值后）"),
        (lambda x, y: f'<rect x="{x}" y="{y}" width="16" height="12" fill="#f2d96b" fill-opacity="0.7" stroke="#c9a92e"/>', "两岛相距恰好一格：空列 x=13"),
        (lambda x, y: f'<path d="M{x} {y+6} L{x+16} {y+6}" stroke="#1f3b2d" stroke-width="3"/>', "成品路径环（删点后顺序连接）"),
        (lambda x, y: f'<circle cx="{x+8}" cy="{y+6}" r="5" fill="none" stroke="#2b5fb0" stroke-width="2"/>', "圈定必须保留的外轮廓转角"),
        (lambda x, y: f'<rect x="{x+3}" y="{y+1}" width="10" height="10" fill="#2e8b57"/>', "圈定白孔像素组（仍在同一孔内）"),
        (lambda x, y: f'<g stroke="#c0392b" stroke-width="2"><line x1="{x+3}" y1="{y+1}" x2="{x+13}" y2="{y+11}"/><line x1="{x+13}" y1="{y+1}" x2="{x+3}" y2="{y+11}"/></g>', "本次删除的原轮廓顶点"),
        (lambda x, y: f'<rect x="{x}" y="{y}" width="16" height="12" fill="#f39c12" fill-opacity="0.7" stroke="#b9530a"/>', "外溢像素（中心在删除弦上，按规则算落墨）共 2"),
    ], OX, ly))
    body.append(f'<text x="{OX}" y="{FH-16}" font-size="14" font-weight="700" fill="#1f3b2d">回查结论：漏墨 0；外溢 (9,2)、(10,3)；与原图同色 414/416；成品顶点 56（每岛上限 30、26）。</text>')
    body.append("</svg>")
    open(f"{DELIV}/acceptance-s1-figure.svg", "w").write("\n".join(body))
    print("wrote acceptance-s1-figure.svg")


def fig_traps():
    fx = K.build_fixture()
    req = fx["request"]
    W, H = fx["w"], fx["h"]
    comps = K.components(K.mask_of(req["pixels"], req["threshold"]))
    by_id = {c["id"]: c for c in comps}
    specA = req["islands"][0]
    cA = by_id[1]
    trA = K.trace_island(cA["cells"], True)
    pA = K.prepare_island(0, specA, {"loops": trA}, cA)
    rm = [[False] * W for _ in range(H)]
    for (x, y) in cA["cells"]:
        rm[y][x] = True
    others = [by_id[2]["cells"]]
    neutral = json.loads(json.dumps(req))
    for s in neutral["islands"]:
        s["maxVertices"] = 10**9; s["maxFlips"] = 10**9

    def cand(slots):
        mask = sum(1 << s for s in slots)
        return K.build_candidate(pA, mask, pA["deletable"], neutral, W, H, rm, others)

    stair = cand([0, 1, 2])   # G2 combo
    hole = cand([4, 5, 6])    # G4 combo

    def attach_pixels(cobj):
        fg = K.fill_grid(cobj.loops, W, H)
        cobj.gainPixels = [(x, y) for y in range(H) for x in range(W)
                           if fg[y][x] and not rm[y][x]]
        cobj.lostPixels = [(x, y) for y in range(H) for x in range(W)
                           if (not fg[y][x]) and rm[y][x]]
    attach_pixels(stair)
    attach_pixels(hole)
    # local panel transform: crop region around A stair (x 2..14, y 1..13)
    FW, FH = 1500, 560
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{FW}" height="{FH}" viewBox="0 0 {FW} {FH}" font-family="sans-serif">',
           f'<defs><clipPath id="clip0"><rect x="40" y="70" width="408" height="442"/></clipPath>'
           f'<clipPath id="clip1"><rect x="770" y="70" width="272" height="238"/></clipPath></defs>',
           f'<rect width="{FW}" height="{FH}" fill="#fbf7ec"/>',
           f'<text x="40" y="34" font-size="20" font-weight="700" fill="#32312e">验收陷阱：单点都合格，组合越界 / 关闭同一小孔（左岛局部）</text>']

    def panel(cand_obj, title, sub, origin_x, crop, clip_id):
        cx0, cy0, cw, ch = crop
        cell = 34
        ox, oy = origin_x, 70

        def PX(x): return ox + (x - cx0) * cell
        def PY(y): return oy + (y - cy0) * cell
        o = [f'<g>', f'<text x="{ox}" y="{oy-18}" font-size="16" font-weight="700" fill="#32312e">{esc(title)}</text>',
             f'<text x="{ox}" y="{oy-2}" font-size="12.5" fill="#5a5145">{esc(sub)}</text>',
             f'<g clip-path="url(#{clip_id})">']
        # original cells in crop
        for y in range(cy0, cy0 + ch):
            for x in range(cx0, cx0 + cw):
                if req["pixels"][y][x] <= 100:
                    o.append(f'<rect x="{PX(x)}" y="{PY(y)}" width="{cell}" height="{cell}" fill="#e6e0d2" stroke="#cfc7b4" stroke-width="0.7"/>')
        # candidate loops
        for ring in cand_obj.loops:
            d = " ".join(("M" if i == 0 else "L") + f"{PX(x):.1f} {PY(y):.1f}" for i, (x, y) in enumerate(ring)) + " Z"
            o.append(f'<path d="{d}" fill="#222" fill-opacity="0.14" stroke="#b03a2e" stroke-width="2.4" stroke-linejoin="round"/>')
        # deleted points
        for (li, vi, pt) in cand_obj.del_slots:
            x, y = pt
            if cx0 <= x < cx0 + cw and cy0 <= y < cy0 + ch:
                cxp, cyp = PX(x), PY(y)
                o.append(f'<g stroke="#c0392b" stroke-width="2.6"><line x1="{cxp-7}" y1="{cyp-7}" x2="{cxp+7}" y2="{cyp+7}"/><line x1="{cxp+7}" y1="{cyp-7}" x2="{cxp-7}" y2="{cyp+7}"/></g>')
        # gain pixels
        for (x, y) in cand_obj.gainPixels:
            if cx0 <= x < cx0 + cw and cy0 <= y < cy0 + ch:
                o.append(f'<rect x="{PX(x)+2}" y="{PY(y)+2}" width="{cell-4}" height="{cell-4}" fill="#f39c12" fill-opacity="0.6" stroke="#b9530a" stroke-width="2"/>')
        # circled marks
        for (mx, my) in [(6, 9), (7, 9)]:
            if cx0 <= mx < cx0 + cw and cy0 <= my < cy0 + ch:
                ccx, ccy = PX(mx) + cell / 2, PY(my) + cell / 2
                o.append(f'<rect x="{ccx-7}" y="{ccy-7}" width="14" height="14" fill="#2e8b57" stroke="#14532d" stroke-width="1.4" rx="3"/>')
                o.append(f'<text x="{ccx+10}" y="{ccy+4}" font-size="12" fill="#14532d">圈选({mx},{my})</text>')
        o.append('</g></g>')
        return "\n".join(o)

    out.append(panel(stair, "陷阱一 G2：斜阶梯三凹角 (9,3)(10,4)(11,5) 组合",
                     "每个单点：翻转1、顶点35，V=35/F=1 下单独合格；组合翻转3 > 上限1 → 越界拒绝（几何本身仍合法）",
                     40, (2, 1, 12, 13), "clip0"))
    out.append(panel(hole, "陷阱二 G4：小孔三点 (5,8)(5,10)(6,10) 组合",
                     "单点翻转 3/1/0 在 V=35/F=5 内均合格；组合翻转5，替换弦切过圈选像素 (6,9)，同一小孔被关闭（原因见验收 JSON）",
                     770, (4, 6, 8, 7), "clip1"))
    out.append("</svg>")
    open(f"{DELIV}/trap-figure.svg", "w").write("\n".join(out))
    print("wrote trap-figure.svg")


if __name__ == "__main__":
    fig_s1()
    fig_traps()

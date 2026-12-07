#!/usr/bin/env python3
"""Cross-check fill_grid against path_filled and benchmark enumeration."""
import random
import time

import inklab as K

fx = K.build_fixture()
req = fx["request"]
W, H = fx["w"], fx["h"]
pix = req["pixels"]
m = K.mask_of(pix, req["threshold"])
comps = K.components(m)
by_id = {c["id"]: c for c in comps}

for spec in req["islands"]:
    c = by_id[spec["id"]]
    tr = K.trace_island(c["cells"], True)
    loops = [lp["points"] for lp in tr]
    fg = K.fill_grid(loops, W, H)
    # baseline must equal the component mask exactly
    rm = [[False] * W for _ in range(H)]
    for (x, y) in c["cells"]:
        rm[y][x] = True
    mism = [(x, y) for y in range(H) for x in range(W) if fg[y][x] != rm[y][x]]
    print(f"island {spec['id']}: baseline fill mismatches vs component = {len(mism)} {mism[:5]}")
    # compare with pointwise evaluator everywhere
    diff = 0
    for y in range(H):
        for x in range(W):
            if fg[y][x] != K.path_filled(loops, x, y):
                diff += 1
    print(f"  fill_grid vs path_filled diffs: {diff}")

# random candidate equivalence on island A
spec = req["islands"][0]
c = by_id[1]
tr = K.trace_island(c["cells"], True)
p = K.prepare_island(0, spec, {"loops": tr}, c)
random.seed(1)
t0 = time.time()
for trial in range(30):
    mask = random.randrange(1 << p["n_slots"])
    # build loops manually via build_candidate with neutral caps
    neutral = dict(req); neutral["islands"] = [dict(s) for s in req["islands"]]
    neutral["islands"][0]["maxVertices"] = 10**9
    neutral["islands"][0]["maxFlips"] = 10**9
    rm = [[False] * W for _ in range(H)]
    for (x, y) in c["cells"]:
        rm[y][x] = True
    others = [by_id[2]["cells"]]
    cand = K.build_candidate(p, mask, p["deletable"], neutral, W, H, rm, others)
    fg = K.fill_grid(cand.loops, W, H)
    d = 0
    for y in range(H):
        for x in range(W):
            if fg[y][x] != K.path_filled(cand.loops, x, y):
                d += 1
    if d:
        print("CANDIDATE MISMATCH mask", mask, "diffs", d)
print("30 random candidates checked in %.2fs" % (time.time() - t0))

# benchmark full enumeration island A
t0 = time.time()
rm = [[False] * W for _ in range(H)]
for (x, y) in by_id[1]["cells"]:
    rm[y][x] = True
others = [by_id[2]["cells"]]
cl = K.enumerate_island(p, req, {"w": W, "h": H}, rm, others)
print("island A enumeration %d candidates in %.2fs; valid(caps)=%d" %
      (len(cl), time.time() - t0, sum(1 for c in cl if c.valid)))

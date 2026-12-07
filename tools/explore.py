#!/usr/bin/env python3
"""Interactive-ish exploration: singleton deletion effects and combo probes."""
import copy
import sys

import inklab as K


def fresh_req():
    fx = K.build_fixture()
    req = fx["request"]
    req["_w"] = fx["w"]
    req["_h"] = fx["h"]
    return fx, req


def pipeline(req):
    pix = req["pixels"]
    W, H = len(pix[0]), len(pix)
    m = K.mask_of(pix, req.get("threshold", 100))
    comps = K.components(m)
    by_id = {c["id"]: c for c in comps}
    preps, lists, refm, others = [], [], {}, {}
    for si, spec in enumerate(req["islands"]):
        c = by_id[spec["id"]]
        tr = K.trace_island(c["cells"], True)
        p = K.prepare_island(si, spec, {"loops": tr}, c)
        preps.append(p)
        rm = [[False] * W for _ in range(H)]
        for (x, y) in c["cells"]:
            rm[y][x] = True
        refm[spec["id"]] = rm
        others[spec["id"]] = [by_id[s["id"]]["cells"] for s in req["islands"] if s["id"] != spec["id"]]
    for p in preps:
        spec = req["islands"][p["spec_index"]]
        cl = K.enumerate_island(p, req, {"w": W, "h": H}, refm[spec["id"]], others[spec["id"]])
        lists.append(cl)
    return comps, by_id, preps, lists, refm, others


def singleton_table(req, island_idx):
    """Print every one-slot deletion candidate with exact effects."""
    comps, by_id, preps, lists, refm, others = pipeline(req)
    p = preps[island_idx]
    spec = req["islands"][island_idx]
    W, H = len(req["pixels"][0]), len(req["pixels"])
    print(f"=== island spec#{island_idx} id={spec['id']} "
          f"orig points={[len(r) for r in p['loops']]} slots={p['n_slots']}")
    slot = 0
    for li, idxs in enumerate(p["deletable"]):
        for vi in idxs:
            mask = 1 << slot
            c = K.build_candidate(p, mask, p["deletable"], req, W, H,
                                   refm[spec["id"]], others[spec["id"]])
            tag = "OUTER" if li == 0 else f"HOLE{li}"
            print(f"slot{slot:2d} {tag:5s} v{vi:2d} pt={p['loops'][li][vi]} "
                  f"flips={c.flips} lost={c.black_lost} gain={c.white_gained} "
                  f"pts={c.points} valid={c.valid} reasons={c.reasons}")
            slot += 1
    return preps, lists


def combo_probe(req, island_idx, slot_masks, label):
    """Build candidate for an explicit bitmask over slots of one island."""
    comps, by_id, preps, lists, refm, others = pipeline(req)
    p = preps[island_idx]
    spec = req["islands"][island_idx]
    W, H = len(req["pixels"][0]), len(req["pixels"])
    mask = 0
    for s in slot_masks:
        mask |= 1 << s
    c = K.build_candidate(p, mask, p["deletable"], req, W, H,
                           refm[spec["id"]], others[spec["id"]])
    print(f"--- combo {label} slots={slot_masks} mask={mask}: "
          f"flips={c.flips} lost={c.black_lost} gain={c.white_gained} pts={c.points} "
          f"valid={c.valid}")
    print("    reasons:", c.reasons)
    print("    deletions:", [s[2] for s in c.del_slots])
    return c


def main():
    fx, req = fresh_req()
    # neutral caps for full diagnostics
    for s in req["islands"]:
        s["maxVertices"] = 10**9
        s["maxFlips"] = 10**9
    which = sys.argv[1] if len(sys.argv) > 1 else "a"
    if which == "a":
        singleton_table(req, 0)
    elif which == "b":
        singleton_table(req, 1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fast scenario optimizer / evidence generator (Python reference).

Enumerates every deletion subset of each acceptance island ONCE with neutral
caps, then evaluates arbitrary (vertex cap, flip cap, relax) scenarios in
memory.  Emits deliverables/python-reference.json for cross-checking the Go
implementation and the downloaded-SVG audit story.
"""
import copy
import json
import time

import inklab as K


def lexkey(c):
    return tuple((s[0], s[1]) for s in c.del_slots)


def main():
    t_start = time.time()
    fx = K.build_fixture()
    req = fx["request"]
    W, H = fx["w"], fx["h"]
    comps = K.components(K.mask_of(req["pixels"], req["threshold"]))
    by_id = {c["id"]: c for c in comps}

    neutral = copy.deepcopy(req)
    for s in neutral["islands"]:
        s["maxVertices"] = 10 ** 9
        s["maxFlips"] = 10 ** 9

    islands = []
    for idx, spec in enumerate(req["islands"]):
        c = by_id[spec["id"]]
        tr = K.trace_island(c["cells"], True)
        p = K.prepare_island(idx, spec, {"loops": tr}, c)
        rm = [[False] * W for _ in range(H)]
        for (x, y) in c["cells"]:
            rm[y][x] = True
        others = [by_id[s["id"]]["cells"] for s in req["islands"] if s["id"] != spec["id"]]
        t0 = time.time()
        cl = K.enumerate_island(p, neutral, {"w": W, "h": H}, rm, others)
        hard = [cnd for cnd in cl if cnd.valid]
        islands.append({"idx": idx, "spec": spec, "prep": p, "cands": cl, "hard": hard,
                        "orig_points": sum(len(r) for r in p["loops"])})
        print(f"island {spec['id']}: {len(cl)} subsets, {len(hard)} hard-valid, "
              f"enum {time.time()-t0:.1f}s, orig points {islands[-1]['orig_points']}")

    def best(island, V, F, relax_v=False, relax_f=False):
        out = []
        for cnd in island["hard"]:
            if not relax_v and cnd.points > V:
                continue
            if not relax_f and cnd.flips > F:
                continue
            out.append(cnd)
        if not out:
            return None
        out.sort(key=lambda c: (c.flips, c.points, lexkey(c)))
        return out[0]

    def cross_clean(cA, cB):
        for r1 in cA.loops:
            for r2 in cB.loops:
                if K.rings_contact(r1, r2):
                    return False
        return True

    def scenario(name, caps):
        """caps: list of (V,F,rv,rf) per island index."""
        picks = []
        for i, isl in enumerate(islands):
            V, F, rv, rf = caps[i]
            b = best(isl, V, F, rv, rf)
            picks.append(b)
        feas = all(b is not None for b in picks)
        cross = True
        if feas:
            cross = cross_clean(picks[0], picks[1])
            feas = cross
        res = {"name": name, "feasible": feas, "crossClean": cross,
               "totalFlips": sum(b.flips for b in picks) if feas else None,
               "totalPoints": sum(b.points for b in picks) if feas else None,
               "islands": []}
        for i, b in enumerate(picks):
            if b is None:
                res["islands"].append({"id": islands[i]["spec"]["id"], "best": None})
            else:
                res["islands"].append({
                    "id": b.island_id, "flips": b.flips,
                    "blackLost": b.black_lost, "whiteGained": b.white_gained,
                    "points": b.points, "deleted": [list(s[2]) for s in b.del_slots],
                    "loops": b.loops})
        print(f"\n=== {name}: feasible={feas} crossClean={cross} "
              f"totFlips={res['totalFlips']} totPoints={res['totalPoints']}")
        for i, b in enumerate(picks):
            if b is None:
                print(f"  island {islands[i]['spec']['id']}: NO eligible candidate")
            else:
                print(f"  island {b.island_id}: flips={b.flips} "
                      f"(lost {b.black_lost}/gain {b.white_gained}) pts={b.points} "
                      f"del={[list(s[2]) for s in b.del_slots]}")
        return res

    # ---- Pareto frontier for island A (points, flips) over hard candidates
    islA = islands[0]
    frontier = {}
    for cnd in islA["hard"]:
        key = (cnd.points, cnd.flips)
        frontier[key] = frontier.get(key, 0) + 1
    print("\nIsland A hard-valid (points -> min flips):")
    minf_by_pts = {}
    for (pts, fl) in frontier:
        minf_by_pts[pts] = min(minf_by_pts.get(pts, 10**9), fl)
    for pts in sorted(minf_by_pts):
        print(f"  points={pts:2d} minFlips={minf_by_pts[pts]}")
    min_points_hard = min(c.points for c in islA["hard"])
    print("  min hard points A:", min_points_hard)
    islB = islands[1]
    min_points_hard_B = min(c.points for c in islB["hard"])
    print("  min hard points B:", min_points_hard_B)

    results = {}
    # S1 canonical delivery
    results["S1-accept"] = scenario("S1-accept", [(30, 8, False, False), (26, 8, False, False)])

    # G2 budget-overrun trap on A's facing stair teeth
    pA = islA["prep"]
    Wg, Hg = W, H
    rmA = [[False] * W for _ in range(H)]
    for (x, y) in by_id[1]["cells"]:
        rmA[y][x] = True
    othersA = [by_id[2]["cells"]]

    stair_slots = [0, 1, 2]  # (9,3),(10,4),(11,5)
    trap_budget = {"name": "G2-stair-budget", "points": [], "combo": None}
    for s in stair_slots:
        cnd = K.build_candidate(pA, 1 << s, pA["deletable"], neutral, W, H, rmA, othersA)
        solo_ok = cnd.valid and cnd.flips <= 1 and cnd.points <= 35
        trap_budget["points"].append({"slot": s, "point": _slot_point(pA, s),
                                      "flips": cnd.flips, "points": cnd.points,
                                      "soloHardValid": cnd.valid, "soloOkUnderV35F1": solo_ok,
                                      "reasons": cnd.reasons})
    combo_mask = sum(1 << s for s in stair_slots)
    cc = K.build_candidate(pA, combo_mask, pA["deletable"], neutral, W, H, rmA, othersA)
    trap_budget["combo"] = {"slots": stair_slots, "del": [list(x[2]) for x in cc.del_slots],
                            "flips": cc.flips, "points": cc.points, "hardValid": cc.valid,
                            "reasons": cc.reasons,
                            "okUnderV35F1": cc.valid and cc.flips <= 1 and cc.points <= 35}
    print("\n=== TRAP G2 stair budget ===")
    for pt in trap_budget["points"]:
        print("  solo", pt)
    print("  combo", trap_budget["combo"])
    results["G2-trap-request"] = scenario("G2-stair-trap-request",
                                          [(35, 1, False, False), (30, 8, False, False)])

    # G4 hole-close trap K = slots 4,5,6 = h0(5,8),h1(5,10),h2(6,10)
    hole_slots = [4, 5, 6]
    trap_hole = {"name": "G4-hole-close", "points": [], "combo": None}
    for s in hole_slots:
        cnd = K.build_candidate(pA, 1 << s, pA["deletable"], neutral, W, H, rmA, othersA)
        # compressed group caps V=35 F=5
        solo_ok = cnd.valid and cnd.flips <= 5 and cnd.points <= 35
        trap_hole["points"].append({"slot": s, "point": _slot_point(pA, s),
                                    "flips": cnd.flips, "points": cnd.points,
                                    "soloHardValid": cnd.valid,
                                    "soloOkUnderV35F5": solo_ok,
                                    "reasons": cnd.reasons})
    cm = sum(1 << s for s in hole_slots)
    cc = K.build_candidate(pA, cm, pA["deletable"], neutral, W, H, rmA, othersA)
    trap_hole["combo"] = {"slots": hole_slots, "del": [list(x[2]) for x in cc.del_slots],
                          "flips": cc.flips, "points": cc.points, "hardValid": cc.valid,
                          "reasons": cc.reasons,
                          "okUnderV35F5": cc.valid and cc.flips <= 5 and cc.points <= 35}
    print("\n=== TRAP G4 hole close ===")
    for pt in trap_hole["points"]:
        print("  solo", pt)
    print("  combo", trap_hole["combo"])
    results["G4-hole-trap-request"] = scenario("G4-hole-trap-request",
                                               [(35, 5, False, False), (30, 8, False, False)])

    # G3 infeasible group + relaxations. Pick V=29, F=1 for A after seeing frontier.
    for V, F in [(29, 1), (28, 1), (27, 1), (29, 0), (26, 2)]:
        r = scenario(f"G3probe V={V} F={F}", [(V, F, False, False), (30, 8, False, False)])
        results[f"G3probe-V{V}-F{F}"] = r

    # Choose the primary infeasible group: V=29 F=1 (check emptiness)
    g3 = [(29, 1, False, False), (30, 8, False, False)]
    results["G3-infeasible"] = scenario("G3-infeasible", g3)
    results["G3-relaxVertex"] = scenario("G3-relax-vertex-only",
                                         [(29, 1, True, False), (30, 8, False, False)])
    results["G3-relaxFlips"] = scenario("G3-relax-flips-only",
                                         [(29, 1, False, True), (30, 8, False, False)])
    # stricter vertex-only-block variant
    results["G3b-infeasible"] = scenario("G3b-infeasible V=24 F=2",
                                         [(24, 2, False, False), (30, 8, False, False)])
    results["G3b-relaxVertex"] = scenario("G3b-relax-vertex-only",
                                          [(24, 2, True, False), (30, 8, False, False)])
    results["G3b-relaxFlips"] = scenario("G3b-relax-flips-only",
                                         [(24, 2, False, True), (30, 8, False, False)])

    out = {"elapsed": time.time() - t_start, "results": results,
           "trapBudget": trap_budget, "trapHole": trap_hole,
           "frontierA": {str(k): v for k, v in sorted(minf_by_pts.items())},
           "minHardPointsA": min_points_hard, "minHardPointsB": min_points_hard_B}
    with open("/workspace/deliverables/python-reference.json", "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=str)
    print("\nwrote deliverables/python-reference.json in %.1fs" % (time.time() - t_start))


def _slot_point(p, slot):
    bit = 0
    for li, idxs in enumerate(p["deletable"]):
        for vi in idxs:
            if bit == slot:
                return list(p["loops"][li][vi])
            bit += 1
    return None


if __name__ == "__main__":
    main()

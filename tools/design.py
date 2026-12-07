#!/usr/bin/env python3
"""Design driver: find trap combos and compute optima for budget scenarios."""
import copy
import json
import time

import inklab as K


def setup():
    fx = K.build_fixture()
    req = fx["request"]
    W, H = fx["w"], fx["h"]
    comps = K.components(K.mask_of(req["pixels"], req["threshold"]))
    by_id = {c["id"]: c for c in comps}
    return fx, req, W, H, comps, by_id


def island_parts(req, by_id, idx):
    spec = req["islands"][idx]
    c = by_id[spec["id"]]
    tr = K.trace_island(c["cells"], True)
    p = K.prepare_island(idx, spec, {"loops": tr}, c)
    W, H = len(req["pixels"][0]), len(req["pixels"])
    rm = [[False] * W for _ in range(H)]
    for (x, y) in c["cells"]:
        rm[y][x] = True
    others = [by_id[s["id"]]["cells"] for s in req["islands"] if s["id"] != spec["id"]]
    return spec, c, tr, p, rm, others


def neutral_req(req):
    r = copy.deepcopy(req)
    for s in r["islands"]:
        s["maxVertices"] = 10 ** 9
        s["maxFlips"] = 10 ** 9
    return r


def hole_combo_search(req, by_id, idx=0):
    """Enumerate hole-only deletion subsets (outer intact), find mark failures."""
    spec, c, tr, p, rm, others = island_parts(req, by_id, idx)
    n_outer_slots = len(p["deletable"][0])
    hole_slots = list(range(n_outer_slots, p["n_slots"]))  # slot bits for loop1
    print(f"island {spec['id']}: outer slots {n_outer_slots}, hole global slots {hole_slots}")
    nr = neutral_req(req)
    nr["islands"][idx]["holeGroups"] = spec["holeGroups"]
    failures = []
    zero_singletons = []
    for hs in hole_slots:
        cnd = K.build_candidate(p, 1 << hs, p["deletable"], nr,
                                len(req["pixels"][0]), len(req["pixels"]), rm, others)
        if cnd.flips == 0 and cnd.valid:
            zero_singletons.append(hs)
    print("zero-flip hard-valid singleton hole slots:",
          [(s, p["loops"][1][p["deletable"][1][s - n_outer_slots]]) for s in zero_singletons])
    for mask in range(1 << len(hole_slots)):
        global_mask = 0
        members = []
        for k, hs in enumerate(hole_slots):
            if (mask >> k) & 1:
                global_mask |= 1 << hs
                members.append(hs)
        if not members:
            continue
        cnd = K.build_candidate(p, global_mask, p["deletable"], nr,
                                 len(req["pixels"][0]), len(req["pixels"]), rm, others)
        mark_fail = [r for r in cnd.reasons if "mark" in r or "leaves hole" in r]
        if mark_fail:
            failures.append((len(members), members, cnd.flips, cnd.reasons,
                             [s[2] for s in cnd.del_slots]))
    failures.sort(key=lambda t: (t[0], t[2]))
    print(f"hole combos violating circled marks: {len(failures)}")
    for f in failures[:12]:
        print("  FAIL size=%d slots=%s flips=%d pts=%d delpts=%s" %
              (f[0], f[1], f[2], 36 - f[0] if idx == 0 else 30 - f[0], f[4]))
        print("       reasons:", f[3])
    return failures, zero_singletons


def solve_scenario(name, req, verbose=True):
    W, H = len(req["pixels"][0]), len(req["pixels"])
    comps = K.components(K.mask_of(req["pixels"], req.get("threshold", 100)))
    by_id = {c["id"]: c for c in comps}
    preps, lists = [], []
    refm, othersm = {}, {}
    for si, spec in enumerate(req["islands"]):
        c = by_id[spec["id"]]
        tr = K.trace_island(c["cells"], True)
        preps.append(K.prepare_island(si, spec, {"loops": tr}, c))
        rm = [[False] * W for _ in range(H)]
        for (x, y) in c["cells"]:
            rm[y][x] = True
        refm[spec["id"]] = rm
        othersm[spec["id"]] = [by_id[s["id"]]["cells"] for s in req["islands"] if s["id"] != spec["id"]]
    for p in preps:
        spec = req["islands"][p["spec_index"]]
        lists.append(K.enumerate_island(p, req, {"w": W, "h": H},
                                        refm[spec["id"]], othersm[spec["id"]]))
    best = K.joint_solve(req, preps, lists)
    if verbose:
        print(f"=== scenario {name}: " + ("INFEASIBLE" if best is None else
              f"best flips={best['flips']} points={best['points']}"))
        if best:
            for cnd in best["cands"]:
                print(f"  island {cnd.island_id}: flips={cnd.flips} "
                      f"(lost {cnd.black_lost}/gain {cnd.white_gained}) pts={cnd.points} "
                      f"del={[list(s[2]) for s in cnd.del_slots]}")
    return best, preps, lists


def main():
    fx, req, W, H, comps, by_id = setup()
    print("########## HOLE A COMBO SEARCH ##########")
    failures_a, zero_a = hole_combo_search(req, by_id, 0)
    print("########## HOLE B COMBO SEARCH ##########")
    failures_b, zero_b = hole_combo_search(req, by_id, 1)
    print("########## S1 canonical budgets ##########")
    t0 = time.time()
    solve_scenario("S1", req)
    print("elapsed %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()

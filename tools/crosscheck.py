#!/usr/bin/env python3
"""Cross-implementation check: Go HTTP acceptance JSON vs Python reference.

Both implementations solve the same pinned fixture with the same exhaustive
deletion-subset semantics and the same lexicographic objective.  This script
asserts they agree on every reported optimum, trap verdict and relaxation
witness.
"""
import json
import sys

GO = "/workspace/deliverables/acceptance-result.json"
PY = "/workspace/deliverables/python-reference.json"

go = json.load(open(GO))
py = json.load(open(PY))
failures = []


def eq(name, a, b):
    ok = a == b
    print(f"{'PASS' if ok else 'FAIL'}  {name}: go={a!r} py={b!r}")
    if not ok:
        failures.append(name)


def pts(ps):
    return [tuple(p) for p in ps]


# ---- S1 canonical plan ----------------------------------------------------
gp = go["plan"]
ps1 = py["results"]["S1-accept"]
eq("S1 feasible", gp["ok"], ps1["feasible"])
eq("S1 totalFlips", gp["totalFlips"], ps1["totalFlips"])
eq("S1 totalPoints", gp["totalPoints"], ps1["totalPoints"])
for gi, pi in zip(gp["islands"], ps1["islands"]):
    eq(f"S1 island {gi['id']} flips", gi["flips"], pi["flips"])
    eq(f"S1 island {gi['id']} points", gi["finalPoints"], pi["points"])
    eq(f"S1 island {gi['id']} deletions",
       pts([d["point"] for d in (gi.get("deleted") or [])]),
       pts(pi["deleted"]))

# ---- Scenario verdicts in suite order -------------------------------------
order = ["G2-trap-request", "G4-hole-trap-request", "G3-infeasible",
         "G3-relaxVertex", "G3-relaxFlips", "G3b-infeasible",
         "G3b-relaxVertex", "G3b-relaxFlips"]
for gs, key in zip(go["scenarios"], order):
    ps = py["results"][key]
    eq(f"{key} feasible", gs["feasible"], ps["feasible"])
    if ps["feasible"]:
        eq(f"{key} flips", gs["totalFlips"], ps["totalFlips"])
        eq(f"{key} points", gs["totalPoints"], ps["totalPoints"])
    for gi, pi in zip(gs["islands"], ps["islands"]):
        if pi.get("flips") is None:
            eq(f"{key} island {gi['id']} infeasible", gi["feasible"], False)
        else:
            eq(f"{key} island {gi['id']} flips", gi["flips"], pi["flips"])
            eq(f"{key} island {gi['id']} points", gi["finalPoints"], pi["points"])
            go_del = pts([d["point"] for d in (gi.get("deleted") or [])])
            eq(f"{key} island {gi['id']} deletions", go_del, pts(pi["deleted"]))

# ---- Traps -----------------------------------------------------------------
gtb, gth = go["traps"]
ptb, pth = py["trapBudget"], py["trapHole"]
eq("budget trap solo flips", [p["flips"] for p in gtb["points"]],
   [p["flips"] for p in ptb["points"]])
eq("budget trap combo flips", gtb["comboFlips"], ptb["combo"]["flips"])
eq("budget trap combo rejected", gtb["comboOk"], False)
eq("hole trap solo flips", [p["flips"] for p in gth["points"]],
   [p["flips"] for p in pth["points"]])
eq("hole trap combo flips", gth["comboFlips"], pth["combo"]["flips"])
eq("hole trap combo rejected", gth["comboOk"], False)
eq("hole trap closure reason", any("6,9" in r for r in gth["comboReasons"]),
   any("6,9" in r for r in pth["combo"]["reasons"]))

print("\n%d cross-check failures" % len(failures))
sys.exit(1 if failures else 0)

"""Read-only classification of N1 runs (phase 61 steps 5-6). Writes nothing."""
import json, sys, collections
from pathlib import Path
root = Path(sys.argv[1])
prog = {}
for line in (root / "matrix-progress.jsonl").open():
    o = json.loads(line); prog[o["run_id"]] = o
runs = []
for d in sorted(p for p in root.iterdir() if p.is_dir() and p.name != "analysis"):
    s = json.loads((d / "summary.json").read_text()); n = s["n1"]
    runs.append((d.name, s, n))
print("runs", len(runs), "progress lines", len(prog), "ids match", set(prog) == {r[0] for r in runs})
arm = lambda n: "N" if n["arm"] == "NEGATIVE_ONLY_READBACK" else "C"
dis = [(rid, s, n) for rid, s, n in runs if not s["agrees"]]
print("agrees=False (summary):", len(dis), " (progress):", sum(1 for o in prog.values() if not o["agrees"]))
assert {r[0] for r in dis} == {k for k, o in prog.items() if not o["agrees"]}
c = collections.Counter(); outside = []
rows = []
for rid, s, n in dis:
    q = n["stale_read_probability"]; rho = n["foreign_writer_rate"]
    uns = n["unsound_refutations"]
    kinds = sorted({d.get("kind", d.get("rule", str(d)[:40])) if isinstance(d, dict) else str(d)[:40] for d in s["disagreements"]})
    rows.append((arm(n), q, round(rho, 4), n["crash_point"], uns, n["lost_effect_count"], n["undetected_duplicate_count"], len(s["disagreements"]), rid))
    c[(arm(n), q > 0, uns > 0)] += 1
    if not (arm(n) == "N" and q > 0 and uns > 0): outside.append(rid)
print("classification (arm, q>0, has UNSOUND):", dict(c))
print("outside arm-N/q>0/UNSOUND:", outside)
# do the disagreements equal unsound refutations exactly?
mism = [r for r in rows if r[4] != r[7] or r[4] != r[5]]
print("runs where #disagreements != #UNSOUND or lost != UNSOUND:", len(mism), mism[:5])
# runs with UNSOUND but agrees=True
hidden = [rid for rid, s, n in runs if n["unsound_refutations"] > 0 and s["agrees"]]
print("UNSOUND>0 but agrees=True:", hidden)
print("UNSOUND total in disagreeing runs:", sum(r[4] for r in rows), " total UNSOUND all runs:", sum(n["unsound_refutations"] for _, _, n in runs))
by = collections.Counter((r[1], r[2], r[3]) for r in rows)
print("\nper (q, rho, crash point): runs  [UNSOUND execs]")
us = collections.Counter(); 
for r in rows: us[(r[1], r[2], r[3])] += r[4]
for k in sorted(by): print(f"  q={k[0]} rho={k[1]} {k[2]:34s} {by[k]:3d}  [{us[k]}]")
print("\nfull list: arm q rho crash_point UNSOUND lost dup n_disagreements run_id")
for r in sorted(rows): print("  ", *r)
# kinds of disagreement
kc = collections.Counter()
for rid, s, n in dis:
    for d in s["disagreements"]: kc[json.dumps(d, sort_keys=True)[:120] if not isinstance(d, str) else d[:120]] += 0
print("\nsample disagreement record:", json.dumps(dis[0][1]["disagreements"][0])[:400])
# ---- step 6 tooling checks
print("\n=== tooling checks ===")
fda = [rid for rid, s, n in runs if not n["foreign_delivery_agrees"]]
print("foreign_delivery_agrees=false:", len(fda), fda)
hf = [(rid, n["foreign_hook_failures"]) for rid, s, n in runs if n["foreign_hook_failures"]]
print("runs with hook failures:", len(hf), " total failures:", sum(x for _, x in hf))
print("total hook calls:", sum(n["foreign_hook_calls"] for _, _, n in runs))
nd = collections.Counter(); nd_bad = []
for rid, s, n in runs:
    if n["foreign_writer_rate"] > 0 and n["foreign_increments_delivered"] == 0:
        nd[(arm(n), n["crash_point"] == "before_intent_write")] += 1
        if n["crash_point"] != "before_intent_write": nd_bad.append(rid)
print("rho>0 zero-delivery runs by (arm, at before_intent_write):", dict(nd))
print("rho>0 zero-delivery OUTSIDE before_intent_write:", nd_bad)
for a in "CN":
    tot = sum(1 for _, _, n in runs if arm(n) == a and n["foreign_writer_rate"] > 0)
    z = sum(v for (aa, _), v in nd.items() if aa == a)
    zb = nd.get((a, True), 0)
    print(f"  arm {a}: rho>0 runs {tot}, zero-delivery {z} (all at before_intent_write: {z == zb})")
deliv = collections.Counter(); 
for _, _, n in runs:
    if n["foreign_writer_rate"] > 0: deliv[arm(n)] += n["foreign_increments_delivered"]
print("delivered increments, rho>0, per arm:", dict(deliv), " mock-logged:", {a: sum(n["foreign_increments_mock_logged"] for _, _, n in runs if arm(n) == a and n["foreign_writer_rate"] > 0) for a in "CN"})
r0 = [rid for rid, s, n in runs if n["foreign_writer_rate"] == 0 and (n["foreign_increments_delivered"] or n["foreign_hook_calls"])]
print("rho=0 runs with any foreign hook call or delivery:", len(r0))
print("coordinator_restarted_unexpectedly:", [k for k, o in prog.items() if o["coordinator_restarted_unexpectedly"]])
print("settled=false (progress):", [k for k, o in prog.items() if not o["settled"]], " (summary):", [rid for rid, s, n in runs if not s["settled"]])
print("status values:", collections.Counter(o["status"] for o in prog.values()))
print("wall seconds sum (h):", round(sum(o["wall_seconds"] for o in prog.values()) / 3600, 2))

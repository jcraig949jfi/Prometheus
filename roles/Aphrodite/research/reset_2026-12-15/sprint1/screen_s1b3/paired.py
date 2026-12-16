"""Read-only follow-up on the S1b3 rows, written after the verdict: overlap and time. Not gated."""
import collections, json, statistics as st
import long as G
C = collections.Counter; lab = lambda x: "right" if x["right"] else "wrong" if x["program"] else "nothing"
pair, opair, osp, t, own_t, lists, stat, sham = C(), C(), C(), [], [], [], C(), []
longcpu = owncpu = 0; own_at = {k: 0 for k in (1, 2, 5, 10, 20, 40)}; all_own = all_none = all_sham = 0; exh = C(); same = C()
for w, rs in G.gate().items():
    for r in rs:
        a = r["arms"]
        all_own += a["Own"]["right"]; all_none += a["None"]["right"]; all_sham += a["Sham"]["right"]
        if a["None"]["program"]:
            opair[lab(a["None"]), lab(a["Own"])] += 1; osp[lab(a["None"]), lab(a["Sham"])] += 1; continue
        d = json.loads((G.OUT / (r["family_id"] + ".json")).read_text()); l = d["long"]; o = a["Own"]
        pair[lab(l), lab(o)] += 1; longcpu += l["cpu_s"]; owncpu += o["cpu_s"]; stat[l["status"]] += 1; exh[tuple(sorted(d["exhausted"]))] += 1
        for k in own_at: own_at[k] += o["right"] and o["cpu_s"] <= k + (1 if k == 40 else 0)
        if l["right"] and o["right"]: t.append(l["cpu_s"] / o["cpu_s"]); own_t.append((o["cpu_s"], l["cpu_s"]))
        if lab(l) != lab(o): print(r["family_id"], "long", lab(l), l["cpu_s"], "| own", lab(o), o["cpu_s"], "| author", lab(a["Author"]), "|", r["witness"][:110])
print("47: (long, own)", dict(pair)); print("88: (none, own)", dict(opair)); print("88: (none, sham)", dict(osp))
print("status", dict(stat), "exhausted streams", dict(exh)); print("cpu h on the 47: long", round(longcpu / 3600, 2), "own", round(owncpu / 3600, 3))
print("own right by cpu s", own_at); print("both right:", len(t), "median own s", st.median(x for x, _ in own_t), "median long s", st.median(y for _, y in own_t), "median ratio", round(st.median(t), 1), "min", round(min(t), 2))
print("right of 135: None", all_none, "Own", all_own, "Sham", all_sham)

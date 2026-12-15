"""Speed zones for every stage, and pace notes ONLY where the map config says "generate" (a stage with hand-made notes
keeps them: the owner's rule is that existing notes are never changed).

Rules (all from the owner, see pace-note-timing-rule.md, new-england-pacenotes-jp-redo.md, stage-generation-playbook-v6-addendum.md):
- grades from line.py (owner's reference turns); Hp/Sq; Long; Cr / Jp / Dp (dips are called)
- "Brake" calls: a fast corner (4+) with a slow corner (2 or tighter, Hp, Sq) right after it is one call, "Brake 5L For 1R";
  a slow corner (2 or tighter, Hp, Sq) after a long fast stretch gets "Brake" in front
- "don't cut" sets DCVal on the corner's first brick (ditch or object at the inside edge); caution (CVal) for Hp, Sq, Jp, Brake
- slow corners (3 or tighter, Hp, Sq) always get a note of their own; fast ones chain at most two (Into < 50 studs, And < 140)
- slow corner after a straight or a fast corner: called SLOW_AHEAD (1,300 studs) ahead
- slow corner after a slow corner: one call at a time; linked (< 200 studs) -> at the previous corner's entry but >= 360 ahead,
  otherwise at its exit but >= 440 ahead
- fast notes: LEAD seconds ahead (6 s slow approach .. 10 s fast) but ONE TURN AHEAD at most: never triggered before the car
  reaches the previous note's feature; if that leaves under MIN_LEAD (3.5 s), MIN_LEAD ahead, but never before the feature before that
- never before the previous note has been read (0.9 s per word + 0.8 s); Finish 300 studs before the end
- distance calls are halved (m_per_stud in maps.py)
usage: python run.py <map> notes [--second]"""
import json, math
import numpy as np
from .maps import cfg_for

GEAR = [55, 85, 115, 145, 170]              # km/h per speed-zone gear
DIST = [(1000, "1KM"), (800, "800"), (500, "500"), (300, "300"), (200, "200"), (150, "150"), (100, "100"), (80, "80"), (60, "60"), (50, "50")]
SLOW_AHEAD = 1300.0
LEAD, MIN_LEAD = 7.0, 3.0
SLOW_LEAD_MAX, SLOW_LEAD_MIN = 6.0, 3.0
BRAKE_FOR_GAP = 150.0      # fast corner then slow corner within this many studs -> one "Brake .. For .." call
BRAKE_STRAIGHT = 600.0     # a slow corner after this much fast road gets "Brake"


def is_slow(c): return c["kind"] in ("Hp", "Sq") or c["num"] <= 3
def is_very_slow(c): return c["kind"] in ("Hp", "Sq") or c["num"] <= 2


def run(W, key, second=False, line_name=None, out_name=None, generate=None):
    cfg = cfg_for(key, second)
    d = json.load(open(f"{W}/{line_name or ('line_b' if second else 'line')}.json"))
    line = np.array(d["line"]); n = len(line)
    S = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line[:, [0, 2]], axis=0), axis=1))])
    corners, crests = d["corners"], d["crests"]
    for c in corners:
        c["slow"] = is_slow(c); c["gear"] = 1 if c["kind"] in ("Hp", "Sq") else c["num"]
        c["s0"], c["s1"] = float(S[c["i0"]]), float(S[c["i1"]])
    for c in crests: c["s"] = float(S[c["i"]])
    # ---- speed zones (corner number = gear; 6s get none)
    zones = []
    for c in corners:
        if c["gear"] <= 5:
            lab = ("Chicane" if c["kind"] == "Ch" else (c["kind"] if c["kind"] in ("Hp", "Sq") else str(c["num"])) + c["side"])
            zones.append(dict(s0=c["s0"], s1=c["s1"], kmh=GEAR[c["gear"] - 1], label=lab, p0=line[c["i0"]].tolist(), p1=line[c["i1"]].tolist()))
    # ---- estimated speed (studs/s): 130 top, gear speed in zones, braking 25, accelerating 8
    v = np.full(n, 130.0)
    for z in zones:
        i0, i1 = np.searchsorted(S, z["s0"]), np.searchsorted(S, z["s1"])
        v[i0:i1 + 1] = np.minimum(v[i0:i1 + 1], z["kmh"] / 3.6 / 0.28)
    for i in range(n - 2, -1, -1): v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * 25 * (S[i + 1] - S[i])))
    v[0] = min(v[0], 20)
    for i in range(1, n): v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * 8 * (S[i] - S[i - 1])))
    Tm = np.concatenate([[0], np.cumsum(np.diff(S) / np.maximum((v[:-1] + v[1:]) / 2, 5))])
    def t_at(s): return float(np.interp(s, S, Tm))
    def s_at(t): return float(np.interp(max(t, 0.0), Tm, S))
    out = dict(map=key, system=cfg["system"], length=float(S[-1]), nodes=d["nodes"], zones=zones, notes=[],
               loop=bool(cfg.get("loop")), start=list(cfg["start"]) if cfg.get("start") else None, finish=list(cfg["finish"]) if cfg.get("finish") else None)
    gen = (cfg.get("notes") == "generate") if generate is None else generate
    report = {}
    if gen:
        mps = cfg.get("m_per_stud", 0.14)
        # narrow bridges (owner, 2026-12-05, El Condor): voice key "NarrowBridge"; it takes a while to say, so it is its own
        # call with slow-corner timing (3..6 s ahead) and counts as extra read time. The bridge deck is a prop, so the gap in the
        # road triangles reads as a crest/jump/dip: drop those within 90 studs of a bridge.
        LP = line[:, [0, 2]]; bridge_s = []
        for bx, bz in cfg.get("bridges", ()):
            dd_ = np.linalg.norm(LP - np.array([bx, bz], float), axis=1); bi = int(dd_.argmin())
            if dd_[bi] < 25: bridge_s.append(float(S[bi]))
        crests = [cr for cr in crests if all(abs(cr["s"] - b_) > 90 for b_ in bridge_s)]
        feats = [dict(kind="corner", s0=c["s0"], s1=c["s1"], c=c) for c in corners]
        feats += [dict(kind="bridge", s0=b_ - 30.0, s1=b_ + 30.0) for b_ in bridge_s]
        for cr in crests:
            host = next((f for f in feats if f["kind"] == "corner" and f["s0"] - 10 <= cr["s"] <= f["s1"] + 10), None)
            if host is not None: host.setdefault("crest", cr["kind"])
            else: feats.append(dict(kind="crest", s0=cr["s"], s1=cr["s"], cr=cr))
        feats.sort(key=lambda f: f["s0"])

        def words_of(f):
            if f["kind"] == "crest": return [f["cr"]["kind"]]
            if f["kind"] == "bridge": return ["NarrowBridge"]
            c = f["c"]
            if c["kind"] == "Ch": return ["ChicaneLeft" if c["side"] == "L" else "ChicaneRight"]
            w = [(c["kind"] if c["kind"] in ("Hp", "Sq") else str(c["num"])) + c["side"]]
            if c["long"] and c["kind"] not in ("Hp", "Sq"): w.append("Long")
            if c.get("cut"): w.append("Cut")          # the line uses a dirt apron inside this corner (cuts.txt)
            if f.get("crest"): w += ["Over", f["crest"]]
            return w

        def slow(f): return f["kind"] == "bridge" or (f["kind"] == "corner" and f["c"]["slow"])

        def very_slow(f): return f["kind"] == "corner" and is_very_slow(f["c"])
        groups = []; i = 0; prev_end = 0.0; prev = None; fast_run_from = 0.0
        while i < len(feats):
            f = feats[i]; words = []; gap = f["s0"] - prev_end; gap_m = gap * mps
            if prev is not None and gap_m >= 50: words.append(next(lbl for dv, lbl in DIST if gap_m >= dv))
            grp = [f]; caution = f["kind"] == "bridge" or f["kind"] == "corner" and f["c"]["kind"] in ("Hp", "Sq", "Ch") or (f["kind"] == "crest" and f["cr"]["kind"] == "Jp")
            nxt = feats[i + 1] if i + 1 < len(feats) else None
            if f["kind"] == "corner" and not slow(f) and f["c"]["num"] >= 4 and nxt is not None and very_slow(nxt) and nxt["s0"] - f["s1"] < BRAKE_FOR_GAP:
                # "Brake 5L For 1R": the fast corner leads straight into a slow one
                words += ["Brake"] + words_of(f) + ["For"] + words_of(nxt); grp.append(nxt); i += 1; caution = True; is_slow_call = True
            else:
                if very_slow(f) and (f["s0"] - fast_run_from) >= BRAKE_STRAIGHT:
                    words.append("Brake"); caution = True
                words += words_of(f); is_slow_call = slow(f)
                if not slow(f) and nxt is not None and not slow(nxt):
                    g = nxt["s0"] - f["s1"]
                    if g < 140:
                        words.append("Into" if g < 50 else "And"); words += words_of(nxt); grp.append(nxt); i += 1
                        caution = caution or (nxt["kind"] == "crest" and nxt["cr"]["kind"] == "Jp")
            dontcut = any(g_["kind"] == "corner" and g_["c"].get("dontcut") for g_ in grp)
            groups.append(dict(words=words, at=grp[0]["s0"], end=grp[-1]["s1"], slow=is_slow_call, caution=caution, dontcut=dontcut, feats=grp))
            if slow(grp[-1]): fast_run_from = grp[-1]["s1"]
            prev = grp[-1]; prev_end = prev["s1"]; i += 1
        # ---- trigger positions (placed, then calls that would come too late are joined onto the call before: "HpL Into HpR")
        def place(groups):
          for k, g in enumerate(groups):
              pg = groups[k - 1] if k > 0 else None; ppg = groups[k - 2] if k > 1 else None
              if g["slow"]:
                  # newer-stage rule (Japan pass, Sweden feedback): at most SLOW_LEAD_MAX s ahead, never before the car reaches
                  # the previous call's corner (its entry if the two are linked, else its exit), but keep SLOW_LEAD_MIN s where possible
                  pos = s_at(t_at(g["at"]) - SLOW_LEAD_MAX)
                  if pg is not None:
                      linked = g["at"] - pg["end"] < 200
                      pos = max(pos, pg["at"] if linked else pg["end"])
                      if t_at(g["at"]) - t_at(pos) < SLOW_LEAD_MIN: pos = max(s_at(t_at(g["at"]) - SLOW_LEAD_MIN), pg["at"])
              else:
                  va = float(np.interp(max(g["at"] - 250, 0), S, v))
                  lead = 4.5 + (LEAD - 4.5) * min(max((va - 55) / 60, 0), 1)
                  pos = s_at(t_at(g["at"]) - lead)
                  if pg is not None and pg["feats"]:                   # one turn ahead at most
                      pf = pg["feats"][-1]; pos = max(pos, pf["s0"])
                      if t_at(g["at"]) - t_at(pos) < MIN_LEAD:
                          pos = s_at(t_at(g["at"]) - MIN_LEAD)
                          j = feats.index(pf)
                          if j > 0: pos = max(pos, feats[j - 1]["s0"])
              g["pos"] = pos
          last_s, last_words = 12.0, 0
          for g in groups:
            earliest = last_s
            if last_words: earliest = s_at(t_at(last_s) + 0.9 * last_words + 0.8)
            g["pos"] = float(min(max(g["pos"], earliest), max(g["at"] - 30, earliest)))
            last_s, last_words = g["pos"], len(g["words"]) + 1.5 * g["words"].count("NarrowBridge")
        HARD_T, HARD_S = cfg.get("hard_lead_t", 0.0), cfg.get("hard_lead_s", 0.0)
        place(groups)
        merged = 0
        while HARD_T > 0:
            bad = next((k for k in range(1, len(groups)) if (t_at(groups[k]["at"]) - t_at(groups[k]["pos"]) < HARD_T or groups[k]["at"] - groups[k]["pos"] < HARD_S)
                        and len(groups[k - 1]["words"]) + len(groups[k]["words"]) <= 9
                        and sum(f_["kind"] == "corner" for f_ in groups[k - 1]["feats"] + groups[k]["feats"]) <= 3), None)
            if bad is None: break
            a_, b_ = groups[bad - 1], groups[bad]
            w = [x for x in b_["words"] if not x.isdigit() and x not in ("1KM",)]
            a_["words"] = a_["words"] + ["Into"] + w; a_["end"] = b_["end"]; a_["feats"] = a_["feats"] + b_["feats"]
            a_["slow"] = a_["slow"] or b_["slow"]; a_["caution"] = a_["caution"] or b_["caution"]; a_["dontcut"] = a_["dontcut"] or b_["dontcut"]
            del groups[bad]; merged += 1; place(groups)
        if HARD_T > 0:
            # backward pass: a call that still comes too late moves earlier, and the calls before it move earlier so each is
            # read out before the next starts (early beats late; Paso 2026-12-06)
            def rd(g): return 0.9 * (len(g["words"]) + 1.5 * g["words"].count("NarrowBridge")) + 0.8
            for k in range(len(groups) - 1, -1, -1):
                g = groups[k]; latest = s_at(t_at(g["at"]) - HARD_T); latest = min(latest, g["at"] - HARD_S)
                if k + 1 < len(groups): latest = min(latest, s_at(t_at(groups[k + 1]["pos"]) - rd(g)))
                g["pos"] = max(min(g["pos"], latest), 12.0)
            for k in range(1, len(groups)):   # bricks of one call never overlap the next (only bites at the start line)
                groups[k]["pos"] = max(groups[k]["pos"], groups[k - 1]["pos"] + 8 * len(groups[k - 1]["words"]) + 4)
        groups.append(dict(words=["Finish"], pos=S[-1] - 300, at=S[-1], end=S[-1], slow=False, caution=False, dontcut=False, feats=[]))
        if groups[-2]["pos"] > groups[-1]["pos"]: groups[-1]["pos"] = groups[-2]["pos"] + 60
        print(f"  late calls joined onto the call before: {merged}")
        json.dump([dict(w=" ".join(g["words"]), pos=g["pos"], at=g["at"], lead_t=t_at(g["at"]) - t_at(g["pos"])) for g in groups], open(f"{W}/note_leads.json", "w"))
        # ---- bricks: one per word, 8 studs apart, across the road
        bricks = []
        for k, g in enumerate(groups):
            for w_i, w in enumerate(g["words"]):
                s = min(g["pos"] + 8 * w_i, S[-1] - 2)
                p = [float(np.interp(s, S, line[:, a])) for a in range(3)]
                p2 = [float(np.interp(min(s + 6, S[-1]), S, line[:, a])) for a in range(3)]; p1 = [float(np.interp(max(s - 6, 0), S, line[:, a])) for a in range(3)]
                dx, dz = p2[0] - p1[0], p2[2] - p1[2]; L = math.hypot(dx, dz) + 1e-9
                bricks.append(dict(name=w, pos=[round(x, 2) for x in p], dir=[round(dx / L, 4), round(dz / L, 4)], note=k + 1, text=" ".join(g["words"]),
                                   caution=bool(g["caution"] and w_i == 0), dontcut=bool(g["dontcut"] and w_i == 0)))
        out["notes"] = bricks
        # ---- report: how many turns early each fast call is (must be 0 at 2+), and lead times
        starts = np.array(sorted(c["s0"] for c in corners))
        early = [0, 0, 0, 0]; short = 0
        for g in groups[:-1]:
            lead_t = t_at(g["at"]) - t_at(g["pos"])
            if lead_t < MIN_LEAD - 0.05: short += 1
            if not g["slow"]:
                k_ = int(((starts > g["pos"] + 1) & (starts < g["at"] - 1)).sum()); early[min(k_, 3)] += 1
        lead = [g["at"] - g["pos"] for g in groups[:-1]]
        report = dict(notes=len(groups), bricks=len(bricks), fast_turns_early=early, under_min_lead=short,
                      brake=sum(1 for g in groups if "Brake" in g["words"]), dontcut=sum(1 for g in groups if g["dontcut"]),
                      dips=sum(1 for g in groups if "Dp" in g["words"]), lead_studs=(float(np.median(lead)), float(min(lead)), float(max(lead))) if lead else None)
        print(f"  notes {len(groups)} bricks {len(bricks)}; fast notes turns early 0/1/2/3+ = {early}; under {MIN_LEAD} s ahead {short}; Brake {report['brake']}; don't cut {report['dontcut']}; dips {report['dips']}")
        print("  first calls:", " | ".join(" ".join(g["words"]) for g in groups[:16]))
    json.dump(out, open(f"{W}/{out_name or ('sys_b' if second else 'sys')}.json", "w"))
    kinds = {}
    for c in corners: k = c["kind"] if c["kind"] in ("Hp", "Sq") else str(c["num"]); kinds[k] = kinds.get(k, 0) + 1
    print(f"{key}{' B' if second else ''}: {len(d['nodes'])} nodes, {len(zones)} zones, corners {dict(sorted(kinds.items()))}, est. time {Tm[-1]:.0f} s"
          + ("" if gen else "  (pace notes: kept as they are)"))
    return out, report

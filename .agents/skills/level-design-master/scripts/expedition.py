"""Composer des missions jouables à partir de séquences distinctes et de détours qui ont une conséquence."""

from collections import Counter
from itertools import combinations
from math import ceil
from audit import check, fields, named, number
from design_cli import finish, integer, run


def validate(spec):
    fields(spec, "name unit speed fast_speed targets stages rewards", "max_states", "Expédition")
    check(named(spec["name"]) and named(spec["unit"]), "Nom et unité requis")
    check(.001 <= number(spec["speed"], "speed", True) <= number(spec["fast_speed"], "fast_speed", True)
          <= 100000, "Vitesses incohérentes")
    integer(spec.get("max_states", 65536), "max_states", 1, 200000)
    stages, rewards, targets = spec["stages"], spec["rewards"], spec["targets"]
    check(isinstance(stages, list) and 2 <= len(stages) <= 64, "De 2 à 64 séquences")
    check(isinstance(targets, list) and 1 <= len(targets) <= 10, "De 1 à 10 formats")
    for t in targets:
        fields(t, "minutes tolerance_s min_fast_s min_kinds max_hot", "min_distance min_decisions", "Format")
        total = integer(t["minutes"], "minutes", 1, 1440)*60
        integer(t["tolerance_s"], "tolerance_s", 0, total-1)
        integer(t["min_fast_s"], "min_fast_s", 0, total)
        integer(t["min_kinds"], "min_kinds", 1, 64)
        integer(t["max_hot"], "max_hot", 1, 64)
        integer(t.get("min_decisions", 0), "min_decisions", 0, 64)
        number(t.get("min_distance", 0), "min_distance")
    check(len({t["minutes"] for t in targets}) == len(targets), "Format répété")

    def travel(data):
        check(number(data["distance"], "distance") <= 1e7, "Distance hors limites")
        integer(data["active_s"], "active_s", 0, 86400)
        integer(data["pressure"], "pressure", 0, 5)
        check(data["distance"] or data["active_s"], "Séquence sans durée")

    idx, actions = {}, set()
    for i, stage in enumerate(stages):
        fields(stage, "id zone kind action effect distance active_s pressure", "fixed needs escape", "Séquence")
        key = stage["id"]
        check(all(named(stage[k]) for k in ("id","zone","kind","action","effect")) and key not in idx,
              "Identifiant ou intention de séquence manquant ou répété")
        check(type(stage.get("fixed",False)) is bool, "fixed doit être booléen")
        stamp = tuple(stage[k].casefold().strip() for k in ("action","effect"))
        check(stamp not in actions, "Action et conséquence dupliquées • "+key)
        actions.add(stamp)
        need = stage.get("needs", [])
        check(isinstance(need, list) and all(named(k) and k in idx for k in need) and
              len(set(need)) == len(need), "Prérequis inconnu ou postérieur • "+key)
        idx[key] = i
        travel(stage)
        if "escape" in stage:
            esc = stage["escape"]
            fields(esc, "action distance active_s pressure", "", "Alternative")
            check(named(esc["action"]) and " ".join(esc["action"].casefold().split()) !=
                  " ".join(stage["action"].casefold().split()), "Alternative identique")
            travel(esc)
    check(isinstance(rewards,list) and len(rewards) <= 24, "Liste de détours invalide")
    names, ends = set(), set()
    for b in rewards:
        fields(b, "id at target clue action distance active_s pressure unlock min_net_s min_relief", "", "Détour")
        check(all(named(b[k]) for k in ("id","at","target","clue","action")) and b["id"] not in names and
              b["at"] in idx and b["target"] in idx and idx[b["at"]] < idx[b["target"]]
              and b["target"] not in ends, "Détour répété ou bénéfice non postérieur")
        names.add(b["id"])
        ends.add(b["target"])
        travel(b)
        fields(b["unlock"], "action distance active_s pressure", "", "Issue du détour")
        check(named(b["unlock"]["action"]), "Conséquence de détour requise")
        travel(b["unlock"])
        integer(b["min_net_s"], "min_net_s", 0)
        integer(b["min_relief"], "min_relief", 0, 5)
        check(b["min_net_s"] or b["min_relief"], "Justifier le bénéfice du détour")


def seconds(spec, part, fast=False):
    speed = spec["fast_speed" if fast else "speed"]
    duration = part["active_s"]
    return ceil(part["distance"]/speed) + (max(1,duration//2) if fast and duration else duration)


def option(spec, stage):
    return min([stage]+([stage["escape"]] if "escape" in stage else []),
               key=lambda a: (seconds(spec,a,True),a["pressure"]))


def evaluate_reward(spec, r, target):
    base = option(spec,target)
    cost = seconds(spec,r)
    unlock = r["unlock"]
    routes = [target] + ([target["escape"]] if "escape" in target else [])
    saving = min(seconds(spec,a) for a in routes)-seconds(spec,unlock)-cost
    relief = min(a["pressure"] for a in routes)-unlock["pressure"]-r["pressure"]
    shortcut = seconds(spec,base,True)-seconds(spec,r,True)-seconds(spec,unlock,True)
    viable = (not r['min_net_s'] or saving >= r['min_net_s']) and (not r['min_relief'] or relief >= r['min_relief'])
    return dict(id=r["id"], at=r["at"], target=r["target"], clue=r["clue"], action=r["action"],
                unlock=unlock["action"], cost_s=cost, net_s=saving, relief=relief, fast_gain_s=shortcut,
                viable=viable)

def audit(spec):
    validate(spec)
    pool = spec["stages"]
    by_id = {s["id"]:s for s in pool}
    main = {k:seconds(spec,s) for k,s in by_id.items()}
    fast = {k:seconds(spec,option(spec,s),True) for k,s in by_id.items()}
    rewards = [evaluate_reward(spec,b,by_id[b["target"]]) for b in spec["rewards"]]
    forced = {s["id"] for s in pool if s.get("fixed")} | {pool[0]["id"],pool[-1]["id"]}
    for s in reversed(pool):
        if s["id"] in forced:
            forced.update(s.get("needs",[]))
    choices = [s["id"] for s in pool if s["id"] not in forced]
    selected, issues, tested, valid = {}, [], 0, 0
    reject = Counter()
    complete = True
    targets = spec["targets"]
    for count in range(len(choices)+1):
        for extra in combinations(choices,count):
            if tested >= spec.get("max_states",65536):
                complete = False
                break
            tested += 1
            keep = forced.union(extra)
            blocks = [s for s in pool if s["id"] in keep]
            if any(not keep.issuperset(s.get("needs",[])) for s in blocks):
                reject["prerequisite"] += 1
                continue
            normal = sum(main[k] for k in keep)
            if not any(abs(normal-t["minutes"]*60)<=t["tolerance_s"] for t in targets):
                reject["duration"] += 1
                continue
            detours = [b for b in rewards if b["at"] in keep and b["target"] in keep]
            quick = sum(fast[k] for k in keep)-sum(max(0,b["fast_gain_s"]) for b in detours)
            kinds = {s["kind"] for s in blocks}
            decisions = len({s["id"] for s in blocks if "escape" in s} | {b["at"] for b in detours})
            length = sum(s["distance"] for s in blocks)
            hot = peak = 0
            for s in blocks:
                hot = hot+1 if s["pressure"] >= 4 else 0
                peak = max(peak,hot)
            for t in targets:
                minutes = t["minutes"]
                delta = abs(normal-minutes*60)
                if delta > t["tolerance_s"]:
                    continue
                failed = [k for k,bad in (("fast", quick<t["min_fast_s"]), ("intensity", peak>t["max_hot"]),
                          ("variety",len(kinds)<t["min_kinds"]), ("decisions",decisions<t.get("min_decisions",0)),
                          ("distance",length<t.get("min_distance",0))) if bad]
                if failed:
                    reject.update(failed)
                    continue
                valid += 1
                score = (delta,-decisions,-len(kinds),-len(detours),peak,-quick,extra)
                if minutes not in selected or score < selected[minutes][0]:
                    selected[minutes] = score,blocks,detours,normal,quick,length,peak,decisions
        if not complete:
            break
    if not complete:
        issues.append(dict(code="MISSION_LIMIT",detail=f"Recherche interrompue après {tested} combinaisons"))
    rows = []
    for t in targets:
        minutes = t["minutes"]
        if minutes not in selected:
            if complete:
                issues.append(dict(code="NO_MISSION",detail=f"Aucune composition pour {minutes} min • {dict(reject)}"))
            continue
        _,blocks,items,normal,quick,length,peak,decisions = selected[minutes]
        for b in items:
            if not b["viable"]:
                issues.append(dict(code="WEAK_REWARD",detail=f"{minutes} min • {b['id']} • gain {b['net_s']} s, "
                                   f"pression épargnée {b['relief']}"))
        elapsed, timeline, speedrun = 0, [], []
        for s in blocks:
            k = s["id"]
            start = elapsed
            elapsed += main[k]
            timeline.append(dict(s,begin_s=start,end_s=elapsed,travel_s=main[k]-s["active_s"]))
            for b in spec["rewards"]:
                if b["at"] == k and any(v["id"] == b["id"] and v["fast_gain_s"]>0 for v in items):
                    speedrun.append(dict(action=b["action"],at=k,after=True,time_s=seconds(spec,b,True)))
            opt = option(spec,s)
            for b in spec["rewards"]:
                if b["target"] == k and any(v["id"] == b["id"] and v["fast_gain_s"]>0 for v in items):
                    opt = b["unlock"]
            speedrun.append(dict(action=opt["action"],at=k,after=False,time_s=seconds(spec,opt,True)))
        # Les détours se prennent à la sortie du secteur qui les propose.
        rank = {s["id"]:i for i,s in enumerate(blocks)}
        speedrun.sort(key=lambda s:(rank[s["at"]],s["after"]))
        rows.append(dict(minutes=minutes, active_s=normal, fast_s=quick, distance=length, max_hot=peak,
                         decisions=decisions, timeline=timeline, speedrun=speedrun, rewards=items))
    return finish(spec["name"],issues,unit=spec["unit"],formats=rows,tested=tested,valid=valid,
                  rejected=dict(reject),complete=complete)


def render(r):
    lines = [f"{r['tested']} combinaisons, {r['valid']} correspondances avec les formats demandés"]
    for a in r["formats"]:
        lines.append(f"{a['minutes']} min • {len(a['timeline'])} séquences, {a['distance']} {r['unit']}, "
                     f"{a['active_s']} s principales, {a['fast_s']} s rapides, {a['decisions']} choix")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))

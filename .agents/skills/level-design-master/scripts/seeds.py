"""Vérifier une campagne de niveaux procéduraux avec des graines reproductibles."""

from collections import defaultdict

from audit import check, fields, named, number
from design_cli import finish, integer, run

PERF = {"frame_p95_ms": ("max_frame_p95_ms", "FRAME"),
        "peak_mb": ("max_peak_mb", "MEMORY"),
        "stall_ms": ("max_stall_ms", "STALL")}


def median(samples):
    values = sorted(samples)
    lo, hi = values[(len(values) - 1) // 2], values[len(values) // 2]
    return lo if lo == hi else lo + (hi - lo) / 2


def audit(plan):
    fields(plan, "name build profile targets runs", "required", "Génération")
    for k in ("name", "build", "profile"):
        check(named(plan[k]), f"Texte requis • {k}")
    t = plan["targets"]
    fields(t, "min_seeds min_active_s max_active_s min_unique_pct",
           "min_repeats max_dominant_pct max_frame_p95_ms max_peak_mb max_stall_ms", "Cibles")
    for k in t:
        if k in ("min_seeds", "min_repeats"):
            integer(t[k], k, 1)
        elif k.endswith("_pct"):
            check(number(t[k], k) <= 100, "Pourcentage hors limites")
        else:
            number(t[k], k, k != "max_stall_ms")
    check(t["min_active_s"] <= t["max_active_s"], "Bornes de durée inversées")
    required = plan.get("required", [])
    check(isinstance(required, list) and all(named(k) and k == k.strip() for k in required)
          and len(set(required)) == len(required),
          "Graines de référence invalides")
    check(isinstance(plan["runs"], list) and 1 <= len(plan["runs"]) <= 50_000, "De 1 à 50 000 essais")
    groups, issues, rerun = defaultdict(list), [], set()
    for r in plan["runs"]:
        fields(r, "seed outcome signature active_s", " ".join(PERF), "Essai")
        check(named(r["seed"]) and r["seed"] == r["seed"].strip(), "Graine textuelle requise, sans espaces externes")
        check(r["outcome"] in ("completed", "blocked"), "Issue inconnue")
        check(isinstance(r["signature"], list) and all(map(named, r["signature"])) and
              (r["signature"] or r["outcome"] == "blocked"), "Séquence de gameplay requise")
        number(r["active_s"], "active_s")
        for key in PERF:
            if key in r:
                number(r[key], key, key != "stall_ms")
        groups[r["seed"]].append(r)

    def flag(code, detail, seeds=()):
        issues.append(dict(code=code, detail=detail))
        rerun.update(seeds)

    if len(groups) < t["min_seeds"]:
        flag("TOO_FEW", f"{len(groups)} graines distinctes sur {t['min_seeds']} prévues")
    missing = sorted(set(required)-groups.keys())
    if missing:
        flag("MISSING_SEED", "Graines non rejouées • " + ", ".join(missing), missing)
    signatures, durations, worst = defaultdict(list), {}, {}
    clean, blocked = 0, []
    for seed, rows in groups.items():
        local = []
        if len(rows) < t.get("min_repeats", 1):
            local.append(("REPEATS", "Nombre de répétitions insuffisant"))
        stable = len({tuple(v.strip().casefold() for v in r["signature"]) for r in rows}) == 1
        if not stable:
            local.append(("UNSTABLE", "Séquences différentes à graine et profil constants"))
        done = [r["active_s"] for r in rows if r["outcome"] == "completed"]
        if len(done) != len(rows):
            blocked.append(seed)
            local.append(("SEED_BLOCKED", f"{len(rows)-len(done)} essai(s) bloqué(s) sur {len(rows)}"))
        elif stable:
            key = tuple(v.strip().casefold() for v in rows[0]["signature"])
            signatures[key].append(seed)
            durations[seed] = median(done)
        if done and min(done) < t["min_active_s"]:
            local.append(("SEED_SHORT", f"Fin en {min(done):g} s sous le minimum de {t['min_active_s']:g} s"))
        if done and max(done) > t["max_active_s"]:
            local.append(("SEED_LONG", f"Fin en {max(done):g} s au-dessus de {t['max_active_s']:g} s"))
        for key, (bound, code) in PERF.items():
            samples = [r[key] for r in rows if key in r]
            if bound in t and len(samples) < len(rows):
                local.append(("NO_SAMPLE", f"Relevé absent • {key}"))
            if samples:
                value = max(samples)
                if key not in worst or value > worst[key]["value"]:
                    worst[key] = dict(seed=seed, value=value)
                if bound in t and value > t[bound]:
                    local.append((code, f"{key} • pic de {value:g} pour {t[bound]:g} admis"))
        if not local:
            clean += 1
        for code, detail in local:
            flag(code, seed + " • " + detail, [seed])

    count = len(durations)
    families = [dict(signature=list(k), seeds=sorted(v)) for k, v in signatures.items()]
    families.sort(key=lambda f: (-len(f["seeds"]), f["signature"]))
    share = 100*len(families)/count if count else None
    dominant = 100*len(families[0]["seeds"])/count if count else None
    if count and share < t["min_unique_pct"]:
        duplicates = [seed for group in families if len(group["seeds"]) > 1 for seed in group["seeds"]]
        flag("CLONES", f"{len(families)} séquences distinctes sur {count} graines stables terminées", duplicates)
    if count and dominant > t.get("max_dominant_pct", 100):
        flag("DOMINANT", f"{dominant:.1f} % des graines stables terminées ont la même séquence",
             families[0]["seeds"])
    return finish(plan["name"], issues, build=plan["build"], profile=plan["profile"],
                  seeds=len(groups), runs=len(plan["runs"]), clean_seeds=clean, blocked=blocked,
                  stable_completed=count, unique_pct=share, dominant_pct=dominant, families=families,
                  median_active_s=median(durations.values()) if count else None,
                  worst=worst, rerun=sorted(rerun))


def render(r):
    lines = [f"{r['build']} • {r['profile']} • {r['runs']} essais, {r['seeds']} graines",
             f"{len(r['families'])} séquences sur {r['stable_completed']} graines stables terminées"]
    if r["rerun"]:
        lines.append("À rejouer • " + ", ".join(r["rerun"]))
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))

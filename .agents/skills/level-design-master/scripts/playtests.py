"""Comparer des relevés de jeu aux objectifs d'un plan. Python 3.9+, sans dépendance."""

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

TIMES = ("main_s", "optional_s", "replay_s", "nonplay_s", "elapsed_s")
PROFILES = {"discovery": "découverte", "direct": "direct", "exploration": "exploration"}
SOURCES = {"new_player": "nouveau joueur", "author": "auteur", "bot": "bot"}


def seconds(obj, key, label):
    value = obj.get(key)
    if type(value) not in (int, float) or not 0 <= value <= sys.float_info.max / 8:
        raise ValueError(f"{label}.{key} doit être un nombre fini de secondes ≥ 0")
    return value


def group_runs(rows):
    if not isinstance(rows, list):
        raise ValueError("Le fichier de parties doit contenir une liste JSON")
    groups = defaultdict(list)
    seen = set()
    for i, row in enumerate(rows):
        label = f"parties[{i}]"
        if not isinstance(row, dict):
            raise ValueError(f"{label} doit être un objet")
        name = row.get("id")
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError(f"{label}.id doit être un texte non vide et unique")
        seen.add(name)
        for key, choices in (("profile", PROFILES), ("source", SOURCES),
                             ("outcome", ("completed", "abandoned"))):
            if not isinstance(row.get(key), str) or row[key] not in choices:
                raise ValueError(f"{label}.{key} doit valoir {' ou '.join(choices)}")
        *parts, elapsed = [seconds(row, key, label) for key in TIMES]
        if not math.isclose(math.fsum(parts), elapsed, rel_tol=0, abs_tol=0.001):
            raise ValueError(f"{label} ({name}) : somme des quatre durées différente de elapsed_s")
        groups[row["profile"], row["source"]].append(row)
    return groups


def analyze(plan, rows):
    if not isinstance(plan, dict) or not isinstance(plan.get("targets"), dict):
        raise ValueError("Le plan doit contenir un objet targets")
    low, high, rush = [seconds(plan["targets"], key, "targets")
                       for key in ("main_min_s", "main_max_s", "rush_min_s")]
    if low <= 0 or high < max(low, rush):
        raise ValueError("Bornes de durée incohérentes")
    summaries, issues = [], []
    completed = newcomers = 0
    for (profile, source), runs in sorted(group_runs(rows).items()):
        wins = [r for r in runs if r["outcome"] == "completed"]
        lost = [r["id"] for r in runs if r["outcome"] == "abandoned"]
        completed += len(wins)
        if profile == "discovery" and source == "new_player":
            newcomers += len(wins)
        summaries.append({
            "profile": profile, "source": source, "completed": len(wins),
            "abandoned": len(lost), "abandoned_ids": lost,
            "medians": {k: median(r[k] for r in wins) for k in TIMES} if wins else None,
        })
        for run in wins:
            t = run["main_s"]
            if profile == "discovery" and not low <= t <= high:
                issues.append(f"{run['id']} : découverte en {t} s, cible de {low} à {high} s")
            elif profile == "direct" and t < rush:
                issues.append(f"{run['id']} : trajet direct en {t} s, minimum de {rush} s")
    if not completed:
        issues.append("Aucune partie terminée")
    return {"groups": summaries, "issues": issues, "new_player_discoveries": newcomers}


def render(report):
    lines = []
    for group in report["groups"]:
        title = f"{PROFILES[group['profile']]} / {SOURCES[group['source']]}"
        lines.append(f"{title} — {group['completed']} réussite(s), {group['abandoned']} abandon(s)")
        if group["medians"]:
            lines.append("  Médianes des réussites en secondes — " +
                         ", ".join(f"{k}={v}" for k, v in group["medians"].items()))
        if group["abandoned_ids"]:
            lines.append("  Abandons — " + ", ".join(group["abandoned_ids"]))
    lines.append(f"Découvertes terminées déclarées par de nouveaux joueurs — {report['new_player_discoveries']}")
    lines.extend(f"Écart — {issue}" for issue in report["issues"])
    return "\n".join(lines)


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        raise ValueError(f"{path} : {exc}") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--json", action="store_true", help="Produire un rapport JSON")
    args = parser.parse_args()
    try:
        report = analyze(read_json(args.plan), read_json(args.runs))
    except (OSError, ValueError, RecursionError, OverflowError) as exc:
        print(f"Erreur — {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render(report))
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())

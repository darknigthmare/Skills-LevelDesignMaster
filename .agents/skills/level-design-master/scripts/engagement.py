"""Isoler le temps de jeu, la réflexion et les arbitrages dans des traces simultanées."""

from collections import Counter, defaultdict
from itertools import combinations

from audit import check, fields, named
from design_cli import finish, integer, run


# L'ordre ne sert qu'à attribuer le temps commun à une seule activité.
MODES = ("pause", "load", "active", "thinking", "repeat", "unchanged", "cosmetic", "wait")
PADDING = ("repeat", "unchanged", "cosmetic", "wait")
MAX_COMPARISONS = 2_000_000


def label(value):
    return named(value) and value == value.strip() and len(value) <= 160


def names(data, low, high, where):
    check(isinstance(data, dict) and low <= len(data) <= high and all(map(label, data))
          and len({k.casefold() for k in data}) == len(data), f"Noms ou nombre d’entrées invalides • {where}")


def decision(span, budget):
    """Comparer toutes les réponses au même horizon, sans pondération implicite."""
    d = span["decision"]
    key = span["id"]
    fields(d, "open_ms horizon coverage chosen criteria options", "", key)
    integer(d["open_ms"], "open_ms", 0, span["begin_ms"])
    check(label(d["horizon"]) and d["coverage"] in ("complete", "sample"), f"Horizon ou couverture • {key}")
    axes, options = d["criteria"], d["options"]
    names(axes, 1, 16, key)
    check(all(v in ("min", "max", "same") for v in axes.values()), f"Critère sans direction • {key}")
    names(options, 2, 12, key)
    check(label(d["chosen"]) and d["chosen"] in options, f"Option jouée absente • {key}")
    cases = options[d["chosen"]]
    names(cases, 1, 16, key)
    n = len(options)
    pairs = n*(n-1)//2
    budget["pairs"] += pairs
    budget["comparisons"] += pairs * len(cases) * len(axes)
    check(budget["pairs"] <= 100000 and budget["comparisons"] <= MAX_COMPARISONS,
          "Trop de comparaisons. Séparer les parties.")
    for name, table in options.items():
        check(isinstance(table, dict) and table.keys() == cases.keys(), f"Réponses différentes • {key} • {name}")
        for case, values in table.items():
            check(isinstance(values, dict) and values.keys() == axes.keys(), f"Critères différents • {key} • {case}")
            for axis, value in values.items():
                if axes[axis] == "same":
                    check(label(value), f"État non comparable • {key} • {axis}")
                else:
                    integer(value, axis, -1_000_000_000)

    # Une couverture partielle ne permet ni de conclure ni de valider un choix.
    report = dict(id=key, horizon=d["horizon"], coverage=d["coverage"], chosen=d["chosen"],
                  cases=len(cases), counted=False, equivalent=[], dominant=[], frontier=[], evidence=[])
    if d["coverage"] == "sample":
        return report

    # Les options équivalentes forment une seule alternative.
    groups = {}
    for name, table in options.items():
        signature = tuple(table[case][axis] for case in cases for axis in axes)
        groups.setdefault(signature, []).append(name)
    report["equivalent"] = [values for values in groups.values() if len(values) > 1]
    representatives = {values[0]: values for values in groups.values()}
    weaker = set()
    for a, b in combinations(representatives, 2):
        better = {}
        different = False
        for case in cases:
            for axis, preference in axes.items():
                x, y = options[a][case][axis], options[b][case][axis]
                if x == y:
                    continue
                if preference == "same":
                    different = True
                    break
                winner = a if (x > y) == (preference == "max") else b
                if winner not in better:
                    better[winner] = dict(case=case, criterion=axis, preference=preference)
            if different or len(better) == 2:
                break
        if not different and len(better) == 1:
            winner, proof = next(iter(better.items()))
            loser = b if winner == a else a
            weaker.add(loser)
            case, axis = proof["case"], proof["criterion"]
            report["evidence"].append(dict(winner=winner, loser=loser,
                                           winning_value=options[winner][case][axis],
                                           losing_value=options[loser][case][axis], **proof))
    frontier = [a for a in representatives if a not in weaker]
    report["frontier"] = frontier
    if len(frontier) == 1 and weaker:
        report["dominant"] = representatives[frontier[0]]
    report["counted"] = len(frontier) >= 2 and span["before"] != span["after"]
    return report


def classify(spans, observed, budget):
    """Lire les états déclarés et relier la réflexion à la fenêtre d'un choix."""
    index, modes, choices = {}, {}, []
    for span in spans:
        check(isinstance(span, dict), "Intervalle attendu")
        kind = span.get("kind")
        check(kind in ("action", "think", "wait", "cosmetic", "pause", "load"), "Type d’intervalle inconnu")
        more = " verb target before after" if kind == "action" else " for" if kind == "think" else ""
        fields(span, "id kind begin_ms end_ms"+more, "decision" if kind == "action" else "", "Intervalle")
        key = span["id"]
        check(label(key) and key not in index, "Identifiant d’intervalle vide ou répété")
        index[key] = span
        start = integer(span["begin_ms"], key, 0, observed-1)
        integer(span["end_ms"], key, start+1, observed)
        if kind == "action":
            check(label(span["verb"]) and label(span["target"]), f"Commande ou cible absente • {key}")
            before, after = span["before"], span["after"]
            names(before, 1, 24, key)
            check(isinstance(after, dict) and before.keys() == after.keys(), f"États incompatibles • {key}")
            for axis, value in before.items():
                check(type(value) is type(after[axis]), f"Type d’état modifié • {key}")
                for v in (value, after[axis]):
                    if type(v) is int:
                        integer(v, axis, -1_000_000_000)
                    else:
                        check(label(v), f"État invalide • {key} • {axis}")
            if "decision" in span:
                choices.append(decision(span, budget))
        else:
            modes[key] = "thinking" if kind == "think" else kind

    previous, unchanged, repeats = {}, [], []
    for span in sorted(spans, key=lambda x: (x["end_ms"], x["begin_ms"], x["id"])):
        key = span["id"]
        if span["kind"] == "think":
            ref = span["for"]
            check(label(ref) and ref in index and "decision" in index[ref], f"Choix non enregistré • {key}")
            action = index[ref]
            check(action["decision"]["open_ms"] <= span["begin_ms"] and span["end_ms"] <= action["begin_ms"],
                  f"Réflexion hors de la fenêtre de choix • {key}")
        if span["kind"] != "action":
            continue
        if span["before"] != span["after"]:
            modes[key] = "active"
            previous.clear()
            continue
        signature = (span["verb"].casefold(), span["target"].casefold(), tuple(sorted(span["before"].items())))
        if signature in previous:
            modes[key] = "repeat"
            repeats.append(dict(id=key, previous=previous[signature]))
        else:
            modes[key] = "unchanged"
            unchanged.append(key)
        previous[signature] = key
    return modes, choices, unchanged, repeats


def measure(spans, modes, observed):
    """Balayer les bornes, sans itération par milliseconde ni cumul des pistes."""
    events = defaultdict(Counter)
    events[0] = Counter()
    events[observed] = Counter()
    raw = Counter()
    for span in spans:
        kind = modes[span["id"]]
        events[span["begin_ms"]][kind] += 1
        events[span["end_ms"]][kind] -= 1
        raw[kind] += span["end_ms"] - span["begin_ms"]
    instants = sorted(events)
    running, totals, timeline = Counter(), Counter(), []
    first_overlap = None
    parallel = 0
    for start, end in zip(instants, instants[1:]):
        running.update(events[start])
        duration = end - start
        candidates = running["active"] + running["thinking"]
        playing = candidates + running["unchanged"] + running["repeat"]
        check(not (playing and (running["load"] or running["pause"])),
              f"Action ou réflexion pendant une pause ou un chargement à {start} ms")
        if candidates > 1 and first_overlap is None:
            first_overlap = start
        if sum(running.values()) > 1:
            parallel += duration
        mode = next((k for k in MODES if running[k]), "untracked")
        totals[mode] += duration
        if timeline and timeline[-1]["kind"] == mode:
            timeline[-1]["end_ms"] = end
        else:
            timeline.append(dict(kind=mode, begin_ms=start, end_ms=end))
    engaged = totals["active"] + totals["thinking"]
    overlap = raw["active"] + raw["thinking"] - engaged
    # Une succession d'attentes et d'habillages peut former un seul bloc sans jeu.
    longest, begin = None, None
    for part in timeline:
        if part["kind"] not in PADDING:
            begin = None
            continue
        if begin is None:
            begin = part["begin_ms"]
        duration = part["end_ms"] - begin
        if longest is None or duration > longest["duration_ms"]:
            longest = dict(begin_ms=begin, end_ms=part["end_ms"], duration_ms=duration)
    result = {k+"_ms": totals[k] for k in MODES + ("untracked",)}
    return dict(result, observed_ms=observed, engaged_ms=engaged, overlap_ms=overlap,
                padding_ms=sum(totals[k] for k in PADDING), longest_padding=longest,
                first_overlap_ms=first_overlap, parallel_ms=parallel, raw_ms=dict(raw), timeline=timeline)


def summarize(attempt, budget):
    fields(attempt, "id genre observed_ms limits spans", "claimed_active_ms", "Partie")
    ident = attempt["id"]
    check(label(ident) and label(attempt["genre"]), "Identifiant et genre requis")
    observed = integer(attempt["observed_ms"], "observed_ms", 1)
    limits = attempt["limits"]
    fields(limits, "min_active_ms min_decisions max_wait_ms max_cosmetic_ms",
           "max_repeat_ms max_unchanged_ms max_overlap_ms max_stretch_ms", "Seuils")
    for key, value in limits.items():
        integer(value, key)
    spans = attempt["spans"]
    check(isinstance(spans, list) and 1 <= len(spans) <= 20000, "De 1 à 20 000 intervalles par partie")
    budget["spans"] += len(spans)
    check(budget["spans"] <= 100000, "Plus de 100 000 intervalles. Séparer le lot.")
    modes, decisions, unchanged, repeats = classify(spans, observed, budget)
    row = measure(spans, modes, observed)
    count = sum(d["counted"] for d in decisions)
    row.update(id=ident, genre=attempt["genre"], decisions=decisions, meaningful=count,
               unchanged=unchanged, repeats=repeats)
    issues = []

    def flag(code, detail, **data):
        issues.append(dict(code="ENGAGE_"+code, attempt=ident, detail=f"{ident} • {detail}", **data))

    labels = {"wait": "Attente imposée", "cosmetic": "Cosmétique", "unchanged": "Action sans changement",
              "repeat": "Répétition sans changement", "untracked": "Temps non documenté"}
    for kind, title in labels.items():
        actual = row[kind+"_ms"]
        limit = limits.get("max_"+kind+"_ms", 0)
        if actual > limit:
            first = next(s for s in row["timeline"] if s["kind"] == kind)
            flag("GAP" if kind == "untracked" else kind.upper(),
                 f"{title} dès {first['begin_ms']} ms • {actual} ms sur {limit} ms admises", at_ms=first["begin_ms"])
    longest = row["longest_padding"]
    if longest and longest["duration_ms"] > limits.get("max_stretch_ms", observed):
        flag("STRETCH", f"De {longest['begin_ms']} à {longest['end_ms']} ms • "
             f"{longest['duration_ms']} ms consécutives sans changement ni réflexion",
             at_ms=longest["begin_ms"])
    if row["overlap_ms"] > limits.get("max_overlap_ms", 0):
        at = row["first_overlap_ms"]
        ids = sorted(s["id"] for s in spans if s["begin_ms"] <= at < s["end_ms"]
                     and modes[s["id"]] in ("active", "thinking"))
        flag("OVERLAP", f"À {at} ms • {ids[0]} et {ids[1]} simultanés. "
             f"Additionner les pistes ajouterait {row['overlap_ms']} ms en tout", at_ms=at)
    if "claimed_active_ms" in attempt:
        declared = integer(attempt["claimed_active_ms"], "claimed_active_ms", 0, 10**14)
        row["claimed_active_ms"] = declared
        if declared > row["active_ms"]:
            flag("CLAIM", f"{declared} ms actives annoncées, excédent de {declared-row['active_ms']} ms")
    if row["active_ms"] < limits["min_active_ms"]:
        flag("ACTIVE", f"{row['active_ms']} ms actives, minimum de {limits['min_active_ms']} ms")
    for d in decisions:
        if d["equivalent"]:
            flag("EQUIVALENT", f"{d['id']} • mêmes conséquences à l’horizon « {d['horizon']} » pour "
                 + ", ".join(d["equivalent"][0]), action=d["id"])
        if d["dominant"]:
            proof = next(p for p in d["evidence"] if p["winner"] == d["dominant"][0])
            flag("DOMINANT", f"{d['id']} • {proof['winner']} domine les autres alternatives distinctes. "
                 f"Exemple contre {proof['loser']} • {proof['case']} • {proof['criterion']} "
                 f"{proof['winning_value']} contre {proof['losing_value']} ({proof['preference']})", action=d["id"])
    if count < limits["min_decisions"]:
        flag("FEW", f"{count} arbitrages vérifiés sur {limits['min_decisions']} attendus")
    return row, issues


def audit(spec):
    fields(spec, "name build source attempts", "", "Engagement")
    check(label(spec["name"]) and label(spec["build"]) and spec["source"] in ("game", "synthetic"),
          "Nom, version ou provenance invalide")
    attempts = spec["attempts"]
    check(isinstance(attempts, list) and 1 <= len(attempts) <= 500, "De 1 à 500 parties par lot")
    rows, seen, issues, budget = [], set(), [], Counter()
    for attempt in attempts:
        row, errors = summarize(attempt, budget)
        key = row["id"].casefold()
        check(key not in seen, f"Partie en double • {row['id']}")
        seen.add(key)
        rows.append(row)
        issues.extend(errors)
    return finish(spec["name"], issues, source=spec["source"], build=spec["build"], attempts=rows)


def render(r):
    lines = ["Traces synthétiques" if r["source"] == "synthetic" else "Traces du jeu"]
    for row in r["attempts"]:
        lines.append(f"{row['id']} • {row['genre']} • {row['observed_ms']} ms observées • {row['active_ms']} ms "
                     f"actives • réflexion {row['thinking_ms']} ms • arbitrages {row['meaningful']}/{len(row['decisions'])}")
        lines.append(f"Attente {row['wait_ms']} ms • cosmétique {row['cosmetic_ms']} ms • sans changement "
                     f"{row['unchanged_ms']+row['repeat_ms']} ms • cumul évité {row['overlap_ms']} ms")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))

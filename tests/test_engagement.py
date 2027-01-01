import copy
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import engagement


def sample():
    return json.loads((SKILL / "assets/engagement.json").read_text(encoding="utf-8"))


def one(index=0):
    s = sample()
    s["attempts"] = [s["attempts"][index]]
    return s


def choice(s):
    return next(v["decision"] for v in s["attempts"][0]["spans"] if "decision" in v)


def codes(r):
    return {i["code"] for i in r["issues"]}


def row(r):
    return r["attempts"][0]


def act(name, begin, end, before, after):
    return dict(id=name, kind="action", begin_ms=begin, end_ms=end, verb="Affecter", target="Équipe",
                before={"postes": before}, after={"postes": after})


def mini(spans, duration):
    s = one()
    a = s["attempts"][0]
    del a["claimed_active_ms"]
    a.update(spans=spans, observed_ms=duration,
             limits=dict(min_active_ms=0, min_decisions=0, max_wait_ms=0, max_cosmetic_ms=0))
    return s


class Engagement(unittest.TestCase):
    def test_sample(self):
        s = sample()
        old = copy.deepcopy(s)
        r = engagement.audit(s)
        self.assertEqual(old, s)
        self.assertEqual(r["status"], "within_model")
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["source"], "synthetic")
        a, b, m = r["attempts"]
        self.assertEqual((a["active_ms"], a["thinking_ms"], a["engaged_ms"]), (5000, 11000, 16000))
        self.assertEqual((b["parallel_ms"], b["wait_ms"], b["raw_ms"]["wait"]), (22000, 3000, 25000))
        self.assertEqual((m["active_ms"], m["load_ms"]), (25000, 2000))
        for result in r["attempts"]:
            self.assertEqual(result["meaningful"], 1)
            self.assertEqual(result["overlap_ms"], 0)
            self.assertEqual(result["observed_ms"], sum(result[k+"_ms"] for k in engagement.MODES+("untracked",)))
            self.assertIn(result["id"], engagement.render(r))

    def test_reversed_input(self):
        s = one(1)
        r = engagement.audit(s)
        s["attempts"][0]["spans"].reverse()
        self.assertEqual(engagement.audit(s), r)

    def test_inflated_claim_and_threshold(self):
        s = one()
        a = s["attempts"][0]
        a["limits"].update(min_active_ms=5001, max_wait_ms=1999, max_cosmetic_ms=999)
        a["claimed_active_ms"] = 16000
        r = engagement.audit(s)
        self.assertEqual(codes(r), {"ENGAGE_WAIT", "ENGAGE_COSMETIC", "ENGAGE_ACTIVE", "ENGAGE_CLAIM"})
        self.assertIn("11000", next(i["detail"] for i in r["issues"] if i["code"] == "ENGAGE_CLAIM"))
        self.assertTrue(all(i["attempt"] == "duel" for i in r["issues"]))

    def test_thinking_remains_distinct(self):
        s = one()
        a = s["attempts"][0]
        a["spans"].append(act("caméra", 4000, 7000, 1, 2))
        r = engagement.audit(s)
        self.assertEqual(codes(r), {"ENGAGE_OVERLAP"})
        self.assertEqual((row(r)["active_ms"], row(r)["thinking_ms"], row(r)["engaged_ms"]), (8000, 8000, 16000))
        self.assertEqual(row(r)["overlap_ms"], 3000)

    def test_fragmenting_idle_time_does_not_hide_a_stretch(self):
        s = sample()
        s["attempts"][0]["limits"]["max_stretch_ms"] = 2999
        r = engagement.audit(s)
        a, b = r["attempts"][:2]
        self.assertEqual(codes(r), {"ENGAGE_STRETCH"})
        self.assertEqual(a["padding_ms"], b["padding_ms"])
        self.assertEqual(a["longest_padding"], dict(begin_ms=15000, end_ms=18000, duration_ms=3000))
        self.assertEqual(b["longest_padding"]["duration_ms"], 1000)

    def test_parallel_tracks_and_triple_charge(self):
        s = mini([act("a", 0, 10, 0, 1), act("b", 5, 15, 2, 4), act("c", 6, 8, 3, 5)], 15)
        a = s["attempts"][0]
        a["claimed_active_ms"] = 22
        r = engagement.audit(s)
        self.assertEqual(codes(r), {"ENGAGE_OVERLAP", "ENGAGE_CLAIM"})
        self.assertEqual((row(r)["parallel_ms"], row(r)["overlap_ms"], row(r)["active_ms"]), (5, 7, 15))
        self.assertEqual(row(r)["first_overlap_ms"], 5)
        a["limits"]["max_overlap_ms"] = 7
        a["claimed_active_ms"] = 15
        self.assertEqual(engagement.audit(s)["issues"], [])

    def test_repeated_noop_and_reset(self):
        spans = [act("a", 0, 5, 1, 1), dict(id="attente", kind="wait", begin_ms=5, end_ms=7),
                 act("b", 7, 10, 1, 1), act("c", 10, 12, 1, 2), act("d", 12, 17, 2, 2),
                 act("e", 17, 25, 2, 3)]
        spans[2]["verb"] = "AFFECTER"
        r = engagement.audit(mini(spans, 25))
        self.assertEqual(codes(r), {"ENGAGE_REPEAT", "ENGAGE_UNCHANGED", "ENGAGE_WAIT"})
        a = row(r)
        self.assertEqual(a["repeats"], [{"id": "b", "previous": "a"}])
        self.assertEqual(a["unchanged"], ["a", "d"])
        self.assertEqual((a["repeat_ms"], a["unchanged_ms"], a["active_ms"]), (3, 10, 10))

    def test_gaps_and_abutting(self):
        r = engagement.audit(mini([act("b", 5, 8, 2, 3), act("a", 2, 5, 1, 2)], 10))
        self.assertEqual(codes(r), {"ENGAGE_GAP"})
        self.assertEqual(row(r)["untracked_ms"], 4)
        self.assertEqual(row(r)["timeline"][1], dict(begin_ms=2, end_ms=8, kind="active"))

    def test_sweep_against_per_millisecond_reference(self):
        rng = random.Random(463)
        for _ in range(50):
            spans = []
            for n in range(rng.randrange(1, 24)):
                start, end = sorted(rng.sample(range(51), 2))
                kind = rng.choice(("active", "wait", "cosmetic"))
                span = act(str(n), start, end, 2, 3) if kind == "active" else dict(
                    id=str(n), kind=kind, begin_ms=start, end_ms=end)
                spans.append(span)
            r = row(engagement.audit(mini(spans, 50)))
            counters = {"active": 0, "cosmetic": 0, "wait": 0, "untracked": 0, "overlap": 0, "parallel": 0}
            for ms in range(50):
                kinds = [s["kind"] for s in spans if s["begin_ms"] <= ms < s["end_ms"]]
                counters["parallel"] += int(len(kinds) > 1)
                counters["overlap"] += max(0, kinds.count("action")-1)
                mode = "active" if "action" in kinds else "cosmetic" if "cosmetic" in kinds else "wait" if kinds else "untracked"
                counters[mode] += 1
            self.assertEqual(counters, {k: r[k+"_ms"] for k in counters})

    def test_independent_lots(self):
        s = sample()
        s["attempts"][2]["limits"]["min_active_ms"] = 25001
        s["source"] = "game"
        r = engagement.audit(s)
        self.assertEqual(len(r["issues"]), 1)
        self.assertEqual(r["issues"][0]["attempt"], "liaison")
        self.assertIn("Traces du jeu", engagement.render(r))

    def test_identical_option_different_names_and_order(self):
        s = one()
        d = choice(s)
        d["options"]["Harpon"] = {k: dict(reversed(list(v.items())))
                                  for k, v in reversed(list(d["options"]["Abri flottant"].items()))}
        r = engagement.audit(s)
        self.assertEqual(codes(r), {"ENGAGE_EQUIVALENT", "ENGAGE_FEW"})
        self.assertEqual(row(r)["decisions"][0]["equivalent"], [["Abri flottant", "Harpon"]])
        self.assertEqual(row(r)["thinking_ms"], 11000)

    def test_mixed_directions_and_dominance_witness(self):
        s = one(1)
        d = choice(s)
        d["options"]["Mur du port"]["crue"]["bois dépensé"] = 3
        r = engagement.audit(s)
        self.assertEqual(codes(r), {"ENGAGE_DOMINANT", "ENGAGE_FEW"})
        result = row(r)["decisions"][0]
        self.assertEqual(result["dominant"], ["Mur du port"])
        proof, = result["evidence"]
        self.assertEqual((proof["criterion"], proof["winning_value"], proof["losing_value"]),
                         ("parcelles protégées", 4, 2))
        d["options"]["Digue basse"]["crue"]["parcelles protégées"] = 4
        d["options"]["Mur du port"]["crue"]["bois dépensé"] = 5
        result = row(engagement.audit(s))["decisions"][0]
        self.assertEqual(result["dominant"], ["Digue basse"])
        self.assertEqual(result["evidence"][0]["preference"], "min")

    def test_single_counterexample_blocks_dominance(self):
        s = one()
        d = choice(s)
        d["options"]["Harpon"]["salve"]["dégâts infligés"] = 0
        self.assertEqual(engagement.audit(s)["issues"], [])
        d["options"]["Harpon"]["repli"]["dégâts infligés"] = 0
        self.assertIn("ENGAGE_DOMINANT", codes(engagement.audit(s)))

    def test_categorical_effect_blocks_dominance(self):
        s = one(2)
        d = choice(s)
        self.assertEqual(engagement.audit(s)["issues"], [])
        d["options"]["Atelier"]["vent"]["spécialité disponible"] = "navigation"
        self.assertEqual(row(engagement.audit(s))["decisions"][0]["dominant"], ["Vigie"])

    def test_tied_best_options_and_remaining_tradeoff(self):
        s = one(1)
        d = choice(s)
        d["options"]["Butte"] = copy.deepcopy(d["options"]["Digue basse"])
        r = engagement.audit(s)
        self.assertEqual(codes(r), {"ENGAGE_EQUIVALENT"})
        self.assertEqual(row(r)["meaningful"], 1)
        d["options"]["Mur du port"]["crue"]["parcelles protégées"] = 2
        r = engagement.audit(s)
        self.assertEqual(codes(r), {"ENGAGE_EQUIVALENT", "ENGAGE_DOMINANT", "ENGAGE_FEW"})
        self.assertEqual(row(r)["decisions"][0]["dominant"], ["Digue basse", "Butte"])

    def test_incomplete_coverage_does_not_prove_a_dominant_option(self):
        s = one(1)
        d = choice(s)
        d["options"]["Mur du port"]["crue"]["parcelles protégées"] = 1
        d["coverage"] = "sample"
        r = engagement.audit(s)
        self.assertEqual(codes(r), {"ENGAGE_FEW"})
        self.assertEqual(row(r)["decisions"][0]["dominant"], [])
        self.assertEqual(row(r)["meaningful"], 0)

    def test_dominance_against_all_pairwise_outcomes(self):
        rng = random.Random(72)
        for _ in range(75):
            s = one(1)
            d = choice(s)
            d["criteria"] = {"cost": "min", "benefit": "max", "type": "same"}
            d["chosen"] = "A"
            outcomes = {key: tuple((rng.randrange(4), rng.randrange(4), rng.choice(("x", "y")))
                                   for _ in range(2)) for key in "ABCD"}
            if rng.randrange(2):
                outcomes["D"] = outcomes["B"]
            d["options"] = {key: {str(i): dict(zip(d["criteria"], point)) for i, point in enumerate(points)}
                            for key, points in outcomes.items()}
            results = set(outcomes.values())

            def dominates(a, b):
                return a != b and all(x[0] <= y[0] and x[1] >= y[1] and x[2] == y[2] for x, y in zip(a, b))

            expected = {a for a in results if not any(dominates(b, a) for b in results)}
            winners = {k for k, a in outcomes.items() if len(results) > 1
                       and all(dominates(a, b) for b in results if b != a)}
            report, = row(engagement.audit(s))["decisions"]
            self.assertEqual({outcomes[k] for k in report["frontier"]}, expected)
            self.assertEqual(set(report["dominant"]), winners)
            self.assertEqual(report["counted"], len(expected) > 1)

    def test_noop_decision_not_counted(self):
        s = one()
        a = s["attempts"][0]["spans"][2]
        a["after"] = a["before"]
        r = engagement.audit(s)
        self.assertEqual(row(r)["meaningful"], 0)
        self.assertIn("ENGAGE_UNCHANGED", codes(r))

    def test_bad_trace_metadata(self):
        for mutate in [
                lambda s, a, v: s.update(source="model"),
                lambda s, a, v: s.update(build=" "),
                lambda s, a, v: s.update(attempts=[]),
                lambda s, a, v: s["attempts"].append(dict(a, id="DUEL")),
                lambda s, a, v: a.update(spans=[]),
                lambda s, a, v: a.update(observed_ms=0),
                lambda s, a, v: a.update(claimed_active_ms=True),
                lambda s, a, v: a["limits"].update(max_repeat_ms=-1),
                lambda s, a, v: a["limits"].update(max_repetitions=0),
                lambda s, a, v: v[2].update(begin_ms=True),
                lambda s, a, v: v[2].update(end_ms=12000),
                lambda s, a, v: v[2].update(end_ms=20001),
                lambda s, a, v: v[2].update(id="pause"),
                lambda s, a, v: v[2].update(kind="wait"),
                lambda s, a, v: v[2].update(kind=[]),
                lambda s, a, v: v[2].update(before={}),
                lambda s, a, v: v[2].update(after={"mana": 1}),
                lambda s, a, v: v[2]["before"].update(mana=True),
                lambda s, a, v: v[2]["after"].update(mana="faible"),
                lambda s, a, v: v[1].update({"for": "inconnu"}),
                lambda s, a, v: v[1].update({"for": "pause"}),
                lambda s, a, v: v[1].update(end_ms=12001),
                lambda s, a, v: v[0].update(end_ms=1001),
                lambda s, a, v: v[3].update(kind="load", begin_ms=14999)]:
            s = one()
            a = s["attempts"][0]
            mutate(s, a, a["spans"])
            with self.subTest(change=mutate.__code__.co_firstlineno), self.assertRaises(ValueError):
                engagement.audit(s)

    def test_bad_counterfactual(self):
        for mutate in [
                lambda d, o: d.update(chosen="oubli"),
                lambda d, o: d.update(coverage="guess"),
                lambda d, o: d.update(open_ms=1001),
                lambda d, o: d.update(criteria={}),
                lambda d, o: d["criteria"].update(coque="minimize"),
                lambda d, o: o.pop("Harpon"),
                lambda d, o: o["Harpon"].pop("salve"),
                lambda d, o: o["Harpon"]["salve"].pop("coque"),
                lambda d, o: o["Harpon"]["salve"].update(coque=False),
                lambda d, o: o["Harpon"]["salve"].update(coque=1.5),
                lambda d, o: o.update(harpon=o["Harpon"])]:
            s = one()
            d = choice(s)
            mutate(d, d["options"])
            with self.subTest(change=mutate.__code__.co_firstlineno), self.assertRaises(ValueError):
                engagement.audit(s)

    def test_cli_and_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as folder:
            fn = Path(folder) / "trace.json"

            def run():
                return subprocess.run([sys.executable, str(SKILL / "scripts/engagement.py"), str(fn), "--json"],
                                      capture_output=True, encoding="utf-8")

            s = one()
            fn.write_text(json.dumps(s), encoding="utf-8")
            ok = run()
            self.assertEqual(ok.returncode, 0)
            self.assertEqual(json.loads(ok.stdout), engagement.audit(s))
            s["attempts"][0]["limits"]["max_wait_ms"] = 0
            fn.write_text(json.dumps(s), encoding="utf-8")
            bad = run()
            self.assertEqual(bad.returncode, 1)
            self.assertEqual(codes(json.loads(bad.stdout)), {"ENGAGE_WAIT"})
            fn.write_text('{"name":1,"name":2}', encoding="utf-8")
            malformed = run()
            self.assertEqual(malformed.returncode, 2)
            self.assertIn("répétée", malformed.stderr)


if __name__ == "__main__":
    unittest.main()

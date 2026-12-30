import copy
import heapq
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL / "scripts"))
import lockroute


def sample():
    return json.loads((SKILL / "assets" / "lockroute.json").read_text(encoding="utf-8"))


def line():
    return dict(name="Pont", grid=[".==D."], start=[0, 0], exit=[4, 0], keys={}, locks=[],
                required=[], step_ms=100, min_ms=400)


def codes(result):
    return {issue["code"] for issue in result["issues"]}


def oracle(plan):
    """Dijkstra directement sur chaque case et chaque ensemble de prises, sans compression."""
    grid, keys = plan["grid"], plan["keys"]
    required = set(plan["required"])
    costs = {}
    heap = [(0, *plan["start"], ())]
    answers = {"compliant": None, "bypass": None, "fastest": None}
    while heap:
        t, x, y, items = heapq.heappop(heap)
        state = (x, y, items)
        if state in costs:
            continue
        costs[state] = t
        if [x, y] == plan["exit"]:
            tag = "compliant" if required.issubset(items) else "bypass"
            if answers[tag] is None:
                answers[tag] = t
            if answers["fastest"] is None:
                answers["fastest"] = t
            continue
        for key, record in keys.items():
            if record["at"] == [x, y] and key not in items:
                new = tuple(sorted((*items, key)))
                heapq.heappush(heap, (t + record["use_ms"], x, y, new))
        for a, b in ((x, y+1), (x, y-1), (x+1, y), (x-1, y)):
            if not (0 <= b < len(grid) and 0 <= a < len(grid[0])) or grid[b][a] in "#F":
                continue
            if any(v["at"] == [a, b] and not set(v["needs"]).issubset(items) for v in plan["locks"]):
                continue
            heapq.heappush(heap, (t + plan["step_ms"], a, b, items))
    return answers


class LockRoute(unittest.TestCase):
    def replay(self, p, route):
        path = route["path"]
        self.assertEqual(path[0], p["start"])
        self.assertEqual(path[-1], p["exit"])
        self.assertNotIn(p["exit"], path[:-1])
        self.assertEqual(route["steps"], len(path)-1)
        self.assertEqual(route["move_ms"], route["steps"]*p["step_ms"])
        elapsed, items = 0, []
        for i, pos in enumerate(path):
            x, y = pos
            self.assertNotIn(p["grid"][y][x], "#F")
            if i:
                a, b = path[i-1]
                self.assertEqual(abs(a-x) + abs(b-y), 1)
                elapsed += p["step_ms"]
            for lock in p["locks"]:
                if lock["at"] == pos:
                    self.assertTrue(set(lock["needs"]).issubset(items))
            for event in route["actions"]:
                if event["step"] == i:
                    key = event["id"]
                    self.assertNotIn(key, items)
                    self.assertEqual(event["at"], pos)
                    self.assertEqual(pos, p["keys"][key]["at"])
                    self.assertEqual(event["begin_ms"], elapsed)
                    elapsed += p["keys"][key]["use_ms"]
                    self.assertEqual(event["end_ms"], elapsed)
                    items.append(key)
        self.assertEqual(items, route["order"])
        self.assertEqual(route["missing"], sorted(set(p["required"])-set(items)))
        self.assertEqual(route["time_ms"], elapsed)
        self.assertEqual(route["use_ms"], elapsed-route["move_ms"])

    def test_greenhouse(self):
        p = sample()
        r = lockroute.audit(p)
        self.assertTrue(r["complete"])
        self.assertEqual(r["issues"], [])
        self.assertIsNone(r["bypass"])
        self.assertEqual(r["compliant"], r["fastest"])
        self.assertEqual(r["fastest"]["order"], ["fusible", "récolte"])
        self.assertEqual(r["fastest"]["time_ms"], 13300)
        self.assertEqual(r["fastest"]["steps"], 28)
        self.replay(p, r["fastest"])
        p["keys"] = dict(reversed(list(p["keys"].items())))
        p["locks"].reverse()
        self.assertEqual(lockroute.audit(p), r)

    def test_breach_before_door(self):
        p = sample()
        p["grid"][2] = p["grid"][2][:8]+"."+p["grid"][2][9:]
        r = lockroute.audit(p)
        self.assertEqual(codes(r), {"BYPASS", "ROUTE_SHORT"})
        self.assertEqual(r["fastest"]["time_ms"], 10600)
        self.assertEqual(r["compliant"]["time_ms"], 13300)
        self.assertIn([8, 2], r["bypass"]["path"])
        self.assertEqual(r["bypass"]["missing"], ["fusible"])
        self.replay(p, r["bypass"])

    def test_incomplete_exit_and_strict_threshold(self):
        p = sample()
        p["locks"].pop()
        p["min_ms"] = 9700
        r = lockroute.audit(p)
        self.assertEqual(codes(r), {"BYPASS"})
        self.assertEqual(r["bypass"]["time_ms"], 9700)
        self.assertEqual(r["bypass"]["missing"], ["récolte"])
        p["min_ms"] += 1
        self.assertIn("ROUTE_SHORT", codes(lockroute.audit(p)))

    def test_slower_bypass_and_paid_alternative(self):
        p = line()
        p.update(grid=["..D..", "....."], required=["pass"], keys={"pass": {"at": [1, 0], "use_ms": 90}},
                 locks=[{"at": [2, 0], "needs": ["pass"]}])
        r = lockroute.audit(p)
        self.assertEqual(codes(r), {"BYPASS"})
        self.assertEqual(r["bypass"]["time_ms"], 600)
        self.assertEqual(r["fastest"]["time_ms"], 490)
        p["keys"]["pass"]["use_ms"] = 201
        r = lockroute.audit(p)
        self.assertEqual(r["fastest"]["time_ms"], 600)
        self.assertEqual(r["compliant"]["time_ms"], 601)

    def test_multiple_actions_at_start_and_overlapping_doors(self):
        p = line()
        p.update(keys={"b": dict(at=[0, 0], use_ms=0), "a": dict(at=[0, 0], use_ms=7)},
                 locks=[dict(at=[4, 0], needs=[key]) for key in ("a", "b")], required=["a"])
        r = lockroute.audit(p)
        self.assertEqual(r["issues"], [])
        route = r["fastest"]
        self.assertEqual(route["time_ms"], 407)
        self.assertEqual(route["steps"], 4)
        self.assertEqual([a["step"] for a in route["actions"]], [0, 0])
        self.replay(p, route)

    def test_exit_cannot_be_crossed_and_reentered(self):
        p = line()
        p.update(exit=[2, 0], keys={"a": dict(at=[3, 0], use_ms=0)}, required=["a"])
        r = lockroute.audit(p)
        self.assertEqual(codes(r), {"BYPASS", "ROUTE_SHORT", "REQUIRED_BLOCKED"})
        self.assertEqual(r["inaccessible_required"], ["a"])
        self.assertIsNone(r["compliant"])

    def test_persistent_door_and_key_on_door(self):
        p = line()
        p.update(keys={"b": dict(at=[3, 0], use_ms=22), "a": dict(at=[1, 0], use_ms=15)},
                 locks=[dict(at=[3, 0], needs=["a"]), dict(at=[4, 0], needs=["b"])], required=["b"])
        self.assertEqual(lockroute.audit(p)["fastest"]["time_ms"], 437)
        p["locks"][0]["needs"] = ["b"]
        r = lockroute.audit(p)
        self.assertEqual(codes(r), {"EXIT_BLOCKED"})
        self.assertEqual(r["inaccessible_required"], ["b"])
        self.assertEqual(r["blocked_locks"][0], {"at": [3, 0], "missing": ["b"]})
        self.assertIn("Verrou", lockroute.render(r))

    def test_blocked_cells_and_diagonals(self):
        p = line()
        p.update(grid=[".F", "#."], exit=[1, 1])
        r = lockroute.audit(p)
        self.assertEqual(codes(r), {"EXIT_BLOCKED"})
        self.assertIsNone(r["fastest"])

    def test_immediate_end(self):
        p = line()
        p["exit"] = p["start"]
        r = lockroute.audit(p)
        self.assertEqual(codes(r), {"ROUTE_SHORT"})
        self.assertEqual(r["fastest"]["path"], [[0, 0]])
        self.assertEqual(r["fastest"]["time_ms"], 0)

    def test_incomplete_search_is_not_a_blocked_route(self):
        p = sample()
        p["max_states"] = 1
        r = lockroute.audit(p)
        self.assertFalse(r["complete"])
        self.assertEqual(r["states"], 1)
        self.assertEqual(codes(r), {"SEARCH_LIMIT"})
        self.assertIsNone(r["inaccessible_required"])
        for cap in range(2, 20):
            p["max_states"] = cap
            r = lockroute.audit(p)
            self.assertLessEqual(r["states"], cap)
            self.assertNotIn("EXIT_BLOCKED", codes(r))

    def test_invalid_plan(self):
        for patch in (dict(name=""), dict(grid=[]), dict(grid=["..", "."]), dict(grid=[". .D."]),
                      dict(start=[True, 0]), dict(exit=[4, 1]), dict(exit=[-1, 0]), dict(unknown=True),
                      dict(keys=[]), dict(required=["a"]), dict(required=[[]]), dict(keys={"a": []}),
                      dict(keys={"a": dict(at=[4, 0], use_ms=1)}), dict(locks=[{"at": [2, 0], "needs": ["x"]}]),
                      dict(locks=[None]), dict(locks=[dict(at=[0, 0], needs=["x"])],
                           keys={"x": dict(at=[1, 0], use_ms=0)}),
                      dict(keys={"a": dict(at=[0, 0], use_ms=-2)}), dict(min_ms=False), dict(step_ms=0),
                      dict(step_ms=1.5), dict(max_states=1000001)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                lockroute.audit(dict(line(), **patch))

    def test_small_grids_against_cell_by_cell_oracle(self):
        rng = random.Random(448)
        for i in range(110):
            p = line()
            grid = ["".join(rng.choices("....=DF#", k=5)) for _ in range(4)]
            cells = [[x, y] for y, row in enumerate(grid) for x, v in enumerate(row) if v not in "#F"]
            start, end = rng.sample(cells, 2)
            keys = {k: dict(at=rng.choice([v for v in cells if v != end]), use_ms=rng.randrange(0, 5)*85)
                    for k in "abc"}
            locks = [dict(at=rng.choice([v for v in cells if v != start]), needs=rng.sample(list(keys), i%3+1))
                     for _ in range(rng.randrange(6))]
            p.update(grid=grid, start=start, exit=end, keys=keys, locks=locks, required=rng.sample(list(keys), i%4))
            original = copy.deepcopy(p)
            r = lockroute.audit(p)
            self.assertEqual(p, original)
            self.assertTrue(r["complete"])
            for kind, value in oracle(p).items():
                with self.subTest(i=i, kind=kind):
                    self.assertEqual(r[kind] and r[kind]["time_ms"], value)
                    if value is not None:
                        self.replay(p, r[kind])

    def test_large_open_room(self):
        p = line()
        positions = [[15*i+1, 0] for i in range(6)]
        keys = {str(i): dict(at=v, use_ms=5) for i, v in enumerate(positions)}
        p.update(grid=["."*300]*110, exit=[299, 109], keys=keys, required=list(keys),
                 locks=[dict(at=[299, 109], needs=list(keys))])
        r = lockroute.audit(p)
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["fastest"]["time_ms"], 40830)
        self.assertLessEqual(r["states"], 8*64)
        self.replay(p, r["fastest"])

    def test_cli(self):
        proc = subprocess.run([sys.executable, str(SKILL/"scripts"/"lockroute.py"),
                               str(SKILL/"assets"/"lockroute.json"), "--json"],
                              capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["compliant"]["time_ms"], 13300)

"""Corrections locales sur une maquette de deux salles de 9 × 9 cases."""

from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0, str(SKILL/"scripts"))
import director


def layout(locked=True):
    return dict(name="Petit canal", size=[9,9], cell_m=1,
                rooms={name:dict(pos=[i,0],label=name,purpose="test",shape="hall")
                       for i,name in enumerate(("quai","sas"))},
                links=[dict(a="quai",b="sas",needs=["roue"] if locked else [])],
                start="quai",exit="sas",goals=dict(roue=dict(room="quai",at=[1,4],use_ms=400)),
                required=["roue"],targets=dict(step_ms=500,rush_step_ms=250,min_ms=0,rush_min_ms=0))


def config():
    return dict(seeds=[1],radius=1,max_steps=100,min_finish_pct=100,max_repeat_pct=100)


def lock():
    # L'ordre des deux pièces est volontairement inversé.
    return dict(id="verrou",cost=1,lock=dict(a="sas",b="quai",key="roue"))


def move(at, room="quai"):
    return dict(id="déplacement",cost=1,move=dict(key="roue",room=room,at=at))


def boards(room="quai"):
    return dict(id="plan-"+room,cost=2,boards=[room])


def policy(*lots, budget=3):
    return dict(budget=budget,edits=list(lots))


class Director(unittest.TestCase):
    def test_least_cost_and_replay(self):
        plan = layout(False)
        bots = dict(config(),max_discovery_steps=20)
        rules = policy(dict(boards("sas"),cost=3),boards(),lock(),budget=6)
        snapshot = deepcopy((plan,bots,rules))
        r = director.optimize(plan,bots,rules)
        self.assertEqual((plan,bots,rules),snapshot)
        self.assertFalse(r["issues"])
        self.assertEqual(r["cost"],3)
        self.assertEqual({e["id"] for e in r["edits"]},{"verrou","plan-quai"})
        self.assertEqual(r["trials"][0]["edits"],["verrou"])
        self.assertIn("BOT_WANDER",r["trials"][0]["rejected"])
        self.assertFalse(r["trials"][-1]["rejected"])
        self.assertTrue(all(t["cost"]<=3 for t in r["trials"]))
        self.assertTrue(r["revised"]["rooms"]["quai"]["map_board"])
        self.assertNotIn("map_board",r["revised"]["rooms"]["sas"])
        self.assertEqual(r["revised"]["links"][0]["needs"],["roue"])
        self.assertIn("BYPASS",{i["code"] for i in r["before"]["issues"]})
        rerun = director.optimize(r["revised"],bots,rules)
        self.assertEqual(rerun["before"],r["after"])
        self.assertEqual(rerun["edits"],[])
        self.assertEqual(rerun["trials"],[])
        self.assertEqual(rerun["cost"],0)
        self.assertIn("plan-quai",director.render(r))

    def test_board_only(self):
        r = director.optimize(layout(),dict(config(),max_discovery_steps=20),policy(boards()))
        self.assertEqual(r["issues"],[])
        self.assertEqual(r["before"]["times_ms"],r["after"]["times_ms"])
        self.assertEqual(r["after"]["bots"]["success_pct"],100)
        self.assertTrue(r["revised"]["rooms"]["quai"]["map_board"])

    def test_move_from_unreachable_room(self):
        plan = layout()
        plan["goals"]["roue"]["room"] = "sas"
        r = director.optimize(plan,config(),policy(move([1,1])))
        self.assertIn("UNREACHED_ROOM",{i["code"] for i in r["before"]["issues"]})
        self.assertFalse(r["issues"])
        self.assertEqual(r["revised"]["goals"]["roue"],dict(room="quai",at=[1,1],use_ms=400))
        self.assertEqual(r["after"]["times_ms"]["fastest"],10900)
        self.assertEqual(plan["goals"]["roue"]["room"],"sas")

    def test_preserve_existing_lock(self):
        plan = layout()
        plan["goals"]["cle"] = dict(room="quai",at=[6,4],use_ms=50)
        plan["links"][0]["needs"] = ["cle"]
        r = director.optimize(plan,config(),policy(lock()))
        self.assertFalse(r["issues"])
        self.assertEqual(r["revised"]["links"][0]["needs"],["cle","roue"])
        self.assertEqual(director.apply_edits(r["revised"],[lock()]),r["revised"])

    def test_budget_and_no_op(self):
        for plan,rules in ((layout(False),policy(lock(),budget=0)),(layout(),policy(lock()))):
            plan["targets"]["min_steps"] = 20
            r = director.optimize(plan,config(),rules)
            self.assertEqual(r["trials"],[])
            self.assertEqual(r["issues"][0]["code"],"NO_REPAIR")
            self.assertIsNone(r["revised"])

    def test_invalid_moves_are_rejected(self):
        plan = layout()
        plan["targets"]["min_steps"] = 20
        for at in ([4,4],[0,2],[8,3]):
            with self.subTest(at=at):
                r = director.optimize(plan,config(),policy(move(at)))
                self.assertEqual(r["trials"][0]["rejected"],["INVALID_EDIT"])
                self.assertIsNone(r["revised"])

    def test_shortcut_rejected_even_when_it_fixes_maximum(self):
        plan = layout()
        plan["targets"]["max_ms"] = 7000
        rules = policy(move([7,4]))
        candidate = director.apply_edits(plan,rules["edits"])
        self.assertFalse(director.blockout.audit(candidate)["issues"])
        r = director.optimize(plan,config(),rules)
        self.assertIn("REGRESSION",r["trials"][0]["rejected"])
        self.assertEqual(r["issues"][0]["code"],"NO_REPAIR")
        self.assertIsNone(r["after"])

    def test_preserve_routes_props_and_enemies(self):
        scene = director.blockout.audit(layout())
        for route in ("stealth","compliant"):
            with self.subTest(route=route):
                r = director.measure(dict(scene,**{route:None}),config(),scene)
                self.assertIn("REGRESSION",{i["code"] for i in r["issues"]})
        for item in ("props","enemies"):
            with self.subTest(item=item):
                r = director.measure(scene,config(),dict(scene,**{item:[{}]}))
                self.assertIn("REGRESSION",{i["code"] for i in r["issues"]})

    def test_incomplete_search(self):
        plan = layout(False)
        scene = director.blockout.audit(plan)
        with patch.object(director.blockout,"audit",return_value=dict(scene,complete=False)):
            r = director.optimize(plan,config(),policy(lock()))
        self.assertEqual(r["issues"][0]["code"],"INCOMPLETE")
        self.assertEqual(r["trials"],[])
        self.assertIsNone(r["revised"])

    def test_inconsistent_replay_blocks_result(self):
        audit = director.blockout.audit
        def replay(plan):
            scene = audit(plan)
            if plan["rooms"]["quai"].get("map_board"):
                scene["sections"]["quai"]["map_board"] = False
            return scene
        with patch.object(director.blockout,"audit",side_effect=replay),self.assertRaises(ValueError):
            director.optimize(layout(),dict(config(),max_discovery_steps=20),policy(boards()))

    def test_policy_limits(self):
        repeated = dict(lock(),id="inverse",lock=dict(a="quai",b="sas",key="roue"))
        for rules in (policy(),policy(lock(),budget=False),policy(lock(),budget=-1),
                      policy(dict(boards(),cost=0)),policy(dict(boards(),cost=True)),
                      policy(*[dict(boards(),id=str(i)) for i in range(6)]),
                      policy(dict(boards(),boards=[])),policy(boards("inconnue")),
                      policy(dict(boards(),boards=["sas","sas"])),policy(boards(),dict(boards(),id="bis")),
                      policy(dict(boards(),id="verrou"),lock()),policy(lock(),repeated),
                      policy(move([1,1]),dict(move([3,5]),id="bis")),policy(move([1,1],"inconnue")),
                      policy(move([9,1])),policy(dict(lock(),boards=["sas"])),
                      policy(dict(lock(),lock=dict(a="sas",b="quai",key="inconnue")))):
            with self.subTest(rules=rules),self.assertRaises(ValueError):
                director.validate(layout(),rules)


class DirectorFiles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.target = self.root/"maquette.json"
        self.backup = self.root/"maquette.json.bak"
        self.plan = self.root/"direction.json"
        self.output = self.root/"copie.json"
        self.original = json.dumps(layout(False),indent=4).encode("utf-8-sig")
        self.target.write_bytes(self.original)
        (self.root/"bots.json").write_text(json.dumps(config()),encoding="utf-8")
        self.setup_plan()

    def setup_plan(self, budget=1, source="maquette.json"):
        request = dict(layout=source,bots="bots.json",policy=policy(lock(),budget=budget))
        self.plan.write_text(json.dumps(request),encoding="utf-8")

    def test_preview_copy_and_exclusive_output(self):
        preview = director.solve(self.plan)
        self.assertFalse(preview["issues"])
        self.assertEqual(self.target.read_bytes(),self.original)
        self.assertEqual(director.solve(self.plan,output=self.output),preview)
        self.assertEqual(json.loads(self.output.read_text(encoding="utf-8")),preview["revised"])
        for path in (self.output,self.target):
            with self.subTest(path=path),self.assertRaises(FileExistsError):
                director.solve(self.plan,output=path)
        self.assertEqual(self.target.read_bytes(),self.original)
        self.assertFalse(self.backup.exists())

    def test_apply_and_reapply(self):
        r = director.solve(self.plan,write=True)
        self.assertEqual(r["backup"],self.backup.name)
        self.assertEqual(self.backup.read_bytes(),self.original)
        self.assertEqual(json.loads(self.target.read_text(encoding="utf-8")),r["revised"])
        fixed = self.target.read_bytes()
        again = director.solve(self.plan,write=True)
        self.assertEqual(again["edits"],[])
        self.assertNotIn("backup",again)
        self.assertEqual(self.target.read_bytes(),fixed)
        self.assertEqual(self.backup.read_bytes(),self.original)

    def test_failed_search_never_writes(self):
        self.setup_plan(budget=0)
        for opts in (dict(write=True),dict(output=self.output)):
            r = director.solve(self.plan,**opts)
            self.assertEqual(r["issues"][0]["code"],"NO_REPAIR")
            self.assertEqual(self.target.read_bytes(),self.original)
            self.assertFalse(self.output.exists() or self.backup.exists())

    def test_existing_backup_protected(self):
        self.backup.write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            director.solve(self.plan,write=True)
        self.assertEqual(self.backup.read_bytes(),b"original")
        self.assertEqual(self.target.read_bytes(),self.original)

    def test_source_modified_during_search(self):
        optimize = director.optimize
        def concurrent_edit(*args):
            result = optimize(*args)
            self.target.write_bytes(self.original+b"\n")
            return result
        with patch.object(director,"optimize",side_effect=concurrent_edit),self.assertRaises(ValueError):
            director.solve(self.plan,write=True)
        self.assertEqual(self.target.read_bytes(),self.original+b"\n")
        self.assertFalse(self.backup.exists())

    def test_failed_replace_leaves_no_temporary_file(self):
        original_files = set(self.root.iterdir())
        with patch.object(director.os,"replace",side_effect=PermissionError),self.assertRaises(PermissionError):
            director.solve(self.plan,write=True)
        self.assertEqual(self.target.read_bytes(),self.original)
        self.assertFalse(set(self.root.iterdir())-original_files-{self.backup})

    def test_partial_backup_removed(self):
        real_open = Path.open
        def fail_on_write(path,*args,**kwargs):
            out = real_open(path,*args,**kwargs)
            return BrokenWriter(out) if path == self.backup else out
        with patch.object(Path,"open",fail_on_write),self.assertRaises(OSError):
            director.replace(self.target,self.original,layout())
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.target.read_bytes(),self.original)

    def test_partial_temporary_file_removed(self):
        partial = self.root/"temp"
        def full_disk(**kwargs):
            return BrokenWriter(partial.open("xb"))
        with patch.object(director.tempfile,"NamedTemporaryFile",side_effect=full_disk):
            with self.assertRaises(OSError):
                director.replace(self.target,self.original,layout())
        self.assertFalse(partial.exists())
        self.assertEqual(self.target.read_bytes(),self.original)

    def test_only_direct_sibling(self):
        zone = self.root/"zone"
        zone.mkdir()
        (zone/self.target.name).write_bytes(self.original)
        for path in ("zone/maquette.json","zone/../maquette.json",str(self.target)):
            self.setup_plan(source=path)
            with self.subTest(path=path),self.assertRaises(ValueError):
                director.solve(self.plan,write=True)
        self.assertEqual(self.target.read_bytes(),self.original)
        self.assertEqual((zone/self.target.name).read_bytes(),self.original)


class BrokenWriter:
    def __init__(self,out):
        self.out = out
        self.name = out.name

    def __enter__(self):
        return self

    def write(self,data):
        self.out.write(data[:4])
        raise OSError("Disque plein")

    def __exit__(self,*args):
        self.out.close()

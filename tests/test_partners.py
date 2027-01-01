import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0,str(SKILL/"scripts"))
import partners


def transmit():
    rooms = ["digue","atelier","grue","vannes","bac"]
    steps = []
    for i,scene in enumerate(rooms[1:]):
        facts = ["sous_tension","treuil_en_marche","sas_libre"][:i+1]+["ami"]
        steps.append(dict(de=rooms[i],action=str(i),geste="Action "+scene,scene=scene,faits=facts,autres=[]))
    return dict(titre="Le bac",etapes=steps,outils={"level-design-master":dict(
        guide_verifie="exemple",statut="à vérifier",demande=dict(trajet="Le bac",salles=rooms))})


class Partners(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.req = partners.read(SKILL/"assets/partners.json")
        self.d = partners.read(SKILL/"assets/blockout.json")

    def get(self,t=None):
        return partners.prepare(self.root,self.req,self.d,t)

    def put(self,path,text):
        p = self.root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(text,encoding="utf-8")

    def test_contract(self):
        r = self.get()
        self.assertFalse(r["issues"])
        self.assertEqual(len(r["partners"]),7)
        self.assertEqual(set(r["contract"]),{"acquis","passages"})
        self.assertEqual(r["witness"][-1]["room"],"bac")
        self.assertEqual(r["partners"]["img2threejs"]["status"],"needs_image")
        self.assertFalse(r["partners"]["earth-centralisations"]["selected"])
        self.assertTrue(all(set(p)=={"nom","salle","avec","sans","obligatoire"}
                            for p in r["contract"]["passages"]))

    def test_paths(self):
        r = self.get(transmit())
        self.assertFalse(r["issues"])
        self.assertEqual(r["unmapped_facts"],["ami"])
        self.assertEqual([x["room"] for x in r["steps"][0]["path"]],
                         ["digue","cabine","tri","atelier","atelier"])
        self.assertEqual(r["contract"]["passages"][1]["sans"],["Treuil","Vanne"])

    def test_remapping(self):
        t = transmit()
        t["etapes"][0]["scene"] = t["etapes"][1]["de"] = "cour"
        t["outils"]["level-design-master"]["demande"]["salles"][1]="cour"
        self.assertIn("STORY_ROOM",str(self.get(t)["issues"]))
        self.req["story"]["scene_rooms"]={"cour":"atelier"}
        self.assertFalse(self.get(t)["issues"])

    def test_conditions(self):
        t = transmit()
        t["etapes"][1]["faits"]=["ami"]
        t["etapes"][2]["de"]="mauvais"
        codes={i["code"] for i in self.get(t)["issues"]}
        self.assertTrue({"STORY_CHAIN","STORY_RESET","STORY_BLOCKED"}<=codes)

    def test_bad_exit(self):
        self.d["links"][0]["needs"]=["Courant"]
        self.assertIn("STORY_EXIT",str(self.get()["issues"]))

    def test_optional_promised(self):
        t = transmit()
        s = t["etapes"]
        s.insert(1,dict(s[0],de="atelier",scene="estacade",action="accès"))
        s[2]["de"]="estacade"
        t["outils"]["level-design-master"]["demande"]["salles"].insert(2,"estacade")
        self.req["story"]["required_scenes"]=["estacade"]
        self.d["links"].append(dict(a="bureau",b="grue"))
        r=self.get(t)
        self.assertIn("STORY_BYPASS",str(r["issues"]))
        self.assertTrue(r["bypasses"])

    def test_pointer_and_conflict(self):
        sha="a"*40
        self.put(".agents/skills/quest-story-makers/SKILL.md","revision: "+sha)
        self.put(".claude/skills/quest-story-makers/SKILL.md","https://github.com/x/y/blob/"+sha+"/SKILL.md")
        self.put(".ai-tools/gamefactory-3a/source.json",json.dumps(dict(commit=sha)))
        r = self.get()
        self.assertEqual(r["partners"]["gamefactory-3a"]["revision"],sha)
        q = r["partners"]["quest-story-makers"]
        self.assertEqual(len(q["pointers"]),2)
        self.assertEqual(q["revision"],sha)
        self.req["revisions"]={"quest-story-makers":"b"*40}
        self.assertIn("REVISION_CONFLICT",str(self.get()["issues"]))

    def test_context(self):
        self.req.update(engine="Autre",geography=dict(zone="Estuaire",echelle="1/1",usage="Carte"),
                        reference=dict(source="Plan",preserver="Cotes",libre="Usure"))
        self.put(".agents/skills/generate2dmap/SKILL.md","exemple")
        self.put(".claude/skills/generate2dsprite/SKILL.md","exemple")
        d=self.get()["partners"]
        self.assertEqual(d["img2threejs"]["status"],"inactive")
        self.assertEqual(d["sprite-forge"]["pointers"],[".claude/skills/generate2dsprite/SKILL.md"])
        self.assertTrue(d["earth-centralisations"]["selected"] and d["fidelity-followers"]["selected"])

    def test_safe(self):
        self.put(".agents/skills/quest-story-makers/SKILL.md","private text "*23000)
        self.put(".ai-tools/gamefactory-3a/source.json","[1]")
        r=self.get()
        self.assertEqual([e["code"] for e in r["issues"]],["POINTER_UNREADABLE"]*2)
        self.assertNotIn("private text",str(r))
        self.req["sprites"]["type"]="../../anything"
        with self.assertRaises(ValueError):
            self.get()

    def test_cli(self):
        output=self.root/"contrat.json"
        args=[sys.executable,str(SKILL/"scripts/partners.py"),str(SKILL/"assets/partners.json"),
              str(SKILL/"assets/blockout.json"),"--root",str(self.root),"--contract",str(output)]
        p=subprocess.run(args,capture_output=True,check=True)
        self.assertEqual(json.loads(p.stdout)["contract"],partners.read(output))
        self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)

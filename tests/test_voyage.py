"""Témoin nautique, choix accessibles et rejeu du moteur JS distribué avec le skill."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
sys.path.insert(0,str(SKILL / "scripts"))
import logbook
import sessions
import voyage

MANIFEST = SKILL / "assets" / "voyage.json"
EXTENSION = SKILL / "assets" / "traversee.json"
NODE = shutil.which("node")


def tiny():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["stations"] = {k:data["stations"][k] for k in ("veille","bac")}
    stages = [dict(id=k,action=k,zone="quai",effect="fait "+k,kind="navigation",
                   distance=60,active_s=30,pressure=1) for k in data["stations"]]
    target = dict(minutes=2,tolerance_s=0,min_fast_s=55,min_kinds=1,max_hot=1)
    return data,dict(name="Port",unit="m",speed=2,fast_speed=4,targets=[target],stages=stages,rewards=[])


class Navigation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = voyage.assemble(MANIFEST)
        cls.course = cls.report["course"]

    def test_all_witnesses_at_maximum_speed(self):
        m = self.course
        self.assertEqual(self.report["status"],"within_model")
        self.assertEqual(len(m["water"]),20)
        self.assertEqual(sum(map(len,m["water"].values())),31)
        kinds = set()
        for key,options in m["water"].items():
            for variant,t in options.items():
                with self.subTest(station=key,variant=variant):
                    self.assertIsNone(t["blocked_m"])
                    rows,path = t["rows"],t["path"]
                    self.assertEqual((rows[0]["s"],path[0],rows[-1]["s"]),(0,0,t["length"]))
                    self.assertEqual(len(path),len(rows))
                    for i,(r,x) in enumerate(zip(rows,path)):
                        kinds.add(r["kind"])
                        self.assertAlmostEqual(r["s"],i*t["length"]/(len(rows)-1))
                        self.assertLessEqual(abs(x-r["x"])+m["radius"],r["w"]+1e-8)
                        self.assertTrue(any(a+m["radius"]-1e-8<=x<=b-m["radius"]+1e-8
                                            for a,b in r["passages"]))
                        if i:
                            seconds = (r["s"]-rows[i-1]["s"])/m["fast"]
                            self.assertLessEqual(abs(x-path[i-1]),seconds*m["lateral"]+1e-8)
        self.assertEqual(kinds,{"water","goal","gate","wreck","aid"})

    def test_branches_and_exact_limits(self):
        rows = [dict(s=0,x=0,passages=[(-5,5)]),
                dict(s=1,x=0,passages=[(-4,-2),(2,4)]),
                dict(s=2,x=4,passages=[(3.5,4.5)])]
        self.assertEqual(voyage.witness(rows,1,2.5,.5),([0,2.5,4],None))
        self.assertEqual(voyage.witness(rows,1,2.49,.5),(None,1))
        self.assertEqual(voyage.witness(rows,1,3,.51),(None,2))
        # La fusion des deux côtés d'une épave ne doit pas créer un passage au milieu.
        rows[2] = dict(s=1.4,x=0,passages=[(-.5,.5)])
        self.assertEqual(voyage.witness(rows,1,2.5,.5),(None,1.4))
        self.assertEqual(voyage.merge([(2,4),(-4,-2),(-2,-1),(3,7),(9,8)]),[[-4,-1],[2,7]])

    def test_durations_decouple_interactions_and_piloting(self):
        m = self.course
        self.assertEqual([f["minutes"] for f in m["formats"]],[20,45,60,90])
        for f in m["formats"]:
            water = m["water"]
            self.assertEqual(f["distance"],sum(water[k]["main"]["length"] for k in f["ids"]))
            self.assertEqual(f["active_s"],f["minutes"]*60)
            self.assertEqual([k for k,v in f["schedule"] if not v.startswith("side:")],f["ids"])
            distance = sum(water[k][v]["length"] for k,v in f["schedule"])
            self.assertEqual(f["fastest_m"],distance)
            self.assertAlmostEqual(f["pilot_s"],distance/m["fast"])
            self.assertAlmostEqual(f["gap_s"],max(0,f["min_fast_s"]-f["pilot_s"]))
            self.assertIn(f"{f['minutes']} min",voyage.render(self.report))
        d,mission = tiny()
        f = voyage.compile_course(d,mission)["course"]["formats"][0]
        self.assertEqual((f["active_s"],f["fast_s"],f["pilot_s"],f["gap_s"]),(120,60,30,25))

    def test_stable_content_and_version(self):
        d,mission = tiny()
        saved = deepcopy((d,mission))
        baseline = voyage.compile_course(d,mission)["course"]
        self.assertEqual((d,mission),saved)
        d["stations"] = dict(reversed(list(d["stations"].items())))
        self.assertEqual(voyage.compile_course(d,mission)["course"],baseline)
        d["stations"]["bac"]["seed"] += 1
        updated = voyage.compile_course(d,mission)["course"]
        self.assertNotEqual(updated["version"],baseline["version"])
        self.assertEqual(updated["water"]["veille"],baseline["water"]["veille"])
        self.assertNotEqual(updated["water"]["bac"],baseline["water"]["bac"])

    def test_infeasible_geometry_or_mission(self):
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        mission = json.loads((MANIFEST.parent/data["mission"]).read_text(encoding="utf-8"))
        data["lateral_mps"] = .5
        r = voyage.compile_course(data,mission)
        self.assertEqual(r["status"],"review")
        self.assertEqual({i["code"] for i in r["issues"]},{"CHANNEL_BLOCKED"})
        failed = [t for opts in r["course"]["water"].values() for t in opts.values() if t["path"] is None]
        self.assertEqual(len(r["issues"]),len(failed))
        self.assertTrue(all(0<t["blocked_m"]<=t["length"] for t in failed))
        with self.assertRaises(ValueError):
            voyage.page(r)
        data,mission = tiny()
        mission["targets"][0]["minutes"] = 3
        r = voyage.compile_course(data,mission)
        self.assertEqual(r["issues"][0]["code"],"NO_MISSION")
        self.assertNotIn("course",r)

    def test_invalid_inputs(self):
        for where,change in (
            ((0,),dict(lateral_mps=.49)), ((0,),dict(lateral_mps=41)), ((0,),dict(hull_m=5.1)),
            ((0,),dict(hull_m=True)), ((0,),dict(stations={})), ((0,),dict(other="x")),
            ((1,),dict(unit="km")), ((1,),dict(speed=.4)), ((1,),dict(fast_speed=41)),
            ((0,"stations","bac"),dict(seed=-1)), ((0,"stations","bac"),dict(theme="inconnu")),
            ((0,"stations","bac"),dict(game="inconnu")), ((0,"stations","bac"),dict(task=" ")),
        ):
            args = node = tiny()
            for k in where:
                node = node[k]
            node.update(change)
            with self.subTest(where=where,change=change), self.assertRaises(ValueError):
                voyage.compile_course(*args)
        for key in ("__proto__","constructor","prototype"):
            d,mission = tiny()
            mission["stages"][1]["id"] = key
            d["stations"][key] = d["stations"].pop("bac")
            with self.assertRaises(ValueError):
                voyage.compile_course(d,mission)
        for distance in (39.99,6000.1,float("inf")):
            with self.assertRaises(ValueError):
                voyage.generate(dict(seed=42),dict(distance=distance),"main",5,2,1)

    def test_cli_json_and_bad_manifest(self):
        def run(name):
            return subprocess.run([sys.executable,"scripts/voyage.py","assets/"+name,"--json"],
                                  capture_output=True,encoding="utf-8",cwd=SKILL,timeout=30)
        proc = run("voyage.json")
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(json.loads(proc.stdout),json.loads(json.dumps(self.report)))
        self.assertEqual(run("expedition.json").returncode,2)

    def test_operation_lengths_and_geometry(self):
        extension = json.loads(EXTENSION.read_text(encoding="utf-8"))
        report = voyage.assemble(EXTENSION)
        self.assertFalse(report["issues"])
        m = report["course"]
        self.assertNotEqual(m["version"],self.course["version"])
        self.assertEqual(m["build"],extension["build"])
        self.assertEqual(sum(map(len,m["water"].values())),31)
        modes = set()
        for key,options in m["water"].items():
            spec = extension["operations"][key]
            self.assertEqual(options.keys(),self.course["water"][key].keys())
            modes.add(spec["mode"])
            for variant,t in options.items():
                with self.subTest(key=key,variant=variant):
                    base = self.course["water"][key][variant]
                    if variant.startswith("side:"):
                        self.assertEqual(t,base)
                        continue
                    self.assertEqual(t["operation"],spec)
                    self.assertEqual(t["initial_m"],base["length"])
                    self.assertEqual(t["length"],t["initial_m"]+spec["meters"])
                    self.assertEqual(t["planned_s"],0)
                    self.assertTrue(any(row["mode"] for row in t["rows"][1:-1]))
                    signals = []
                    for i,(r,x) in enumerate(zip(t["rows"],t["path"])):
                        mode = spec["mode"] if r["s"]>t["initial_m"] else None
                        self.assertEqual(r["mode"],mode)
                        if mode=="radio" and r["kind"]=="goal":
                            signals.append(r["radio"])
                            self.assertEqual(r["radio"],(i//3+m["stations"][key]["seed"])%2)
                        else:
                            self.assertIsNone(r["radio"])
                        if mode=="slalom" and r["kind"] not in ("goal","water"):
                            self.assertEqual((r["kind"],r["pos"]-r["x"]),("gate",8 if i%2 else -8))
                        if mode=="escorte":
                            lo,hi = x-m["radius"],x+4+m["radius"]
                            self.assertGreaterEqual(lo,r["x"]-r["w"]-1e-8)
                            self.assertLessEqual(hi,r["x"]+r["w"]+1e-8)
                            a,b = r["pos"]-r["half"],r["pos"]+r["half"]
                            if r["kind"] in ("goal","gate"):
                                self.assertTrue(a-1e-8<=lo and hi<=b+1e-8)
                            if r["kind"]=="wreck":
                                self.assertTrue(hi<=a+1e-8 or lo>=b-1e-8)
                    if spec["mode"]=="radio":
                        self.assertEqual(set(signals),{0,1})
        self.assertEqual(modes,{"radio","sonar","slalom","escorte"})
        for base,f in zip(self.course["formats"],m["formats"]):
            extra = sum(extension["operations"][k]["meters"] for k in f["ids"])
            self.assertEqual(f["distance"],base["distance"]+extra)
            self.assertEqual(f["fastest_m"],base["fastest_m"]+extra)
            self.assertEqual(f["gap_s"],0)

    def test_invalid_operation(self):
        data,mission = tiny()
        op = dict(mode="sonar",meters=300,brief="Repérer le phare")
        for changes in (dict(meters=99),dict(meters=3001),dict(meters=True),dict(mode="absent"),
                        dict(brief=" "),dict(negative=True)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                voyage.compile_course(data,mission,dict(veille=op,bac=dict(op,**changes)))
        with self.assertRaises(ValueError):
            voyage.compile_course(data,mission,dict(veille=op))

    def test_self_contained_page_preserves_special_labels(self):
        data,mission = tiny()
        title = 'Île </script><script>alert(1)</script> & "balise" \u2028'
        data["stations"]["veille"]["title"] = title
        markup = voyage.page(voyage.compile_course(data,mission))
        for token in ("__ART__","__ENGINE__","__COURSE__","<script>alert(1)</script>"):
            self.assertNotIn(token,markup)
        payload = markup.split('id="course">',1)[1].split('</script>',1)[0]
        self.assertEqual(json.loads(payload)["stations"]["veille"]["title"],title)
        self.assertIn((SKILL/"scripts"/"voyage_engine.js").read_text(encoding="utf-8"),markup)


@unittest.skipUnless(NODE,"Node.js nécessaire pour exécuter le moteur de navigation")
class Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = voyage.assemble(MANIFEST)["course"]
        cls.full = voyage.assemble(EXTENSION)["course"]
        cls.engine = (SKILL/"scripts"/"voyage_engine.js").read_text(encoding="utf-8")

    def verify(self,script,course=None):
        prelude = """
const assert = require('node:assert/strict');
const m = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const close = (a,b) => assert(Math.abs(a-b) < 1e-6, a+' != '+b);
"""
        result = subprocess.run([NODE,"-e",self.engine+prelude+script],input=json.dumps(course or self.m),
                                capture_output=True,encoding="utf-8",timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        return result.stdout

    def test_run_every_track_and_recover_after_steering_errors(self):
        self.verify("""
let errors=0;
for(const options of Object.values(m.water)) for(const t of Object.values(options)){
  const goals=t.rows.filter(row=>row.kind==='goal').length;
  for(const fast of [true,false]){
    const p=Sea.run(t,m,fast);
    close(p.seconds,t.length/(fast?m.fast:m.speed));
    assert.deepEqual([p.done,p.impacts,p.contacts,p.resets],[true,0,goals,0]);
    const q=Sea.start(4);
    for(let i=0;!q.done&&i<100000;i++){
      const before={...q},dt=[1/30,1/60,.048][i%3];
      Sea.advance(t,q,dt,t.path[q.i+1],fast,m);
      assert(Math.abs(before.x-q.x)<=m.lateral*(q.seconds-before.seconds)+1e-6);
      if(q.i!==before.i) close(q.x,t.path[q.i]);
      const bank=Sea.section(t,q.s);
      assert(Math.abs(q.x-bank.x)+m.radius<=bank.w+1e-6);
    }
    assert(q.done && !q.impacts && !q.resets);
    close(q.seconds,p.seconds);
  }
  // Manquer la première cible, puis reprendre la conduite sur le tracé témoin.
  const p=Sea.start(4);
  for(let i=0;!p.done&&i<100000;i++){
    const aim=!p.resets?(t.rows[1].pos>=t.rows[1].x?-100:100):t.path[p.i+1];
    Sea.advance(t,p,1/30,aim,true,m);
  }
  assert(p.done && p.resets>=1 && p.contacts===goals);
  assert(p.seconds>t.length/m.fast);
  errors++;
}
assert.equal(errors,31);
""")

    def test_all_extended_tracks_and_wrong_radio_then_recovery(self):
        self.verify("""
let tracks=0,misses=0;
for(const [k,options] of Object.entries(m.water))for(const [variant,t] of Object.entries(options)){
  const signals=t.rows.filter(r=>r.radio!=null);
  for(const fast of [true,false]){
    const p=Sea.run(t,m,fast);
    close(p.seconds,t.length/(fast?m.fast:m.speed));
    close(p.replay,0);
    if(signals.length)assert.equal(p.radio,signals.at(-1).radio);
  }
  assert(Sea.solved(Sea.solve(Sea.job(m,k,variant))));
  tracks++;
  if(!signals.length)continue;
  // Rater chaque bande une fois à vitesse maximale, puis reprendre à vitesse normale.
  const p=Sea.start(4),wrong=new Set();
  for(let i=0;!p.done&&i<100000;i++){
    const index=p.i+1,row=t.rows[index],retry=wrong.has(index),before={...p};
    if(row.radio!=null)p.radio=retry?row.radio:1-row.radio;
    const message=Sea.advance(t,p,1/30,t.path[index],!retry,m);
    if(p.resets>before.resets){
      assert(!retry && row.radio!=null && message.includes('fréquence'));
      assert.equal(p.contacts,before.contacts);
      close(p.record,row.s);close(p.s,row.s-13);
      close(p.replay,wrong.size*13/m.speed);
      wrong.add(index);
    }
    if(retry && p.i===index){
      assert.equal(p.contacts,before.contacts+1);
      close(p.replay,wrong.size*13/m.speed);
    }
  }
  assert(p.done && !p.impacts);
  assert.equal(p.resets,signals.length);
  close(p.seconds-p.replay,t.length/m.fast);
  misses+=p.resets;
}
assert.equal(tracks,31);
assert.equal(misses,27);
""",self.full)

    def test_escort_both_hulls_inside_when_steering_hard_right(self):
        self.verify("""
let count=0;
for(const options of Object.values(m.water))for(const t of Object.values(options)){
  if(t.operation?.mode!=='escorte')continue;
  const p=Sea.start(4),retried=new Set();
  let endStop=false;
  for(let i=0;!p.done&&i<100000;i++){
    const index=p.i+1,prev=p.resets;
    const maxRight=p.s>=t.initial_m && !retried.has(index);
    Sea.advance(t,p,1/30,maxRight?1000:t.path[index],true,m);
    if(p.resets>prev)retried.add(index);
    if(p.s<t.initial_m)continue;
    const bank=Sea.section(t,p.s);
    assert(p.x-m.radius>=bank.x-bank.w-1e-6);
    assert(p.x+4+m.radius<=bank.x+bank.w+1e-6);
    if(index===t.rows.length-1 && Math.abs(p.x+4+m.radius-bank.x-bank.w)<1e-6)endStop=true;
  }
  assert(p.done && endStop);
  count++;
}
assert.equal(count,8);
""",self.full)

    def test_extended_robot_export_meets_all_time_floors(self):
        payload = self.verify("""
const attempts=[];
for(const f of m.formats)for(const quick of [false,true]){
  const log=Sea.auto(m,f,quick),profile=quick?'direct':'discovery';
  attempts.push({id:profile+f.minutes,minutes:f.minutes,source:'bot',profile,outcome:'completed',log});
}
process.stdout.write(JSON.stringify({name:m.name,build:m.build,version:m.version,attempts}));
""",self.full)
        journal = json.loads(payload)
        r = logbook.audit(self.full,journal)
        self.assertEqual(r["issues"],[])
        self.assertEqual((len(r["attempts"]),len(r["sessions"]),len(r["groups"])),(8,8,8))
        self.assertEqual(r["new_player_discoveries"],0)
        for group,attempt,batch in zip(r["groups"],r["attempts"],r["sessions"]):
            self.assertEqual(attempt["replay_ms"],0)
            self.assertGreaterEqual(attempt["active_ms"],group["min_fast_ms"])
            if group["profile"]=="discovery":
                self.assertGreaterEqual(attempt["main_ms"],group["min_main_ms"])
            self.assertEqual(batch["source"],"synthetic")
            self.assertEqual(sessions.audit(batch)["issues"],[])
        for attempt in journal["attempts"]:
            for row in attempt["log"]:
                row.pop("replay_ms",None)
        self.assertEqual(r,logbook.audit(self.full,journal))

    def test_recorded_retry_and_legacy_estimate(self):
        payload = self.verify("""
const t=m.water.veille.main,p=Sea.start(4);
for(let i=0;!p.done&&i<100000;i++){
  const row=t.rows[p.i+1];
  if(row.radio!=null)p.radio=p.resets?row.radio:1-row.radio;
  Sea.advance(t,p,1/30,t.path[p.i+1],p.s<p.record,m);
}
assert(p.done && p.resets===1 && !p.impacts);
close(p.replay,13/m.fast);
close(p.seconds-p.replay,t.length/m.speed);
process.stdout.write(JSON.stringify({id:'veille',variant:'main',move_ms:Math.round(1000*p.seconds),
  replay_ms:Math.round(1000*p.replay),work_ms:1000,other_ms:0,turns:2,contacts:p.contacts,
  impacts:p.impacts,resets:p.resets,hints:0,hull:p.hull}));
""",self.full)
        row = json.loads(payload)
        fmt = self.full["formats"][0]
        attempt = dict(id="reprise",minutes=fmt["minutes"],source="author",profile="discovery",
                       outcome="abandoned",log=[row])
        exact,packet = logbook.measure(self.full,fmt,attempt)
        self.assertEqual(exact["replay_ms"],2600)
        self.assertFalse(exact["sectors"][0]["replay_estimated"])
        self.assertEqual(exact["main_ms"],row["move_ms"]-2600+row["work_ms"])
        self.assertEqual(packet["spans"][-1]["mode"],"replay")
        del row["replay_ms"]
        legacy,_ = logbook.measure(self.full,fmt,attempt)
        self.assertTrue(legacy["sectors"][0]["replay_estimated"])
        self.assertEqual(legacy["replay_ms"],round(13000/self.full["speed"]))
        self.assertLessEqual(legacy["main_ms"],exact["main_ms"])
        self.assertEqual(legacy["elapsed_ms"],exact["elapsed_ms"])

    def test_damage_resets_repair_and_terminal_state(self):
        self.verify("""
const model={radius:1,lateral:5,fast:5,speed:2},water=[[-10,10]];
const row=(s,kind,passages=water)=>({s,kind,passages,x:0,w:10,pos:4,half:2});
const track={length:80,path:[0,0,0,4,4],rows:[row(0,'water'),row(20,'goal',[[-3,3]]),
  row(40,'gate',[[-3,3]]),row(60,'wreck',[[-10,-2],[2,10]]),row(80,'aid')]};
const p=Sea.start(2),go=(aim,dt=4)=>Sea.advance(track,p,dt,aim,true,model);
go(10,0);go(10,-2);assert.deepEqual(p,Sea.start(2));
go(10);assert.deepEqual([p.i,p.s,p.resets,p.contacts,p.hull],[0,7,1,0,2]);
close(p.replay,0);
go(0,2.6);assert.deepEqual([p.i,p.contacts,p.hull],[1,1,2]);
close(p.replay,2.6);
go(10);assert.deepEqual([p.i,p.impacts,p.hull],[2,1,1]);
go(0);assert.deepEqual([p.i,p.s,p.x,p.hull,p.resets,p.impacts],[2,40,0,3,2,2]);
go(4);go(4);
close(p.replay,2.6+4);
close(p.seconds-p.replay,track.length/model.fast);
assert.deepEqual([p.done,p.s,p.boxes,p.hull,p.contacts],[true,80,1,4,1]);
const final={...p};go(-4);assert.deepEqual(p,final);
""")

    def test_all_legal_schedules_and_automatic_routes(self):
        script = """
const coverage=new Set(),counts=[];
for(const f of m.formats){
  let minimum=Infinity,count=0;
  function walk(log,index,meters){
    const choices=Sea.options(m,f,log),k=f.ids[index],prev=f.ids[index-1],wanted=[];
    const earned=id=>log.some(x=>x.variant==='side:'+id);
    if(k){
      for(const b of f.rewards){
        if(b.at===prev && !earned(b.id))wanted.push([prev,'side:'+b.id]);
        if(b.target===k && earned(b.id))wanted.push([k,'unlock']);
      }
      wanted.push([k,'main']);
      if(m.stages[k].escape)wanted.push([k,'escape']);
    }
    assert.deepEqual([...choices].sort(),wanted.sort());
    if(!k){count++;minimum=Math.min(minimum,meters);return}
    for(const [id,variant] of choices){
      coverage.add(id+'/'+variant);
      walk([...log,{id,variant}],index+(variant.startsWith('side:')?0:1),
           meters+m.water[id][variant].length);
    }
  }
  walk([],0,0);
  counts.push(count);
  assert.equal(minimum,f.fastest_m);
  for(const quick of [false,true]){
    const log=Sea.auto(m,f,quick),expected=quick?f.schedule:f.ids.map(id=>[id,'main']);
    assert.deepEqual(log.map(r=>[r.id,r.variant]),expected);
    assert.deepEqual(Sea.options(m,f,log),[]);
    for(const r of log){
      const t=m.water[r.id][r.variant];
      assert.equal(r.move_ms,Math.round(t.length/(quick?m.fast:m.speed)*1000));
      assert.equal(r.contacts,t.rows.filter(s=>s.kind==='goal').length);
      assert(r.turns>0 && !r.impacts && !r.resets);
    }
  }
}
assert.deepEqual(counts,[60,480,960,960]);
for(const [k,opts] of Object.entries(m.water)){
  for(const v of Object.keys(opts))assert(coverage.has(k+'/'+v));
}
"""
        for course in (self.m,self.full):
            with self.subTest(build=course["build"]):
                self.verify(script,course)

    def test_all_jobs_and_perturbed_puzzles(self):
        self.verify("""
function check(q){
  assert(Sea.solved(q));
  if(q.type==='charge'){
    assert.equal(new Set(q.a).size,8);
    assert.equal(q.a.filter((_,i)=>q.on[i]).reduce((a,b)=>a+b,0),q.target);
  }else if(q.type==='radio'){
    assert.deepEqual(q.a,Array(9).fill(0));
  }else if(q.type==='reseau'){
    assert(q.a[0]&8 && q.a[15]&2);
    const reached=new Set([0]);
    for(const i of reached){
      for(const [dx,dy,out,back] of [[1,0,2,8],[0,1,4,1],[-1,0,8,2],[0,-1,1,4]]){
        const x=i%4+dx,y=Math.floor(i/4)+dy,j=x+4*y;
        if(x>=0&&y>=0&&x<4&&y<4&&q.a[i]&out&&q.a[j]&back)reached.add(j);
      }
    }
    assert(reached.has(15));
  }else assert.equal(q.hits,q.need);
}
for(const [k,options] of Object.entries(m.water))for(const [v,t] of Object.entries(options)){
  const q=Sea.job(m,k,v);
  assert.equal(q.type,v.startsWith('side:')?'treuil':m.stations[k].game);
  assert.equal(q.pressure,t.pressure);
  assert(!Sea.solved(q));
  check(Sea.solve(q));
}
for(const type of ['charge','radio','reseau','treuil'])for(let pressure=0;pressure<=5;pressure++){
  for(const seed of [0,42,1000000000]){
    const q=Sea.newJob(type,seed,pressure);
    assert.deepEqual(q,Sea.newJob(type,seed,pressure));
    assert(!Sea.solved(q));
    if(type==='treuil'){
      Sea.press(q,0);assert.equal(q.hits,0);
      for(let ticks=1;!Sea.solved(q)&&ticks<900;ticks++){
        q.clock+=1/30;
        if(Math.abs(Sea.cursor(q)-q.zones[q.hits])<=q.width)Sea.press(q,0);
      }
    }else{
      for(let i=0;i<11 && !Sea.solved(q);i++)Sea.press(q,(i*7+seed)%q.a.length);
      for(let i=0;i<60 && !Sea.solved(q);i++){
        const before=JSON.stringify(q),hint=Sea.hint(q);
        assert.equal(JSON.stringify(q),before);
        assert(Number.isInteger(hint)&&hint>=0&&hint<q.a.length);
        Sea.press(q,hint);
      }
    }
    check(q);
  }
}
""")


if __name__ == "__main__":
    unittest.main()

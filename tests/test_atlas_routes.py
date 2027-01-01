"""Plans de l’atlas sur Node. Scénarios synthétiques et contrats des exemples fournis."""

import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "level-design-master"
ROUTES = SKILL / "scripts" / "atlas_routes.js"
PRESETS = SKILL / "assets" / "atlas-plans.json"
NODE = shutil.which("node")
HARNESS = r"""
const assert = require('node:assert/strict')
const routes = require(process.argv[2])
const {build, inspect, follow, compare, command, validate, copy} = routes
const report = p => inspect(build(p))
const codes = r => r.alerts.map(x => x.code)
const trace = t => t.steps.map(step => step.id)
function step(id, extra = {}) {
    return {id, label: id.toUpperCase(), x:0, y:0, z:0, verb:'Observer', work:0, wait:0,
        prop:'', qty:0, places:0, foes:0, gain:0, goal:false, save:false, ...extra}
}
function edge(from, to, extra = {}) {
    return {from, to, need:'', cost:0, distance:0, ...extra}
}
function plan(extra = {}) {
    return {version:1, id:'quai', title:'Le quai', unit:'m', source:'exemple',
        context:'', refs:[], start:'a', exit:'z', scale:1, speed:2, fast:4, target:1,
        retry:100, pressure:3, resource:'jeton', initial:0, capacity:4,
        nodes:[step('a'), step('z',{work:1})], links:[edge('a','z')], ...extra}
}
function rejects(f) {
    assert.throws(f, err => err.constructor===Error && err.message.length>0)
}
"""


@unittest.skipUnless(NODE, "Node.js indisponible")
class AtlasRoutesTests(unittest.TestCase):
    def node(self, *args, script=None, status=0):
        proc = subprocess.run(
            [NODE, *args], input=script, capture_output=True, encoding="utf-8", timeout=20
        )
        self.assertEqual(proc.returncode, status, proc.stderr or proc.stdout)
        if status == 2:
            self.assertEqual(proc.stdout, "")
            self.assertTrue(proc.stderr.strip())
            self.assertNotIn("    at ", proc.stderr)
        else:
            self.assertEqual(proc.stderr, "")
        return proc.stdout

    def js(self, body):
        return self.node("-", ROUTES, script=HARNESS + body)

    def test_strict_schema_provenance_and_bounds(self):
        self.js(r"""
            for(const patch of [
                {version:2}, {autre:0}, {id:'9a'}, {id:'a'.repeat(61)}, {title:'   '},
                {unit:'min'}, {source:'inconnue'}, {source:'jeu',context:'   '},
                {context:'u'.repeat(501)}, {refs:['ab','ab']}, {refs:['../a']},
                {refs:['a','b','c','d','e','f','g']}, {scale:0}, {speed:0}, {fast:1},
                {fast:Infinity}, {target:NaN}, {retry:-1}, {capacity:101},
                {initial:5}, {initial:1.5}, {pressure:1.5}, {resource:''},
                {start:'z'}, {exit:'inconnue'}, {nodes:[step('a')]},
                {nodes:[step('a'),step('a'),step('z')]},
                {nodes:Array.from({length:25},(_,i)=>step('a'+i)),start:'a0',exit:'a1',links:[]}
            ])rejects(()=>validate(plan(patch)))
            for(const props of [
                {x:-1}, {y:101}, {z:-10001}, {work:'1'}, {wait:-0.1},
                {verb:'  '}, {prop:1}, {foes:0.1}, {qty:-1}, {gain:10001},
                {goal:1}, {save:'true'}, {id:'aa/'}, {foreign:true}
            ])rejects(()=>validate(plan({nodes:[step('a',props),step('z')]})))
            const p=plan({source:'jeu',context:'Ponton, manette, révision 2',initial:100,
                capacity:100,scale:0.001,speed:0.001,fast:10000,retry:0,
                nodes:[step('a',{z:-10000}),step('z',{x:100,y:100,z:10000})]})
            assert.equal(validate(p),p)
            const incomplete=copy(p)
            delete incomplete.nodes[0].places
            rejects(()=>validate(incomplete))
            rejects(()=>validate(null))
        """)

    def test_invalid_edges_and_duplicate_connections(self):
        self.js(r"""
            for(const links of [
                [edge('a','a')],[edge('z','a')],[edge('q','z')],[edge('a','q')],
                [edge('a','z',{need:'x'})],[edge('a','z',{cost:-1})],
                [edge('a','z',{cost:0.5})],[edge('a','z',{distance:-1})],
                [edge('a','z'),edge('a','z',{cost:1})], [edge('a','z',{extra:1})]
            ])rejects(()=>build(plan({links})))
            const nodes=Array.from({length:12},(_,i)=>step('n'+i))
            const links=nodes.slice(0,-1).flatMap(a=>nodes.filter(b=>a!==b).map(b=>edge(a.id,b.id)))
            const p=plan({nodes,links:links.slice(0,96),start:'n0',exit:'n11'})
            validate(p)
            rejects(()=>validate({...p,links:links.slice(0,97)}))
        """)

    def test_shortest_active_expert_and_elapsed_are_independent(self):
        self.js(r"""
            // Trois chemins exclusifs, trois optima différents. A et Z ont un coût commun.
            const p=plan({
                nodes:[step('a',{work:1,wait:2}),step('b',{work:6,wait:10}),
                       step('c',{work:0,wait:12}),step('d',{work:10}),step('z',{work:2})],
                links:[edge('a','b',{distance:4}),edge('b','z'),
                       edge('a','c',{distance:20}),edge('c','z'),
                       edge('a','d',{distance:2}),edge('d','z')],target:9})
            const old=copy(p),r=report(p)
            assert.deepEqual(p,old)
            assert.deepEqual(trace(r.normal),['a','b','z'])
            assert.deepEqual(trace(r.expert),['a','c','z'])
            assert.deepEqual(trace(r.clock),['a','d','z'])
            assert.deepEqual([r.normal.active,r.normal.wait,r.normal.elapsed],[11,12,23])
            assert.deepEqual([r.expert.active,r.expert.elapsed,r.clock.elapsed],[8,22,16])
            assert.deepEqual(r.decisions,['a'])
            assert.deepEqual(r.mandatory,[])
            assert.deepEqual(codes(r),['duree'])
            assert.deepEqual(r.alerts[0].path,trace(r.expert))
            assert.equal(report({...p,target:8}).alerts.length,0)
        """)

    def test_geometry_climb_and_explicit_distance(self):
        self.js(r"""
            const p=plan({scale:2,nodes:[step('a'),step('b',{x:3,z:8}),step('z',{x:3,z:4})],
                links:[edge('a','b'),edge('b','z',{distance:6})]})
            const r=report(p)
            assert.equal(r.normal.distance,16)
            assert.equal(r.normal.climb,8)
            assert.equal(r.normal.travel,8)
            assert.equal(r.expert.travel,4)
            assert.deepEqual(r.normal.steps.map(n=>n.move),[0,5,3])
            assert.deepEqual(codes(r),[])
            p.links[1].distance=3
            const short=report(p)
            assert.deepEqual(codes(short),['mesure'])
            assert.equal(short.normal.distance,13)
            assert.equal(short.alerts[0].node,'b')
        """)

    def test_goals_start_exit_early_escape_and_replay(self):
        self.js(r"""
            const p=plan({nodes:[step('a',{goal:true}),step('b',{goal:true,work:5}),
                step('z',{goal:true,work:1})],
                links:[edge('a','z'),edge('a','b',{need:'a'}),edge('b','z',{need:'b'})]})
            const m=build(p),r=inspect(m)
            assert.equal(r.complete,true)
            assert.equal(r.falseDecisions,1)
            assert.deepEqual(r.mandatory,['b'])
            assert.deepEqual(r.decisions,[])
            assert.deepEqual(codes(r).sort(),['alternative','sortie'])
            assert.deepEqual(r.early.missing,['b'])
            assert.deepEqual(trace(r.early),['a','z'])
            const early=follow(m,trace(r.early))
            assert.equal(early.terminal,true)
            assert.equal(early.success,false)
            assert.equal(early.viable,false)
            assert.deepEqual(early.choices,[])
            const win=follow(m,trace(r.normal))
            assert.equal(win.terminal,true)
            assert.equal(win.success,true)
            assert.deepEqual(win.missing,[])
            assert.equal(win.active,6)
            assert.deepEqual(follow(m,['a']).choices.map(e=>e.viable),[false,true])
        """)

    def test_stock_cap_gain_once_cost_and_prerequisite(self):
        self.js(r"""
            const p=plan({initial:1,capacity:3,nodes:[step('a',{gain:1}),step('b',{gain:2}),step('z')],
                links:[edge('a','b'),edge('b','a',{cost:1}),edge('a','z',{need:'b',cost:3})]})
            // Dépassement de la capacité en B. Revenir en A consomme une unité.
            const m=build(p)
            const locked=follow(m,['a']).choices.find(c=>c.to==='z')
            assert.equal(locked.open,false)
            assert.equal(locked.reasons.length,2)
            const state=follow(m,['a','b','a','b','a'])
            assert.deepEqual(state.steps.map(s=>s.stock),[2,3,2,2,1])
            assert.equal(state.choices.find(c=>c.to==='z').reasons.length,1)
            assert.equal(inspect(m).complete,false)
            rejects(()=>follow(m,['a','b','a','z']))
            p.links[2].cost=2
            const fixed=build(p)
            const win=follow(fixed,['a','b','a','z'])
            assert.equal(win.stock,0)
            assert.equal(win.success,true)
            assert.equal(inspect(fixed).complete,true)
            assert.equal(follow(fixed,['a','b','a','b','a']).viable,false)
        """)

    def test_losing_choice_witness_and_same_place_different_stocks(self):
        self.js(r"""
            const p=plan({initial:1,capacity:1,nodes:['a','b','c','d','z'].map(id=>step(id,{work:1})),
                links:[edge('a','b',{cost:1}),edge('a','c'),edge('b','d'),edge('c','d'),
                       edge('d','z',{cost:1})]})
            const m=build(p),r=inspect(m)
            assert.deepEqual(r.perNode.find(n=>n.id==='d'),{id:'d',visits:2,minimum:0,maximum:1})
            assert.deepEqual(r.mandatory,['c','d'])
            assert.equal(r.deadStates,2)
            assert.equal(r.falseDecisions,1)
            assert.equal(r.decisionStates,0)
            const witness=r.alerts.find(e=>e.code==='impasse')
            assert.deepEqual(witness.path,['a','b'])
            assert.equal(follow(m,witness.path).viable,false)
            assert.equal(follow(m,['a','b','d']).choices[0].open,false)
            assert.equal(follow(m,['a','c','d']).choices[0].open,true)
            p.nodes[1].gain=1
            const fixed=report(p)
            assert.deepEqual(fixed.mandatory,['d'])
            assert.deepEqual(fixed.decisions,['a'])
            assert.equal(fixed.falseDecisions,0)
            assert.equal(fixed.deadStates,0)
            assert.deepEqual(fixed.alerts,[])
        """)

    def test_impossible_prerequisites_and_unreachable_alerts(self):
        self.js(r"""
            const p=plan({nodes:[step('a'),step('b',{goal:true}),step('c'),step('z')],
                links:[edge('a','b',{need:'c'}),edge('a','c',{need:'b'}),edge('b','z')]})
            const r=report(p)
            assert.equal(r.complete,false)
            assert.deepEqual([r.normal,r.expert,r.clock,r.early],[null,null,null,null])
            assert.deepEqual(r.isolated,['b','c','z'])
            assert.deepEqual(r.unusable,[['a','b'],['a','c'],['b','z']])
            assert.equal(codes(r).filter(c=>c==='liaison').length,2)
            assert.ok(codes(r).includes('bloque'))
            assert.deepEqual(r.perNode[1],{id:'b',visits:0,minimum:null,maximum:null})
            assert.deepEqual(r.mandatory,[])
            assert.ok(command(p,r).includes('inaccessible'))
        """)

    def test_local_budgets_totals_and_alert_priorities(self):
        self.js(r"""
            const p=plan({nodes:[step('a',{qty:5,places:2,foes:5,gain:6}),step('z',{work:1,
                prop:'Boîte de secours',qty:1,places:4,foes:3})]})
            const r=report(p)
            assert.deepEqual(codes(r).sort(),['places','pression','stock','usage'])
            assert.ok(r.alerts.every(a=>a.node==='a'&&a.fix.length&&a.text.length))
            assert.deepEqual(r.totals,{props:6,missing:3,peak:5,target:1})
            p.nodes.push(step('iso',{foes:30}))
            assert.equal(report(p).totals.peak,5)
            p.nodes=Array.from({length:8},(_,i)=>step('n'+i,{qty:4}))
            p.start='n0';p.exit='n7';p.links=[]
            const bad=report(p),text=command(p,bad)
            assert.equal(text.split('\n').filter(l=>l.startsWith('- ')).length,8)
            assert.ok(text.includes(String(bad.alerts.length-8)+' autres signalements'))
        """)

    def test_retry_resets_after_saved_action_not_after_wait(self):
        self.js(r"""
            const p=plan({nodes:[step('a',{work:1}),step('b',{work:2,save:true,wait:60}),
                step('z',{work:4,wait:7})],
                links:[edge('a','b',{distance:2}),edge('b','z',{distance:4})],retry:5})
            let r=report(p)
            assert.deepEqual(r.normal.steps.map(s=>s.leg),[1,4,6])
            assert.deepEqual(r.normal.retry,{longest:6,from:'b',at:'z'})
            assert.deepEqual([r.normal.active,r.normal.elapsed],[10,77])
            assert.deepEqual(codes(r),['reprise'])
            p.retry=6
            assert.deepEqual(codes(report(p)),[])
            p.nodes[1].save=false
            assert.deepEqual(report(p).normal.retry,{longest:10,from:'a',at:'z'})
        """)

    def test_non_spatial_turns_and_seconds(self):
        self.js(r"""
            for(const unit of ['tour','s']){
                const p=plan({unit, nodes:[step('a',{x:100,z:-12,work:2}),step('z',{work:3,wait:1,z:19})]})
                const r=report(p)
                assert.equal(r.unit,unit==='tour'?'tours':'s')
                assert.deepEqual([r.normal.distance,r.normal.travel,r.normal.climb],[0,0,0])
                assert.equal(r.normal.active,5)
                assert.equal(r.normal.elapsed,6)
                assert.deepEqual(r.normal,r.expert)
                rejects(()=>build({...p,links:[edge('a','z',{distance:2})]}))
                if(unit==='tour'){
                    for(const k of ['target','retry'])rejects(()=>build({...p,[k]:1.5}))
                    for(const k of ['work','wait'])rejects(()=>build({...p,nodes:[step('a',{[k]:1.5}),step('z')]}))
                }else{
                    p.nodes[0].work=0.25
                    assert.equal(report(p).normal.active,3.25)
                }
            }
        """)

    def test_replay_limits_directed_steps_and_zero_cost_cycles(self):
        self.js(r"""
            const m=build(plan({nodes:[step('a'),step('b'),step('z',{work:1})],
                links:[edge('a','b'),edge('b','a'),edge('b','z')]}))
            assert.equal(inspect(m).states,3)
            assert.equal(inspect(m).transitions,3)
            assert.deepEqual(trace(inspect(m).normal),['a','b','z'])
            const seq=Array.from({length:12001},(_,i)=>i%2?'b':'a')
            assert.equal(follow(m,seq).steps.length,12001)
            for(const bad of [null,[],['b'],['a','z'],['a','b','z','b'],[...seq,'b']])
                rejects(()=>follow(m,bad))
        """)

    def test_long_witness_is_replayable_after_spending_last_token(self):
        self.js(r"""
            const ids=['a','b','c','d','e','f','g']
            const p=plan({initial:100,capacity:100,nodes:[...ids.map(id=>step(id)),step('z',{work:1})],
                links:[edge('a','z',{cost:1}),
                    ...ids.map((x,i)=>edge(x,ids[(i+1)%ids.length],{cost:Number(i===0)}))]})
            const m=build(p),r=inspect(m)
            const trap=r.alerts.find(e=>e.code==='impasse')
            const choice=r.alerts.find(e=>e.code==='alternative')
            assert.equal(choice.path.length,694)
            assert.equal(trap.path.length,695)
            const before=follow(m,choice.path),after=follow(m,trap.path)
            assert.equal(before.stock,1)
            assert.equal(before.viable,true)
            assert.equal(after.stock,0)
            assert.equal(after.viable,false)
        """)

    def test_full_goal_mask_and_one_missing_goal(self):
        self.js(r"""
            const ids=Array.from({length:24},(_,i)=>'n'+i)
            const p=plan({nodes:ids.map(id=>step(id,{goal:true,work:1})),start:ids[0],exit:ids[23],
                links:ids.slice(1).map((id,i)=>edge(ids[i],id,{need:ids[i]}))})
            p.links.push(edge('n21','n23'))
            const r=report(p)
            assert.deepEqual(trace(r.normal),ids)
            assert.equal(r.normal.active,24)
            assert.deepEqual(r.mandatory,ids.slice(1,-1))
            assert.equal(r.early.active,23)
            assert.deepEqual(r.early.missing,['n22'])
        """)

    def test_state_and_transition_limits(self):
        self.js(r"""
            const middle=Array.from({length:12},(_,i)=>'n'+i)
            const star=plan({nodes:[step('a'),...middle.map(id=>step(id,{goal:true})),step('z')],
                links:middle.flatMap(id=>[edge('a',id),edge(id,'a')])})
            assert.throws(()=>build(star),/12 000 états/)
            const ids=['a',...middle.slice(0,9)]
            const dense=plan({initial:12,capacity:12,nodes:[...ids.map(id=>step(id,{goal:true})),step('z')],
                links:ids.flatMap(from=>ids.filter(to=>from!==to).map(to=>
                    edge(from,to,{cost:Number(from==='n0'&&to==='n1')})))})
            assert.throws(()=>build(dense),/90 000 transitions/)
        """)

    def test_compare_deltas_rules_and_unsolved_results(self):
        self.js(r"""
            const a=plan({nodes:[step('a',{foes:3,qty:2}),step('z',{work:2,wait:7})]})
            const b=copy(a)
            b.nodes[0].places=2;b.nodes[0].foes=1;b.nodes[1].work=5;b.nodes[1].wait=1
            const r=compare(a,b)
            assert.deepEqual(r.change,{normal:3,expert:3,wait:-6,branches:0,lost:3,
                alerts:-1,slots:-2,peak:-2})
            assert.deepEqual(r.differentRules,[])
            const changed=compare(a,{...b,speed:3,target:9,source:'simulation',initial:2})
            assert.deepEqual(changed.differentRules.sort(),['initial','source','speed','target'])
            assert.throws(()=>compare(a,{...b,unit:'tour'}))
            for(const broken of [compare(a,{...b,links:[]}),compare({...a,links:[]},b)]){
                for(const k of ['normal','expert','wait','lost'])assert.equal(broken.change[k],null)
            }
        """)

    def test_same_state_detour_does_not_inflate_branch_count(self):
        self.js(r"""
            const p=plan({nodes:[step('a'),step('b'),step('z',{work:1})],
                links:[edge('a','b'),edge('b','a'),edge('a','z')]})
            const r=report(p)
            assert.deepEqual(r.decisions,[])
            assert.equal(r.forcedReturns,1)
            assert.equal(r.falseDecisions,0)
            assert.ok(follow(build(p),['a','b','a','z']).success)
            p.nodes[1].gain=1
            assert.deepEqual(report(p).decisions,['a'])
            p.target=1.001
            assert.ok(report(p).alerts[0].text.includes('moins de 0,01'))
        """)

    def test_explicit_replay_speed_is_validated(self):
        self.js(r"""
            const m=build(plan({links:[edge('a','z',{distance:8})]}))
            const path=['a','z']
            for(const speed of [0,-5,Infinity,NaN,'2',null,10001,0.0001])
                rejects(()=>follow(m,path,speed))
            assert.equal(follow(m,path,4).active,3)
            assert.equal(follow(m,path).active,5)
        """)

    def test_compare_to_exhaustive_enumeration_on_small_acyclic_plans(self):
        self.js(r"""
            // Les graphes acycliques permettent de vérifier chaque chemin sans réutiliser le moteur.
            let seed=9421
            function draw(n) {
                seed=(Math.imul(seed,1664525)+1013904223)>>>0
                return seed%n
            }
            const ids=['a','b','c','d','e','f','z']
            for(let trial=0;trial<64;trial++){
                const nodes=ids.map(id=>step(id,{goal:draw(6)===0,gain:draw(4),work:draw(5),wait:draw(9)}))
                const links=[]
                ids.forEach((from,i)=>ids.slice(i+1).forEach((to,j)=>{
                    if(!j||draw(3)!==0)links.push(edge(from,to,{cost:draw(3),distance:1+draw(10),
                        need:draw(6)===0?ids[draw(ids.length)]:''}))
                }))
                const p=plan({nodes,links,initial:draw(5)})
                const completed=[],early=[]
                function visit(id,prefix,stock,metres,work,wait){
                    const n=nodes[ids.indexOf(id)]
                    const path=[...prefix,id],balance=Math.min(p.capacity,stock+n.gain)
                    const activity=work+n.work,delay=wait+n.wait
                    if(id===p.exit){
                        const valid=nodes.every(x=>!x.goal||path.includes(x.id))
                        const out=valid?completed:early
                        out.push({path,normal:activity+metres/p.speed,expert:activity+metres/p.fast,
                                  clock:activity+delay+metres/p.speed})
                        return
                    }
                    for(const e of links)if(e.from===id&&(!e.need||path.includes(e.need))&&e.cost<=balance)
                        visit(e.to,path,balance-e.cost,metres+e.distance,activity,delay)
                }
                visit(p.start,[],p.initial,0,0,0)
                const r=report(p)
                const best=(set,k)=>set.length?Math.min(...set.map(x=>x[k])):null
                assert.equal(r.normal?.active??null,best(completed,'normal'))
                assert.equal(r.expert?.active??null,best(completed,'expert'))
                assert.equal(r.clock?.elapsed??null,best(completed,'clock'))
                assert.equal(r.early?.active??null,best(early,'expert'))
                assert.deepEqual(r.mandatory,completed.length?
                    ids.slice(1,-1).filter(id=>completed.every(x=>x.path.includes(id))):[])
            }
        """)

    def test_cli_inspect_replay_command_compare_and_exit_codes(self):
        clean = json.loads(self.js("""
            console.log(JSON.stringify(plan({refs:['celeste'],source:'jeu',context:'Quai, profil novice'})))
        """))
        with TemporaryDirectory() as tmp:
            a = Path(tmp, "A - jetée.json")
            b = Path(tmp, "B.json")
            a.write_text(json.dumps(clean, ensure_ascii=False), encoding="utf-8-sig")
            b.write_text(json.dumps(dict(clean, target=10)), encoding="utf-8")
            report = json.loads(self.node(ROUTES, "--analyser", a))
            self.assertTrue(report["complete"])
            self.assertFalse(report["alerts"])
            self.assertEqual(json.loads(self.node(ROUTES, "--controle", a)), report)
            warned = json.loads(self.node(ROUTES, "--controle", b, status=1))
            self.assertEqual(warned, json.loads(self.node(ROUTES, "--analyser", b)))
            self.assertEqual([x["code"] for x in warned["alerts"]], ["duree"])
            self.assertEqual(json.loads(self.node(ROUTES, "--jouer", a, "a"))["choices"][0]["to"], "z")
            self.assertTrue(json.loads(self.node(ROUTES, "--jouer", a, "a", "z"))["success"])
            self.node(ROUTES, "--jouer", a, "z", status=2)
            result = json.loads(self.node(ROUTES, "--comparer", a, b))
            self.assertEqual(result["differentRules"], ["target"])
            self.assertEqual(result["change"]["alerts"], 1)
            brief = self.node(ROUTES, "--consigne", b)
            for part in ("Le quai", "profil novice", "jeu", "celeste", "A → Z", "10 s", "9 s"):
                self.assertIn(part, brief)

    def test_cli_rejects_bad_files_and_arguments(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "test.json")
            for args in ((), ("--inconnu",), ("--analyser", tmp), ("--jouer", path),
                         ("--comparer", path), ("--analyser", path), ("--controle", path, path)):
                with self.subTest(args=args):
                    self.node(ROUTES, *args, status=2)
            for contents in ("{", "[]", "null", "{}"):
                path.write_text(contents, encoding="utf-8")
                self.node(ROUTES, "--analyser", path, status=2)
            valid = self.js("console.log(JSON.stringify(plan()))")
            path.write_bytes(valid.encode("utf-8") + b" " * 1_000_001)
            self.node(ROUTES, "--analyser", path, status=2)

    def test_every_game_can_seed_a_plan(self):
        self.js(r"""
            const file=require('node:path').join(require('node:path').dirname(process.argv[2]),
                                                 '../assets/corpus.json')
            for(const game of require(file).games)validate(plan({refs:[game.id]}))
        """)

    def test_variants_address_the_example_without_moving_targets(self):
        examples = {p["id"]: p for p in json.loads(PRESETS.read_text(encoding="utf-8"))}
        with TemporaryDirectory() as folder:
            baseline, proposal = Path(folder) / "a.json", Path(folder) / "b.json"
            for name in ("quai", "course", "cartes"):
                with self.subTest(name=name):
                    baseline.write_text(json.dumps(examples[name]), encoding="utf-8")
                    proposal.write_text(self.node(ROUTES, "--variante", name), encoding="utf-8")
                    result = json.loads(self.node(ROUTES, "--comparer", baseline, proposal))
                    a, b = result["before"], result["after"]
                    self.assertTrue(a["alerts"])
                    self.assertFalse(b["alerts"])
                    self.assertTrue(b["complete"])
                    self.assertEqual(result["differentRules"], [])
                    self.assertGreaterEqual(b["expert"]["active"], a["totals"]["target"])
                    if name == "quai":
                        self.assertEqual(a["totals"]["props"], b["totals"]["props"])
                        self.assertLess(b["normal"]["retry"]["longest"], a["normal"]["retry"]["longest"])
                    elif name == "course":
                        self.assertIsNone(b["early"])
                        self.assertIn("porte", b["mandatory"])
                    else:
                        self.assertEqual(b["deadStates"], 0)
                        self.assertEqual(b["expert"]["active"], 6)
                    self.node(ROUTES, "--controle", proposal)
        self.node(ROUTES, "--variante", "plongee", status=2)

    def test_presets_are_listed_valid_and_replayable(self):
        examples = json.loads(PRESETS.read_text(encoding="utf-8"))
        games = json.loads((SKILL / "assets" / "corpus.json").read_text(encoding="utf-8"))["games"]
        game_ids = {g["id"] for g in games}
        index = json.loads(self.node(ROUTES, "--liste"))
        self.assertTrue(index)
        self.assertEqual(len({entry["id"] for entry in index}), len(examples))
        self.assertEqual(index, [{k: p[k] for k in ("id", "title", "unit", "refs")} for p in examples])
        for plan in examples:
            with self.subTest(plan=plan["id"]):
                self.assertEqual(plan["source"], "exemple")
                self.assertTrue(plan["refs"])
                self.assertLessEqual(set(plan["refs"]), game_ids)
        selected = json.loads(self.node(ROUTES, "--exemple", examples[0]["id"]))
        self.assertEqual(selected, examples[0])
        self.node(ROUTES, "--exemple", "nom-absent-du-catalogue", status=2)
        self.js(r"""
            const plans=require('node:path').join(require('node:path').dirname(process.argv[2]),
                                                 '../assets/atlas-plans.json')
            for(const p of require(plans)){
                const m=build(p),r=inspect(m)
                assert.ok(command(p,r).includes(p.title))
                for(const [key,speed] of [['normal',p.speed],['expert',p.fast],['clock',p.speed],['early',p.fast]]){
                    const trip=r[key]
                    if(!trip)continue
                    const replay=follow(m,trace(trip),speed)
                    assert.equal(replay.active,trip.active)
                    assert.equal(replay.elapsed,trip.elapsed)
                    assert.equal(replay.success,key!=='early')
                    assert.equal(replay.terminal,true)
                }
                for(const a of r.alerts)if(a.path.length)follow(m,a.path)
            }
        """)


if __name__ == "__main__":
    unittest.main()

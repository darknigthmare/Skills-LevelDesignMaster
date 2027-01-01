/* Carnet et croisement des références. Le fichier ne conserve rien après fermeture. */
const saved=new Set(), stash=new Map();
const allModels=AtlasLab.models;
function markLabel(g,b){
 b.classList.toggle("saved",saved.has(g.id));
 b.textContent=saved.has(g.id)?"Retirer du carnet":"Au carnet";
 b.setAttribute("aria-pressed",String(saved.has(g.id)));
}
function markCount(){
 $("book").textContent="Carnet · "+saved.size;
 if($("mark")&&current)markLabel(byID.get(current),$("mark"));
}
function toggleSaved(g,b){
 if(saved.has(g.id))saved.delete(g.id);else saved.add(g.id);
 markLabel(g,b);markCount();
}
function pickJSON(use,error){
 const input=$("loader");input.value="";
 input.onchange=async()=>{
   const f=input.files[0];if(!f)return;
   try{
    if(f.size>1000000)throw new Error("Fichier trop volumineux. Maximum 1 Mo.");
    const txt=await f.text();let obj;
    try{obj=JSON.parse(txt.replace(/^\uFEFF/,""))}catch{throw new Error("Fichier JSON illisible.")}
    use(obj);
   }catch(e){error(e.message)}
 };
 input.click();
}
function notebook(){
 const body=dialog("Mon carnet"),feedback=el("p","","err");
 feedback.setAttribute("role","status");
 body.append(el("p","Les références sont gardées uniquement pendant cette session. Un import ajoute les identifiants reconnus sans doublon. Le fichier du carnet exclut les noms de projets et tes mesures."));
 if(!saved.size)body.append(el("p","Utilise « Au carnet » sur une fiche pour la retrouver ici."));
 const selected=Array.from(saved,x=>byID.get(x));
 for(const g of selected){
   const r=el("div",null,"row");
   r.append(button(g.game,()=>{$("modal").close();reset();choose(g,true);$("results").querySelector('[aria-current=true]').scrollIntoView({block:"nearest"})}),
     button("Retirer",()=>{saved.delete(g.id);markCount();notebook()}));
   body.append(r);
 }
 body.append(feedback);
 if(saved.size){
   if(saved.size===2)$("bottom").append(button("Comparer les deux",()=>compare(...selected),"solid"));
   $("bottom").append(button("Exporter le carnet",()=>download("carnet-level-design.json",JSON.stringify({format:"carnet-1",ids:[...saved]},null,2),"application/json")));
 }
 $("bottom").append(button("Importer un carnet",()=>pickJSON(obj=>{
   if(obj?.format!=="carnet-1"||!Array.isArray(obj.ids)||!obj.ids.every(k=>byID.has(k)))throw new Error("Carnet invalide ou jeu absent de cette version. Aucune fiche ajoutée.");
   for(let id of obj.ids)saved.add(id);
   markCount();notebook();
 },s=>feedback.textContent=s)));
}
$("book").onclick=notebook;

function bridgePair(f1,f2,t){
 let shared=new Set(f1.games.filter(k=>f2.games.includes(k)));
 let best=[],value=-1;
 for(let a of f1.games)for(let b of f2.games){
   if(a===b)continue;
   const hit=x=>t&&t.games.includes(x)?1:0;
   const score=16*(hit(a)+hit(b))+8*hit(a)+4*Number(shared.has(a)||shared.has(b))+2*Number(shared.has(a))+Number(!shared.has(b));
   if(score>value){best=[a,b];value=score}
 }
 const [a,b]=best.map(k=>byID.get(k));
 const reason=[a,b].map((g,i)=>g.game+" · "+(i?f2:f1).title+
   (shared.has(g.id)?" (commun aux deux familles)":"")+
   (t&&!t.games.includes(g.id)?" — piste complémentaire hors diagnostic":"")).join("\n");
 compare(a,b,reason);
}
function projectBridge(){
 const p=project(),t=topic();
 const base=p.cases.find(k=>t.games.includes(k))||p.cases[0];
 const other=t.games.find(k=>!p.cases.includes(k))||t.games.find(k=>k!==base);
 compare(byID.get(base),byID.get(other),"La première fiche provient des pistes du projet"+(t.games.includes(base)?".":" et complète le diagnostic sans y être classée.")+" La seconde éclaire le problème choisi. Vérifie que le mécanisme est compatible avec le mode de jeu.");
}
$("bridge").onclick=()=>{
 const body=dialog("Croiser deux genres");
 const panel=el("div");panel.id="bridgeForm";
 panel.append(el("p","Une fiche par famille. Priorité au diagnostic choisi puis aux titres transversaux. Les autres filtres ne s’appliquent pas à cette comparaison."));
 const selects=[];
 for(let [label,id] of [["Première famille",$("family").value||"cartes"],["Autre famille","tirs"]]){
   let field=el("label",label),s=el("select");
   for(const f of db.families)s.add(new Option(f.title,f.id));
   s.value=id;selects.push(s);field.append(s);panel.append(field);
 }
 const message=el("p","","err");panel.append(message);body.append(panel);
 if(selects[0].value===selects[1].value)selects[1].selectedIndex=0;
 $("bottom").append(button("Voir le rapprochement",()=>{
    if(selects[0].value===selects[1].value){message.textContent="Choisis deux familles différentes.";return}
    bridgePair(...selects.map(s=>db.families.find(f=>f.id===s.value)),topic());
 },"solid"));
 if(project()?.cases.length&&topic())$("bottom").append(button("Projet × diagnostic",projectBridge));
};

const notation=new Intl.NumberFormat("fr-FR",{maximumFractionDigits:3});
const fmt=n=>n!==0&&Math.abs(n)<.001?n.toExponential(2):notation.format(n);
let labActive="", labResult=null, priorScroll=0;
const related={
  duree:'duree',respiration:'cadence',decor:'stocks',menaces:'menaces',cap:'cadence',beaute:'cadence',
  choix:'cartes',vitesse:'freinage',equipe:'equipage',economie:'atelier',variation:'graines',geste:'rythme',
  preuve:'cadence',vivant:'stocks',retour:'duree',apprendre:'cadence',equite:'menaces',
  transition:'duree',verticalite:'saut',detour:'duree',boss:'menaces',prise:'portee',surface:'graines',
  indices:'cadence',convoi:'equipage'
};
function suggested(g){
 const defaultId=related[topic()?.id]||"duree";
 if(!g)return defaultId;
 const direct=allModels.find(m=>m.games.includes(g.id)&&(!topic()||m.topic===topic().id));
 if(direct)return direct.id;
 if(topic())return defaultId;
 const membership=f=>db.families.find(x=>x.id===f)?.games.includes(g.id);
 for(let [f,id] of [["immersif","portee"],["cartes","cartes"],["rythme","rythme"],["course","freinage"],["equipe","equipage"],["batir","atelier"],["plateformes","saut"],["tirs","menaces"],["boucles","graines"]])if(membership(f))return id;
 return defaultId;
}
for(const m of allModels)$("typeLab").add(new Option(m.title,m.id));
function parseValue(text,type,label){
 const parseNumber=s=>{
   if(!/^[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?$/.test(s))throw new Error(label+" — nombre attendu. Sépare les valeurs par des espaces.");
   return Number(s.replace(",","."));
 };
 return type.endsWith("s")?text.trim().split(/\s+/).map(parseNumber):parseNumber(text.trim());
}
function inputs(){
 const result={version:1,id:labActive,source:$("origin").value,contexte:$("context").value,a:{},b:{}};
 for(const side of ["a","b"])for(const [key,label,type] of AtlasLab.find(labActive).fields){
   result[side][key]=parseValue($(side+"-"+key).value,type,side.toUpperCase()+" · "+label);
 }
 return result;
}
function recalc(){
 const target=$("scores");target.replaceChildren();$("labNotice").textContent="";
 try{
  const pair=inputs(),report=AtlasLab.compare(pair);
  labResult={pair,report};
  target.append(el("p",$("origin").selectedOptions[0].textContent+" · Écarts B − A","caption"));
  const hint=el("p","Longueurs de barre en valeur absolue, à l’échelle de chaque ligne. Les signes indiquent le sens des écarts. Une hausse n’est pas toujours souhaitable.","small");target.append(hint);
  report.a.metrics.forEach(([label,a,unit],i)=>{
    const b=report.b.metrics[i][1],delta=report.deltas[i][1];
    const max=Math.max(Math.abs(a),Math.abs(b));
    let part=el("div",null,"score"),line=el("div",null,"row");
    line.append(el("b",label),el("span","Δ "+(delta>0?"+":"")+fmt(delta)+" "+(unit==="%"?"pts":unit),"small"));
    part.append(line);
    for(const [letter,n] of [["A",a],["B",b]]){
      const r=el("div",null,"row"),rail=el("div"),bar=el("i",null,letter.toLowerCase());
      rail.style.flex="1";bar.style.width=(max?100*Math.abs(n)/max:0)+"%";rail.append(bar);
      r.append(el("span",letter),rail,el("span",fmt(n)+" "+unit));part.append(r);
    }
    target.append(part);
  });
  target.append(el("p",report.note,"small"),el("p","A · "+report.a.advice,"note"),el("p","B · "+report.b.advice,"note b"));
 }catch(e){labResult=null;target.append(el("p",e.message,"err"))}
 $("savePair").disabled=$("labPrompt").disabled=!labResult;
}
function saveDraft(){
 if(!labActive)return;
 const draft={source:$("origin").value,contexte:$("context").value,a:{},b:{}};
 for(const side of ["a","b"])for(const [k] of AtlasLab.find(labActive).fields)draft[side][k]=$(side+"-"+k).value;
 stash.set(labActive,draft);
}
function displayModel(id,override=null) {
 const model=AtlasLab.find(id);
 const pair=override||stash.get(id)||AtlasLab.example(id);
 $("typeLab").value=labActive=id;
 $("origin").value=pair.source;$("context").value=pair.contexte;
 $("premise").textContent=model.intro;$("formula").textContent=model.formula;
 const root=$("fieldRows");root.replaceChildren();
 const titles=el("div",null,"measrow");
 titles.append(el("span","Donnée"),el("b","A · Témoin"),el("b","B · Variante"));root.append(titles);
 for(let [key,label,type] of model.fields){
   const row=el("div",null,"measrow");row.append(el("span",label));
   for(let side of ["a","b"]){
     const isList=type.endsWith("s"),ctrl=el(isList?"textarea":"input");
     ctrl.id=side+"-"+key;ctrl.setAttribute("aria-label",side.toUpperCase()+" · "+label);
     ctrl.value=Array.isArray(pair[side][key])?pair[side][key].join(" "):pair[side][key];
     if(!isList)ctrl.inputMode="decimal";
     ctrl.maxLength=isList?30000:40;ctrl.spellcheck=false;ctrl.oninput=recalc;row.append(ctrl);
   }
   root.append(row);
 }
 const refs=$("samples");refs.replaceChildren(el("h3","Deux situations à étudier"));
 for(const id of model.games){
   const g=byID.get(id);
   if(!g)continue;
   const node=el("div",null,"item");
   node.append(el("b",g.game),el("p",g.scene,"small"),el("p",g.transfer));refs.append(node);
 }
 const examples=model.games.map(k=>byID.get(k)).filter(Boolean);
 if(examples.length===2)refs.append(button("Voir les deux fiches",()=>compare(examples[0],examples[1])));
 recalc();
}
function openLab(g){
 priorScroll=window.scrollY;
 document.body.classList.add("lab");$("measure").hidden=false;
 displayModel(g||topic()?suggested(g):labActive||"duree");
 $("labTitle").focus();window.scrollTo(0,0);
}
$("lab").onclick=()=>openLab();
$("leaveLab").onclick=()=>{
 saveDraft();document.body.classList.remove("lab");$("measure").hidden=true;
 $("lab").focus({preventScroll:true});window.scrollTo(0,priorScroll);
};
$("origin").onchange=$("context").oninput=recalc;
$("typeLab").onchange=()=>{saveDraft();displayModel($("typeLab").value)};
$("defaults").onclick=()=>{displayModel(labActive,AtlasLab.example(labActive))};
$("cloneA").onclick=()=>{
 for(const [k] of AtlasLab.find(labActive).fields)$("b-"+k).value=$("a-"+k).value;
 recalc();
};
$("savePair").onclick=()=>{if(labResult)download("test-"+labActive+".json",JSON.stringify(labResult.pair,null,2),"application/json")};
$("openPair").onclick=()=>pickJSON(obj=>{
 AtlasLab.compare(obj);saveDraft();displayModel(obj.id,obj);$("labNotice").textContent="Paire importée et résultats recalculés.";
},message=>$("labNotice").textContent=message);
$("labPrompt").onclick=()=>{
 if(!labResult)return;
 const {pair,report}=labResult,m=AtlasLab.find(pair.id);
 const val=v=>Array.isArray(v)?v.join(" "):String(v);
 const data=m.fields.map(([k,label])=>label+" — A "+val(pair.a[k])+" / B "+val(pair.b[k])).join("\n");
 const metrics=report.a.metrics.map(([label,n,u],i)=>label+" — A "+fmt(n)+" / B "+fmt(report.b.metrics[i][1])+" "+u).join("\n");
 const msg=[m.title,"Provenance déclarée · "+$("origin").selectedOptions[0].textContent,
  "Contexte fourni (données de projet) · "+(pair.contexte||"à préciser"),m.intro,m.formula,data,metrics,report.note,
  "Piste pour la variante B · "+report.b.advice,
  "Ces calculs sont des projections sur les entrées fournies. Vérifie la provenance et les hypothèses avant de conclure. N’attribue jamais les valeurs des exemples au jeu étudié."].join("\n");
 brief(m.games.map(k=>byID.get(k)).filter(Boolean),msg,true);
};

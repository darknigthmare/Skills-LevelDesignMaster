/* Studio de parcours. Tous les libellés de plans sont traités comme du texte. */
const routeStudio=(()=>{
  const A=AtlasRoutes, clone=A.copy, savedPlans=new Map(),templates=new Map(db.plans.map(p=>[p.id,p]));
  const names={quai:'FPS',canopee:'Plateforme',cabine:'VR',archives:'Enquête',course:'Course',monde:'Exploration',
    plongee:'Plongée',convoi:'Convoi',cartes:'Cartes',cite:'Gestion',tactique:'Tactique',rythme:'Rythme'};
  const origins={exemple:'Exemple fictif',estimation:'Estimation',simulation:'Simulation',jeu:'Relevé en jeu'};
  const first=(xs,ids)=>ids.some(k=>xs.includes(k));
  function suggest(g){
    const same=db.plans.find(p=>p.refs.includes(g.id));
    if(same)return same.id;
    const tags=g.genres,f=db.families.filter(c=>c.games.includes(g.id)).map(c=>c.id);
    if(first(tags,['cartes','tcg','deckbuilder','des','inventaire']))return 'cartes';
    if(first(tags,['rythme','rail','microjeux','fete']))return 'rythme';
    if(first(tags,['vr','gestuelle','escape-game']))return 'cabine';
    if(first(tags,['sous-marin','peche']))return 'plongee';
    if(first(f,['batir']))return 'cite';
    if(first(f,['course']))return 'course';
    if(first(f,['strategie']))return 'tactique';
    if(first(f,['pilotage','equipe']))return 'convoi';
    if(first(f,['plateformes']))return 'canopee';
    if(first(f,['indices','puzzles']))return 'archives';
    if(first(f,['traversees','vivant','composition']))return 'monde';
    if(first(f,['cartes']))return 'cartes';
    if(first(f,['rythme']))return 'rythme';
    return 'quai';
  }
  let key='',state,originGame=null,priorY=0,model,r,drag=null,mode='normal',tab='step',selected;
  const titleOf=id=>model.nodes.get(id)?.label||id;
  const labelUnit=()=>state.p.unit==='tour'?'tours':'s';
  const display=(n,unit=labelUnit())=>{
    if(n===undefined||n===null)return '—';
    if(unit==='s'&&n>=60){
      const seconds=Math.round(n*10)/10;
      return Math.floor(seconds/60)+' min '+fmt(Math.round((seconds%60)*10)/10)+' s';
    }
    return fmt(n)+' '+unit;
  };
  const pathIds=t=>t?t.steps.map(s=>s.id):[];
  const state0=p=>({p:clone(p),base:clone(p),undo:[],redo:[],path:[p.start]});
  function warn(msg){$("routeInfo").textContent=msg}
  function buttonTo(txt,fn,cls){return button(txt,()=>{try{fn()}catch(e){warn(e.message)}},cls)}
  const row=(...items)=>{let item=el('div',null,'row');item.append(...items);return item};
  const item=(n,t,c)=>{let out=el(n,t,c);$("routeBody").append(out);return out};
  function showMessage(msg){const out=dialog('Vérification du plan');out.append(el('p',msg,'err'))}
  function loadPlan(k){
    if(!savedPlans.has(k))savedPlans.set(k,state0(templates.get(k)));
    key=k;state=savedPlans.get(k);selected=state.p.start;mode='normal';tab='step';
    $("planSelect").value=k;
    render();
  }
  function open(g){
    priorY=window.scrollY;originGame=g||null;
    const hint=g||byID.get(project()?.cases[0]);
    const id=hint?suggest(hint):key||db.plans[0].id;
    document.body.classList.add('planning');$("studio").hidden=false;
    loadPlan(id);$("rpTitle").focus();window.scrollTo(0,0);
  }
  function leave(){
    $("studio").hidden=true;document.body.classList.remove('planning');
    $("route").focus({preventScroll:true});window.scrollTo(0,priorY);
  }
  function pushBounded(stack,p){stack.push(clone(p));if(stack.length>40)stack.shift()}
  function adopt(p,sel,notice){
    const next=A.build(p);let reset=false;
    try{A.follow(next,state.path)}catch{reset=true}
    state.p=p;
    if(reset)state.path=[p.start];
    if(sel)selected=sel;
    if(!next.nodes.has(selected))selected=p.start;
    render(notice+(reset?' Ton essai a été réinitialisé car le chemin a changé.':''));
  }
  function commit(mut,sel=null,explicitSource=false){
    const p=clone(state.p);mut(p);
    if(!explicitSource&&['jeu','simulation'].includes(p.source))p.source='estimation';
    const old=state.p;
    adopt(p,sel,"Variante recalculée. La version A reste disponible dans Comparer.");
    pushBounded(state.undo,old);state.redo=[];buttons();
  }
  function restore(a,b){
    if(!a.length)return;
    const old=state.p;adopt(a.at(-1),null,'Version restaurée.');a.pop();pushBounded(b,old);buttons();
  }
  function buttons(){
    $('undoRoute').disabled=!state.undo.length;$('redoRoute').disabled=!state.redo.length;
  }
  function visibleTrace(){
    if(mode==='try')return A.follow(model,state.path);
    return r[mode];
  }
  function routeStats(){
    const root=$('routeStats');root.replaceChildren();
    function metric(t,v,bad=false){
      const card=el('div',null,bad?'warn':'');card.append(el('span',t,'caption'),el('strong',v));root.append(card);
    }
    metric("Jeu actif",display(r.normal?.active),!r.normal);
    metric(state.p.unit==='m'?'Route rapide':'Avec attente',display(state.p.unit==='m'?r.expert?.active:r.normal?.elapsed),!r.expert||r.expert.active<state.p.target);
    metric("Objectif actif",display(state.p.target));
    metric('Bifurcations viables',r.decisions.length);
    metric('À vérifier',r.alerts.length+' point'+(r.alerts.length===1?'':'s'),!!r.alerts.length);
  }
  function render(msg=''){
    const p=state.p;model=A.build(p);r=A.inspect(model);
    if(!r[mode]&&mode!=='try')mode=r.normal?'normal':'try';
    $('rpTitle').textContent=p.title;
    $('routeLead').textContent=origins[p.source]+' · '+p.context+
      (originGame?'  Analogie proposée pour '+originGame.game+'. Les données sont propres au modèle.':'');
    routeStats();buttons();warn(msg);
    const traces=$('traces');traces.replaceChildren();
    const available=[['normal',p.unit==='m'?'Normal':'Jeu actif'],['expert','Rapide'],['clock','Temps écoulé'],['early','Sortie anticipée'],['try','Mon essai']];
    for(const [id,title] of available){
      if((!r[id]&&id!=='try')||(id==='expert'&&p.unit!=='m'))continue;
      const b=buttonTo(title,()=>{mode=id;if(mode==='try')tab='play';else if(tab==='play')tab='step';render()});
      b.dataset.trace=id;b.setAttribute('aria-pressed',mode===id);traces.append(b);
    }
    const refs=$('routeRefs');refs.replaceChildren(el('span','Références','caption'));
    for(const id of activeRefs()){
      const g=byID.get(id);
      if(!g){refs.append(el('span',id,'small'));continue}
      refs.append(button(g.game,()=>{let body=dialog(g.game);body.append(el('h3',g.scene),el('p',g.design),el('p',g.transfer),el('p',g.test),sources(g))}));
    }
    paint();meter();panel();
  }
  const pos=n=>[68+7.48*n.x,48+3.35*n.y];
  function svg(name,attrs={},txt){
    let node=document.createElementNS('http://www.w3.org/2000/svg',name);
    for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
    if(txt!==undefined)node.textContent=txt;
    return node;
  }
  function paint(){
    const board=$("diagram"),p=state.p,t=visibleTrace(),points=pathIds(t),via=new Set(points.slice(1).map((id,i)=>points[i]+'|'+id));
    const troublesome=new Set(r.alerts.map(x=>x.node));
    const focus=mode==='try'?state.path.at(-1):selected;
    board.replaceChildren();
    board.append(svg("title",{},p.title),svg('rect',{x:0,y:0,width:884,height:466,fill:'#143638'}));
    const background=svg('g',{'pointer-events':'none'});board.append(background);
    for(const [x,y,rx,ry] of [[230,295,99,68],[780,90,132,88],[35,-24,160,79]]){
      for(let j=1;j<=13;j++){
        const pts=[];
        for(let i=0;i<72;i++){
          const a=Math.PI*i/36,rad=(.15+j*.125)*(1+.12*Math.sin(a*3+x)+.06*Math.sin(6*a+j*.1)+.03*Math.cos(a*8));
          pts.push((x+rad*rx*Math.cos(a)+rad*36*Math.sin(a)).toFixed(1)+','+(y+rad*ry*Math.sin(a)).toFixed(1));
        }
        background.append(svg('polygon',{points:pts.join(' '),fill:'none',stroke:'#659b8f','stroke-width':j%4===0?1.4:.8,opacity:j%4===0?.34:.17}));
      }
    }
    for(let i=0;i<=10;i++)for(let j=0;j<=10;j++){
      background.append(svg('circle',{cx:68+i*74.8,cy:48+j*33.5,r:1.35,fill:'#a6e2ce',opacity:0.23}));
    }
    const label=(x,y,txt,size=13,color='#b5d4cb',anchor='start')=>svg('text',{x,y,fill:color,'text-anchor':anchor,
      'font-size':size,'font-family':'system-ui, sans-serif','font-weight':'600','paint-order':'stroke',stroke:'#143638','stroke-width':4,'stroke-linejoin':'round'},txt);
    background.append(label(18,23,p.unit==='m'?'PLAN SCHÉMATIQUE   /   1 unité = '+fmt(p.scale)+' m':'SÉQUENCE   /   '+(p.unit==='tour'?'TOURS':'SECONDES'),12));
    background.append(label(865,23,'DÉPART  →  SORTIE',12,'#efc892','end'));
    for(const e of p.links){
      const a=model.nodes.get(e.from),b=model.nodes.get(e.to);
      const [x,y]=pos(a),[u,v]=pos(b);
      const d=Math.hypot(u-x,v-y)||1,dx=(u-x)/d,dy=(v-y)/d;
      const offset=p.links.some(l=>l.to===e.from&&l.from===e.to)?6:0;
      const col=via.has(e.from+'|'+e.to)?'#ffb568':!model.usable.has(e)?'#d78680':'#90bdb3';
      const X=x-dy*offset,Y=y+dx*offset,U=u-dy*offset,V=v+dx*offset;
      const endX=U-24*dx,endY=V-24*dy;
      const arrow=svg('g');arrow.append(svg('title',{},a.label+' → '+b.label+(e.need?' · après '+titleOf(e.need):'')+(e.cost?' · coût '+e.cost:'')+(p.unit==='m'?' · '+fmt(model.lengths.get(e))+' m':'')));
      arrow.append(svg('line',{x1:X+20*dx,y1:Y+20*dy,x2:endX,y2:endY,stroke:col,'stroke-width':col==='#ffb568'?4:2.1,'stroke-linecap':'round','stroke-dasharray':e.need?'9 6':'none'}));
      arrow.append(svg('path',{d:'M'+endX+','+endY+' l'+(-10*dx-5*dy)+','+(-10*dy+5*dx)+' l'+(10*dy)+','+(-10*dx)+'Z',fill:col}));
      if(e.cost||e.need)arrow.append(label((X+U)/2-12*dy,(Y+V)/2+12*dx+5,(e.need?'◇ ':'')+(e.cost?'−'+e.cost:''),14,'#ffdfaa','middle'));
      board.append(arrow);
    }
    for(const [i,n] of p.nodes.entries()){
      const [x,y]=pos(n),active=n.id===focus,on=points.includes(n.id),locked=r.isolated.includes(n.id);
      const color=locked?'#ffb9ad':active?'#ffbb74':on?'#fde6bc':'#c6ebda';
      const g=svg('g',{transform:'translate('+x+','+y+')',tabindex:'0',role:'button','data-node':n.id,'aria-label':n.label+' · '+n.verb});
      g.append(svg('title',{},n.label+' · '+n.verb));
      if(active)g.append(svg('circle',{cx:0,cy:0,r:25,fill:'none',stroke:color,'stroke-width':1.4,'stroke-dasharray':'4 3'}));
      g.append(svg('circle',{r:18,fill:active?color:'#123032',stroke:color,'stroke-width':2.7}));
      const marker=label(0,5,String(i+1).padStart(2,'0'),14,active?'#143638':color,'middle');marker.removeAttribute('stroke');g.append(marker);
      if(n.goal)g.append(svg('path',{d:'M0 -31 l6 6 -6 6 -6 -6Z',fill:'#fff6d5'}));
      if(n.save)g.append(svg('circle',{cx:-19,cy:-15,r:5,fill:'#80e5ca',stroke:'#153b38','stroke-width':1.3}));
      if(troublesome.has(n.id))g.append(svg('circle',{cx:22,cy:-16,r:10,fill:'#b7482c'}),svg('text',{x:22,y:-11,'text-anchor':'middle',fill:'white','font-size':15,'font-weight':800},'!'));
      const short=n.label.length>18?n.label.slice(0,17)+'…':n.label;
      g.append(label(0,40,short,short.length>14?13:15,'#fffdf4','middle'));
      const go=()=>{selected=n.id;tab='step';if(mode==='try')mode=r.normal?'normal':'try';render()};
      g.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();go();board.querySelector('[data-node="'+n.id+'"]')?.focus()}});
      g.addEventListener('pointerdown',ev=>{
        if(!ev.isPrimary||ev.button!==0)return;
        ev.preventDefault();board.setPointerCapture(ev.pointerId);
        drag={id:n.id,g,startX:ev.clientX,startY:ev.clientY,pointer:ev.pointerId,go};
      });
      board.append(g);
    }
    board.append(label(18,451,'◇  Prérequis    /    −  Coût',13),label(865,451,'Trait orange · trajet retenu',13,'#ffcc91','end'));
  }
  const diagram=$('diagram');
  diagram.addEventListener('pointermove',ev=>{
    if(!drag||drag.pointer!==ev.pointerId||Math.hypot(ev.clientX-drag.startX,ev.clientY-drag.startY)<5)return;
    const q=new DOMPoint(ev.clientX,ev.clientY).matrixTransform(diagram.getScreenCTM().inverse());
    const clamp=n=>Math.min(100,Math.max(0,Math.round(n)));
    drag.xy={x:clamp((q.x-68)/7.48),y:clamp((q.y-48)/3.35)};
    drag.g.setAttribute('transform','translate('+pos(drag.xy).join(',')+')');
  });
  diagram.addEventListener('pointercancel',()=>{drag=null;paint()});
  diagram.addEventListener('pointerup',ev=>{
    if(!drag||drag.pointer!==ev.pointerId)return;
    const d=drag;drag=null;
    if(!d.xy){d.go();return}
    try{commit(p=>Object.assign(p.nodes.find(n=>n.id===d.id),d.xy),d.id)}
    catch(e){paint();warn(e.message)}
  });
  function focusStep(id){
    selected=id;tab='step';if(mode==='try'&&r.normal)mode='normal';render();
    $('routeSide').scrollIntoView({block:'nearest'});
  }
  function meter(){
    const t=visibleTrace(),area=$('routeMeter'),p=state.p;
    area.replaceChildren();
    if(!t)return;
    const bands=el('div',null,'band');
    const parts=[['move','Trajet','#24766d'],['work','Action','#dc8634'],['wait','Attente','#87969c']];
    const segment=(s,k,name,color)=>{
      if(s[k]<=0)return;
      const mark=el('i');mark.style.flex=String(s[k])+' 1 0%';mark.style.background=color;
      mark.title=(s.id?titleOf(s.id)+' · ':'')+name+' '+display(s[k]);bands.append(mark);
    };
    if(t.steps.length<=64){
      for(const s of t.steps)for(const part of parts)segment(s,...part);
    }else{
      for(const part of parts)segment({...t,move:t.travel},...part);
    }
    const partsRow=row();
    for(const [k,name,color] of parts){
      if(k==='move'&&p.unit!=='m')continue;
      const txt=el('span',name+' '+display(k==='move'?t.travel:t[k]),'small');
      txt.style.borderLeft='9px solid '+color;txt.style.paddingLeft='6px';partsRow.append(txt);
    }
    area.append(row(el('strong',display(t.active)+' de jeu actif'),
      el('span',display(t.elapsed)+' au total'+(p.unit==='m'?' · '+display(t.distance,'m')+' · D+ '+display(t.climb,'m'):''),'small')),bands,partsRow);
    const detail=el('details'),list=el('ol');
    detail.append(el('summary',t.steps.length+' étapes · déroulé et réserve'),list);
    const page=(start)=>{
      for(const s of t.steps.slice(start,start+40)){
        const li=el('li');li.append(buttonTo(titleOf(s.id),()=>focusStep(s.id)),
          document.createTextNode('  '+display(s.elapsed)+' écoulés · '+p.resource+' '+s.stock+' · depuis la reprise '+display(s.leg)));
        list.append(li);
      }
      if(start+40<t.steps.length){
        const more=buttonTo('Voir la suite',()=>{more.remove();page(start+40)});detail.append(more);
      }
    };
    page(0);area.append(detail);
  }
  function panel(){
    const tabs=$('routeTabs');tabs.replaceChildren();
    for(const [k,txt] of [['step','Étape'],['play','Jouer'],['issues','Audit · '+r.alerts.length],['compare','Comparer']]){
      const b=buttonTo(txt,()=>{tab=k;if(tab==='play')mode='try';else if(mode==='try'&&r.normal)mode='normal';render()});
      b.dataset.tab=k;b.setAttribute('aria-pressed',tab===k);tabs.append(b);
    }
    $('routeBody').replaceChildren();
    ({step:stepView,play:playView,issues:issuesView,compare:compareView})[tab]();
  }
  function stepView(){
    const p=state.p,n=model.nodes.get(selected),stats=r.perNode.find(s=>s.id===n.id);
    item('div',[n.id===p.start?'Départ':n.id===p.exit?'Sortie':'Étape '+(p.nodes.indexOf(n)+1),n.goal?'Objectif':'',n.save?'Reprise':''].filter(Boolean).join(' · '),'caption');
    item('h3',n.label);item('p',n.verb);
    item('div','Action '+display(n.work)+' · attente '+display(n.wait)+(p.unit==='m'?' · altitude '+display(n.z,'m'):''),'small');
    item('p','Objets '+n.qty+' / '+n.places+' places · pression '+n.foes+' / '+p.pressure+(n.prop?' — '+n.prop:''),'small');
    item('p',stats.visits?p.resource+' après arrivée · '+stats.minimum+' à '+stats.maximum+' / '+p.capacity+'  (gain initial +'+n.gain+')':'Étape inaccessible.','small');
    for(const a of r.alerts.filter(a=>a.node===n.id))item('div',a.text,'stripe');
    const actions=row(buttonTo('Modifier',()=>editStep(n),'solid'),buttonTo('Ajouter une étape',()=>editStep()));
    if(n.id!==p.start&&n.id!==p.exit){
      const lock=p.links.some(e=>e.need===n.id&&e.from!==n.id&&e.to!==n.id);
      if(!lock)actions.append(buttonTo('Retirer',()=>commit(o=>{
        o.nodes=o.nodes.filter(k=>k.id!==n.id);o.links=o.links.filter(l=>l.to!==n.id&&l.from!==n.id)
      },p.start)));
      else item('p','Cette étape sert de prérequis. Modifier les passages concernés avant de la retirer.','small');
    }
    $('routeBody').append(actions);
    const links=item('div',null,'stepBox');
    links.append(el('strong',n.id===p.exit?'Arrivées':'Passages'));
    if(n.id!==p.exit)links.append(row(buttonTo('Relier à une étape',()=>editLink())));
    p.links.forEach((l,i)=>{
      if(l.from!==n.id&&l.to!==n.id)return;
      const out=l.from===n.id,other=out?l.to:l.from;
      const box=item('div',null,'stepBox');
      box.append(buttonTo((out?'Vers ':'Depuis ')+titleOf(other),()=>focusStep(other)),
        el('p',[p.unit==='m'?display(model.lengths.get(l),'m')+(l.distance?' mesurés':' à vol d’oiseau'):'',l.cost?'Coût '+l.cost:'Sans coût',l.need?'Après '+titleOf(l.need):'',model.usable.has(l)?'':'Inaccessible'].filter(Boolean).join(' · '),'small'),
        row(buttonTo('Liaison',()=>editLink(i)),buttonTo('Insérer',()=>editStep(null,i)),
          buttonTo('Couper',()=>commit(o=>o.links.splice(i,1)))));
    });
  }
  function play(path){
    A.follow(model,path);state.path=path.slice();selected=path.at(-1);tab='play';mode='try';render();
  }
  function playView(){
    const p=state.p,t=A.follow(model,state.path),n=model.nodes.get(state.path.at(-1));
    item('div','Passage '+state.path.length+' · '+display(t.elapsed),'caption');
    item('h3',n.label);item('p',n.verb);
    item('p',p.resource+' · '+t.stock+' / '+p.capacity+' — pression '+n.foes+' / '+p.pressure,'small');
    if(t.missing.length)item('p','Objectifs restants · '+t.missing.map(titleOf).join(', '),'small');
    if(t.success)item('div','Parcours terminé · '+display(t.active)+' de jeu actif pour une cible de '+display(p.target)+'.','advice');
    else if(!t.viable)item('div',t.terminal?'Sortie prématurée. Il manque un objectif.':'Aucune victoire accessible depuis cet état. Reviens en arrière pour essayer un autre choix.','stripe');
    for(const c of t.choices){
      const b=buttonTo('',()=>play([...state.path,c.to]),'pathbutton');b.disabled=!c.open;
      b.append(el('strong','→ '+titleOf(c.to)),el('span',[p.unit==='m'?display(c.distance,'m'):'',c.cost?'Coût '+c.cost:'',...c.reasons].filter(Boolean).join(' · '),'small'));
      $('routeBody').append(b);
    }
    const undo=buttonTo('Retour',()=>play(state.path.slice(0,-1)));undo.disabled=state.path.length<2;
    const actions=row(undo,buttonTo('Recommencer',()=>play([p.start])));
    const last=state.path.slice(0,-1).findLastIndex(id=>model.nodes.get(id).save);
    if(last>=0)actions.append(buttonTo('Reprendre au dernier point',()=>play(state.path.slice(0,last+1))));
    actions.append(buttonTo('Modifier ici',()=>editStep(n)));
    $('routeBody').append(actions);
  }
  function issuesView(){
    item('h3',r.complete?'Une sortie valide existe':'Sortie bloquée');
    item('p',r.states+' états · '+r.transitions+' transitions · '+r.deadStates+' états sans issue hors sortie · '+r.falseDecisions+' faux choix · '+r.forcedReturns+' retours obligés au même état','small');
    item('p','Passages obligés hors départ et sortie · '+(r.complete?r.mandatory.map(titleOf).join(' / ')||'aucun':'indéterminés'),'small');
    item('p','Bifurcations viables · '+(r.decisions.map(titleOf).join(' / ')||'aucune'),'small');
    const rt=r.normal?.retry;
    if(rt&&rt.at)item('p','Plus longue reprise en jeu actif · '+display(rt.longest)+' sur '+display(state.p.retry)+' prévus, de '+titleOf(rt.from)+' à '+titleOf(rt.at)+'.','small');
    if(!r.alerts.length)item('p','Aucune anomalie détectée dans le modèle. Vérifier la lisibilité et les durées sur une partie réelle.','advice');
    for(const a of r.alerts){
      const box=item('div',null,'stepBox');
      const actions=row(buttonTo('Voir · '+titleOf(a.node),()=>focusStep(a.node)));
      if(a.path.length)actions.append(buttonTo('Rejouer',()=>play(a.path),'solid'));
      box.append(el('strong',a.text),el('p',a.fix),actions);
    }
  }
  function activeRefs(){
    return [...new Set([...(originGame?[originGame.id]:[]),...state.p.refs])];
  }
  function compareView(){
    const p=state.p,{before:a,after:b,differentRules:changed}=A.compare(state.base,p);
    item('h3','Référence A et variante B');
    if(['quai','cartes','course'].includes(key)){
      const variant=A.variant(templates.get(key));
      item('p','Un essai disponible · '+variant.context,'small');
      $('routeBody').append(row(buttonTo('Essayer la variante proposée',()=>{
        commit(o=>Object.assign(o,variant),variant.start,true);
      },'solid')));
      item('p','Remplace B par une variante de l’exemple initial. Annuler permet de retrouver tes modifications.','small');
    }
    item('p','A · '+a.title+' / B · '+b.title+'. Chaque chemin est recalculé.','small');
    if(changed.length)item('p','Hypothèses modifiées · '+changed.map(k=>settingNames[k]).join(', ')+'. Isoler ces effets avant de conclure.','stripe');
    const table=item('table'),head=el('tr');
    for(const h of ['Indicateur','A','B'])head.append(el('th',h));table.append(head);
    function line(title,read){
      const tr=el('tr');tr.append(el('td',title),el('td',String(read(a))),el('td',String(read(b))));table.append(tr);
    }
    line('Jeu actif',o=>display(o.normal?.active));
    if(p.unit==='m')line('Rapide',o=>display(o.expert?.active));
    line('Attente',o=>display(o.normal?.wait));
    line('Reprise',o=>display(o.normal?.retry.longest));
    line('Bifurcations',o=>o.decisions.length);line('Faux choix',o=>o.falseDecisions);
    line('Places manquantes',o=>o.totals.missing);line('Pression max.',o=>o.totals.peak);line('Alertes',o=>o.alerts.length);
    for(const [key,report,plan] of [['A',a,state.base],['B',b,p]]){
      const nodes=new Map(plan.nodes.map(n=>[n.id,n.label]));
      item('p',key+' · '+(report.expert?report.expert.steps.map(s=>nodes.get(s.id)).join(' → '):'inaccessible'),'small');
    }
    const stamp=t=>t.code+'|'+t.node+'|'+t.text;
    for(const [label,l,m] of [['Résolu',a,b],['Apparu',b,a]]){
      const other=new Set(m.alerts.map(stamp));
      for(const z of l.alerts)if(!other.has(stamp(z)))item('p',label+' · '+z.text,label==='Résolu'?'advice':'stripe');
    }
    $('routeBody').append(row(buttonTo('Conserver B comme A',()=>{state.base=clone(p);render('Référence A mise à jour.')}),buttonTo('Revenir à A',()=>commit(o=>Object.assign(o,clone(state.base)),null,true)),buttonTo('Exporter A',()=>savePlan(state.base,'-A'))));
  }
  function editor(title,obj,fields,save,note){
    const body=dialog(title),form=el('form'),controls=new Map();
    form.id='routeEdit';if(note)body.append(el('p',note,'small'));body.append(form);
    const err=el('p','','err');err.setAttribute('role','alert');
    for(const [k,text,type='text',full=false] of fields){
      const label=el('label',text,full?'full':'');
      const control=el(Array.isArray(type)?'select':type==='area'?'textarea':'input');
      if(Array.isArray(type)){
        for(const [v,txt] of type)control.add(new Option(txt,v));
      }else if(type!=='area'){
        control.type=type;if(type==='number'){control.step='any';control.required=true}
      }
      control.name=k;control.id='edit-'+k;
      if(type==='checkbox'){control.checked=obj[k];label.classList.add('tick')}
      else control.value=obj[k];
      label.append(control);form.append(label);controls.set(k,control);
    }
    form.onsubmit=e=>{
      e.preventDefault();
      try{
        const values={};
        for(const [k,c] of controls)values[k]=c.type==='checkbox'?c.checked:c.type==='number'?c.valueAsNumber:c.value.trim();
        save(values);$('modal').close();
      }catch(ex){err.textContent=ex.message}
    };
    $('bottom').append(err,button('Appliquer',()=>form.requestSubmit(),'solid'));
  }
  const settingNames={speed:'Vitesse (m/s)',fast:'Vitesse rapide (m/s)',scale:'Mètres par unité',target:'Cible de jeu actif',
    pressure:'Pression simultanée',retry:'Budget de reprise',initial:'Stock initial',capacity:'Capacité',source:'Origine',resource:'Ressource'};
  function settings(){
    const p=state.p,fields=[['title','Titre','text',true],['context','Contexte et provenance','area',true],['source','Origine',Object.entries(origins)],['resource','Nom de la ressource']];
    for(const key of ['target','retry','initial','capacity','pressure',...(p.unit==='m'?['scale','speed','fast']:[])]){
      fields.push([key,settingNames[key]+(['target','retry'].includes(key)?' ('+labelUnit()+')':''),'number']);
    }
    fields.push(['refs','Références de l’atlas · identifiants séparés par des virgules','text',true]);
    editor('Réglages du plan',{...p,refs:p.refs.join(', ')},fields,x=>{
      x.refs=x.refs.split(',').map(s=>s.trim()).filter(Boolean);
      const explicit=x.source!==p.source;
      commit(o=>Object.assign(o,x),null,explicit);
    },'Choisis des budgets propres à ce niveau. Toute modification d’un relevé ou d’une simulation repasse en estimation. Pour documenter une nouvelle mesure, change ensuite son origine et précise le protocole.');
  }
  function editStep(n=null,index=null){
    const p=state.p,link=index!==null?p.links[index]:null;
    const a=model.nodes.get(link?.from||selected),b=link?model.nodes.get(link.to):null;
    let i=1;while(model.nodes.has('etape-'+i))i++;
    const obj=n||{id:'etape-'+i,label:'',x:b?(a.x+b.x)/2:(a.x+18)%100,y:b?(a.y+b.y)/2:(a.y+25)%100,z:b?(a.z+b.z)/2:a.z,
      verb:'',work:0,wait:0,prop:'',qty:0,places:0,foes:0,gain:0,goal:false,save:false};
    const fields=[['label','Nom de l’étape','text',true],['verb','Action et conséquences pour le joueur','area',true],
      ['work','Action ('+labelUnit()+')','number'],['wait','Attente ('+labelUnit()+')','number'],
      ['prop','Objet, usage et support','text',true],['qty','Objets placés','number'],['places','Places utiles','number'],
      ['foes','Menaces simultanées','number'],['gain','Gain au premier passage','number'],
      ['goal','Objectif obligatoire','checkbox'],['save','Point de reprise','checkbox'],['x','X (0–100)','number'],['y','Y (0–100)','number']];
    if(p.unit==='m')fields.push(['z','Altitude (m)','number']);
    const note=n?'L’action et l’attente se répètent à chaque passage. Le gain est unique.':link?
      titleOf(a.id)+' → '+titleOf(b.id)+' · le coût et le prérequis sont conservés à l’entrée. Une longueur fixe est divisée en deux.':'Relie ensuite cette étape au parcours. Décris une décision vérifiable avant de lui attribuer une durée.';
    editor(n?'Modifier une étape':link?'Insérer une étape':'Ajouter une étape',obj,fields,x=>{
      commit(o=>{
        if(n)Object.assign(o.nodes.find(k=>k.id===n.id),x);
        else{
          o.nodes.push({...obj,...x});
          if(link)o.links.splice(index,1,{...link,to:obj.id,distance:link.distance/2},
            {from:obj.id,to:link.to,cost:0,need:'',distance:link.distance/2});
        }
      },obj.id);
    },note);
  }
  function editLink(index=null){
    const p=state.p,names=p.nodes.map(n=>[n.id,n.label+' · '+n.id]);
    const obj=index===null?{from:selected,to:names.find(([id])=>id!==selected&&!p.links.some(l=>l.from===selected&&l.to===id))?.[0]||p.exit,
      cost:0,need:'',distance:0}:p.links[index];
    const fields=[['from','Depuis',names.filter(([id])=>id!==p.exit)],['to','Vers',names],
      ['need','Étape déjà visitée',[['','Aucune'],...names]],['cost','Coût · '+p.resource,'number']];
    if(p.unit==='m')fields.push(['distance','Longueur en mètres · 0 pour le calcul direct','number',true]);
    editor('Passage à sens unique',obj,fields,x=>commit(o=>{
      o.links[index===null?o.links.length:index]={...obj,...x};
    },x.from),'Le coût est débité avant le gain de l’étape suivante. Pour un aller-retour, créer un passage dans chaque sens.');
  }
  function savePlan(p,suffix=''){download(p.id+suffix+'.json',JSON.stringify(p,null,2),'application/json')}
  function register(p,prefix){
    A.inspect(A.build(p));
    const k='local-'+($('planSelect').options.length+1);
    savedPlans.set(k,state0(p));$('planSelect').add(new Option(prefix+' · '+p.title,k));
    originGame=null;loadPlan(k);
  }
  function createPlan(){
    const fields=[['title','Titre du niveau','text',true],['unit','Mesure',[['m','Mètres et secondes'],['s','Secondes'],['tour','Tours']]],
      ['target','Cible de jeu actif (secondes ou tours)','number'],['context','Situation et conditions de départ','area',true]];
    editor('Créer un plan',{title:'',unit:state.p.unit,target:state.p.target,context:''},fields,values=>{
      const node=(id,label,x,verb)=>({id,label,x,y:50,z:0,verb,work:0,wait:0,prop:'',qty:0,places:0,foes:0,gain:0,goal:false,save:false});
      register({version:1,id:'plan-'+($('planSelect').options.length+1),...values,source:'estimation',refs:originGame?[originGame.id]:[],
        start:'depart',exit:'fin',scale:1,speed:1,fast:1,retry:values.target,pressure:0,resource:'Réserve',initial:0,capacity:0,
        nodes:[node('depart','Départ',10,'Décrire le premier choix.'),node('fin','Arrivée',90,'Décrire la condition de fin.')],
        links:[{from:'depart',to:'fin',need:'',cost:0,distance:0}]},'Création');
      warn('Plan vierge. Renseigne tes budgets dans Réglages, puis utilise Insérer pour construire le trajet.');
    },'Tu démarres avec un départ et une arrivée. Par défaut, une unité vaut un mètre et la vitesse vaut 1 m/s. En tours ou en secondes, la position sert uniquement au dessin.');
  }
  for(const [id,p] of templates)$('planSelect').add(new Option(names[id]+' · '+p.title,id));
  $('newRoute').onclick=createPlan;
  $('planSelect').onchange=e=>{originGame=null;loadPlan(e.target.value)};
  $('route').onclick=()=>open();$('leaveRoute').onclick=leave;$('optionsRoute').onclick=settings;
  $('undoRoute').onclick=()=>restore(state.undo,state.redo);$('redoRoute').onclick=()=>restore(state.redo,state.undo);
  $('exportRoute').onclick=()=>savePlan(state.p);
  $('reportRoute').onclick=()=>download(state.p.id+'-audit.json',JSON.stringify({...A.compare(state.base,state.p),
    plans:{a:state.base,b:state.p},attempt:A.follow(model,state.path)},null,2),'application/json');
  $('importRoute').onclick=()=>pickJSON(p=>{
    register(p,'Import');warn('Import validé. Les autres plans restent disponibles.');
  },showMessage);
  $('routeSVG').onclick=()=>download(state.p.id+'.svg',new XMLSerializer().serializeToString($('diagram')),'image/svg+xml');
  $('promptRoute').onclick=()=>brief(activeRefs().map(id=>byID.get(id)).filter(Boolean),A.command(state.p,r),true);
  return {open};
})();

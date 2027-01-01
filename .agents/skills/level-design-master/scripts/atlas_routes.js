/* Atlas 03. Une même analyse de parcours pour Node et pour le fichier HTML. */
"use strict";
const AtlasRoutes = (() => {
  const sources=['exemple','estimation','simulation','jeu'];
  const MAX_STATES=12000, MAX_ARCS=90000;
  const copy=x=>JSON.parse(JSON.stringify(x));
  const requireThat=(ok,message)=>{if(!ok)throw new Error(message)};
  function record(o,names,where){
    requireThat(o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).length===names.length
      &&names.every(k=>Object.prototype.hasOwnProperty.call(o,k)),where+" · champs manquants ou inattendus.");
  }
  function str(x,where,max=100,optional=false){
    requireThat(typeof x==='string' && (optional||x.trim().length) && x.length<=max,where+" · texte invalide ou trop long.");
  }
  function numeric(n,what,min=0,max=1e6,int=false){
    requireThat(Number.isFinite(n)&&n>=min&&n<=max&&(!int||Number.isInteger(n)),
      what+" · "+(int?"entier":"nombre")+" attendu entre "+min+" et "+max+".");
  }
  const identifier=x=>typeof x==='string'&&/^[a-z][a-z0-9-]{0,59}$/.test(x);
  function validate(p) {
    record(p,['version','id','title','unit','source','context','refs','start','exit','scale','speed','fast','target',
      'retry','pressure','resource','initial','capacity','nodes','links'],'Plan');
    requireThat(p.version===1&&identifier(p.id),'Version ou identifiant du plan invalide.');
    requireThat(['m','s','tour'].includes(p.unit),'Unité inconnue.');
    requireThat(sources.includes(p.source),'Provenance inconnue.');
    str(p.title,'Nom du plan');str(p.context,'Contexte',500,p.source!=='jeu');str(p.resource,'Ressource',45);
    const ref=x=>typeof x==='string'&&/^[a-z0-9][a-z0-9-]{0,59}$/.test(x);
    requireThat(Array.isArray(p.refs)&&p.refs.length<=6&&p.refs.every(ref)&&new Set(p.refs).size===p.refs.length,
      'Références invalides ou dupliquées.');
    numeric(p.target,'Cible',0.001,1e7,p.unit==='tour');
    numeric(p.retry,'Budget de reprise',0,1e7,p.unit==='tour');
    numeric(p.pressure,'Pression maximale',0,10000,true);
    numeric(p.capacity,'Réserve maximale',0,100,true);
    numeric(p.initial,'Réserve de départ',0,p.capacity,true);
    numeric(p.scale,'Échelle',0.001,10000);numeric(p.speed,'Vitesse',0.001,10000);
    numeric(p.fast,'Vitesse rapide',p.speed,10000);
    requireThat(Array.isArray(p.nodes)&&p.nodes.length>=2&&p.nodes.length<=24,'Prévoir de 2 à 24 étapes.');
    const ids=new Set();
    for(const n of p.nodes){
      record(n,['id','label','x','y','z','verb','work','wait','prop','qty','places','foes','gain','goal','save'],'Étape');
      requireThat(identifier(n.id)&&!ids.has(n.id),'Identifiant d’étape incorrect ou en double.');
      ids.add(n.id);
      str(n.label,'Lieu',48);str(n.verb,n.label+' · action',220);str(n.prop,n.label+' · usage',100,true);
      for(const field of ['x','y'])numeric(n[field],n.label+' · '+field,0,100);
      numeric(n.z,n.label+' · altitude',-10000,10000);
      numeric(n.work,n.label+' · activité',0,1e6,p.unit==='tour');numeric(n.wait,n.label+' · attente',0,1e6,p.unit==='tour');
      for(const k of ['qty','places','foes','gain'])numeric(n[k],n.label+' · '+k,0,10000,true);
      requireThat(typeof n.goal==='boolean'&&typeof n.save==='boolean',n.label+' · indicateurs invalides.');
    }
    requireThat(ids.has(p.start)&&ids.has(p.exit)&&p.start!==p.exit,'Départ et sortie doivent être deux étapes distinctes.');
    requireThat(Array.isArray(p.links)&&p.links.length<=96,'Prévoir au maximum 96 liaisons.');
    const seen=new Set();
    for(const l of p.links){
      record(l,['from','to','need','cost','distance'],'Liaison');
      const key=l.from+' → '+l.to;
      requireThat(ids.has(l.from)&&ids.has(l.to)&&l.from!==l.to&&l.from!==p.exit,key+' · sens ou extrémités invalides.');
      requireThat(!seen.has(key),key+' · liaison en double.');seen.add(key);
      requireThat(l.need===''||ids.has(l.need),key+' · prérequis introuvable.');
      numeric(l.cost,key+' · coût',0,10000,true);numeric(l.distance,key+' · longueur',0,1e7);
      requireThat(p.unit==='m'||l.distance===0,key+' · les mesures en secondes ou en tours excluent les mètres.');
    }
    return p;
  }
  const nodeMap=p=>new Map(p.nodes.map(n=>[n.id,n]));
  function geometry(p,a,b){
    return p.unit==='m'?Math.hypot((a.x-b.x)*p.scale,(a.y-b.y)*p.scale,a.z-b.z):0;
  }
  function build(plan){
    const p=validate(plan),nodes=nodeMap(p);
    const outgoing=new Map(p.nodes.map(n=>[n.id,[]]));
    const relevant=new Set(p.links.map(l=>l.need).filter(Boolean));
    const bits=new Map(),lengths=new Map();
    let goals=0;
    for(const n of p.nodes){
      if(n.goal||n.gain||relevant.has(n.id))bits.set(n.id,1<<bits.size);
      if(n.goal)goals|=bits.get(n.id);
    }
    for(const e of p.links){
      outgoing.get(e.from).push(e);
      lengths.set(e,e.distance||geometry(p,nodes.get(e.from),nodes.get(e.to)));
    }
    function enter(id,mask,stock){
      const n=nodes.get(id),flag=bits.get(id)||0;
      const after=Math.min(p.capacity,stock+((flag&mask)?0:n.gain));
      return {id,mask:mask|flag,stock:after};
    }
    const graph=[],lookup=new Map(),reverse=[],via=[],incoming=[null];
    function intern(s,edge){
      const key=s.id+'|'+s.mask+'|'+s.stock;
      if(lookup.has(key))return lookup.get(key);
      requireThat(graph.length<MAX_STATES,'Plus de 12 000 états. Découper le plan par chapitre ou réduire les variantes de stock.');
      const ix=graph.length;
      lookup.set(key,ix);graph.push({...s,next:[],won:s.id===p.exit&&(s.mask&goals)===goals});
      reverse.push([]);via.push(edge?edge.from:-1);incoming[ix]=edge||null;
      return ix;
    }
    intern(enter(p.start,0,p.initial),null);
    let transitions=0;
    const visited=new Set(),usable=new Set();
    for(let i=0;i<graph.length;i++){
      const s=graph[i];visited.add(s.id);
      for(const l of outgoing.get(s.id)){
        if((l.need&&!(s.mask&bits.get(l.need)))||l.cost>s.stock)continue;
        requireThat(++transitions<=MAX_ARCS,'Plus de 90 000 transitions. Décomposer la scène.');
        usable.add(l);
        const edge={from:i,link:l,length:lengths.get(l)};
        const j=intern(enter(l.to,s.mask,s.stock-l.cost),edge);
        edge.to=j;graph[i].next.push(edge);reverse[j].push(i);
      }
    }
    const wins=graph.flatMap((s,i)=>s.won?[i]:[]),good=new Set(wins);
    for(let i=0;i<wins.length;i++)for(const r of reverse[wins[i]])if(!good.has(r)){good.add(r);wins.push(r)}
    return {p,nodes,graph,via,incoming,bits,good,visited,usable,transitions,outgoing,lengths};
  }

  // File de priorité stable. Les arcs ont tous un coût positif ou nul.
  function queue(){
    const a=[],before=(x,y)=>x.cost<y.cost||(x.cost===y.cost&&x.i<y.i);
    function push(i,cost){
      const o={i,cost};let n=a.length;
      while(n&&before(o,a[(n-1)>>1])){a[n]=a[(n-1)>>1];n=(n-1)>>1}
      a[n]=o;
    }
    function pop(){
      if(!a.length)return null;
      const first=a[0],last=a.pop();
      if(a.length){
        let n=0;
        while(2*n+1<a.length){
          let k=2*n+1;if(k+1<a.length&&before(a[k+1],a[k]))k++;
          if(!before(a[k],last))break;
          a[n]=a[k];n=k;
        }
        a[n]=last;
      }
      return first;
    }
    return {push,pop};
  }
  function shortest(m,speed,elapsed=false){
    const pq=queue(),dist=Array(m.graph.length).fill(Infinity),prev=Array(m.graph.length);
    dist[0]=0;pq.push(0,0);
    let ok=null,early=null,u;
    while((u=pq.pop())){
      const {cost,i}=u,s=m.graph[i];
      if(cost!==dist[i])continue;
      if(s.id===m.p.exit){
        if(s.won&&ok===null)ok=i;
        if(!s.won&&early===null)early=i;
        if(ok!==null&&early!==null)break;
      }
      for(const e of s.next){
        const n=m.nodes.get(e.link.to);
        const value=cost+e.length/speed+n.work+(elapsed?n.wait:0);
        if(value<dist[e.to]){
          dist[e.to]=value;prev[e.to]=e;pq.push(e.to,value);
        }
      }
    }
    function path(i){
      if(i===null)return null;
      const edges=[];
      while(i!==0){const e=prev[i];edges.push(e);i=e.from}
      return trace(m,edges.reverse(),speed);
    }
    return {ok:path(ok),early:path(early)};
  }

  function trace(m,edges,speed){
    const steps=[];
    let active=0,wait=0,travel=0,distance=0,work=0,climb=0,segment=0,longest=0,at='',anchor=m.p.start,from='',last=null;
    for(const e of [null,...edges]){
      const ix=e?e.to:0,s=m.graph[ix],n=m.nodes.get(s.id),len=e?e.length:0;
      const move=len/speed;
      if(m.p.unit==='m'&&last)climb+=Math.max(0,n.z-last.z);
      distance+=len;travel+=move;work+=n.work;active+=move+n.work;wait+=n.wait;
      segment+=move+n.work;
      if(segment>longest){longest=segment;at=s.id;from=anchor}
      steps.push({id:n.id,stock:s.stock,move,work:n.work,wait:n.wait,active,elapsed:active+wait,leg:segment});
      if(n.save){segment=0;anchor=n.id}
      last=n;
    }
    const end=edges.length?edges[edges.length-1].to:0,g=m.graph[end];
    const missing=m.p.nodes.filter(n=>n.goal&&!(g.mask&m.bits.get(n.id))).map(n=>n.id);
    return {steps,active,elapsed:active+wait,travel,work,wait,distance,climb,retry:{longest,from,at},
      missing,success:g.won,terminal:g.id===m.p.exit};
  }

  function follow(m,path,speed=m.p.speed){
    numeric(speed,'Vitesse de rejeu',0.001,10000);
    requireThat(Array.isArray(path)&&path.length&&path.length<=MAX_STATES+1&&path[0]===m.p.start,'Le chemin doit commencer au départ et contenir au plus 12 001 étapes.');
    let ix=0;const edges=[];
    for(const id of path.slice(1)){
      const e=m.graph[ix].next.find(t=>t.link.to===id);
      requireThat(e,'Étape '+(edges.length+2)+' inaccessible depuis '+m.graph[ix].id+'. Vérifier sens, coût et prérequis.');
      ix=e.to;edges.push(e);
    }
    const s=m.graph[ix];
    const choices=m.outgoing.get(s.id).map(l=>{
      const edge=s.next.find(e=>e.link===l);
      const reasons=[];
      if(l.need&&!(s.mask&m.bits.get(l.need)))reasons.push('Passer par '+m.nodes.get(l.need).label);
      if(l.cost>s.stock)reasons.push('Il manque '+(l.cost-s.stock)+' · '+m.p.resource);
      return {to:l.to,cost:l.cost,distance:m.lengths.get(l),open:!!edge,reasons,viable:!!edge&&m.good.has(edge.to)};
    });
    return {...trace(m,edges,speed),stock:s.stock,viable:m.good.has(ix),choices};
  }
  function witness(m,i){
    const path=[];
    while(i>=0){path.push(m.graph[i].id);i=m.via[i]}
    return path.reverse();
  }
  // Un changement de masque est irréversible. À masque fixe, le stock ne peut
  // que baisser. Il suffit donc de tester les retours dans un groupe de 24 lieux.
  function avoidsReturn(m,i,e){
    const origin=m.graph[i],queue=[e.to],seen=new Set([i,e.to]);
    for(let j=0;j<queue.length;j++){
      const state=m.graph[queue[j]];
      if(state.won||state.mask!==origin.mask||state.stock!==origin.stock)return true;
      for(const edge of state.next)if(m.good.has(edge.to)&&!seen.has(edge.to)){
        queue.push(edge.to);seen.add(edge.to);
      }
    }
    return false;
  }
  function inspect(m){
    const {p,nodes,graph,good,visited,usable}=m;
    const standard=shortest(m,p.speed),normal=standard.ok;
    const fastest=p.unit==='m'?shortest(m,p.fast):standard,expert=fastest.ok;
    const clock=shortest(m,p.speed,true).ok;
    const unit=p.unit==='tour'?'tours':'s';
    const alerts=[],list=(code,node,text,fix,path=[])=>alerts.push({code,node,text,fix,path});
    const names=ids=>ids.map(id=>nodes.get(id).label).join(' → ');
    const round=n=>n>0&&n<0.01?'moins de 0,01':Number(n.toFixed(2));
    const auto=fastest.early;
    if(!normal)list('bloque',p.start,'Aucun parcours ne permet de terminer avec tous les objectifs.',
      'Revoir le dernier prérequis, le sens des liaisons et le coût des passages. Tester aussi le stock minimal.');
    if(auto)list('sortie',p.exit,'Sortie accessible sans '+names(auto.missing)+'.',
      'Vérifier la condition de fin ou transformer cette route en retour utile après validation.',auto.steps.map(s=>s.id));
    const traps=[],choices=[],falseChoices=[],splits=new Set(),isolated=[],unusable=[];
    let dead=0,returns=0;
    for(let i=0;i<graph.length;i++){
      const s=graph[i];
      if(s.id===p.exit)continue;
      if(!good.has(i))dead++;
      const useful=s.next.filter(e=>good.has(e.to));
      const forward=useful.length>1?useful.filter(e=>avoidsReturn(m,i,e)):useful;
      returns+=useful.length-forward.length;
      if(forward.length>=2){splits.add(s.id);choices.push(i)}
      if(good.has(i)&&s.next.length>useful.length&&forward.length===1)falseChoices.push(i);
      if(good.has(i))for(const e of s.next){
        if(!good.has(e.to)&&e.link.to!==p.exit)traps.push(e);
      }
    }
    const seen=new Set();
    for(const e of traps){
      const k=e.link.from+' → '+e.link.to;
      if(seen.has(k))continue;
      seen.add(k);
      const path=witness(m,e.from);path.push(e.link.to);
      list('impasse',e.link.to,'Depuis '+nodes.get(e.link.from).label+', ce choix peut rendre la victoire impossible.',
        'Prévoir une voie de retour, un remboursement ou une fin explicite. Rejouer avec le même stock.',path);
    }
    if(expert&&expert.active+1e-8<p.target){
      list('duree',p.exit,'La route rapide manque de '+round(p.target-expert.active)+' '+unit+' d’activité.',
        'Examiner la première action contournée. Proposer une conséquence qui oblige à repenser le trajet, puis mesurer sans ajouter les attentes.',expert.steps.map(s=>s.id));
    }
    if(normal&&normal.retry.longest>p.retry+1e-8)list('reprise',normal.retry.at,
      'Un échec peut faire rejouer '+round(normal.retry.longest)+' '+unit+' sur la route normale.',
      'Tester une reprise après une décision déjà maîtrisée. Vérifier la restauration des ressources.');
    for(const n of p.nodes){
      if(!visited.has(n.id)){
        isolated.push(n.id);list('isole',n.id,n.label+' reste inaccessible dans tous les états explorés.',
          'Revoir les liaisons entrantes, les prérequis circulaires et les réserves.');
      }
      if(n.qty&&!n.prop.trim())list('usage',n.id,n.label+' contient des objets sans usage décrit.',
        'Nommer le geste, le support et la raison de cette quantité ou retirer les objets superflus.');
      if(n.qty>n.places)list('places',n.id,n.label+' manque de '+(n.qty-n.places)+' emplacement(s) utile(s).',
        'Déplacer la réserve vers un support accessible. Revoir la circulation et les interactions.');
      if(n.foes>p.pressure)list('pression',n.id,n.label+' dépasse la pression prévue de '+(n.foes-p.pressure)+'.',
        'Décaler une intervention, dégager une issue ou annoncer le signal plus tôt. Vérifier les fenêtres réelles.');
      if(n.gain>p.capacity)list('stock',n.id,n.label+' fournit plus que la capacité totale.',
        'Séparer le gain entre deux moments utiles ou expliquer la perte du surplus.');
    }
    for(const l of p.links){
      if(!usable.has(l)){
        unusable.push([l.from,l.to]);
        if(visited.has(l.from))list('liaison',l.from,names([l.from,l.to])+' ne peut jamais être empruntée.',
          'Identifier la condition impossible ou la dépense qui ferme cette liaison.');
      }
      if(l.distance&&l.distance+1e-7<geometry(p,nodes.get(l.from),nodes.get(l.to)))list('mesure',l.from,
        names([l.from,l.to])+' est plus courte que la distance directe.',
        'Contrôler l’échelle et le relevé. Pour un transfert instantané, séparer les espaces du plan.');
    }
    const mandatory=[];
    if(normal)for(const n of p.nodes){
      if(!visited.has(n.id)||n.id===p.start||n.id===p.exit)continue;
      const queue=[0],reached=new Set(queue);let bypass=false;
      for(let j=0;j<queue.length&&!bypass;j++){
        const s=graph[queue[j]];
        if(s.won){bypass=true;break}
        for(const e of s.next)if(e.link.to!==n.id&&good.has(e.to)&&!reached.has(e.to)){
          reached.add(e.to);queue.push(e.to);
        }
      }
      if(!bypass)mandatory.push(n.id);
    }
    let example=null;
    if(falseChoices.length){
      const i=falseChoices[0];
      example=witness(m,i);
      list('alternative',graph[i].id,'Une bifurcation ne garde qu’une seule option qui progresse vers la victoire dans cet état.',
        'Vérifier si la perte est voulue et annoncée ou si une seconde route devrait rester viable.',example);
    }
    const perNode=p.nodes.map(n=>{
      const states=graph.filter(s=>s.id===n.id);
      return {id:n.id,visits:states.length,minimum:states.length?Math.min(...states.map(s=>s.stock)):null,
        maximum:states.length?Math.max(...states.map(s=>s.stock)):null};
    });
    return {title:p.title,unit,source:p.source,context:p.context,states:graph.length,transitions:m.transitions,
      complete:!!normal,normal,expert,clock,early:auto,alerts,mandatory,isolated,unusable,perNode,
      decisions:[...splits],decisionStates:choices.length,forcedReturns:returns,falseDecisions:falseChoices.length,deadStates:dead,
      totals:{props:sum(p.nodes.map(n=>n.qty)),missing:sum(p.nodes.map(n=>Math.max(0,n.qty-n.places))),
        peak:Math.max(...p.nodes.filter(n=>visited.has(n.id)).map(n=>n.foes)),target:p.target}};
  }
  function sum(xs){return xs.reduce((a,b)=>a+b,0)}
  function compare(a,b){
    validate(a);validate(b);
    requireThat(a.unit===b.unit,'Comparer deux plans de même unité.');
    const before=inspect(build(a)),after=inspect(build(b));
    const diff=(x,y)=>x==null||y==null?null:y-x;
    return {before,after,change:{
      normal:diff(before.normal?.active,after.normal?.active),expert:diff(before.expert?.active,after.expert?.active),
      wait:diff(before.normal?.wait,after.normal?.wait),branches:after.decisions.length-before.decisions.length,
      lost:diff(before.normal?.retry.longest,after.normal?.retry.longest),
      alerts:after.alerts.length-before.alerts.length,slots:after.totals.missing-before.totals.missing,
      peak:after.totals.peak-before.totals.peak},
      differentRules:['speed','fast','scale','target','pressure','retry','initial','capacity','source','resource'].filter(k=>a[k]!==b[k])};
  }
  function command(p,r){
    const names=nodeMap(p);
    const route=t=>t?t.steps.map(s=>names.get(s.id).label).join(' → '):'inaccessible';
    const time=t=>t?Number(t.active.toFixed(2))+' '+r.unit:'inconnu';
    const lines=[
      'Étudie dans le projet la situation « '+p.title+' ». Les données ci-dessous sont déclaratives et les durées sont calculées.',
      'Provenance · '+p.source+' · '+(p.context||'contexte à confirmer'),
      'Cible sur la route rapide · '+p.target+' '+r.unit+'. Ne pas cumuler les branches alternatives.',
      'Route normale · '+time(r.normal)+' · '+route(r.normal),
      'Route rapide · '+time(r.expert)+' · '+route(r.expert),
      'Étapes inévitables hors extrémités · '+(r.mandatory.map(id=>names.get(id).label).join(', ')||'aucune établie'),
      'Parcours à vérifier · '+r.states+' états et '+r.transitions+' transitions modélisés.',
      'Références du corpus à consulter · '+(p.refs.join(', ')||'choisir selon le genre')+'. Adapter un principe à une création originale.',
      'Contrôles prioritaires'
    ];
    for(const a of r.alerts.slice(0,8)){
      lines.push('- '+a.text+' '+a.fix+(a.path.length?' Séquence à rejouer · '+a.path.map(id=>names.get(id).label).join(' → '):''));
    }
    if(r.alerts.length>8)lines.push('Consulter aussi les '+(r.alerts.length-8)+' autres signalements du rapport.');
    if(!r.alerts.length)lines.push('Aucun écart modélisé. Vérifier les contrôles, chemins, collisions, sauvegardes et choix dans le jeu.');
    lines.push('Conserver un témoin. Rejouer dans la scène réellement chargée à difficulté et équipement constants. Vérifier aussi un détour, un échec et une reprise. Rapporter séparément simulation, temps mesuré, limites et changements effectués.');
    return lines.join('\n');
  }
  // Variantes écrites pour les exemples livrés, jamais appliquées aux imports.
  function variant(example){
    const p=copy(validate(example)),nodes=nodeMap(p);
    if(p.id==='quai'){
      p.title='Les forges du large · le déviateur';
      p.context='À la relève, la quatrième sentinelle inspecte le déviateur. Le joueur choisit à quel accès rendre le courant. Deux caisses ont été rapprochées des postes qui les utilisent. Tester les deux sorties et la restauration des charges.';
      Object.assign(nodes.get('jetee'),{foes:3,save:true});
      Object.assign(nodes.get('cale'),{qty:3,save:true});
      Object.assign(nodes.get('ecluse'),{qty:3,places:3,prop:'Deux volants sur les vannes et une caisse de pièces dans la niche du pupitre'});
      const step={id:'deviateur',label:'Déviateur',x:71,y:14,z:18,work:39,wait:0,
        verb:'Lire le trajet de la sentinelle puis commuter les fusibles sous son regard. Alimenter le treuil de la digue coûte une charge. Rétablir le rail du laminoir expose aux patrouilles.',
        prop:'Caisse de fusibles dans la niche du déviateur',qty:1,places:1,foes:1,gain:0,goal:false,save:false};
      p.nodes.splice(p.nodes.findIndex(n=>n.id==='atelier'),0,step);
      for(const e of p.links)if(e.from==='relais')e.from=step.id;
      p.links.push({from:'relais',to:step.id,need:'',cost:0,distance:0});
    }else if(p.id==='course'){
      p.title='Les épingles de la cendre · assistance séparée';
      p.context='La sortie du poste radio est réservée aux secours. Séparer la voie de service par une glissière continue et vérifier les trajectoires de coupe avec la voiture la plus rapide.';
      p.links=p.links.filter(l=>l.from!=='radio'||l.to!=='chrono');
      Object.assign(nodes.get('radio'),{qty:3,places:3,prop:'Deux feux de départ et une glissière séparant la voie de service de la piste'});
    }else if(p.id==='cartes'){
      p.title='Le pacte des copistes · la contre-épreuve';
      p.context='Une dose finance le faux sceau. Une seconde carte permet de répondre aux objections avant la lecture. Tester si garder la contre-épreuve en main vaut le risque de la voie courte.';
      p.links.find(l=>l.to==='faux').cost=1;
      Object.assign(nodes.get('faux'),{verb:'Employer une dose pour détourner une objection et révéler l’ordre des deux arguments restants. Préparer la réponse à conserver.',prop:'Empreinte factice sur la première objection'});
      const step={id:'preuve',label:'Contre-épreuve',x:56,y:50,z:0,work:1,wait:0,
        verb:'Jouer la contre-épreuve sur l’argument prioritaire. Choisir la clause qui restera à défendre lors de la prochaine négociation.',
        prop:'Carte de réponse insérée devant la clause conservée',qty:1,places:1,foes:1,gain:0,goal:false,save:false};
      p.nodes.splice(p.nodes.findIndex(n=>n.id==='lecture'),0,step);
      p.links.find(l=>l.from==='faux').to=step.id;
      p.links.push({from:step.id,to:'lecture',need:'',cost:0,distance:0});
    }else throw new Error('Variantes disponibles pour quai, course et cartes.');
    return validate(p);
  }
  return {validate,build,inspect,follow,compare,command,geometry,copy,variant};
})();

if(typeof module!=='undefined'&&module.exports&&typeof require==='function'){
  module.exports=AtlasRoutes;
  if(require.main===module){
    const fs=require('node:fs'),path=require('node:path');
    function read(file){
      const stat=fs.statSync(file);
      if(!stat.isFile()||stat.size>1000000)throw new Error('Choisir un fichier JSON ordinaire de 1 Mo maximum.');
      return JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/,''));
    }
    function run(args){
      const [op,...rest]=args;
      const presets=()=>read(path.join(__dirname,'..','assets','atlas-plans.json'));
      if(op==='--liste'&&!rest.length)return presets().map(({id,title,unit,refs})=>({id,title,unit,refs}));
      if(['--exemple','--variante'].includes(op)&&rest.length===1){
        const p=presets().find(p=>p.id===rest[0]);
        if(!p)throw new Error('Plan inconnu. Consulter --liste.');
        return op==='--variante'?AtlasRoutes.variant(p):AtlasRoutes.validate(p);
      }
      if(op==='--comparer'&&rest.length===2)return AtlasRoutes.compare(...rest.map(read));
      if(op==='--jouer'&&rest.length>=2)return AtlasRoutes.follow(AtlasRoutes.build(read(rest[0])),rest.slice(1));
      if(['--consigne','--analyser','--controle'].includes(op)&&rest.length===1){
        const p=read(rest[0]),r=AtlasRoutes.inspect(AtlasRoutes.build(p));
        if(op==='--controle'&&r.alerts.length)process.exitCode=1;
        return op==='--consigne'?AtlasRoutes.command(p,r):r;
      }
      throw new Error('node atlas_routes.js --liste | --exemple NOM | --variante NOM | --analyser PLAN | --controle PLAN | --jouer PLAN ETAPES... | --comparer A B | --consigne PLAN');
    }
    try{
      const answer=run(process.argv.slice(2));
      process.stdout.write((typeof answer==='string'?answer:JSON.stringify(answer,null,2))+'\n');
    }catch(e){console.error(e.message);process.exitCode=2}
  }
}

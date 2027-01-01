// Cinématique longitudinale dans un chenal. Tous les calculs sont en mètres et secondes.
const Sea = (()=>{
 const clamp=(n,a,b)=>Math.max(a,Math.min(n,b)),mix=(a,b,t)=>a+(b-a)*t;
 function start(ship){return {s:0,x:0,i:0,hull:ship,radio:0,contacts:0,boxes:0,impacts:0,resets:0,seconds:0,record:0,replay:0,flash:0,done:false}}
 function section(t,s){
   const q=clamp(s/t.length,0,1)*(t.rows.length-1),i=Math.min(Math.floor(q),t.rows.length-2);
   const a=t.rows[i],b=t.rows[i+1];return {x:mix(a.x,b.x,q-i),w:mix(a.w,b.w,q-i),i}
 }
 function advance(t,p,dt,aim,throttle,model){
   if(p.done||dt<=0)return '';
   const row=t.rows[p.i+1],rate=throttle?model.fast:model.speed;
   const duration=Math.min(dt,(row.s-p.s)/rate);
   p.seconds+=duration;p.flash=Math.max(0,p.flash-duration);
   p.replay+=Math.min(duration,Math.max(0,p.record-p.s)/rate);
   p.s=Math.min(row.s,p.s+duration*rate);p.record=Math.max(p.record,p.s);
   const {x,w}=section(t,p.s),delta=duration*model.lateral;
   const companion=s=>t.operation?.mode==='escorte'&&s>=t.initial_m?4:0;
   p.x=clamp(p.x+clamp(aim-p.x,-delta,delta),x-w+model.radius,x+w-model.radius-companion(p.s));
   if(row.s-p.s>1e-7)return '';
   p.s=row.s;
   const safe=row.passages.some(([a,b])=>p.x>=a+model.radius-1e-6&&p.x<=b-model.radius+1e-6);
   let message='';
   const mismatch=row.radio!=null&&row.radio!==p.radio;
   if(row.kind==='goal'&&(!safe||mismatch)){
     p.s=Math.max(t.rows[p.i].s,row.s-13);p.resets++;p.flash=.7;
     const c=section(t,p.s);p.x=clamp(p.x,c.x-c.w+model.radius,c.x+c.w-model.radius-companion(p.s));
     return mismatch?'Mauvaise fréquence • change de bande':'Cible manquée • nouvelle approche';
   }
   if(!safe){
     p.hull--;p.impacts++;p.flash=.8;message='Impact • coque endommagée';
     if(p.hull<=0){
       p.hull=3;p.resets++;p.s=t.rows[p.i].s;p.x=t.path[p.i];
       return 'Remorquage • reprise à la dernière porte'
     }
   }else if(row.kind==='goal'){
     p.contacts++;message='Point de passage validé'
   }else if(row.kind==='aid'&&Math.abs(row.pos-p.x)<=row.half){
     p.hull=Math.min(4,p.hull+1);p.boxes++;message='Matériel récupéré • coque réparée'
   }
   p.i++;p.done=p.i===t.rows.length-1;return message
 }
 function run(t,model,fast){
   const p=start(4);
   for(let j=0;j<800000&&!p.done;j++){
     p.radio=t.rows[p.i+1].radio??p.radio;
     advance(t,p,1/30,t.path[p.i+1],fast,model)
   }
   if(!p.done||p.impacts||p.resets||p.contacts!==t.rows.filter(v=>v.kind==='goal').length)throw Error('Trajectoire non rejouable');
   return p
 }
 function rng(n){return ()=>{n=(Math.imul(n,1664525)+1013904223)>>>0;return n/4294967296}}
 function newJob(type,seed,pressure){
   const roll=rng(seed+pressure*293),pick=n=>Math.floor(roll()*n),q={type,seed,pressure,hits:0,turns:0,hints:0};
   if(type==='radio'){
     q.a=Array(9).fill(0);
     for(let i=0;i<pressure+2;i++)flip(q.a,pick(9));
     if(!q.a.some(Boolean))flip(q.a,pick(9))
   }else if(type==='charge'){
     q.a=[];while(q.a.length<8){const v=2+pick(27);if(!q.a.includes(v))q.a.push(v)}
     q.target=q.a[0]+q.a[2]+q.a[5]+(pressure>=4?q.a[7]:0);
     for(let i=7;i>0;i--){let j=pick(i+1);[q.a[i],q.a[j]]=[q.a[j],q.a[i]]}
     q.on=Array(8).fill(0)
   }else if(type==='reseau'){
     // Chaque bit correspond à une sortie, dans l’ordre nord, est, sud, ouest.
     const shapes=[[0,1,5,4,8,9,10,6,7,11,15],[0,4,8,9,5,1,2,6,10,14,15],[0,1,2,6,5,4,8,12,13,9,10,11,15],
                   [0,4,5,6,2,3,7,11,10,9,13,14,15]];
     q.line=shapes[pick(shapes.length)];q.a=Array.from({length:16},()=>[3,5,6,9,10,12][pick(6)]);
     q.solution={};
     function bit(a,b){return ({'-4':1,1:2,4:4,'-1':8})[b-a]}
     q.line.forEach((v,i)=>{let mask=bit(v,i?q.line[i-1]:-1)|bit(v,i<q.line.length-1?q.line[i+1]:16);
       q.solution[v]=mask;q.a[v]=mask;
       for(let j=pick(4);j>0;j--)q.a[v]=rotate(q.a[v])
     });q.a[0]=rotate(q.solution[0]);if(flow(q).has(15))q.a[0]=rotate(q.a[0])
   }else{
     q.need=pressure>=4?3:2;q.clock=0;q.speed=.48+pressure*.065;
     q.zones=[.24+roll()*.1,.69+roll()*.08,.41+roll()*.14];q.width=.16-.012*pressure
   }
   return q
 }
 function rotate(m){return ((m<<1)&15)|(m>>3)}
 function flip(a,i){for(let j=0;j<9;j++)if(Math.abs(i%3-j%3)+Math.abs((i/3|0)-(j/3|0))<=1)a[j]^=1}
 function flow(q){
    const reached=new Set(),pending=q.a[0]&8?[0]:[];
    while(pending.length){
      const i=pending.pop();if(reached.has(i))continue;reached.add(i);
      for(const [delta,out,back] of [[-4,1,4],[1,2,8],[4,4,1],[-1,8,2]]){
        const j=i+delta;if(j<0||j>=16||Math.abs(i%4-j%4)>1)continue;
        if((q.a[i]&out)&&(q.a[j]&back)&&!reached.has(j))pending.push(j);
      }
    }
    return reached
 }
 function sum(q){return q.a.reduce((s,n,i)=>s+n*q.on[i],0)}
 function cursor(q){return .5-.5*Math.cos(q.clock*q.speed*Math.PI*2)}
 function solved(q){
   if(q.type==='charge')return sum(q)===q.target;
   if(q.type==='radio')return !q.a.some(Boolean);
   if(q.type==='reseau')return !!(q.a[15]&2)&&flow(q).has(15);
   return q.hits===q.need
 }
 function press(q,i){
    q.turns++;
    if(q.type==='charge')q.on[i]^=1;
    else if(q.type==='radio')flip(q.a,i);
    else if(q.type==='reseau')q.a[i]=rotate(q.a[i]);
    else if(Math.abs(cursor(q)-q.zones[q.hits])<=q.width)q.hits++;
    return solved(q)
 }
 function hint(q){
   if(q.type==='treuil')return 0;
   if(q.type==='reseau')return q.line.find(i=>q.solution[i]!==q.a[i]);
   const n=q.a.length;let best=n+1,next;
   for(let mask=1;mask<(1<<n);mask++){
     const copy={...q,a:q.a.slice(),on:q.on?.slice()};let k=0,first;
     for(let i=0;i<n;i++)if(mask>>i&1){if(!k)first=i;k++;press(copy,i)}
     if(k<best&&solved(copy)){next=first;best=k}
   }
   return next
 }
 function solve(q){
   for(let i=0;!solved(q)&&i<90;i++){
     if(q.type==='treuil'){
       do{q.clock+=1/60}while(Math.abs(cursor(q)-q.zones[q.hits])>q.width);
       press(q,0)
     }else press(q,hint(q))
   }
   if(!solved(q))throw Error('Intervention sans solution');
   return q
 }
 function options(model,f,log){
    const done=log.filter(a=>!a.variant.startsWith('side:')),k=f.ids[done.length],prev=done.at(-1)?.id;
    const earned=id=>log.some(s=>s.variant==='side:'+id);
    const choices=[];
    if(!k)return choices;
    for(const b of f.rewards)if(b.at===prev&&!earned(b.id))choices.push([prev,'side:'+b.id]);
    choices.push([k,'main']);
    if(model.water[k].escape)choices.push([k,'escape']);
    if(f.rewards.some(b=>b.target===k&&earned(b.id)))choices.push([k,'unlock']);
    return choices
 }
 function job(model,k,v){
   const t=model.water[k][v],station=model.stations[k];
   return newJob(v.startsWith('side:')?'treuil':station.game,station.seed,t.pressure)
 }
 function auto(model,f,quick){
    const log=[],schedule=quick?f.schedule:f.ids.map(k=>[k,'main']);
    for(const [id,variant] of schedule){
      if(!options(model,f,log).some(([a,b])=>a===id&&b===variant))throw Error('Choix invalide');
      const p=run(model.water[id][variant],model,quick),q=solve(job(model,id,variant));
      log.push({id,variant,move_ms:Math.round(p.seconds*1000),work_ms:Math.round((q.clock||0)*1000),
                other_ms:0,turns:q.turns,contacts:p.contacts,impacts:0,resets:0,hints:0,hull:p.hull})
    }
    return log
 }
 return {start,section,advance,run,newJob,flow,sum,cursor,solved,press,hint,solve,options,job,auto}
})();

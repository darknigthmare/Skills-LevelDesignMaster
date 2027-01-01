// Port et chenal dessinés à l’échelle de l’écran, sans ressources externes.
const Art=(()=>{
 let g,W,H;
 const tau=Math.PI*2;
 function init(canvas){
   const b=canvas.getBoundingClientRect(),ratio=Math.min(2,window.devicePixelRatio||1);
   W=b.width;H=b.height;
   if(!W||!H)return false;
   if(canvas.width!==Math.round(W*ratio)||canvas.height!==Math.round(H*ratio)){
     canvas.width=Math.round(W*ratio);canvas.height=Math.round(H*ratio)
   }
   g=canvas.getContext('2d');g.setTransform(ratio,0,0,ratio,0,0);return true
 }
 function noise(n){const k=Math.sin(n*12.9898+23.1)*43758.545;return k-Math.floor(k)}
 function rect(x,y,w,h,c){g.fillStyle=c;g.fillRect(x,y,w,h)}
 function poly(coords,c,stroke,width=1){
    g.beginPath();for(let i=0;i<coords.length;i+=2)g[i?'lineTo':'moveTo'](coords[i],coords[i+1]);
    if(c){g.closePath();g.fillStyle=c;g.fill()}
    if(stroke){g.strokeStyle=stroke;g.lineWidth=width;g.stroke()}
 }
 function circle(x,y,r,c){g.fillStyle=c;g.beginPath();g.arc(x,y,r,0,tau);g.fill()}
 function glow(x,y,r,c){const p=g.createRadialGradient(x,y,0,x,y,r);p.addColorStop(0,c);p.addColorStop(1,'transparent');circle(x,y,r,p)}
 function grad(y,h,stops){const p=g.createLinearGradient(0,y,0,y+h);stops.forEach(([a,b])=>p.addColorStop(a,b));return p}
 function lighthouse(x,y,s,t){
    g.save();g.translate(x,y);g.scale(s,s);
    poly([-22,0,-12,-117,11,-117,26,0],'#f4dbc3');
    poly([0,0,1,-117,13,-117,26,0],'#88555a');
    for(let i=0;i<3;i++){let h=-32-35*i,w=21-i*3.1;poly([-w,h,w+2,h,w+1,h-16,-w+1,h-16],'#b9483e')}
    for(const dy of [-16,-56,-94])rect(-9,dy,5,10,'#203044');
    rect(-19,-121,39,7,'#162939');rect(-14,-144,28,23,'#172a3a');rect(-10,-142,21,18,'#ffec92');
    poly([-20,-144,0,-163,20,-144],'#60383f');rect(-1,-172,2,14,'#263142');
    const cone=g.createLinearGradient(0,0,-580,0);cone.addColorStop(0,'#fff5b9ab');cone.addColorStop(1,'#ffebbf00');
    const a=20*Math.sin(t*.6);poly([0,-133,-580,-242+a,-580,-74+a],cone);glow(0,-133,56,'#ffda88af');g.restore()
 }
 function port(canvas,t){
   if(!init(canvas))return;
   const sea=H*.65,x=W*(W<620?.73:.77),unit=Math.min(W/800,H/585);
   rect(0,0,W,sea+1,grad(0,sea,[[0,'#09233d'],[.46,'#35617b'],[.78,'#d08776'],[1,'#ffbe78']]));
   for(let i=0;i<84;i++)circle(W*noise(i),H*.34*noise(i+810),i%9?1:1.55,'#ceeaff77');
   glow(x-90*unit,sea-100*unit,210*unit,'#ffbc74');circle(x-90*unit,sea-100*unit,53*unit,'#ffecba');
   for(let i=0;i<32;i++){
     let u=(noise(i*8)*W*1.3+t*(i%4+1)*1.6)%(W*1.3)-.2*W,v=H*(.17+.38*noise(i+45));
     poly([u,v,u+46,v-7,u+103,v-4,u+178,v+2,u+72,v+1],'#ffd6b124')
   }
   for(let i=0;i<3;i++){
     const points=[0,sea+1];
     for(let j=0;j<=60;j++)points.push(j*W/60,sea-H*(.035+(.065-.018*i)*(1+Math.sin(j*.5+i)+noise(j+i)*.9)));
     points.push(W,sea+1);poly(points,['#76566788','#57455b','#293849'][i])
   }
   for(let i=0;i<43;i++){
     let u=i*W/42,v=sea-18-36*noise(i);
     rect(u,v,W/39+1,sea-v,'#162b40');
     for(let j=0;j<3;j++)if(noise(i+j*42)>.4)rect(u+1+j*6,v+5,3,2,'#ffce87')
   }
   rect(0,sea,W,H-sea,grad(sea,H-sea,[[0,'#386278'],[.3,'#183c53'],[1,'#092534']]));
   for(let i=0;i<470;i++){
     const u=noise(i)*W,v=noise(2000+i)*(H-sea);
     const hot=Math.abs(u-x+90*unit)<(25+noise(i*19)*110)*unit;
     rect(u+Math.sin(t+v)*4,sea+v,6+noise(i*27)*42,.6+v/H*4,hot?'#ffbf7285':'#abd4da27')
   }
   lighthouse(x,sea-36*unit,unit*1.13,t);
   poly([x-170*unit,sea+6,x-114*unit,sea-8*unit,x-50*unit,sea-40*unit,x+45*unit,sea-55*unit,
         x+86*unit,sea-20*unit,W,sea-20*unit,W,sea+6],'#0b2132');
   g.save();g.translate(x-112*unit,sea+76*unit+Math.sin(t*1.5)*2);g.scale(unit,unit);
   poly([-100,0,89,-8,60,21,-83,21],'#0a1e2c');poly([-100,-1,90,-10,82,-1,-97,8],'#f07342');
   rect(-53,-33,80,30,'#f5debd');rect(-56,-36,88,5,'#132f3d');rect(-19,-65,3,32,'#14283d');rect(-29,-54,23,2,'#223645');
   for(let j=0;j<5;j++)rect(-46+14*j,-28,11,12,'#163249');
   for(let j=0;j<5;j++){circle(-66+j*31,2,8,'#0c2131');circle(-66+j*31,2,4,'#835645')}
   circle(-17,-66,2,'#ffe79d');glow(-17,-66,12,'#ffeaba99');g.restore();
   const shade=g.createLinearGradient(0,0,W,0);shade.addColorStop(0,'#041724ee');shade.addColorStop(.4,'#041724a0');shade.addColorStop(.75,'#04172400');rect(0,0,W,H,shade)
 }
 function boat(x,y,size,t,speed,tilt){
   g.save();g.translate(x,y);g.rotate(tilt);g.scale(size,size);
   for(let i=0;i<35;i++){
     const age=(i/35+t*speed*.2)%1,u=(i%2?1:-1)*(.6+age*1.4)*(.75+noise(i)*.45);
     circle(u,1+age*5,.08+age*.12,'#d4f7fb66')
   }
   poly([-1,1.8,-1.08,-.9,-.73,-1.6,0,-2.36,.73,-1.6,1.08,-.9,1,1.8],'#162c38','#fff6cb',.11);
   poly([-.84,1.4,-.92,-.94,0,-2.04,.92,-.94,.84,1.4],'#fa7740');
   rect(-.64,-.91,1.28,1.58,'#fcf1d8');rect(-.56,-.74,1.12,.46,'#102937');rect(-.43,.2,.86,.12,'#55727a');
   rect(-.4,1.42,.8,.54,'#233342');circle(-1,-.72,.14,'#ff5341');circle(1,-.72,.14,'#6df5c9');
   poly([0,-2,-2.6,-9,2.6,-9],grad(-9,7,[[0,'#fff5bb00'],[1,'#fff5bb55']]));g.restore()
 }
 function channel(canvas,t,p,tr,st,fast){
   if(!init(canvas))return;
   const dark=st.theme==='tunnel',scale=Math.min(W/74,H/72),py=H*.72;
   const cx=Sea.section(tr,p.s).x*.68+p.x*.32;
   const X=x=>W/2+(x-cx)*scale,Y=s=>py+(p.s-s)*scale;
   const low=p.s-(H-py)/scale-12,high=p.s+py/scale+12;
   const seed=st.seed;
   rect(0,0,W,H,grad(0,H,[[0,dark?'#071925':'#0d3446'],[.7,dark?'#124053':'#165864'],[1,'#0e394f']]));
   for(let j=Math.floor(low/2);j<high/2;j++){
     let s=j*2;
     for(let i=0;i<5;i++){
       let v=j*7+i,x=(noise(v)*80-40)+Math.sin(s/2+t)*.55;
       rect(X(x),Y(s+noise(v+11)*2),scale*(.6+noise(v+77)*2),1.2,'#90f7e82e')
     }
   }
   for(const side of [-1,1]){
     const bank=[side<0?-1:W+1,H+50],sand=[],shore=[];
     for(let s=Math.floor(low);s<=high+2;s+=2){
       const c=Sea.section(tr,s),x=X(c.x+c.w*side),y=Y(s);
       bank.push(x,y);sand.push(x+side*scale*.9,y);shore.push(x,y)
     }
     bank.push(side<0?-1:W+1,-25);
     poly(bank,dark?'#10212c':st.theme==='salines'?'#556565':'#213e48');
     poly(sand,null,'#627e79',scale*1.7);poly(shore,null,'#91d7cb',2.2);
     for(let i=Math.floor(low/9);i<high/9;i++){
       const s=i*9,c=Sea.section(tr,s),r=seed+i*7+side*567;let x=X(c.x+(c.w+3.7)*side);
       const y=Y(s);
       g.save();g.translate(x,y);g.scale(scale,scale);if(side===-1)g.scale(-1,1);
       if(['port','usine','tunnel'].includes(st.theme)){
         rect(-2,-4,12,8.5,dark?'#344858':'#4c6467');
         if(st.theme==='usine'&&i%2===0){
           circle(4.5,0,3.8,'#202f39');circle(4.5,-.4,3.65,'#99a9a2');circle(4.5,-.4,3.2,'#718786');circle(4.5,-.4,.74,'#c7cdbc')
         }else{
           let col=['#c76444','#9b9f82','#4c7b86','#365369'][Math.floor(noise(r)*4)];
           rect(.4,-3.3,9,3.8,'#132f3b');rect(0,-3.5,9,3.6,col);
           for(let k=1;k<9;k+=.85)rect(k,-3.45,.2,3.35,'#193d4a4a');
           rect(1,1.3,11,.4,'#acc4b8');rect(1,2.1,11,.35,'#718c8b')
         }
         if(dark){rect(-1.9,-4,1.2,8.8,'#233c4c');rect(-1.8,-2,.25,2.9,'#a4f0e2')}
       }else{
         for(let j=0;j<12;j++){
           let u=-1+noise(r+j)*11,v=noise(r*3+j)*8-4,b=.56+noise(r*4+j)*1.5;
           circle(u+.23,v+.55,b,'#102b33');circle(u,v,b,j%2?'#49696a':'#5f7772');circle(u-.16,v-.34,b*.67,'#78918a')
         }
         if(st.theme==='phare'&&(i+(side===1?10:0))%20===0){
           circle(3,0,3.4,'#354148');circle(3,0,2.92,'#ffefe0');circle(3,0,2.45,'#ba4934');
           circle(3,0,1.27,'#fdd29a');glow(3,0,7,'#ffd28999');
           g.save();g.translate(3,0);g.rotate(Math.sin(t*.6+i)*.5);
           poly([0,0,-36,-4,-36,4],'#ffeeab23');g.restore()
         }else if(st.theme==='epaves'&&i%4===0){
           g.rotate(.36);poly([-2,-3,2,-4,4,0,1,6,-1,4],'#874f3e','#d4a680',.13);rect(.1,-2,2,4,'#2c3c44')
         }else if(st.theme==='salines'&&i%2){rect(-1,-3,12,7,'#b28667');rect(-.8,-2.8,11.6,6.6,'#a35a48');rect(4,-2.8,.4,6.6,'#be826c')}
       }
       if(!(i%3)){circle(-2.8,0,.34,'#ffe9a8');glow(-2.8,0,2,'#ffd68a88')}
       g.restore()
     }
   }
   function buoy(x,y,col){
     glow(x,y,scale*2.7,col+'70');circle(x,y,scale*.79,'#071e2b');circle(x,y,scale*.61,col);
     circle(x,y-scale*.22,scale*.25,'#ffffff')
   }
   function block(a,b,y){
      if(a>=b)return;
      const x=X(a),w=(b-a)*scale;
      rect(x,y-scale*.5,w,scale*1.6,'#0e2634');rect(x,y-scale*.73,w,scale*1.2,'#ba503b');
      for(let j=0;j<w-scale;j+=scale*1.6)poly([x+j,y+scale*.46,x+j+scale*.56,y+scale*.46,x+j+scale,y-scale*.7,x+j+.5*scale,y-scale*.7],'#ffe1a1')
   }
   for(const [i,row] of tr.rows.entries()){
     if(!i||row.s<low||row.s>high)continue;
     const x=X(row.pos),y=Y(row.s),a=row.pos-row.half,b=row.pos+row.half;
     if(row.kind==='goal'){
        if(i<=p.i)continue;
        const col=row.radio===1?'#ffc078':'#64ffd8';
        buoy(X(a),y,col);buoy(X(b),y,col);
        rect(X(a),y-1,X(b)-X(a),2,col);
        circle(x,y,scale*(1.9+.15*Math.sin(t*5)),'#103b48');
        g.save();g.translate(x,y);g.rotate(Math.PI*.25);rect(-scale*.8,-scale*.8,1.6*scale,1.6*scale,col);g.restore();
        glow(x,y,scale*4,'#8effe975')
        if(row.radio!=null){
          g.font='bold 14px system-ui';g.textAlign='center';g.fillStyle=col;
          rect(x-12,y-scale*2-21,24,21,'#051c2a');g.fillStyle=col;g.fillText(row.radio?'B':'A',x,y-scale*2-5)
        }
     }else if(row.kind==='gate'){
        block(row.x-row.w,a,y);block(b,row.x+row.w,y);buoy(X(a),y,'#ff7049');buoy(X(b),y,'#ff7049');
     }else if(row.kind==='wreck'){block(a,b,y);buoy(x,y,'#ff7049')}
     else if(row.kind==='aid'&&i>p.i){
        glow(x,y,scale*5,'#ffcb5888');rect(x-scale,y-scale,2*scale,2*scale,'#ffd170');
        rect(x-scale*.74,y-scale*.2,1.48*scale,.4*scale,'#274044');rect(x-scale*.2,y-scale*.74,.4*scale,1.48*scale,'#274044')
     }
     if(i===tr.rows.length-1){
       for(let j=0;j<16;j++)rect(X(row.x-row.w+j*row.w/8),y,scale*row.w/8,5,j%2?'#173646':'#f9d79c')
     }
   }
   if(tr.operation&&p.s>=tr.initial_m){
     if(tr.operation.mode==='escorte'){
       poly([X(p.x),py,X(p.x+4),py],null,'#ffe095',2);boat(X(p.x+4),py,scale*.93,t,fast?5:3,p.turn||0)
     }
     if(tr.operation.mode==='sonar'){
       const reach=(p.pulse>0?58:14)*scale;
       rect(0,0,W,H,grad(py-reach,reach,[[0,'#051422fa'],[.37,'#0c25399f'],[1,'#0e334000']]));
       if(p.pulse>0){
         g.strokeStyle='#89efd9aa';g.lineWidth=2;g.beginPath();g.arc(X(p.x),py,scale*(2.5-p.pulse)*26,0,tau);g.stroke()
       }
     }
   }
   boat(X(p.x),py,scale*1.35,t,fast?5:3,p.turn||0);
   if(p.flash>0)rect(0,0,W,H,'rgba(250,88,36,'+p.flash*.26+')')
 }
 return {port,channel}
})();

/* Tetrad v4 / explicit pen ports. Pure geometry; no font outlines, serial or G-code. */
'use strict';
const CY=/^[А-Яа-яЁё]$/u, LA=/^[A-Za-z]$/, LCASE=/^[а-яёa-z]$/, script=c=>CY.test(c)?'cy':LA.test(c)?'la':'', norm=v=>{let l=Math.hypot(...v)||1;return [v[0]/l,v[1]/l]}, dot=(a,b)=>a[0]*b[0]+a[1]*b[1], sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],dist=(a,b)=>Math.hypot(...sub(a,b)),clamp=(n,a,b)=>Math.max(a,Math.min(b,n)), add=(a,b)=>[a[0]+b[0],a[1]+b[1]], round=n=>+n.toFixed(4);
const segdist=(p,a,b)=>{let v=sub(b,a),dd=dot(v,v),t=dd?clamp(dot(sub(p,a),v)/dd,0,1):0;return dist(p,[a[0]+t*v[0],a[1]+t*v[1]])};
// Geometry gate: reject true interior stroke intersections; only tiny terminal contact zones are exempt.
function cross2(a,b){return a[0]*b[1]-a[1]*b[0]}
function contact(a,b,c,d){
 if(Math.max(a[0],b[0])<Math.min(c[0],d[0])||Math.max(c[0],d[0])<Math.min(a[0],b[0])||Math.max(a[1],b[1])<Math.min(c[1],d[1])||Math.max(c[1],d[1])<Math.min(a[1],b[1]))return null;
 const h=sub(b,a),i=sub(d,c),den=cross2(h,i),q=sub(c,a);
 if(Math.abs(den)<1e-8){
  if(Math.abs(cross2(q,h))>1e-6)return null;
  const ll=dot(h,h);if(ll<1e-8)return null;
  const t0=dot(q,h)/ll,t1=dot(sub(d,a),h)/ll,lo=Math.max(0,Math.min(t0,t1)),hi=Math.min(1,Math.max(t0,t1));
  if(hi<lo)return null;return[a[0]+(lo+hi)*.5*h[0],a[1]+(lo+hi)*.5*h[1]];
 }
 const t=cross2(q,i)/den,u=cross2(q,h)/den;if(t< -1e-7||t>1+1e-7||u< -1e-7||u>1+1e-7)return null;return[a[0]+t*h[0],a[1]+t*h[1]];
}
function strokeCross(left,right,shift=0,exempt=[]){
 for(const a of left)for(const b of right){
  if(a.length<2||b.length<2)continue;
  for(let i=1;i<a.length;i++)for(let j=1;j<b.length;j++){
   const p=contact(a[i-1],a[i],[b[j-1][0]+shift,b[j-1][1]],[b[j][0]+shift,b[j][1]]);
   if(p&&!exempt.some(q=>dist(p,q)<27))return true;
  }
 }return false;
}
/* Shape-preserving vector smoothing. Exact route endpoints, sharp turns and junctions are locked. */
function bboxSeg(a,b){return [Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[0],b[0]),Math.max(a[1],b[1])]}
function boxHit(a,b,pad=0){return !(a[2]+pad<b[0]||b[2]+pad<a[0]||a[3]+pad<b[1]||b[3]+pad<a[1])}
function segmentList(p){return p.slice(1).map((b,i)=>({a:p[i],b,box:bboxSeg(p[i],b),i}))}
function intersectionCount(a,b=null){const aa=segmentList(a),bb=b?segmentList(b):aa,found=[];for(let i=0;i<aa.length;i++)for(let j=b?0:i+2;j<bb.length;j++){if(!b&&i===0&&j===bb.length-1&&dist(a[0],a.at(-1))<.001)continue;if(!boxHit(aa[i].box,bb[j].box))continue;let p=contact(aa[i].a,aa[i].b,bb[j].a,bb[j].b);if(p&&!found.some(q=>dist(p,q)<3))found.push(p)}return found.length}
function splitCubic(a,b,c,d){let mid=(u,v)=>[(u[0]+v[0])/2,(u[1]+v[1])/2],ab=mid(a,b),bc=mid(b,c),cd=mid(c,d),abc=mid(ab,bc),bcd=mid(bc,cd),m=mid(abc,bcd);return [[a,ab,abc,m],[m,bcd,cd,d]]}
function tessellate(a,b,c,d,tol,depth=0){if(depth>=8||Math.max(segdist(b,a,d),segdist(c,a,d))<=tol)return [d];let [l,r]=splitCubic(a,b,c,d);return tessellate(...l,tol,depth+1).concat(tessellate(...r,tol,depth+1))}
function protectNodes(p,others){let arc=[0],seg=segmentList(p),external=others.flatMap(segmentList);for(let i=1;i<p.length;i++)arc.push(arc.at(-1)+dist(p[i-1],p[i]));let locks=[];for(let i=0;i<p.length;i++){let q=p[i];if(i<2||i>=p.length-2||arc[i]<38||arc.at(-1)-arc[i]<38){locks.push(true);continue}let u=norm(sub(q,p[i-1])),v=norm(sub(p[i+1],q));if(dot(u,v)<.25){locks.push(true);continue}let box=[q[0],q[1],q[0],q[1]],near=external.some(s=>boxHit(box,s.box,22)&&segdist(q,s.a,s.b)<22);if(!near)for(let s of seg){if(Math.min(Math.abs(arc[i]-arc[s.i]),Math.abs(arc[i]-arc[s.i+1]))<62)continue;if(boxHit(box,s.box,20)&&segdist(q,s.a,s.b)<20){near=true;break}}locks.push(near)}return locks}
function rdpLocked(p,locks,tol){if(tol<=0||p.length<=2)return p;let keep=new Set([0,p.length-1]);for(let i=0;i<locks.length;i++)if(locks[i])keep.add(i);let anchors=[...keep].sort((a,b)=>a-b),todo=anchors.slice(1).map((b,i)=>[anchors[i],b]);while(todo.length){let [a,b]=todo.pop();if(b<=a+1)continue;let m=-1,d=tol;for(let i=a+1;i<b;i++){let e=segdist(p[i],p[a],p[b]);if(e>d){m=i;d=e}}if(m>=0){keep.add(m);todo.push([a,m],[m,b])}}return p.filter((q,i)=>keep.has(i))}
function localOptimize(p,others,soft,eco,size){if(p.length<4||(!soft&&!eco))return p;let locks=protectNodes(p,others),points=[p[0]],fixed=[true],tess=Math.max(.65,Math.min(3,.016/size));function push(q,lock=false){if(dist(q,points.at(-1))<1e-8){fixed[fixed.length-1] ||= lock;return}points.push(q);fixed.push(lock)}for(let i=1;i<p.length-1;i++){let q=p[i],L=dist(p[i-1],q),R=dist(q,p[i+1]),u=norm(sub(q,p[i-1])),v=norm(sub(p[i+1],q)),cos=dot(u,v);if(!soft||locks[i]||L<5||R<5||cos>.996){push(q,locks[i]);continue}let cut=Math.min(42,L*.44,R*.44)*soft/100;if(cut<1){push(q,locks[i]);continue}let a=[q[0]-u[0]*cut,q[1]-u[1]*cut],d=[q[0]+v[0]*cut,q[1]+v[1]*cut],b=[a[0]+u[0]*cut*.67,a[1]+u[1]*cut*.67],c=[d[0]-v[0]*cut*.67,d[1]-v[1]*cut*.67];push(a);for(let v of tessellate(a,b,c,d,tess))push(v)}push(p.at(-1),true);let out=rdpLocked(points,fixed,eco*.00038/size);
 // No new or lost self crossing, and no new/lost intersection with a separate run or mark.
 if(intersectionCount(p)!==intersectionCount(out)||others.some(x=>intersectionCount(p,x)!==intersectionCount(out,x)))return p;return out}
function smoothGeometry(runs,marks,soft=0,eco=0,size=3/428){if(!soft&&!eco)return runs;let result=runs.map(p=>p);for(let i=0;i<result.length;i++){const others=result.filter((p,j)=>j!==i).concat(marks);result[i]=localOptimize(result[i],others,soft,eco,size)}return result}

function validateLibrary(lib){
 if(lib.version!==4||!lib.chars||!lib.alts||!lib.glyphs||lib.unitsPerEm!==1000||!Number.isFinite(lib.xHeight)||lib.xHeight<=0)throw Error('Это не библиотека штрихов v4');
 for(let id of [...Object.values(lib.chars),...Object.values(lib.alts).flat()])if(!lib.glyphs[id])throw Error('Нет глифа '+id);
 const pt=p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite);
 function form(g,id){
  if(!(Number.isFinite(g.advance)&&g.advance>=0&&Array.isArray(g.strokes)&&g.plans?.length&&g.ports))throw Error('Неверные данные '+id);
  for(let p of Object.values(g.ports))if(!pt(p.xy)||!pt(p.tangent)||Math.hypot(...p.tangent)<.5)throw Error('Неверный порт '+id);
  for(let s of g.strokes)if(!s.p?.length||!s.p.every(pt))throw Error('Неверный штрих '+id);
  for(let plan of g.plans){
   if(plan.entry&&!g.ports[plan.entry]||plan.exit&&!g.ports[plan.exit])throw Error('Неизвестный порт '+id);
   for(let path of plan.runs)if(!path.length||!path.every(pt))throw Error('Неверный путь '+id);
   for(let [k,i,j] of [['entry',0,0],['exit',-1,-1]])if(plan[k]&&(!plan.runs.length||dist(g.ports[plan[k]].xy,plan.runs.at(i).at(j))>.001))throw Error('Порт не совпадает с концом маршрута '+id+':'+plan.id+':'+k);
  }
  if(!Array.isArray(g.marks)||g.marks.some(i=>!Number.isInteger(i)||i<0||i>=g.strokes.length))throw Error('Неверный индекс знака '+id);
 }
 for(let [id,g] of Object.entries(lib.glyphs)){form(g,id);if(g.initial)form(g.initial,id+':initial')}
 return true
}
function layout(lib,input,settings={}){
 const o={height:3,paper:148,slant:33,width:100,strength:72,alternates:true,connected:true,leading:3.1,softness:0,economy:0,...settings};if(!(o.height>=1.5&&o.height<=6&&o.paper>=100&&o.paper<=210&&o.width>=80&&o.width<=125&&o.slant>=18&&o.slant<=45&&o.strength>=0&&o.strength<=100&&o.softness>=0&&o.softness<=100&&o.economy>=0&&o.economy<=100))throw Error('Недопустимый размер или параметры письма');
 const size=o.height/lib.xHeight,shear=Math.tan(o.slant*Math.PI/180),w=o.width/100,z=o.connected?o.strength/100:0,ink=lib.glyphs,occ=new Map(),unavailable=new Set(),tokens=[];let atom=[],ty='';function flush(){if(atom.length)tokens.push({kind:'word',items:atom});atom=[];ty=''}
 function charItem(c){let base=lib.chars[c];if(!base){unavailable.add(c);return null}let list=[base,...(lib.alts[c]||[])],ct=occ.get(c)||0;occ.set(c,ct+1);let pref=o.alternates?ct%list.length:0;return {char:c,variants:o.alternates?list:[base],preferred:list[pref],ct}}
 for(let c of Array.from(input.normalize('NFC').replace(/\r/g,'').replace(/\t/g,'    '))){if(c==='\n'){flush();tokens.push({kind:'newline'});continue}if(!lib.chars[c]){unavailable.add(c);flush();continue}if([' ','\u00a0','\u2009'].includes(c)){flush();tokens.push({kind:'space',advance:ink[lib.chars[c]].advance*w});continue}if(script(c)){let s=script(c);if(ty&&ty!==s)flush();ty=s;atom.push(charItem(c))}else if(c==='\u0301'&&atom.length){atom[atom.length-1].stress=lib.chars[c]}else{flush();tokens.push({kind:'symbol',items:[charItem(c)]})}}
 flush();
 function T([x,y]){return [(x+shear*y)*w,y]};function tangent(v){return norm(T(v))}
 const forms=new Map(),pairs=new Map();
 function geometry(n,first=false){let base=ink[n],useInitial=!!(first&&base.initial),key=n+(useInitial?':initial':':medial');if(forms.has(key))return forms.get(key);let g=useInitial?{...base,...base.initial}:base,ps=g.plans.map(pl=>{let inP=g.ports[pl.entry],outP=g.ports[pl.exit];let marks=g.marks.map(i=>g.strokes[i].p.map(T)),runs=smoothGeometry(pl.runs.map(path=>path.map(T)),marks,o.softness,o.economy,size);return {n,g,context:useInitial?'initial':'medial',plan:pl.id,runs,marks,advance:g.advance*w,ip:inP?{...inP,p:T(inP.xy),v:tangent(inP.tangent)}:null,op:outP?{...outP,p:T(outP.xy),v:tangent(outP.tangent)}:null,cost:pl.weights,innerJoins:pl.innerJoins||0}});forms.set(key,ps);return ps}
 function candidate(item,useConnected,first=false){let n=item.preferred,g=(first&&ink[n].initial)?ink[n].initial:ink[n];if(!useConnected||z===0){let a=geometry(n,first).find(p=>p.plan===g.preferredPlan)||geometry(n,first)[0];return [{...a,bias:0,char:item.char}]}let available=[item.preferred,...item.variants.filter(x=>x!==item.preferred)].slice(0,4);let out=[];for(let key of available){let g=(first&&ink[key].initial)?ink[key].initial:ink[key],ps=geometry(key,first),minimum=Math.min(...ps.map(p=>p.cost));let candidates=ps.map(p=>({...p,bias:(p.cost-minimum)+Math.max(0,p.runs.length-1)*35+(key===item.preferred?0:105)+(p.plan===g.preferredPlan?-24:0),char:item.char})).sort((a,b)=>a.bias-b.bias);out.push(...candidates.slice(0,7))}return out}
 function bridge(a,b){
  if(!z||!a.op?.allow||!b.ip?.allow||!LCASE.test(b.char)||script(a.char)!==script(b.char)||!script(a.char))return null;
  const key=a.n+'/'+a.context+'/'+a.plan+'>'+b.n+'/'+b.context+'/'+b.plan;if(pairs.has(key))return pairs.get(key);
  let best=null,ref=lib.joinPrior[(a.char+b.char).toLowerCase()];const minY=-42-26*z,maxY=205+125*z,A=a.op.p;const uw=b.ip.p;
  if(A[1]<minY||uw[1]<minY||A[1]>maxY||uw[1]>maxY||Math.abs(A[1]-uw[1])>100+125*z){pairs.set(key,null);return null}
  if(!LCASE.test(a.char)&&(A[1]>195||A[0]-a.advance<-90)){pairs.set(key,null);return null}
  let shifts=[0,-24,-48,-72,-96,24,48,72,96];
  const preferSnap=(A[0]-uw[0]-a.advance)/w;
  if(Math.abs(A[1]-uw[1])<=22&&preferSnap>=-96&&preferSnap<=96)shifts.push(preferSnap);
  for(let kern of shifts){let off=a.advance+kern*w;if(off<a.advance*.76)continue;let B=[uw[0]+off,uw[1]],dx=B[0]-A[0],dy=B[1]-A[1],d=dist(A,B),v=norm(sub(B,A)),ta=dot(a.op.v,v),tb=dot(b.ip.v,v);if(dx<-5||dx>95+165*z||d>125+160*z)continue;if(d>35&&(ta<-.18-.20*z||tb<-.18-.20*z))continue;
   let path=[],snap=d<=22&&dot(a.op.v,b.ip.v)>-.18,control=[];
   if(snap){path=[B]}
   else{const len=Math.min(d*.34,76+18*z),smooth=t=>norm([Math.max(.18,t[0]),clamp(t[1],-.9,.9)]),u=smooth(a.op.v),v2=smooth(b.ip.v);let P=[A[0]+len*u[0],A[1]+len*u[1]],Q=[B[0]-len*v2[0],B[1]-len*v2[1]];if(dx>3){P[0]=clamp(P[0],A[0],A[0]+dx*.55);Q[0]=clamp(Q[0],B[0]-dx*.55,B[0])}control=[P,Q];if(o.economy){path=tessellate(A,P,Q,B,Math.max(.7,Math.min(4,(.012+o.economy*.0002)/size)));}else for(let i=1,n=Math.max(3,Math.min(18,Math.ceil(d/15)));i<=n;i++){let t=i/n,h=1-t;path.push([h*h*h*A[0]+3*h*h*t*P[0]+3*h*t*t*Q[0]+t*t*t*B[0],h*h*h*A[1]+3*h*h*t*P[1]+3*h*t*t*Q[1]+t*t*t*B[1]])}}
   // Only contact areas are exempt; do not paint across any other existing letter stroke or mark.
   let unsafe=false;if(!snap&&d>36){for(let p of path.slice(0,-1)){if(dist(p,A)<36||dist(p,B)<36)continue;for(let [f,shift] of [[a,0],[b,off]])for(let q of f.runs.concat(f.marks))for(let i=1;i<q.length;i++){if(segdist(p,[q[i-1][0]+shift,q[i-1][1]],[q[i][0]+shift,q[i][1]])<11+4*(1-z))unsafe=true}if(unsafe)break}}if(unsafe)continue;
   // Entire segment intersection, not just sampled points. Bodies also must remain separate.
   const left=a.runs.concat(a.marks),right=b.runs.concat(b.marks),wire=[A,...path];
   if(strokeCross(left,right,off,[A,B])||strokeCross(wire.length?[wire]:[],left,0,[A,B])||strokeCross(wire.length?[wire]:[],right,off,[A,B]))continue;
   if(!snap){const first=wire.find(p=>dist(p,A)>2)||B,last=[...wire].reverse().find(p=>dist(p,B)>2)||A,v0=norm(sub(first,A)),v1=norm(sub(B,last));if(dot(v0,a.op.v)<-.10||dot(v1,b.ip.v)<-.10||wire.some((p,i)=>i&&p[0]<wire[i-1][0]-4))continue;}
   let penalty=d*.54+Math.abs(dy)*.14+Math.abs(kern)*.72+Math.max(0,.20-ta)*57+Math.max(0,.20-tb)*57+(ref==null?Math.max(0,(A[1]+B[1])/2-195)*.22:Math.abs((A[1]+B[1])/2-ref)*.17)+(a.op.level!==b.ip.level?13:0)+(dx<0?35:0),gain=145+176*z-penalty+(snap?36:0);if(gain<=0)continue;let r={path,control,A,B,d,kern:kern*w,gain,snap,entry:b.ip.id,exit:a.op.id,level:a.op.level+'→'+b.ip.level};if(!best||r.gain>best.gain)best=r;
  }pairs.set(key,best);return best;
 }
 function solve(items,type){let C=items.map((x,i)=>candidate(x,type==='word',type==='word'&&i===0)),q=C[0].map((p,i)=>({cost:p.bias,prev:-1,wire:null})),layers=[q];for(let i=1;i<items.length;i++){let next=C[i].map((p,j)=>{let best={cost:Infinity,prev:-1,wire:null};for(let k=0;k<q.length;k++){let wire=type==='word'?bridge(C[i-1][k],p):null,cost=q[k].cost+p.bias-(wire?wire.gain:0);if(cost<best.cost)best={cost,prev:k,wire}}return best});layers.push(next);q=next}let k=q.reduce((best,p,i)=>p.cost<q[best].cost?i:best,0),plans=[],wires=[];for(let i=items.length-1;i>=0;i--){let p=layers[i][k];plans.unshift(C[i][k]);wires.unshift(p.wire);k=p.prev}
  // Convert all letter coordinates to a common word frame. Path order is writing order, marks last.
  let x=0,paths=[],marks=[],joins=[],baseCount=0,inner=0,used=[],trail=null,starts=[],lettersDebug=[];
  for(let i=0;i<plans.length;i++){let p=plans[i],wire=wires[i];if(i&&wire)x+=wire.kern;else if(i){const prev=plans[i-1],a=prev.runs.concat(prev.marks),b=p.runs.concat(p.marks);if(strokeCross(a,b,prev.advance,[])){for(const gap of [24,48,72,96,132,180,240,320,440,620]){if(!strokeCross(a,b,prev.advance+gap*w,[])){x+=gap*w;break}}}}starts.push(x);let project=q=>[q[0]+x,q[1]],R=p.runs.map(q=>q.map(project));lettersDebug.push({char:p.char,glyph:p.n,context:p.context,plan:p.plan,paths:p.runs.map(q=>q.map(project)),marks:p.marks.map(q=>q.map(project)),entry:p.ip?{xy:project(p.ip.p),v:p.ip.v,allow:p.ip.allow,level:p.ip.level}:null,exit:p.op?{xy:project(p.op.p),v:p.op.v,allow:p.op.allow,level:p.op.level}:null});baseCount+=p.g.strokes.length;inner+=p.innerJoins;used.push({char:p.char,glyph:p.n,context:p.context,plan:p.plan,entry:p.ip?.id||null,exit:p.op?.id||null,source:p.g.source?.kind||'unknown'});
   if(wire&&trail&&R.length){let off=starts[i-1],prev=trail[trail.length-1],nxt=R[0][0];let joinedPath=[];if(wire.snap){let mid=[(prev[0]+nxt[0])/2,(prev[1]+nxt[1])/2];trail[trail.length-1]=mid;R[0][0]=mid;joinedPath=[mid];}else{joinedPath=wire.path.map(q=>[q[0]+off,q[1]]);trail.push(...joinedPath)}let a=R.shift();trail.push(...(dist(trail[trail.length-1],a[0])<0.0001?a.slice(1):a));joins.push({pair:plans[i-1].char+p.char,points:wire.snap?[prev,joinedPath[0],nxt]:[prev,...joinedPath],snapped:wire.snap,level:wire.level,from:wire.exit,to:wire.entry,length:wire.d,kern:wire.kern});}
   for(let q of R){paths.push(q);trail=q}
   for(let q of p.marks)marks.push(q.map(project));if(items[i].stress){let accent=ink[items[i].stress];baseCount+=accent.strokes.length;for(let q of accent.strokes)marks.push(q.p.map(T).map(v=>[v[0]+x+p.advance,v[1]]));}
   x+=p.advance;
  }
  paths.push(...marks);let pts=paths.flat();let minX=Math.min(0,...pts.map(p=>p[0])),maxX=Math.max(x,...pts.map(p=>p[0]));return {paths,joins,marks:marks.length,baseCount,inner,variants:used,advance:Math.max(x,maxX),minX,maxX,lettersDebug};
 }
 const margin=8,lim=(o.paper-margin)/size,m=margin/size;let X=m,Y=margin+o.height*2.35,maxY=Y,paths=[],joins=[],lettersDebug=[],baselineList=[Y],stats={sourcePaths:0,pathCount:0,joiningPaths:0,snaps:0,curves:0,marks:0,internal:0,letters:0,variants:{},words:[],penTravelMm:0,penDrawMm:0};
 function newline(){X=m;Y+=o.height*o.leading;baselineList.push(Y)};
 function put(block){let off=X-Math.min(0,block.minX);for(let path of block.paths){let mm=path.map(([x,y])=>[round((off+x)*size),round(Y-y*size)]);paths.push(mm);for(let p of mm)maxY=Math.max(maxY,p[1])}for(let e of block.joins){joins.push({...e,points:e.points.map(([x,y])=>[round((off+x)*size),round(Y-y*size)])});if(e.snapped)stats.snaps++;else stats.curves++}let mm=q=>[round((off+q[0])*size),round(Y-q[1]*size)];for(let a of block.lettersDebug)lettersDebug.push({...a,paths:a.paths.map(p=>p.map(mm)),marks:a.marks.map(p=>p.map(mm)),entry:a.entry?{...a.entry,xy:mm(a.entry.xy),v:[a.entry.v[0],-a.entry.v[1]]}:null,exit:a.exit?{...a.exit,xy:mm(a.exit.xy),v:[a.exit.v[0],-a.exit.v[1]]}:null});stats.sourcePaths+=block.baseCount;stats.joiningPaths+=block.joins.length;stats.marks+=block.marks;stats.internal+=block.inner;for(let u of block.variants){stats.variants[u.glyph]=(stats.variants[u.glyph]||0)+1;stats.letters++}stats.words.push({word:block.variants.map(b=>b.char).join(''),routes:block.variants.map(b=>({glyph:b.glyph,context:b.context,plan:b.plan,entry:b.entry,exit:b.exit})),sourcePaths:block.baseCount,paths:block.paths.length,joins:block.joins.length,marks:block.marks});X=off+block.advance;}
 for(let t of tokens){if(t.kind==='newline'){newline();continue}if(t.kind==='space'){if(X>m+3)X+=t.advance;continue}let rem=t.items;while(rem.length){let block=solve(rem,t.kind),width=block.maxX-block.minX;if(X>m+3&&X+width>lim)newline();if(m+width>lim&&rem.length>1){let n=Math.max(1,Math.floor(rem.length*(lim-m)/width));while(n>1){block=solve(rem.slice(0,n),t.kind);if(m+block.maxX-block.minX<=lim)break;n--}if(n===1)block=solve(rem.slice(0,1),t.kind);put(block);rem=rem.slice(n);if(rem.length)newline();}else{put(block);break}}}
 let H=Math.max(26,Math.ceil(Math.max(maxY,Y+o.height)+margin));stats.pathCount=paths.length;stats.penLifts=Math.max(0,paths.length-1);for(let i=0;i<paths.length;i++){let p=paths[i];if(i)stats.penTravelMm+=dist(paths[i-1].at(-1),p[0]);for(let k=1;k<p.length;k++)stats.penDrawMm+=dist(p[k-1],p[k])}
 stats.penDrawMm=round(stats.penDrawMm);stats.penTravelMm=round(stats.penTravelMm);
 return {version:4,width:o.paper,height:H,paths,joins,lettersDebug,baselines:baselineList,missing:[...unavailable],stats,source:'axis-library-v4',options:o};
}
function pathD(path){return path.map((p,i)=>(i?'L':'M')+p[0]+' '+p[1]).join(' ')}
function svg(result){return '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="'+result.width+'mm" height="'+result.height+'mm" viewBox="0 0 '+result.width+' '+result.height+'">\n'+result.paths.map(p=>'<path d="'+pathD(p.length===1?[p[0],[round(p[0][0]+.02),p[0][1]]]:p)+'" stroke="#172c4b" stroke-width="0.24" fill="none" stroke-linecap="round" stroke-linejoin="round"/>').join('\n')+'\n</svg>'}
function scene(result){if(result.missing.length)throw Error('Нет начертаний: '+result.missing.join(' '));return {objects:[{id:'sasha-v4',name:'Тетрадь Саши · осевые траектории',visible:true,no_optimize:true,paths:result.paths}]}}
if(typeof module!=='undefined'&&module.exports)module.exports={layout,validateLibrary,svg,scene,pathD,smoothGeometry,intersectionCount};

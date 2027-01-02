window.__ModuleLoader__.load({id:'dsh-astrid-penlab',factory:require=>{const Scan=(function(){const module={exports:{}};/* Penlab • local geometry and topology. Zero dependencies. */
(function(root,f){if(typeof module!=='undefined'&&module.exports)module.exports=f();else root.PenScan=f()})(globalThis,function(){
'use strict';
const letters=['абвгдеёжзийклмнопрстуфхцчшщъыьэюя','АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ','abcdefghijklmnopqrstuvwxyz','ABCDEFGHIJKLMNOPQRSTUVWXYZ','0123456789.,:;!?«»()[]+-=/%№—–\'"…'].map(s=>Array.from(s));
letters.push(['щека','зубной','река','линия','чай','мама','союз','пульс','вход','нить','ямка','ручка']);
const titles=['Кириллица · строчные','Кириллица · прописные','Латиница · строчные','Латиница · прописные','Цифры и знаки','Связки · образец слов'];
const marks=[[12,12],[198,12],[198,285],[12,285]], dpi=5; // px/mm at recognition
function cells(n){const words=n===5,col=words?2:5,cw=180/col,rh=words?34:29;return letters[n].map((c,i)=>{const x=15+i%col*cw,y=37+Math.floor(i/col)*rh;return {c,x,y,w:cw,h:rh,roi:[x+1.6,y+5.3,cw-3.2,rh-7.3],baseline:y+rh-8.5}})}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
function pathsD(p){return p.map((a,i)=>(i?'L':'M')+a.map(v=>+v.toFixed(2)).join(' ')).join(' ')}
function sheet(n,demo=false){let s='<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297"><rect width="210" height="297" fill="white"/><g font-family="DejaVu Sans,Arial,sans-serif"><text x="19" y="13" font-size="3" letter-spacing=".8">ASTRID / PEN LAB</text><text x="19" y="23" font-size="6">'+esc(titles[n])+'</text><text x="19" y="29" font-size="2.8">Лист '+(n+1)+' / 6 · Печатать 100 % · Синяя или чёрная ручка. Не пересекать рамки.</text>';for(let [i,[x,y]] of marks.entries()){let h=i?2.3:3.1;s+='<rect x="'+(x-h)+'" y="'+(y-h)+'" width="'+h*2+'" height="'+h*2+'"/>'}for(let j=0;j<4;j++){let v=((n+1)>>(j%3))&1;if(j===3)v=(n+1).toString(2).split('1').length%2;s+='<rect x="'+(168+j*3)+'" y="23" width="2" height="2" fill="'+(v?'#000':'#fff')+'"/>'}for(const [i,t] of cells(n).entries()){s+='<rect x="'+t.x+'" y="'+t.y+'" width="'+t.w+'" height="'+t.h+'" fill="none" stroke="#a9b4c3" stroke-width=".22"/><text x="'+(t.x+1.5)+'" y="'+(t.y+3.6)+'" font-size="2.7">'+esc(t.c)+'</text><path d="M'+(t.x+1)+' '+t.baseline+'h'+(t.w-2)+'" stroke="#cddbea" stroke-width=".22"/>';if(demo&&n===0&&i<3){const p=[[[3,0],[6,-8],[9,-11],[13,-11],[14,-8],[11,-2],[7,0],[6,-2],[7,-6],[13,-10],[13,-3],[14,0],[18,-2]],[[3,-1],[5,-5],[6,-10],[13,-15],[17,-16],[12,-12],[7,-7],[6,-3],[8,0],[12,-1],[15,-4],[14,-8],[11,-9],[8,-6],[7,-3],[9,-1],[18,-2]],[[3,-1],[7,-3],[12,-8],[14,-14],[12,-15],[9,-12],[8,-7],[8,-2],[10,0],[14,-1],[16,-4],[14,-6],[11,-6],[9,-3],[16,-2]]][i].map(([x,y])=>[t.x+5+x,t.baseline+y*.72]);s+='<path d="'+pathsD(p)+'" fill="none" stroke="#22233a" stroke-width=".65" stroke-linecap="round" stroke-linejoin="round"/>'}}return s+'<text x="19" y="279" font-size="2.8">Вариант: ______   Дата: ___________   Для дополнительных вариантов заполните ещё одну копию.</text></g></svg>'}
function solve(A,b){A=A.map((r,i)=>[...r,b[i]]);for(let i=0;i<8;i++){let p=i;for(let j=i+1;j<8;j++)if(Math.abs(A[j][i])>Math.abs(A[p][i]))p=j;if(Math.abs(A[p][i])<1e-8)throw Error('Метки почти на одной прямой');[A[p],A[i]]=[A[i],A[p]];let d=A[i][i];for(let k=i;k<=8;k++)A[i][k]/=d;for(let j=0;j<8;j++)if(j!==i){let q=A[j][i];for(let k=i;k<=8;k++)A[j][k]-=q*A[i][k]}}return A.map(r=>r[8])}
function homography(src,dst){let A=[],b=[];for(let i=0;i<4;i++){let [x,y]=src[i],[u,v]=dst[i];A.push([x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]);b.push(u,v)}let h=solve(A,b);return (x,y)=>[(h[0]*x+h[1]*y+h[2])/(h[6]*x+h[7]*y+1),(h[3]*x+h[4]*y+h[5])/(h[6]*x+h[7]*y+1)]}
function comps(a,w,h,diag=false){let seen=new Uint8Array(a.length),queue=new Int32Array(a.length),out=[];for(let i=0;i<a.length;i++){if(!a[i]||seen[i])continue;let read=0,end=1;queue[0]=i;seen[i]=1;let minx=w,miny=h,maxx=0,maxy=0,sx=0,sy=0;while(read<end){let at=queue[read++],x=at%w,y=Math.floor(at/w);minx=Math.min(minx,x);maxx=Math.max(maxx,x);miny=Math.min(miny,y);maxy=Math.max(maxy,y);sx+=x;sy+=y;for(let yy=Math.max(0,y-1);yy<=Math.min(h-1,y+1);yy++)for(let xx=Math.max(0,x-1);xx<=Math.min(w-1,x+1);xx++){if(!diag&&xx!==x&&yy!==y)continue;let k=yy*w+xx;if(a[k]&&!seen[k]){queue[end++]=k;seen[k]=1}}}out.push({x:sx/end,y:sy/end,w:maxx-minx+1,h:maxy-miny+1,n:end})}return out}
function markers(img){const {width:w,height:h,data}=img,m=new Uint8Array(w*h);for(let i=0;i<m.length;i++){let x=i%w,y=Math.floor(i/w);if((x<w*.29||x>w*.71)&&(y<h*.3||y>h*.7)&&Math.max(data[4*i],data[4*i+1],data[4*i+2])<125)m[i]=1}let cand=comps(m,w,h).filter(q=>q.w>=4&&q.h>=4&&q.w<w*.13&&q.h<h*.13&&q.n/(q.w*q.h)>.68&&q.w/q.h>.55&&q.w/q.h<1.8);let q=[[0,0],[1,0],[1,1],[0,1]].map(([rx,ry])=>cand.filter(c=>(c.x>w/2)==!!rx&&(c.y>h/2)==!!ry).sort((a,b)=>{function score(c){let expected=w*.023;return Math.abs(Math.log(c.w/expected))*.4+Math.hypot(c.x/w-(rx?.94:.06),c.y/h-(ry?.96:.04))*3-c.n/(c.w*c.h)*.7}return score(a)-score(b)})[0]);if(q.some(x=>!x))return null;let areas=q.map(c=>c.n);let largest=areas.indexOf(Math.max(...areas));if(largest!==0)return null;return q.map(c=>[c.x,c.y])}
function warp(img,corners){const T=homography(marks,corners),w=210*dpi,h=297*dpi,G=new Uint8Array(w*h);for(let y=0;y<h;y++)for(let x=0;x<w;x++){let [a,b]=T((x+.5)/dpi,(y+.5)/dpi),i=(Math.min(img.height-1,Math.round(b))*img.width+Math.min(img.width-1,Math.round(a)))*4;G[y*w+x]=a<0||b<0||a>=img.width||b>=img.height?255:(img.data[i]*.29+img.data[i+1]*.59+img.data[i+2]*.12)}return {width:w,height:h,gray:G}}
function code(w){const t=[];for(let j=0;j<4;j++){let k=0;for(let dy=-2;dy<=2;dy++)for(let dx=-2;dx<=2;dx++)k+=w.gray[(24*dpi+dy)*w.width+(169+j*3)*dpi+dx];t.push(k/25<145?1:0)}const n=t[0]+2*t[1]+4*t[2];return n>=1&&n<=6&&t[3]===(n.toString(2).split('1').length%2)?n-1:-1}
function thin(a,w,h){a=a.slice();let removed;do{removed=0;for(let phase=0;phase<2;phase++){let list=[];for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){let i=y*w+x;if(!a[i])continue;const s=[a[i-w],a[i-w+1],a[i+1],a[i+w+1],a[i+w],a[i+w-1],a[i-1],a[i-w-1]];let count=0,runs=0;for(let j=0;j<8;j++){count+=s[j];if(!s[j]&&s[(j+1)%8])runs++}if(count<2||count>6||runs!==1)continue;if(phase===0?(s[0]*s[2]*s[4]||s[2]*s[4]*s[6]):(s[0]*s[2]*s[6]||s[0]*s[4]*s[6]))continue;list.push(i)}for(const i of list)a[i]=0;removed+=list.length}}while(removed>0);return a}
function graph(a,w,h){const pts=[],neighbors=new Map;for(let i=0;i<a.length;i++)if(a[i]){pts.push(i);let x=i%w,y=Math.floor(i/w),v=[];for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){let xx=x+dx,yy=y+dy;if((!dx&&!dy)||xx<0||xx>=w||yy<0||yy>=h||!a[yy*w+xx])continue;if(dx&&dy&&(a[y*w+xx]||a[yy*w+x]))continue;v.push(yy*w+xx)}neighbors.set(i,v)}const paths=[],used=new Set,edge=(u,v)=>Math.min(u,v)*a.length+Math.max(u,v);function trace(start,next){let p=[start],u=start,v=next;while(!used.has(edge(u,v))){used.add(edge(u,v));p.push(v);let ns=neighbors.get(v);if(ns.length!==2)break;let nxt=ns[0]===u?ns[1]:ns[0];u=v;v=nxt}if(p.length>1)paths.push(p)}for(const u of pts){let ns=neighbors.get(u);if(ns.length===0)paths.push([u]);if(ns.length!==2)for(const v of ns)trace(u,v)}for(const u of pts)for(const v of neighbors.get(u))trace(u,v);return paths.map(p=>p.map(i=>[i%w,Math.floor(i/w)]))}
function rdp(p,tol=.65){if(p.length<3)return p;const keep=new Uint8Array(p.length),stack=[[0,p.length-1]];keep[0]=keep[p.length-1]=1;while(stack.length){let [l,r]=stack.pop(),[x,y]=p[l],dx=p[r][0]-x,dy=p[r][1]-y,len=dx*dx+dy*dy,m=tol*tol,k=-1;for(let i=l+1;i<r;i++){let a=p[i][0]-x,b=p[i][1]-y,t=len?Math.max(0,Math.min(1,(a*dx+b*dy)/len)):0,d=(a-t*dx)**2+(b-t*dy)**2;if(d>m){m=d;k=i}}if(k>=0){keep[k]=1;stack.push([l,k],[k,r])}}return p.filter((_,i)=>keep[i])}
function extract(warp,t,threshold=146){let [X,Y,W,H]=t.roi.map(v=>Math.round(v*dpi)),a=new Uint8Array(W*H),g=new Uint8Array(W*H);for(let y=0;y<H;y++)for(let x=0;x<W;x++){let i=y*W+x;g[i]=warp.gray[(Y+y)*warp.width+X+x];a[i]=x&&y&&x<W-1&&y<H-1&&g[i]<threshold?1:0}let gray=[...g].sort((a,b)=>a-b);const white=gray[Math.floor(gray.length*.85)]; // compensate for uniform exposure; cap protects pale rules
const th=Math.min(threshold,white-55);for(let i=0;i<a.length;i++)if(g[i]>=th)a[i]=0;let paths=graph(thin(a,W,H),W,H).filter(p=>p.length>1||a.reduce((s,n)=>s+n,0)>2).map(p=>rdp(p));if(!paths.length)return null;let xmin=Infinity,xmax=-Infinity;for(let p of paths)for(let [x] of p){xmin=Math.min(xmin,x);xmax=Math.max(xmax,x)}const unitsPerPx=1000/(14*dpi);return {p:paths.map(p=>p.map(([x,y])=>[Math.round((x-xmin)*unitsPerPx+25),Math.round((t.baseline*dpi-Y-y)*unitsPerPx)])),w:Math.max(115,Math.round((xmax-xmin)*unitsPerPx+95)),entry:null,exit:null,reviewed:false,sourceCrop:{w:W,h:H,xmin,base:t.baseline*dpi-Y,upp:unitsPerPx},gray:g}}
return {letters,titles,marks,dpi,cells,sheet,pathsD,esc,homography,markers,warp,code,thin,graph,rdp,extract};
});

return module.exports})();const Profile=(function(){const module={exports:{}};/* Penlab • editable centreline profiles and legacy adapters. */
(function(root,f){if(typeof module!=='undefined'&&module.exports)module.exports=f();else root.PenProfile=f()})(globalThis,function(){
'use strict';const cp=o=>JSON.parse(JSON.stringify(o)),r=x=>Math.round(x*1000)/1000,pt=q=>Array.isArray(q)&&q.length===2&&q.every(v=>Number.isFinite(v)&&Math.abs(v)<1e6),own=(o,k)=>Object.hasOwn(o,k);
function blank(){return {format:'astrid.penlab',schema:1,unitsPerEm:1000,chars:{},alts:{},glyphs:{},samples:[]}}
function valid(g){if(!g||!Number.isFinite(g.w)||g.w<0||g.w>50000||!Array.isArray(g.p)||g.p.length>2000||g.p.some(p=>!Array.isArray(p)||!p.length||p.length>50000||!p.every(pt)))throw Error('Неверные штрихи или ширина глифа');if(g.marks!==undefined&&(!Array.isArray(g.marks)||g.marks.some(i=>!Number.isInteger(i)||!g.p[i])||new Set(g.marks).size!==g.marks.length))throw Error('Неверные отдельные штрихи');for(let k of ['entry','exit'])if(g[k]!==null&&g[k]!==undefined&&(!Number.isInteger(g[k])||!g.p[g[k]]||g.marks?.includes(g[k])))throw Error('Нет штриха порта '+k);return g}
function read(o){if(!o||!o.chars||!o.glyphs||Object.keys(o.glyphs).length>6000)throw Error('Неизвестный формат или слишком большой профиль');let q=blank(),t=Math.tan((o.defaultSlant??33)*Math.PI/180);for(const [k,g] of Object.entries(o.glyphs)){if(['__proto__','prototype','constructor'].includes(k))throw Error('Недопустимый ID');if(g.strokes&&o.version===4){let a=g.plans?.find(v=>v.id===g.preferredPlan)||g.plans?.[0],arr=a?.runs||g.strokes.filter(s=>s.role!=='mark').map(s=>s.p);let p=[...arr,...(g.marks||[]).map(i=>g.strokes[i].p)].map(s=>s.map(([x,y])=>[r(x+t*y),y]));q.glyphs[k]=valid({w:g.advance,p,entry:g.ports?.[a?.entry]?.allow===true?0:null,exit:g.ports?.[a?.exit]?.allow===true?arr.length-1:null,marks:(g.marks||[]).map((_,i)=>arr.length+i),reviewed:true})}else q.glyphs[k]=cp(valid({w:g.w,p:g.p,entry:g.entry??null,exit:g.exit??null,marks:g.marks||[],reviewed:g.reviewed!==false}))}for(const [c,k] of Object.entries(o.chars)){if(Array.from(c).length!==1||!own(q.glyphs,k))throw Error('Некорректная таблица символов');q.chars[c]=k;let al=o.alts?.[c]||[];if(!Array.isArray(al)||al.some(s=>!own(q.glyphs,s)))throw Error('Некорректный вариант');q.alts[c]=[...new Set(al.filter(s=>s!==k))]}if(Array.isArray(o.samples))q.samples=o.samples.filter(s=>typeof s.text==='string'&&s.text.length<30&&s.glyph?.p).slice(0,200).map(s=>({text:s.text,glyph:valid(s.glyph)}));return q}
function add(lib,c,g,replace=false){g=cp(valid(g));delete g.gray;delete g.sourceCrop;if(Array.from(c).length!==1){lib.samples.push({text:c,glyph:g});return}let id='uni'+c.codePointAt(0).toString(16).padStart(4,'0'),base=lib.chars[c];if(!base){lib.chars[c]=id;lib.alts[c]=[];}else if(replace)id=base;else {id=base+'.alt'+((lib.alts[c]||[]).length+1);(lib.alts[c]??=[]).push(id)}lib.glyphs[id]=g}
function simple(lib){return {chars:{...lib.chars},alts:cp(lib.alts),glyphs:Object.fromEntries(Object.entries(lib.glyphs).map(([k,g])=>[k,{w:g.w,p:g.p}]))}}
function ductus(lib){let out={version:4,revision:'penlab-1.0',unitsPerEm:1000,xHeight:428,coordinateSystem:'x right, y up, baseline=0',defaultSlant:33,chars:{...lib.chars},alts:cp(lib.alts),glyphs:{},joinPrior:{},sourceDescription:'Paper cells reviewed in ASTRID Pen Lab.'};let t=Math.tan(33*Math.PI/180);for(let [id,g] of Object.entries(lib.glyphs)){let p=g.p.map(s=>s.map(([x,y])=>[r(x-y*t),y]));let eligible=(i)=>Number.isInteger(i)&&p[i]?.length>1,entry=eligible(g.entry)?g.entry:null,exit=eligible(g.exit)?g.exit:null;if(entry!==null&&entry===exit&&p.length>1){/* other components become delayed detached marks */}let idx=p.map((_,i)=>i),body,marks=(g.marks||[]).filter(i=>i!==entry&&i!==exit);if(entry!==null&&entry===exit){body=[entry];marks=idx.filter(i=>i!==entry)}else {body=idx.filter(i=>i!==entry&&i!==exit&&!marks.includes(i));if(entry!==null)body.unshift(entry);if(exit!==null)body.push(exit)}let ports={};for(const [role,i] of [['in',entry],['out',exit]])if(i!==null){let pp=p[i],at=role==='in'?pp[0]:pp.at(-1),v=role==='in'?pp.find(e=>e[0]!==at[0]||e[1]!==at[1]):[...pp].reverse().find(e=>e[0]!==at[0]||e[1]!==at[1]);if(!v)continue;let dx=role==='in'?v[0]-at[0]:at[0]-v[0],dy=role==='in'?v[1]-at[1]:at[1]-v[1],l=Math.hypot(dx,dy);ports[role]={id:role,role,stroke:i,orientation:'forward',endpoint:role==='in'?'start':'end',xy:at,tangent:[dx/l,dy/l],level:at[1]<170?'low':at[1]<390?'middle':'high',allow:true,review:g.reviewed?'manual':'auto',confidence:g.reviewed?'confirmed':'estimated'}}let plan={runs:body.map(i=>p[i]),penLifts:Math.max(0,body.length-1),weights:0,route:body.map(stroke=>({stroke,reverse:false})),innerJoins:0,id:'p0',entry:ports.in?'in':null,exit:ports.out?'out':null};let c=Object.keys(lib.chars).find(c=>lib.chars[c]===id||lib.alts[c]?.includes(id))||'';out.glyphs[id]={char:c,advance:g.w,strokes:p.map((s,i)=>({id:i,role:marks.includes(i)?'mark':'body',p:s})),ports,plans:[plan],marks,preferredPlan:'p0'}}if(!out.chars[' ']){let id='penlab.space';out.chars[' ']=id;out.alts[' ']=[];out.glyphs[id]={char:' ',advance:330,strokes:[],marks:[],ports:{},preferredPlan:'p0',plans:[{runs:[],penLifts:0,weights:0,route:[],innerJoins:0,id:'p0',entry:null,exit:null}]}}return out}
return {blank,read,valid,add,simple,ductus}
});

return module.exports})();const Layout=(function(){const module={exports:{}};/* PenLab paginated notebook. CJS and a dependency-free browser module. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.PenLayout = factory();
})(globalThis, function () {
  'use strict';
  const FORMAT = 'penlab.note/1', EPS = 1e-8;
  const LIMIT = Object.freeze({blocks:600,chars:32000,glyphs:3000,profilePoints:250000,
    diagramPoints:25000,pagePoints:150000,pages:256,rows:10000});
  class PenLayoutError extends Error {
    constructor(code, message, details = {}) { super(message); this.name='PenLayoutError'; this.code=code; this.details=details; }
  }
  function fail(code, message, details) { throw new PenLayoutError(code,message,details); }
  const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
  function obj(o, at) { if(!o || typeof o!=='object' || Array.isArray(o)) fail('BAD_OBJECT',at+': нужен объект'); return o; }
  function keys(o,allowed,at) { obj(o,at); for(const k of Object.keys(o)) if(!allowed.includes(k)) fail('UNKNOWN_FIELD',at+': неизвестное поле '+k); return o; }
  function num(v,min,max,at) { if(!Number.isFinite(v)||v<min||v>max) fail('BAD_NUMBER',at+': число вне диапазона '+min+'…'+max);return v; }
  function opt(o,k,d,min,max,at=k) { return own(o,k)?num(o[k],min,max,at):d; }
  function integer(v,min,max,at) {num(v,min,max,at);if(!Number.isSafeInteger(v))fail('BAD_INTEGER',at+': нужно целое число');return v;}
  function bool(v,at) { if(typeof v!=='boolean')fail('BAD_BOOLEAN',at+': нужно true или false');return v; }
  function arr(a,min,max,at) { if(!Array.isArray(a)||a.length<min||a.length>max)fail('BAD_ARRAY',at+': недопустимое число элементов');return a; }
  const dict=(o,k)=>own(o,k)?o[k]:undefined;
  const round=n=>Math.round(n*1e6)/1e6;
  function normalizeDraft(value) {
    const d=keys(value,['format','title','page','style','blocks'],'draft');
    if(own(d,'format') && d.format!==FORMAT)fail('BAD_FORMAT','Поддерживается '+FORMAT);
    const page=keys(own(d,'page')?d.page:{},['widthMm','heightMm','marginMm'],'page');
    const style=keys(own(d,'style')?d.style:{},['emMm','lineGapMm','blockGapMm','trackingMm','inkMm','seed','joinWriting'],'style');
    let chars=0, diagramPoints=0;
    function str(v,at,limit) {
      if(typeof v!=='string'||v.length>2*limit||!v.trim()||/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\u202a-\u202e\u2066-\u2069]/u.test(v))fail('BAD_TEXT',at+': нужен непустой текст без управляющих кодов');
      v=v.normalize('NFC').replace(/\r\n?/g,'\n').replace(/[\u2028\u2029]/g,'\n').trim();
      const n=[...v].length;if(n>limit||(chars+=n)>LIMIT.chars)fail('TEXT_LIMIT','Слишком много текста; разделите документ');return v;
    }
    const widthMm=opt(page,'widthMm',210,40,600),heightMm=opt(page,'heightMm',297,40,840),marginMm=opt(page,'marginMm',15,0,100);
    if(widthMm-2*marginMm<10||heightMm-2*marginMm<10)fail('PAGE_INTERIOR','Поля не оставляют рабочей области минимум 10 × 10 мм');
    const normalized={format:FORMAT};
    if(own(d,'title'))normalized.title=str(d.title,'title',160);
    normalized.page={widthMm,heightMm,marginMm};
    normalized.style={emMm:opt(style,'emMm',5.5,1,30),lineGapMm:opt(style,'lineGapMm',1.45,0,25),blockGapMm:opt(style,'blockGapMm',2.4,0,50),
      trackingMm:opt(style,'trackingMm',0.05,0,5),inkMm:opt(style,'inkMm',0.35,0.05,3),
      seed:integer(own(style,'seed')?style.seed:1,0,4294967295,'seed'),
      joinWriting:own(style,'joinWriting')?bool(style.joinWriting,'style.joinWriting'):true};
    const types={heading:['text','emMm'],paragraph:['text','emMm'],formula:['text','emMm'],list:['items','ordered','emMm'],
      diagram:['widthMm','heightMm','paths'],space:['heightMm']};
    normalized.blocks=arr(d.blocks,1,LIMIT.blocks,'blocks').map((b,i)=>{
      const at='blocks['+i+']';obj(b,at);if(typeof b.type!=='string'||!own(types,b.type))fail('BLOCK_TYPE',at+': неизвестный тип блока');
      keys(b,['type','align','indentMm','newPage',...types[b.type]],at);
      const n={type:b.type};
      if(own(b,'newPage'))n.newPage=bool(b.newPage,at+'.newPage');
      if(own(b,'align')){if(!['left','right','center'].includes(b.align))fail('BAD_ALIGN',at+': align = left, center или right');n.align=b.align;}
      if(own(b,'indentMm'))n.indentMm=num(b.indentMm,0,widthMm-2*marginMm-1,at+'.indentMm');
      if(own(b,'emMm'))n.emMm=num(b.emMm,1,45,at+'.emMm');
      if(['heading','paragraph','formula'].includes(b.type)) n.text=str(b.text,at+'.text',LIMIT.chars);
      if(b.type==='list'){
        n.items=arr(b.items,1,600,at+'.items').map((t,j)=>str(t,at+'.items['+j+']',LIMIT.chars));
        if(own(b,'ordered'))n.ordered=bool(b.ordered,at+'.ordered');
      }
      if(b.type==='diagram'||b.type==='space') n.heightMm=num(b.heightMm,0.25,840,at+'.heightMm');
      if(b.type==='diagram'){
        n.widthMm=num(b.widthMm,0.25,600,at+'.widthMm');
        n.paths=arr(b.paths,1,3000,at+'.paths').map((p,j)=>arr(p,2,10000,at+'.paths['+j+']').map(pt=>{
          if(++diagramPoints>LIMIT.diagramPoints)fail('DIAGRAM_LIMIT','Слишком много точек схем');
          arr(pt,2,2,at+'.point');
          return [num(pt[0],0,n.widthMm,at+'.x'),num(pt[1],0,n.heightMm,at+'.y')];
        }));
      }
      return n;
    });
    return normalized;
  }
  // Accept both a simple centerline map and the owner's full Ductus map.
  // Optional profile metadata is not copied into a draft or into tool results.
  function readProfile(profile,joinWriting=true) {
    if(profile===undefined||profile===null)return null;
    const p=obj(profile,'profile'),chars=obj(p.chars,'profile.chars'),glyphs=obj(p.glyphs,'profile.glyphs');
    if(own(p,'unitsPerEm')&&p.unitsPerEm!==1000)fail('PROFILE_UNITS','Ожидается 1000 единиц на em');
    const alt=own(p,'alts')?obj(p.alts,'profile.alts'):{}, map=new Map(), samples=new Map();
    const ids=Object.keys(glyphs);
    if(ids.length>LIMIT.glyphs||Object.keys(chars).length>LIMIT.glyphs||Object.keys(alt).length>LIMIT.glyphs)fail('PROFILE_LIMIT','Слишком много глифов или сопоставлений');
    let points=0;
    for(const id of ids){
      if(!id.length||id.length>128)fail('GLYPH_ID','Некорректный идентификатор глифа');
      const g=obj(glyphs[id],'glyph '+id),w=num(own(g,'w')?g.w:g.advance,0,8000,'advance '+id);
      const shear=!own(g,'p')&&own(p,'defaultSlant')?Math.tan(num(p.defaultSlant,-70,70,'defaultSlant')*Math.PI/180):0;
      const flat=own(g,'p'),original=flat?arr(g.p,0,1024,id+'.p'):
        arr(g.strokes,0,1024,id+'.strokes').map(s=>obj(s,'stroke').p);
      let runs=original,marks=[],entry=false,exit=false,entryPort,exitPort;
      if(joinWriting&&flat&&(g.entry!=null||g.exit!=null)){
        // Compact editable profile: entry refers to the first point of the
        // selected stroke, exit to the last. Route follows the editor's rule.
        const port=k=>g[k]==null?null:integer(g[k],0,original.length-1,id+'.'+k);
        const first=port('entry'),last=port('exit');
        const detached=new Set(own(g,'marks')?arr(g.marks,0,original.length,id+'.marks').map(i=>integer(i,0,original.length-1,id+'.mark')):[]);
        if(detached.has(first)||detached.has(last))fail('PORT_MARK','Нельзя соединять надстрочный знак: '+id);
        if(first!==null&&first===last){runs=[original[first]];marks=original.filter((_,i)=>i!==first);}
        else {
          const order=original.map((_,i)=>i).filter(i=>i!==first&&i!==last&&!detached.has(i));
          if(first!==null)order.unshift(first);if(last!==null)order.push(last);
          runs=order.map(i=>original[i]);marks=original.filter((_,i)=>detached.has(i));
        }
        entry=first!==null;exit=last!==null;
      }else if(joinWriting&&!flat&&Array.isArray(g.plans)&&g.plans.length){
        // Native route order and mark index list are supplied by the source.
        // Never invent a route or accept an unapproved or detached port.
        const pl=g.plans.find(q=>q&&q.id===g.preferredPlan)||g.plans[0];
        obj(pl,'route '+id);
        runs=arr(pl.runs,0,1024,id+'.runs');
        marks=arr(g.marks||[],0,original.length,id+'.marks').map(i=>original[integer(i,0,original.length-1,id+'.mark')]);
        function nativePort(k){
          if(!pl[k])return;
          const port=obj(dict(obj(g.ports,'ports '+id),pl[k]),id+'.'+k);
          if(port.allow!==true)return;
          if(port.role!==(k==='entry'?'in':'out')||!Number.isInteger(port.stroke)||port.stroke<0||port.stroke>=original.length||
            (g.marks||[]).includes(port.stroke)||g.strokes[port.stroke].role==='mark')return;
          return port;
        }
        entryPort=nativePort('entry');exitPort=nativePort('exit');
        entry=!!entryPort;exit=!!exitPort;
      }
      let xlo=0,xhi=w,top=0,bottom=0,pts=0;
      const paths=[...runs,...marks];
      // Validate original geometry as well, even when a native route differs.
      function measure(ps,measureBounds){
        for(const path of ps){arr(path,1,20000,'glyph stroke');for(const pt of path){
          if(++points>LIMIT.profilePoints)fail('PROFILE_LIMIT','Слишком много точек профиля');
          arr(pt,2,2,'glyph point');const y=num(pt[1],-8000,8000,'glyph y'), x=num(pt[0],-8000,8000,'glyph x')+shear*y;
          if(measureBounds){xlo=Math.min(xlo,x);xhi=Math.max(xhi,x);top=Math.max(top,y);bottom=Math.max(bottom,-y);pts++;}
        }}
      }
      if(runs!==original)measure(original,false);
      measure(paths,true);
      function endpoint(k,allowed,port){
        if(!allowed||!runs.length)return false;
        const path=k==='entry'?runs[0]:runs.at(-1),pt=k==='entry'?path[0]:path.at(-1);
        if(port){
          arr(port.xy,2,2,id+'.port.xy');const x=num(port.xy[0],-8000,8000,'port x'),y=num(port.xy[1],-8000,8000,'port y');
          if(Math.hypot(x-pt[0],y-pt[1])>.001)return false;
        }
        // A degenerate dot or a path without direction cannot be a connector.
        return path.some(q=>Math.hypot(q[0]-pt[0],q[1]-pt[1])>1e-6);
      }
      entry=endpoint('entry',entry,entryPort);exit=endpoint('exit',exit,exitPort);
      samples.set(id,{w,xlo,xhi,top,bottom,paths,runs,marks,pts,shear,entry,exit});
    }
    for(const ch of Object.keys(alt))if(!own(chars,ch))fail('BAD_ALTS','У альтернатив отсутствует основное соответствие: '+ch);
    for(const ch of Object.keys(chars)){
      if([...ch].length!==1)fail('CHAR_KEY','Ключ chars должен быть одним символом');
      const raw=[chars[ch],...arr(dict(alt,ch)===undefined?[]:alt[ch],0,128,'alts '+ch)], variants=[];
      for(const id of raw){
        if(typeof id!=='string'&&!Number.isSafeInteger(id))fail('GLYPH_ID','Неверный ID для '+ch);
        const g=samples.get(String(id));
        if(!g)fail('DANGLING_GLYPH','Нет контура '+id+' для символа '+ch,{char:ch,id});
        if((g.pts||/\s/u.test(ch))&&!variants.includes(g))variants.push(g);
      }
      if(variants.length)map.set(ch,variants);
    }
    return map;
  }
  function textRuns(b){
    if(b.type==='list')return b.items.map((s,i)=>b.ordered?(i+1)+'. '+s:s);
    return own(b,'text')?[b.text]:[];
  }
  function diagnostics(d,p) {
    const missing=new Map();let total=0,supported=0;
    for(const b of d.blocks)for(const text of textRuns(b))for(const ch of text)if(!/\s/u.test(ch)){
      total++;if(p){if(p.has(ch))supported++;else missing.set(ch,(missing.get(ch)||0)+1);}
    }
    return {exact:!!p&&!missing.size,hasProfile:!!p,totalGlyphs:total,supportedGlyphs:supported,
      missingGlyphs:Array.from(missing,([char,count])=>({char,count})),joinWriting:d.style.joinWriting,mode:!p?'estimated':missing.size?'mixed':'measured'};
  }
  function coverage(draft,profile) {const d=normalizeDraft(draft);return diagnostics(d,readProfile(profile,d.style.joinWriting));}
  function select(seed,block,idx,variants){
    let u=(seed ^ Math.imul(block+1,0x85ebca6b)^Math.imul(idx+1,0x9e3779b9))>>>0;
    u=Math.imul(u^(u>>>16),0x7feb352d);u=Math.imul(u^(u>>>15),0x846ca68b);
    return variants[((u^(u>>>16))>>>0)%variants.length];
  }
  const fallback=c=>({w:/[ilI1.,:;!|]/u.test(c)?320:/[ЖжШшЩщWM]/u.test(c)?850:600,xlo:0,top:780,bottom:260});
  function makeLayout(d,profile,diag) {
    const {widthMm:W,heightMm:H,marginMm:M}=d.page,{lineGapMm:LG,blockGapMm:BG,trackingMm:track,inkMm:ink,seed}=d.style;
    const usable=W-2*M,usableH=H-2*M,logical=[];let splits=0;
    const addRow=r=>{if(logical.length>=LIMIT.rows)fail('ROW_LIMIT','Слишком много строк');logical.push(r);};
    for(let bi=0;bi<d.blocks.length;bi++){
      const b=d.blocks[bi], type=b.type, indent=b.indentMm||0, avail=usable-indent;
      const start=logical.length, align=b.align||(type==='formula'?'center':'left');
      const placeX=w=>M+indent+(align==='center'?(avail-w)/2:align==='right'?avail-w:0);
      if(type==='space'||type==='diagram'){
        const w=type==='space'?avail:b.widthMm+ink,h=type==='space'?b.heightMm:b.heightMm+ink;
        if(w>avail+EPS)fail('DIAGRAM_WIDTH','Схема шире доступной полосы, включая толщину пера',{blockIndex:bi,requiredMm:round(w),availableMm:round(avail)});
        addRow({type,bi,w,h,x:placeX(w),paths:b.paths});
      }else{
        const em=b.emMm||d.style.emMm*(type==='heading'?1.36:1),s=em/1000;
        const isList=type==='list',bullet=isList&&!b.ordered;
        const marker=bullet?Math.max(em*.85,ink*3):0;
        const cap=avail-marker-ink;
        if(cap<=0)fail('NARROW_BLOCK','Не хватает места для строки',{blockIndex:bi});
        let idx=0;
        function makeCell(ch){
          const variants=profile&&profile.get(ch);
          const g=variants?select(seed,bi,idx++,variants):(idx++,fallback(ch));
          const span=((g.xhi===undefined?g.w:g.xhi)-g.xlo)*s;
          return {ch,g,s,w:Math.max(span,ink*.1)+track+ink};
        }
        const sw=(profile&&profile.get(' ')&&profile.get(' ')[0].w||380)*s;
        function space(){return {ch:' ',w:sw};}
        let line=[],len=0,first=false;
        function emit(force){
          if(!line.length&&!force)return;
          let top=.75*em,bottom=.22*em;
          for(const cell of line)if(cell.g){top=Math.max(top,cell.g.top*s);bottom=Math.max(bottom,cell.g.bottom*s);}
          const w=marker+len+ink, h=top+bottom+ink;
          addRow({type,bi,w,h,x:placeX(w),baselineRel:ink/2+top,raw:line,origin:marker+ink/2,
            text:line.map(c=>c.ch).join(''),bullet:bullet&&first,marker});
          line=[];len=0;first=false;
        }
        for(const entry of textRuns(b)){
          first=true;
          for(const hardLine of entry.split('\n')){
            const words=hardLine.trim()?hardLine.trim().split(/\s+/u):[];
            // Formula rows are atomic: never silently break an expression.
            if(type==='formula'){
              for(const [j,word] of words.entries()){
                if(j){const sp=space();line.push(sp);len+=sp.w;}
                for(const ch of word){const c=makeCell(ch);line.push(c);len+=c.w;}
              }
              if(len>cap+EPS)fail('FORMULA_WIDTH','Формула не помещается: уменьшите emMm или задайте осмысленный разрыв строки',{blockIndex:bi,requiredMm:round(len+ink),availableMm:round(avail)});
            }else{
              for(const word of words){
                const cells=Array.from(word,makeCell),ww=cells.reduce((a,c)=>a+c.w,0);
                if(line.length){if(len+sw+ww>cap+EPS)emit(false);else {line.push(space());len+=sw;}}
                for(const c of cells){
                  if(c.w>cap+EPS)fail('GLYPH_WIDTH','Символ шире строки',{blockIndex:bi,char:c.ch,requiredMm:round(c.w+marker+ink),availableMm:round(avail)});
                  if(line.length&&len+c.w>cap+EPS){emit(false);splits++;}
                  line.push(c);len+=c.w;
                }
              }
            }
            emit(true);
          }
        }
      }
      if(start<logical.length){logical[start].blockStart=true;logical[start].newPage=!!b.newPage;}
    }
    const pages=[];let current,cursor;
    function next(){if(pages.length>=LIMIT.pages)fail('PAGE_LIMIT','Слишком много страниц; разделите конспект');current={number:pages.length+1,widthMm:W,heightMm:H,rows:[]};pages.push(current);cursor=M;}
    next();
    for(let i=0;i<logical.length;i++){
      const r=logical[i];
      if(r.h>usableH+EPS)fail('BLOCK_HEIGHT','Элемент выше рабочей области страницы',{blockIndex:r.bi,requiredMm:round(r.h),availableMm:round(usableH)});
      let gap=r.blockStart?BG:LG;
      // Avoid isolated last heading lines if a following row can fit on a fresh page.
      let want=r.h,after=logical[i+1];
      if(r.type==='heading'&&after&&after.blockStart&&!after.newPage&&r.h+BG+after.h<=usableH+EPS)want+=BG+after.h;
      if(current.rows.length&&(r.newPage||cursor+gap+want>H-M+EPS))next();
      if(!current.rows.length)gap=0;
      r.y=cursor+gap;cursor=r.y+r.h;current.rows.push(r);
    }
    diag.hardWordBreaks=splits;
    return pages;
  }
  function publicItem(r){
    const item={type:r.type,blockIndex:r.bi,box:{x:round(r.x),y:round(r.y),width:round(r.w),height:round(r.h)}};
    if(r.raw){item.text=r.text;item.baselineMm=round(r.y+r.baselineRel);if(r.bullet)item.bullet=true;}
    return item;
  }
  function plan(draft,profile){
    const d=normalizeDraft(draft),p=readProfile(profile,d.style.joinWriting),diag=diagnostics(d,p);
    const pages=makeLayout(d,p,diag).map(q=>({number:q.number,widthMm:q.widthMm,heightMm:q.heightMm,items:q.rows.map(publicItem)}));
    return {draft:d,pages,diagnostics:diag};
  }
  function script(ch){
    if(!/^\p{L}$/u.test(ch))return '';
    return /\p{Script=Cyrillic}/u.test(ch)?'cyrl':/\p{Script=Latin}/u.test(ch)?'latn':'';
  }
  const sq=x=>x*x,dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
  function unit(x,y){const n=Math.hypot(x,y);return n>EPS?[x/n,y/n]:null;}
  const dot=(u,v)=>u[0]*v[0]+u[1]*v[1];
  function tangent(path,out){
    const p=out?path.at(-1):path[0];
    const q=out?[...path].reverse().find(v=>dist(v,p)>EPS):path.find(v=>dist(v,p)>EPS);
    return q?(out?unit(p[0]-q[0],p[1]-q[1]):unit(q[0]-p[0],q[1]-p[1])):null;
  }
  function pointSegment(p,a,b){
    const dx=b[0]-a[0],dy=b[1]-a[1],f=sq(dx)+sq(dy);
    const t=f>EPS?Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/f)):0;
    return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);
  }
  function segmentDistance(a,b,c,d){
    const turn=(p,q,r)=>(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]);
    const lo=(v,w,k)=>Math.min(v[k],w[k]),hi=(v,w,k)=>Math.max(v[k],w[k]);
    if([0,1].every(k=>lo(a,b,k)<=hi(c,d,k)+EPS&&lo(c,d,k)<=hi(a,b,k)+EPS)&&
       turn(a,b,c)*turn(a,b,d)<=0&&turn(c,d,a)*turn(c,d,b)<=0)return 0;
    return Math.min(pointSegment(a,c,d),pointSegment(b,c,d),pointSegment(c,a,b),pointSegment(d,a,b));
  }
  // Returns an actual, bounded writing curve or null. No inferred ports.
  // Both adjacent bodies and detached marks are checked segment by segment.
  function bridge(left,right,row,ink,em){
    const last=left.runs.at(-1),first=right.runs[0];
    if(!left.cell.g.exit||!right.cell.g.entry||!last||!first||
       left.cell.g.pts+right.cell.g.pts>4000)return null;
    const A=last.at(-1),B=first[0],dx=B[0]-A[0],dy=B[1]-A[1],d=dist(A,B);
    if(dx<-EPS||dx>em*.62||d>em*.66||Math.abs(dy)>em*.31)return null;
    const ta=tangent(last,true),tb=tangent(first,false);if(!ta||!tb||d<EPS)return null;
    const v=unit(dx,dy);if(dot(v,ta)<-.18||dot(v,tb)<-.18)return null;
    const norm=t=>unit(Math.max(.12,t[0]),Math.max(-.95,Math.min(.95,t[1])));
    const u=norm(ta),w=norm(tb),h=Math.min(d*.34,em*.115);
    const P=[A[0]+Math.min(h*u[0],dx*.48),A[1]+h*u[1]],Q=[B[0]-Math.min(h*w[0],dx*.48),B[1]-h*w[1]];
    const inside=p=>p[0]>=row.x+ink/2-EPS&&p[0]<=row.x+row.w-ink/2+EPS&&
      p[1]>=row.y+ink/2-EPS&&p[1]<=row.y+row.h-ink/2+EPS;
    // Cubic lies in its control hull. Reject before tessellation if that hull
    // intrudes outside row geometry, or the route grows implausibly long.
    if(![A,P,Q,B].every(inside))return null;
    const N=Math.max(6,Math.min(18,Math.ceil(d/Math.max(.055,em*.025)))),wire=[A];let len=0;
    for(let i=1;i<=N;i++){
      const t=i/N,k=1-t,pt=i===N?B:[round(k*k*k*A[0]+3*k*k*t*P[0]+3*k*t*t*Q[0]+t*t*t*B[0]),round(k*k*k*A[1]+3*k*k*t*P[1]+3*k*t*t*Q[1]+t*t*t*B[1])];
      len+=dist(wire.at(-1),pt);wire.push(pt);
    }
    const a=unit(wire[1][0]-A[0],wire[1][1]-A[1]),b=unit(B[0]-wire[N-1][0],B[1]-wire[N-1][1]);
    if(!a||!b||dot(a,ta)<-.1||dot(b,tb)<-.1||len>d*1.38+EPS||len>em*.70)return null;
    const near=Math.max(ink*.9,em*.055),clear=Math.min(ink*.45,em*.033);
    function touches(paths,contact,portPath){
      for(const path of paths){
        for(let i=0;i<wire.length-1;i++){
          const a=wire[i],b=wire[i+1];
          for(let j=0;j<Math.max(1,path.length-1);j++){
            const c=path[j],d=path[Math.min(j+1,path.length-1)];
            if(Math.max(a[0],b[0])+clear<Math.min(c[0],d[0])||Math.max(c[0],d[0])+clear<Math.min(a[0],b[0])||
               Math.max(a[1],b[1])+clear<Math.min(c[1],d[1])||Math.max(c[1],d[1])+clear<Math.min(a[1],b[1]))continue;
            if(path===portPath&&contact&&Math.max(dist(a,contact),dist(b,contact))<=near&&
               Math.min(dist(c,contact),dist(d,contact))<=near)continue;
            if(segmentDistance(a,b,c,d)<clear-EPS)return true;
          }
        }
      }
      return false;
    }
    if(touches([...left.runs,...left.marks],A,last)||touches([...right.runs,...right.marks],B,first)||
       (left.incoming&&touches([left.incoming],null,null)))return null;
    return wire;
  }
  function render(draft,profile,pageNumber=1) {
    const d=normalizeDraft(draft),p=readProfile(profile,d.style.joinWriting),diag=diagnostics(d,p);
    if(!p)fail('NEED_PROFILE','Для вывода траекторий нужен предоставленный профиль');
    if(!diag.exact)fail('MISSING_GLYPHS','В профиле нет части символов: '+diag.missingGlyphs.slice(0,20).map(m=>m.char).join(' '),{missingGlyphs:diag.missingGlyphs});
    const pages=makeLayout(d,p,diag);integer(pageNumber,1,pages.length,'pageNumber');
    const page=pages[pageNumber-1], paths=[];let points=0,joinedPairs=0;
    function reserve(n){points+=n;if(points>LIMIT.pagePoints)fail('PAGE_POINTS','Слишком сложная страница; разбейте её на части',{pageNumber});}
    function project(path,tx,ty,scale,ySign,shear=0) {
      reserve(Math.max(2,path.length));
      const result=path.map(([x,y])=>[round(tx+(x+shear*y)*scale),round(ty+y*scale*ySign)]);
      if(result.length===1)result.push(result[0].slice());
      return result;
    }
    function add(...args){paths.push(project(...args));}
    const ink=d.style.inkMm;
    for(const r of page.rows){
      if(r.type==='space')continue;
      if(r.type==='diagram'){for(const path of r.paths)add(path,r.x+ink/2,r.y+ink/2,1,1);continue;}
      let x=r.x+r.origin;const y=r.y+r.baselineRel;
      if(r.bullet)add([[0,0],[r.marker*.50,0]],r.x+ink/2,y-.24*(d.blocks[r.bi].emMm||d.style.emMm),1,1);
      let previous=null,trail=null,delayed=[];
      function endWord(){for(const p of delayed)paths.push(p);delayed=[];previous=null;trail=null;}
      for(const cell of r.raw){
        if(!cell.g){endWord();x+=cell.w;continue;}
        const g=cell.g,s=cell.s,scr=script(cell.ch),tx=x-g.xlo*s;
        if(!d.style.joinWriting||!scr){
          endWord();
          for(const path of g.paths)add(path,tx,y,s,-1,g.shear);
        }else{
          if(previous&&previous.scr!==scr)endWord();
          const map=path=>project(path,tx,y,s,-1,g.shear);
          const current={cell,scr,runs:g.runs.map(map),marks:g.marks.map(map)};
          const wire=previous&&trail?bridge(previous,current,r,ink,s*1000):null;
          let start=0;
          if(wire){
            // Preserve all source points and route order. The shared boundary
            // points need not be duplicated; this truly removes a pen lift.
            const fresh=current.runs[0];reserve(wire.length-2);trail.push(...wire.slice(1,-1),...fresh);
            current.incoming=wire;joinedPairs++;start=1;
          }
          for(let i=start;i<current.runs.length;i++){trail=current.runs[i].slice();paths.push(trail);}
          delayed.push(...current.marks);
          previous=current;
        }
        x+=cell.w;
      }
      endWord();
    }
    diag.joinedPairs=joinedPairs;
    return {pageNumber,pageCount:pages.length,widthMm:page.widthMm,heightMm:page.heightMm,inkMm:ink,paths,diagnostics:diag};
  }
  return Object.freeze({format:FORMAT,limits:LIMIT,PenLayoutError,normalizeDraft,coverage,plan,render});
});

return module.exports})();const Ductus=(function(){const module={exports:{}};/* Tetrad v4 / explicit pen ports. Pure geometry; no font outlines, serial or G-code. */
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

return module.exports})();const theme="/* ASTRID / FRID – all visual state is neutral and local to the Pen Lab shadow root. */\n*{box-sizing:border-box}\n:host{display:block;--base:#111;--surface:#181818;--panel:#1b1b1b;--raised:#252525;--line:#393939;--line-soft:#2c2c2c;--text:#f1f1f1;--sub:#b4b4b4;--dim:#989898;--white:#ececec;font:14px/1.48 -apple-system,BlinkMacSystemFont,\"Segoe UI\",\"DejaVu Sans\",sans-serif;color:var(--text);background:var(--base);color-scheme:dark}\n.pen{display:block;width:100%;min-height:100vh;padding:0 clamp(14px,2.4vw,36px) 25px;background:radial-gradient(ellipse at 42% 25%,#202020 0,transparent 42%),radial-gradient(ellipse at 89% 65%,#1a1a1a 0,transparent 36%),var(--base);letter-spacing:0}\n.pen h1,.pen h2,.pen h3,.pen p{margin:0}.pen button,.pen input,.pen textarea,.pen select{font:inherit}\n.pen button,.pen select,.pen input:not([type=range]):not([type=checkbox]),.pen textarea{border:1px solid var(--line);border-radius:10px;background:#232323;color:var(--text);min-width:0}\n.pen button{padding:9px 14px;cursor:pointer;text-align:center;transition:background .12s,border-color .12s}\n.pen button:hover:not(:disabled),.pen button:focus-visible{background:#363636;border-color:#626262}\n.pen button:disabled{opacity:.42;cursor:not-allowed}.pen button:focus-visible,.pen input:focus-visible,.pen select:focus-visible,.pen textarea:focus-visible,.pen summary:focus-visible{outline:2px solid #fff;outline-offset:3px}\n.pen .accent,.pen button.lightbtn{background:var(--white);border-color:#e2e2e2;color:#151515;font-weight:650}\n.pen .accent:hover:not(:disabled),.pen button.lightbtn:hover:not(:disabled){background:#fff;border-color:#fff;color:#111}\n.pen input,.pen select,.pen textarea{padding:8px 11px;max-width:100%}.pen input[type=checkbox],.pen input[type=range]{accent-color:#e5e5e5}\n.pen .mono,.kicker,.num,.pen small,.stage-number,.step-no{font-family:ui-monospace,SFMono-Regular,Consolas,monospace}\n.kicker{font-size:10px;letter-spacing:1.55px;text-transform:uppercase;color:var(--dim);line-height:1.35}\n.pen h1{font-size:clamp(29px,3.8vw,47px);letter-spacing:-.04em;font-weight:680;line-height:1.06}\n.mast,.row,.foot,.tagrow,.steps{display:flex;align-items:center;gap:12px}.mast,.foot{justify-content:space-between}\n.mast{margin:0 calc(-1 * clamp(14px,2.4vw,36px));padding:12px clamp(14px,2.4vw,36px);background:#181818;border-bottom:1px solid var(--line-soft);min-height:54px}\n.mast b{font-size:15px;letter-spacing:.7px}.pin{color:#ededed;font-size:12px;line-height:1}.brand{display:flex;gap:11px;align-items:center}.brand-icon{width:29px;height:29px;display:grid;place-items:center;flex:none}.brand-icon svg{display:block;width:29px;height:29px}.brand .kicker{padding-left:12px;border-left:1px solid #414141}\n.mast-right{display:flex;gap:14px;align-items:center}.mast .local{font-size:11px;color:#d4d4d4;display:flex;align-items:center;gap:7px;white-space:nowrap}.mast .local .pin{width:7px;height:7px;background:#eee;border-radius:50%;box-shadow:0 0 0 4px #333}\n.top{display:flex;align-items:flex-end;justify-content:space-between;gap:18px;margin:27px 0 19px}.top .kicker{margin-bottom:8px}.subtitle{color:var(--sub);margin-top:8px!important;font-size:14px}.top-meta{display:grid;gap:3px;text-align:right;white-space:nowrap}.top-meta b{font-size:14px}\n.nav{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:5px;padding:5px;margin:0 0 14px;background:#181818;border:1px solid #303030;border-radius:14px}\n.nav button{display:flex;align-items:center;justify-content:center;gap:9px;border:1px solid transparent;background:transparent;border-radius:9px;padding:10px 8px;white-space:nowrap;font-size:13px;font-weight:550;color:#c0c0c0}\n.nav button.active{background:#ececec;color:#151515;border-color:#f5f5f5;font-weight:650}.nav button.active:hover{background:#f5f5f5;color:#111}.nav button:not(.active):hover{background:#262626}.nav svg{width:16px;height:16px;flex:none}.nav .step-no{font-size:10px;opacity:.62}\n.status-wrap{min-height:22px;margin:0 0 10px;display:flex;align-items:center;gap:8px;color:#aaa;font-size:12px}.status-wrap:before{content:\"\";width:6px;height:6px;border-radius:50%;background:#c9c9c9;flex:none}.notice{min-height:17px;color:#d1d1d1;overflow-wrap:anywhere;line-height:1.4}\n.grid{display:grid;grid-template-columns:minmax(0,1.58fr) minmax(250px,.88fr);gap:12px;align-items:start}.grid>*{min-width:0}\n.card{background:var(--surface);border:1px solid var(--line);border-radius:19px;padding:20px;min-width:0}\n.card+.card,.stack>.card+.card{margin-top:12px}.grid>.card+.card,.notegrid>.card+.card{margin:0}.card.light{background:#ececec;color:#151515;border-color:#ddd}.card.light .kicker,.card.light .muted{color:#565656}\n.cover{position:relative;overflow:hidden;padding:28px;min-height:285px;display:flex;flex-direction:column;justify-content:space-between;isolation:isolate;border-color:#373737;background:radial-gradient(ellipse at 67% 54%,#383838 0,transparent 58%),radial-gradient(circle,#65656533 .75px,transparent 1px) 0 0/10px 10px,#1b1b1b}\n.cover h2{line-height:.99;font-size:clamp(30px,4.2vw,58px);font-weight:690;letter-spacing:-.05em;max-width:64%;z-index:1}.cover p{max-width:63%;font-size:14px;color:#cdcdcd;z-index:1}.cover svg.cover-art{position:absolute;right:5%;top:12%;width:43%;height:75%;pointer-events:none;z-index:-1;overflow:visible}\n.cover .row{margin-bottom:0;max-width:75%}.cover.light{background:radial-gradient(circle,#b8b8b8 .7px,transparent 1px) 0 0/10px 10px,#ededed}.cover.light h2,.cover.light p{color:#181818}.cover.light svg.cover-art{opacity:.7}.cover.light .cover-art .ink{stroke:#252525}.cover.light .cover-art .endpoint{fill:#252525}\n.cover .kicker{color:#c7c7c7}.cover.light .kicker{color:#444}\n.num{font-size:clamp(23px,3vw,34px);font-weight:550;letter-spacing:-1.6px;line-height:1.1}.card h2:not(.cover h2){font-size:21px;letter-spacing:-.025em;margin:4px 0 12px;font-weight:640}.card h3{font-size:16px;letter-spacing:-.01em;margin:4px 0 9px}\n.muted,.foot{color:var(--sub)}.foot{padding:17px 0 0;font-size:11px;flex-wrap:wrap;letter-spacing:.4px}.foot span{font-family:ui-monospace,Consolas,monospace}\n.listrow,.workflow-row{display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid var(--line-soft);width:100%;text-align:left}.listrow:last-child,.workflow-row:last-child{border-bottom:0}\n.pen button.workflow-row{border:0;border-bottom:1px solid #353535;border-radius:0;background:none;text-align:left;padding:10px 0}.pen button.workflow-row:last-child{border:0}.pen button.workflow-row:hover{background:#222}.workflow-row .step-copy{flex:1;display:grid;gap:2px}.workflow-row .step-copy b{font-size:13px;font-weight:600}.workflow-row .step-copy small{color:#aaa;font:11px/1.3 inherit}.workflow-row .arr{font-size:17px;color:#b1b1b1}\n.orb{border-radius:9px;border:1px solid #454545;background:#242424;color:#e3e3e3;width:34px;height:34px;display:grid;place-items:center;font:12px monospace;flex:none}\n.row,.tagrow{flex-wrap:wrap}.row{margin:10px 0}.compact{gap:6px}.compact button{font-size:12px;padding:7px 10px}.field{display:grid;gap:5px;color:#c6c6c6;margin:11px 0}.field input,.field select{width:100%}.field input[type=checkbox]{width:auto;justify-self:start}\n.slots{display:grid;grid-template-columns:repeat(auto-fill,minmax(46px,1fr));gap:6px}.slots button{padding:7px 4px;min-height:36px;font-size:15px}.slots .sel,.pen .toolsel{background:#e8e8e8!important;border-color:#e8e8e8!important;color:#151515!important}\n.artbox{background:#ededed;border:1px solid #bfbfbf;border-radius:12px;overflow:hidden;position:relative}.artbox svg{display:block}.artbox canvas,.scanbox canvas{display:block;width:100%;height:auto;touch-action:none;cursor:crosshair}\n.scanbox{width:min(100%,550px);margin:10px auto;border:1px solid #424242;background:#242424;padding:10px;border-radius:11px}.scanbox canvas{width:auto;height:auto;max-width:100%;max-height:62vh;margin:auto;}\n.pen .inknote{font:11px/1.5 ui-monospace,Consolas,monospace;color:#aaa}.warn{color:#e8e8e8;padding:9px 11px;border:1px dashed #717171;border-radius:8px;background:#242424}\n.paper{width:100%;background:#282828;padding:17px;overflow:auto;text-align:center;border:1px solid #383838;border-radius:12px}.paper svg{background:white;display:block;margin:auto;max-height:min(480px,65vh);max-width:100%;box-shadow:0 3px 12px #0005}.paper svg text{font-family:\"DejaVu Sans\",sans-serif}\n.pen textarea{width:100%;font:13px/1.5 ui-monospace,Consolas,monospace;resize:vertical;min-height:100px}.pill{border:1px solid #424242;background:#232323;padding:4px 9px;border-radius:20px;font:10px ui-monospace,monospace;color:#c5c5c5;white-space:nowrap}\n.notegrid{display:grid;grid-template-columns:minmax(0,.96fr) minmax(0,1.04fr);gap:12px;align-items:start}.pad{margin-top:12px}.pen ul{margin:7px 0;padding-left:22px}.tabbody{min-height:350px}.vis{display:none!important}.pen [data-results]{max-height:226px;overflow:auto;scrollbar-color:#555 transparent}.pen label{display:block}\n.pen .metricgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}.metricgrid>div{background:#222;border:1px solid #353535;border-radius:12px;padding:14px 12px;overflow-wrap:anywhere}.metricgrid small{color:#b4b4b4}\n.pen .actionbar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.pen .stage-number{font:11px ui-monospace,monospace;color:#c7c7c7;letter-spacing:2px}.visual{margin:15px 0;padding:13px;border:1px solid #414141;border-radius:11px;background:#1a1a1a}.visual summary{cursor:pointer;font-weight:650}.visualgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}.visual input,.visual select{min-width:0;max-width:100%}.visual .field{margin:8px 0}.visual textarea{min-height:70px}\n#notepaper svg{width:auto;height:clamp(240px,55vh,620px);max-width:100%;max-height:none;box-shadow:none}#notepaper{background:#292929}#pn{font:13px ui-monospace,monospace;color:#ddd;min-width:60px;text-align:center}.editing-note{position:sticky;top:10px}.guide{display:grid;gap:9px}.profile-actions{margin-top:15px}\n.empty-editor{min-height:245px;border:1px dashed #494949;border-radius:12px;display:grid;place-items:center;text-align:center;color:#bbb;padding:27px;background:radial-gradient(circle,#62626230 .65px,transparent .8px) 0 0/9px 9px,#191919}.empty-editor b{display:block;font-size:18px;color:#eee;margin-bottom:8px}\n.section-label{display:flex;align-items:center;gap:8px;justify-content:space-between}.section-label h2{margin-bottom:0!important}.dropzone{transition:border-color .15s}.dropzone.drag-over{border-style:solid;border-color:white}\n@media(min-width:1500px){.pen>.tabbody,.pen>.top,.pen>.nav,.pen>.status-wrap,.pen>.foot{max-width:1510px;margin-left:auto;margin-right:auto}}\n@media(max-width:900px){.grid,.notegrid{grid-template-columns:1fr}.grid>.card+.card,.notegrid>.card+.card{margin:0}.editing-note{position:static}.cover{min-height:245px}.nav{gap:3px}.nav button{font-size:12px;gap:5px}.nav svg{width:14px}.card{padding:17px}.top{margin-top:19px}.brand+.kicker{display:none}}\n@media(max-width:530px){.pen{padding:0 12px 20px}.mast{margin:0 -12px;padding:12px}.nav{display:flex;overflow:auto;scrollbar-width:thin}.nav button{flex:0 0 auto;padding:10px}.nav .step-no{display:none}.top{display:block;margin:18px 0 14px}.top-meta{display:none}.cover{padding:20px;min-height:230px}.cover h2{font-size:34px;max-width:100%}.cover svg.cover-art{opacity:.35;right:1%;width:52%}.cover p{max-width:100%;font-size:13px}.cover .row{max-width:none}.card{padding:15px}.brand .kicker{display:none}.visualgrid{grid-template-columns:repeat(2,minmax(0,1fr))}.metricgrid>div{padding:10px 7px}.metricgrid small{font-size:10px}.mast .local{font-size:10px}.paper{padding:10px}.scanbox{padding:5px}.scanbox canvas{max-height:none}.foot{font-size:10px}}\n@media(prefers-reduced-motion:reduce){*{transition:none!important}}\n\n.overview-grid{align-items:stretch}.overview-grid .cover{min-height:100%}.overview-grid .cover h2{margin:8px 0}.overview-grid .cover p{margin-bottom:8px}.subheading{font-size:11px;color:#b8b8b8}.mark-guide{display:flex;gap:12px;flex-wrap:wrap;margin:8px 0}.mark-guide span{font-size:11px;color:#b5b5b5}.action-group{display:flex;gap:7px;flex-wrap:wrap}.diagram-field textarea{min-height:75px}\n\n/* Quiet FRID refinement: one level of window frames, unobtrusive tools. */\n.pen{background:#121212;padding-bottom:32px}\n.mast{background:#171717;border-bottom-color:#2c2c2c;min-height:51px}\n.brand-icon{width:24px;height:24px}.brand-icon svg{width:24px;height:24px}\n.mast-name{color:#aaa;font-size:13px;font-weight:450;margin-left:2px}\n.mast .local{font-size:12px;color:#b8b8b8}\n.top{display:block;margin:33px 0 23px}.pen h1{font-size:clamp(29px,3.8vw,42px);letter-spacing:-.036em;font-weight:650}\n.subtitle{margin-top:7px!important;font-size:14px;color:#b9b9b9}\n.nav{display:flex;align-items:center;gap:22px;border:0;border-bottom:1px solid #363636;border-radius:0;padding:0;margin:0 0 25px;background:transparent;overflow:auto;scrollbar-width:thin}\n.pen .nav button{display:block;padding:10px 2px 13px;border:0;border-bottom:2px solid transparent;border-radius:0;min-width:76px;background:transparent;color:#aaa;font-size:14px;font-weight:500;flex:none}\n.pen .nav button.active{border-bottom-color:#e8e8e8;background:transparent;color:#f0f0f0;font-weight:650}\n.pen .nav button.active:hover,.pen .nav button:hover{background:transparent;color:#f0f0f0;border-bottom-color:#777}\n.pen .nav button.active:hover{border-bottom-color:#eee}\n.status-wrap{min-height:0;margin:0 0 13px;gap:0}.status-wrap:before{display:none}.status-wrap:has(.notice:empty){margin:0;display:block;height:0}\n.notice{font-size:13px;color:#d0d0d0}\n.grid,.notegrid{gap:16px}\n.card{background:#181818;border:1px solid #353535;border-radius:15px;padding:24px;min-width:0}\n.card h2:not(.cover h2){font-size:22px;font-weight:620;letter-spacing:-.02em;margin:0 0 15px}\n.overview-grid{grid-template-columns:minmax(0,1.42fr) minmax(270px,.9fr)}\n.overview-grid .cover{min-height:305px}\n.cover{background:radial-gradient(ellipse at 86% 44%,#222 0,transparent 58%),#181818;justify-content:space-between;gap:35px;padding:32px;isolation:isolate}\n.cover:before{content:\"\";position:absolute;inset:0 0 0 50%;background:radial-gradient(circle,#81818128 .6px,transparent 1px) 0 0/13px 13px;mask-image:linear-gradient(to right,transparent,#000);pointer-events:none;z-index:-1}\n.cover h2{max-width:65%;font-size:clamp(24px,3.1vw,38px);font-weight:650;letter-spacing:-.03em;line-height:1.13;margin:0 0 13px!important}\n.cover p{max-width:60%;font-size:15px;line-height:1.55;color:#bdbdbd}\n.cover svg.cover-art{right:4%;top:12%;width:35%;height:68%;opacity:.48;z-index:-1}\n.cover .row{max-width:100%;margin:0;gap:8px}.overview-grid .cover button{white-space:nowrap}\n.library-panel{display:flex;flex-direction:column;justify-content:space-between;gap:20px}\n.pen .metricgrid{display:flex;justify-content:space-between;gap:17px}\n.metricgrid>div{border:0;background:transparent;display:flex;flex-direction:column;gap:4px;padding:0;min-width:0}\n.metricgrid .num{font-family:inherit;font-size:36px;font-weight:530;letter-spacing:-.03em}\n.metricgrid>div>span:last-child{font-size:13px;color:#aaa;overflow-wrap:anywhere}\n.profile-actions{margin-top:0;display:flex;flex-wrap:wrap;gap:8px}\n.pen button:not([data-tab]):not(.accent):not(.lightbtn):not(.toolsel):not(.active){border-color:transparent;background:#242424}\n.pen button:not([data-tab]):not(.accent):not(.lightbtn):not(.toolsel):not(.active):hover:not(:disabled){background:#373737}\n.pen .nav button:not(.active){background:transparent}\n.pen .slots button{border-color:transparent;background:#242424}.pen .slots .sel{background:#ededed!important}\n.compact{gap:5px}.compact button{font-size:13px;padding:7px 10px}\n.field{margin:13px 0;color:#c5c5c5}\n.paper{background:transparent;border:0;border-radius:0;padding:12px 0}\n#notepaper{background:transparent}\n.paper svg{box-shadow:0 1px 5px #0005}\n.scanbox{background:transparent;border:0;border-radius:0;padding:0}\n.artbox{border:1px solid #a6a6a6;border-radius:8px}\n.empty-editor{min-height:220px;border:0;background:#1d1d1d;border-radius:8px;padding:30px}\n.empty-editor b{font-size:19px;color:#ddd}\n.visual{border:0;border-top:1px solid #383838;border-bottom:1px solid #383838;border-radius:0;background:transparent;padding:14px 0;margin:18px 0}\n.pen .inknote{font-family:inherit;font-size:12px;color:#aaa;line-height:1.5}\n.warn{border:0;background:transparent;padding:0;color:#d2d2d2}\n@media(max-width:900px){.overview-grid,.grid,.notegrid{grid-template-columns:1fr}.card{padding:20px}.cover{padding:25px}.cover h2{font-size:32px}.top{margin:27px 0 17px}.nav{gap:15px}.overview-grid .cover{min-height:245px}}\n@media(max-width:530px){.top{margin:22px 0 17px}.nav{gap:14px;margin-bottom:17px}.pen .nav button{min-width:auto;padding:10px 3px 12px}.card{padding:17px}.cover{padding:20px;gap:25px}.cover h2{max-width:100%;font-size:26px}.cover p{max-width:100%;font-size:14px}.cover svg.cover-art{opacity:.13;width:45%}.overview-grid .cover button{white-space:normal}.pen .metricgrid{gap:12px}.metricgrid .num{font-size:29px}.metricgrid>div>span:last-child{font-size:12px}.mast-name{font-size:12px}}\n\n/* CURRENT desktop / compact ORBIT phone: selected ASTRID workspace style.\n   The editing canvas, scan pixels, paper preview and plotter paths stay unchanged. */\n:host{--base:#0d0e0e;--surface:#181818;--panel:#1d1d1d;--raised:#292929;--line:#3b3b3b;--line-soft:#343434;--text:#f5f5f5;--sub:#bcbcbc;--dim:#a6a6a6;--white:#eee}\n.pen{background:radial-gradient(ellipse at 86% -12%,#3f3f3f 0,#262626 22%,#181818 46%,transparent 73%),#111;min-height:100vh;padding-bottom:34px}\n.mast{background:#171717b8;border-bottom-color:#393939;min-height:58px;backdrop-filter:blur(12px)}\n.top{margin:38px 0 24px}.pen h1{font-size:clamp(30px,4.2vw,49px);font-weight:680;letter-spacing:-.05em;line-height:1.04}.subtitle{font-size:15px;color:var(--sub)}\n.nav{display:flex;align-items:center;gap:4px;padding:4px;margin:0 0 24px;background:#1f1f1f;border:1px solid #444;border-radius:26px;overflow:auto;scrollbar-width:thin;width:max-content;max-width:100%}\n.pen .nav button{min-width:76px;border:0;border-bottom:0;border-radius:22px;padding:10px 18px;font-size:13px;font-weight:580;color:#b9b9b9;background:transparent}\n.pen .nav button.active,.pen .nav button.active:hover{background:#eee;color:#151515;font-weight:650;border:0;box-shadow:0 2px 6px #0002}\n.pen .nav button:not(.active):hover{background:#303030;color:#fff;border:0}\n.grid,.notegrid{gap:16px}.card{background:#191919e8;border-color:#393939;border-radius:22px;padding:25px;box-shadow:none}.card h2:not(.cover h2){font-size:23px;font-weight:650;letter-spacing:-.034em}\n.cover{background:radial-gradient(ellipse at 86% 20%,#353535 0,transparent 58%),#1b1b1b;min-width:0;padding:34px}.cover:before{display:none}.cover h2{font-size:clamp(28px,3.8vw,42px);font-weight:680;letter-spacing:-.05em}.cover p{line-height:1.5;color:var(--sub)}\n.pen .accent,.pen button.lightbtn{border-radius:24px;padding:10px 17px;background:#eee;border-color:#eee;color:#141414}\n.pen input:not([type=range]):not([type=checkbox]),.pen select,.pen textarea{border-radius:12px;background:#202020;border-color:#414141}\n.pen button:focus-visible,.pen input:focus-visible,.pen select:focus-visible,.pen textarea:focus-visible{outline:2px solid #f0f0f0;outline-offset:2px}\n@media(max-width:700px){\n .pen{padding:0 12px 24px;background:radial-gradient(ellipse at 52% 7%,#3b3b3b 0,#242424 26%,#171717 54%,transparent 75%),#111}\n .mast{min-height:48px;margin:0 -12px;padding:10px 12px}.mast .local{font-size:11px}.top{margin:23px 0 15px}.pen h1{font-size:clamp(28px,7vw,34px);line-height:1.09;letter-spacing:-.045em}.subtitle{font-size:13px;color:var(--sub)}\n .nav{width:100%;margin-bottom:16px;border-radius:22px;padding:3px;gap:3px}.pen .nav button{min-width:0;flex:1 1 0;padding:9px 5px;border-radius:18px;font-size:12px;white-space:nowrap}\n .grid,.notegrid,.overview-grid{gap:10px;grid-template-columns:minmax(0,1fr)}.card{padding:17px;border-radius:17px}.cover{padding:20px;gap:19px}.overview-grid .cover{min-height:230px}.cover h2{max-width:100%;font-size:29px;letter-spacing:-.04em}.cover p{max-width:100%;font-size:14px}.cover .row{flex-wrap:wrap;gap:6px}.cover svg.cover-art{display:none}.library-panel{gap:12px}\n .pen .accent,.pen button.lightbtn{padding:9px 13px;border-radius:20px}.card h2:not(.cover h2){font-size:20px}.pen .metricgrid{gap:8px}\n}\n@media(prefers-reduced-motion:reduce){.pen *{transition:none!important;animation:none!important}}\n";
/* ASTRID Pen Lab. UI uses only local user-selected files and never opens a serial port. */
function mountPenLab(target,S,P,L,D,theme){
const shadow=target.shadowRoot||target.attachShadow({mode:'open'});shadow.innerHTML='<style>'+theme+'</style><div class="pen"><header class="mast"><div class="brand"><i class="brand-icon" aria-hidden="true"><svg viewBox="0 0 32 32" fill="#eee">'+Array.from({length:6},(_,i)=>'<circle cx="'+(16-i*2.35)+'" cy="'+(5+i*4.2)+'" r="1.25"/><circle cx="'+(16+i*2.35)+'" cy="'+(5+i*4.2)+'" r="1.25"/>').join('')+'<circle cx="11" cy="18.2" r="1.25"/><circle cx="16" cy="18.2" r="1.25"/><circle cx="21" cy="18.2" r="1.25"/></svg></i><b>ASTRID</b><span class="mast-name">Почерк</span></div><div class="mast-right"><span class="local">Локальный профиль</span></div></header><div class="top"><div><h1>Лаборатория почерка</h1><p class="subtitle" id="subtitle">Ваш собственный почерк, от образца на бумаге до готовых страниц.</p></div></div><nav class="nav" aria-label="Этапы работы"></nav><div class="status-wrap"><span class="notice" role="status" aria-live="polite"></span></div><main class="tabbody"></main></div>';
const $=q=>shadow.querySelector(q),$$=q=>[...shadow.querySelectorAll(q)],e=S.esc, main=$('main'),nav=$('nav'),notice=$('.notice');
const steps=['Обзор','Бланки','Скан','Штрихи','Конспект'];
let tab=0,lib=P.blank(),storeOK=true, sheet=0,src=null,scanName='',warped=null,manual=[],manualMode=false,result=[],threshold=146,pick=-1,fromProfile=null,g=null,c='',sel=0,mode='select',draw=[],history=[],raf=0,timer=0,original=null,edmat=null,existing=false,scanGeneration=0,loadedPage=false,pageNo=1,noteView=null,inputText='аба',warnText='',scanWarn='',pageLocked=false,disposed=false;
let draft={format:'penlab.note/1',title:'Проба почерка',blocks:[{type:'heading',text:'аба'},{type:'paragraph',text:'аба баба аба'},{type:'diagram',widthMm:38,heightMm:12,paths:[[[0,6],[9,0],[18,6],[9,12],[0,6]],[[21,6],[36,6]],[[32,3],[36,6],[32,9]]]}]},draftText=JSON.stringify(draft,null,2);try{const z=localStorage.getItem('astrid.penlab.profile.v1');if(z)lib=P.read(JSON.parse(z));let v=localStorage.getItem('astrid.penlab.draft.v1');if(v){draft=JSON.parse(v);draftText=JSON.stringify(draft,null,2)}}catch{storeOK=false}
function status(s){notice.textContent=s}
function stop(){if(raf)cancelAnimationFrame(raf);raf=0}
let profileEpoch=0,wordCache=null;
function save(){profileEpoch++;wordCache=null;try{localStorage.setItem('astrid.penlab.profile.v1',JSON.stringify(lib));storeOK=true}catch{storeOK=false;status('Локальное сохранение недоступно: скачайте профиль JSON.')} }
function dl(name,data,type){let url=URL.createObjectURL(new Blob([data],{type})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),20000)}
const json=(name,o)=>dl(name,JSON.stringify(o), 'application/json'),btn=(id,text,cl='')=>'<button type="button" data-do="'+id+'" class="'+cl+'">'+e(text)+'</button>',lab=(s,content)=>'<label class="field">'+e(s)+content+'</label>', nobj=()=>Object.keys(lib.glyphs).length;
const headings=['Лаборатория почерка','Бланки и образцы','Сканирование листа','Редактор штрихов','Конспекты'];
const subtitles=['Ваш собственный почерк, от образца на бумаге до готовых страниц.','Подготовьте измеряемый образец для своей библиотеки начертаний.','Выравнивание листа и извлечение центральных линий чернил.','Проверьте последовательность пера, входы, выходы и отдельные знаки.','Соберите многостраничный конспект и проверьте реальные траектории.'];
function navigate(i){stop();tab=i;notice.textContent='';nav.innerHTML=steps.map((s,j)=>'<button data-tab="'+j+'" class="'+(j===i?'active':'')+'" aria-current="'+(j===i?'page':'false')+'">'+s+'</button>').join('');nav.querySelectorAll('button').forEach(b=>b.onclick=()=>navigate(+b.dataset.tab));$('.top h1').textContent=headings[i];$('#subtitle').textContent=subtitles[i];render()}

const coverArt='<svg class="cover-art" viewBox="0 0 240 180" aria-hidden="true"><path d="M13 109Q37 109 55 87Q75 65 67 95Q54 129 78 105Q112 65 112 39Q108 18 93 66Q79 110 107 109Q124 108 136 89Q151 64 148 81Q144 105 136 109Q131 111 135 99Q146 75 157 79Q160 81 153 94Q139 122 165 101Q182 87 190 96Q199 105 223 97" class="ink" fill="none" stroke="#eeeeee" stroke-width="2.6" stroke-linecap="round"/><circle cx="13" cy="109" r="3.7" class="endpoint" fill="#eeeeee"/><circle cx="223" cy="97" r="3.7" class="endpoint" fill="#eeeeee"/></svg>';
function overview(){const cnt=Object.keys(lib.chars).length,unit=cnt%100>=11&&cnt%100<=14?'символов':cnt%10===1?'символ':cnt%10>=2&&cnt%10<=4?'символа':'символов';
return '<div class="grid overview-grid"><section class="card cover"><div><h2>Начните с образца</h2><p>Заполните бланк, загрузите скан и проверьте осевые линии. Образцы остаются на вашем устройстве.</p></div><div class="row">'+btn('forms','Начать с бланка','accent')+btn('scan','Открыть скан')+btn('demo','Попробовать демоскан')+'</div>'+coverArt+'</section><section class="card library-panel"><h2>Моя библиотека</h2><div class="metricgrid"><div><span class="num" id="profile-count" aria-label="'+cnt+' '+unit+'">'+cnt+'</span><span>'+unit+'</span></div><div><span class="num">'+(nobj()-cnt)+'</span><span>вариантов</span></div><div><span class="num">'+lib.samples.length+'</span><span>образцов слов</span></div></div><div class="profile-actions">'+btn('openProfile','Открыть профиль JSON')+btn('saveProfile','Сохранить профиль')+btn('manage','Редактировать буквы')+'</div></section></div>'}

function sheetsel(){return '<select id="sheet">'+S.titles.map((s,i)=>'<option value="'+i+'" '+(i===sheet?'selected':'')+'>'+(i+1)+'. '+e(s)+'</option>').join('')+'</select>'}
function forms(){return '<div class="grid"><div class="card"><h2>Бумажный бланк</h2><div class="paper">'+S.sheet(sheet)+'</div></div><div class="card"><h2>Что заполнить</h2>'+lab('Набор',sheetsel())+'<p class="muted">Синяя или чёрная ручка. Пишите по светлой линии, не задевая границы. Не загибайте лист и не обрезайте четыре чёрные метки. Для второго варианта заполните копию этого же листа.</p><div class="row">'+btn('print','Печать A4','accent')+btn('formsvg','Скачать SVG')+btn('printAll','Печать всех 6')+'</div><p class="inknote">210 × 297 мм · 100 % · без полей браузера. Все 6 бланков есть также в комплектном PDF.</p></div></div>'}
function scanner(){return '<div class="grid"><div class="card dropzone"><h2>Скан листа</h2><div class="row">'+btn('scan','Открыть JPG / PNG','accent')+btn('demo','Демоскан')+(src?btn('corners','Метки вручную'):'')+'</div><p class="inknote">'+e(scanName||'Лист должен быть повёрнут надписью вверх.')+'</p>'+(src?'<div class="scanbox"><canvas id="sheetcan"></canvas></div>':'<div class="empty-editor"><div><b>Пока нет скана</b><span>Перетащите фотографию или выберите файл.</span></div></div>')+'</div><div class="card"><h2>Разбор по ячейкам</h2>'+lab('Набор бланка',sheetsel())+lab('Порог чернил: '+threshold,'<input type="range" min="65" max="195" value="'+threshold+'" id="th">')+'<div class="row">'+btn('process','Прочитать ячейки')+'</div><p class="'+(scanWarn?'warn':'muted')+'">'+e(scanWarn||'Код набора проверяется после выравнивания. Подтвердите каждую непустую букву в редакторе.')+'</p>'+(result.length?'<div class="row"><small>'+result.length+' заполнено</small></div><div class="slots">'+result.map((v,i)=>'<button data-cell="'+i+'">'+e(v.c)+(v.saved?' ✓':'')+'</button>').join('')+'</div>':'')+'</div></div>'}

function editor(){let keys=Object.keys(lib.chars),gs=g?'<div class="artbox"><canvas id="glyphcan" width="1000" height="520"></canvas></div><div class="row compact">'+btn('play','▶ Ход пера','lightbtn')+btn('undo','Отменить')+btn('reverse','Развернуть')+btn('up','Раньше')+btn('down','Позже')+btn('join','Соединить со следующим')+btn('delete','Удалить штрих')+'</div>':'<div class="empty-editor"><div><b>Выберите начертание</b>Откройте скан или загрузите свой профиль.<div class="row" style="justify-content:center">'+btn('backscan','К сканам')+btn('openProfile','Открыть профиль','accent')+'</div></div></div>';return '<div class="grid"><div class="card"><h2>'+(g?'Начертание «'+e(c)+'»':'Траектории пера')+'</h2>'+gs+(g?'<p class="inknote">Сплошной круг — начало выбранного штриха. Кольцо — конец. Ромбики показывают отдельные стыки букв. Светло-серый — исходные чернила при наличии скана.</p>':'')+'<div class="row">'+btn('backscan','К ячейкам')+btn('openProfile','Открыть профиль')+'</div></div><div class="card"><h2>Инструменты</h2>'+(g?'<div class="row compact">'+[['select','Выбор'],['start','Начало'],['end','Конец'],['entry','Вход буквы'],['exit','Выход буквы'],['split','Разрез'],['draw','Дорисовать']].map(([m,t])=>btn('mode-'+m,t,m===mode?'toolsel':'')).join('')+'</div><p class="muted">'+e(modeHelp[mode])+'</p><div class="row compact">'+btn('noports','Снять оба стыка')+btn('mark',g.marks?.includes(sel)?'✓ Отдельная метка':'Отдельная метка')+'</div>'+lab('Ширина (advance), 1000 = em','<input id="advance" type="number" min="1" max="20000" value="'+g.w+'">')+'<p class="inknote">Штрих '+(sel+1)+' / '+g.p.length+' · вход '+(g.entry==null?'—':g.entry+1)+' · выход '+(g.exit==null?'—':g.exit+1)+'</p><div class="row">'+btn('commit',fromProfile?'Сохранить букву':'Принять в профиль','accent')+'</div>':'')+'<div class="row">'+btn('saveProfile','Профиль JSON')+btn('legacy','strokes.json')+btn('ductus','Ductus 4.5')+'</div></div></div><div class="grid pad"><div class="card"><h2>Проба соединений</h2><p class="muted">Показан сохранённый профиль. Примите изменения, чтобы обновить пробу.</p><div class="row"><input id="testword" value="'+e(inputText)+'" aria-label="Пробное слово">'+btn('tryword','Проверить')+'</div><div id="word"></div></div><div class="card"><h2>Библиотека</h2><div class="slots" data-results>'+keys.map((v,i)=>'<button data-char="'+i+'" class="'+(fromProfile&&v===c?'sel':'')+'" aria-label="Начертания '+e(v)+'">'+e(v)+'</button>').join('')+'</div><p class="inknote">'+(lib.samples.length?'Целых слов-образцов: '+lib.samples.length+'. Хранятся как референсы стыков, не делятся автоматически.':'Для вариантов повторно заполните ячейку и сохраните её.')+'</p></div></div>'}
let blockPick=0,editOpen=false,lastGeom=null;
function blockPanel(){let a;try{a=JSON.parse(draftText)}catch{return ''}if(!Array.isArray(a.blocks)||!a.blocks.length)return '';
blockPick=Math.max(0,Math.min(blockPick,a.blocks.length-1));let b=a.blocks[blockPick];const inp=(id,v)=>'<input type="number" step=".1" id="'+id+'" value="'+e(v)+'">',types={heading:'Заголовок',paragraph:'Абзац',formula:'Формула',list:'Список',diagram:'Схема',space:'Свободная зона'};
return '<details class="visual" '+(editOpen?'open':'')+'><summary>Визуальная правка страницы</summary><div class="visualgrid">'+lab('Ширина · мм',inp('vw',a.page?.widthMm??210))+lab('Высота · мм',inp('vh',a.page?.heightMm??297))+lab('Поля · мм',inp('vm',a.page?.marginMm??15))+'</div><div class="visualgrid">'+lab('Размер письма · мм',inp('vem',a.style?.emMm??5.5))+lab('След пера · мм',inp('vink',a.style?.inkMm??.35))+lab('Связное письмо','<input id="vj" type="checkbox" '+(a.style?.joinWriting!==false?'checked':'')+'>')+'</div>'+lab('Выберите блок','<select id="vb">'+a.blocks.map((r,i)=>'<option value="'+i+'" '+(i===blockPick?'selected':'')+'>'+e((i+1)+'. '+(types[r.type]||r.type)+' · '+String(r.text||r.items?.[0]||'').slice(0,28))+'</option>').join('')+'</select>')+'<div class="visualgrid">'+lab('Выравнивание','<select id="va">'+[['left','Слева'],['center','По центру'],['right','Справа']].map(([v,t])=>'<option value="'+v+'" '+((b.align|| (b.type==='formula'?'center':'left'))===v?'selected':'')+'>'+t+'</option>').join('')+'</select>')+lab('Отступ · мм',inp('vi',b.indentMm??0))+lab('Начать с листа','<input id="vp" type="checkbox" '+(b.newPage?'checked':'')+'>')+'</div>'+(['heading','paragraph','formula','list'].includes(b.type)?lab(b.type==='list'?'Пункты · по одному в строке':'Текст блока','<textarea id="vt" rows="2">'+e(b.type==='list'?(b.items||[]).join('\n'):(b.text||''))+'</textarea>'):'')+btn('applyVisual','Применить к макету')+'</details>'}
const modeHelp={select:'Нажмите на линию, чтобы выбрать штрих.',start:'Щёлкните у нужного конца. Открытый штрих разворачивается, у кольца начало перемещается к выбранной точке.',end:'Щёлкните у конца штриха. Порядок обхода обновится.',entry:'Выберите начало входящего штриха. Нажатие у другого конца развернёт штрих.',exit:'Выберите конец исходящего штриха основной буквы. Надстрочная дужка «й» остаётся самостоятельной.',split:'Нажмите внутри штриха, чтобы разделить его на два.',draw:'Проведите недостающий штрих мышью или пером. Начало и конец можно затем переставить.'};
function notes(){return '<div class="notegrid"><div class="card"><h2>Макет конспекта</h2><p class="muted">Вставьте план от агента или измените блоки вручную. Поля и переносы пересчитываются в миллиметрах.</p>'+lab('План · JSON', '<textarea id="draft" rows="11" spellcheck="false">'+e(draftText)+'</textarea>')+'<div class="row">'+btn('plan','Рассчитать','accent')+btn('richnote','Пример конспекта')+btn('loadnote','Открыть план')+btn('savenote','Скачать план')+'</div>'+blockPanel()+'<div class="row compact">'+btn('saveScene','Сохранить осевые линии JSON')+btn('savesvg','SVG страницы')+'</div><p class="inknote">Для точного экспорта нужны все начертания. При нехватке букв доступен макет без подмены почерка системным шрифтом. JSON сцены можно открыть в ASTRID → Мастерская → Плоттер для проверки геометрии и G-code; станок здесь не запускается.</p></div><div class="card"><h2>Предпросмотр</h2><div class="row compact">'+btn('prev','←')+'<span id="pn"></span>'+btn('next','→')+'</div><div class="paper" id="notepaper"></div><p id="diag" class="inknote"></p></div></div>'}
function render(){if(disposed)return;stop();main.innerHTML=[overview,forms,scanner,editor,notes][tab]();main.querySelectorAll('[data-do]').forEach(b=>b.onclick=()=>{try{let v=action(b.dataset.do);if(v?.catch)v.catch(ex=>status(ex.message))}catch(ex){status(ex.message)}});$('#sheet')?.addEventListener('change',ev=>{sheet=+ev.target.value;result=[];pick=-1;render()});$('#th')?.addEventListener('change',ev=>{threshold=+ev.target.value;result=[];render()});main.querySelectorAll('[data-cell]').forEach(b=>b.onclick=()=>loadCell(+b.dataset.cell));main.querySelectorAll('[data-char]').forEach(b=>b.onclick=()=>{let ch=Object.keys(lib.chars)[+b.dataset.char],ids=[lib.chars[ch],...(lib.alts[ch]||[])];let id=ids[(ids.indexOf(fromProfile)+1)%ids.length];fromProfile=id;pick=-1;c=ch;g=JSON.parse(JSON.stringify(lib.glyphs[id]));sel=0;mode='select';original=null;history=[];navigate(3);status('Редактируется '+id+' • варианты переключаются повторным нажатием буквы.')});if(tab===2){if(src)drawSheet();const dz=$('.dropzone');dz.ondragover=ev=>{ev.preventDefault();dz.classList.add('drag-over')};dz.ondragleave=()=>dz.classList.remove('drag-over');dz.ondrop=ev=>{ev.preventDefault();dz.classList.remove('drag-over');let file=ev.dataTransfer.files[0];if(file){if(!/^image\/(jpeg|png|webp)$/.test(file.type)){status('Выберите JPG, PNG или WebP.');return}loadImg(file,file.name).catch(ex=>status(ex.message))}}}if(tab===3){if(g)bindEditor();word()}if(tab===4){const vb=$('#vb'),det=$('.visual');if(det)det.ontoggle=()=>{editOpen=det.open};if(vb)vb.onchange=()=>{blockPick=+vb.value;editOpen=true;render()};$('#draft').oninput=ev=>{draftText=ev.target.value;noteView=null;lastGeom=null;setNoteButtons();$('#pn').textContent='—';$('#diag').textContent='План изменён. Нажмите «Рассчитать».';$('#notepaper').innerHTML=''};calc()}}
function newScan(img,name){let scale=Math.min(1,1800/Math.max(img.height,img.width)),cn=document.createElement('canvas');cn.width=Math.max(1,Math.round(img.width*scale));cn.height=Math.max(1,Math.round(img.height*scale));let ct=cn.getContext('2d',{willReadFrequently:true});ct.fillStyle='white';ct.fillRect(0,0,cn.width,cn.height);ct.drawImage(img,0,0,cn.width,cn.height);src=cn;scanName=name;warped=null;result=[];manual=[];scanWarn='';manualMode=false;let q=S.markers(ct.getImageData(0,0,cn.width,cn.height));if(q)register(q);else{manualMode=true;scanWarn='Не все четыре метки распознаны. Нажмите центры по порядку: верхняя левая, верхняя правая, нижняя правая, нижняя левая.'}navigate(2)}
function register(q){let p=q.map((a,i)=>{let b=q[(i+1)%4],c=q[(i+2)%4];return (b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0])});if(p.some(a=>a<=0))throw Error('Неверный порядок меток: начните с верхней левой, затем по часовой стрелке.');warped=S.warp(src.getContext('2d').getImageData(0,0,src.width,src.height),q);manual=q;manualMode=false;let id=S.code(warped);loadedPage=id>=0;if(loadedPage){sheet=id;scanWarn='Код листа: '+(id+1)+'. Проверьте ячейки и ход пера.'}else scanWarn='Код набора не прочитан. Выберите правильный набор вручную перед разбором.'}
function drawSheet(){let c=$('#sheetcan');c.width=src.width;c.height=src.height;const ct=c.getContext('2d');ct.drawImage(src,0,0);ct.fillStyle='#181818';ct.strokeStyle='#181818';ct.lineWidth=src.width/300;for(let i=0;i<manual.length;i++){const [x,y]=manual[i];ct.beginPath();ct.arc(x,y,src.width*.015,0,7);ct.strokeStyle='#ffffff';ct.lineWidth=src.width/180;ct.stroke();ct.strokeStyle='#111111';ct.lineWidth=src.width/340;ct.stroke();ct.font=src.width*.024+'px monospace';ct.strokeStyle='#ffffff';ct.lineWidth=src.width/160;ct.strokeText(String(i+1),x+src.width*.019,y);ct.fillStyle='#111111';ct.fillText(String(i+1),x+src.width*.019,y)}c.onclick=ev=>{if(!manualMode)return;let r=c.getBoundingClientRect();manual.push([(ev.clientX-r.left)*c.width/r.width,(ev.clientY-r.top)*c.height/r.height]);if(manual.length===4){try{register(manual)}catch(er){manual=[];scanWarn=er.message};render()}else drawSheet()}}
function processAll(){if(!warped){status('Сначала загрузите скан и укажите четыре метки.');return}if(S.code(warped)>=0&&S.code(warped)!==sheet){status('Выбранный набор не совпадает с кодом листа.');return}result=[];for(let t of S.cells(sheet)){let v=S.extract(warped,t,threshold);if(v){const {gray,sourceCrop,...glyph}=v;result.push({c:t.c,glyph,sourceCrop,gray,saved:false})}}render();status('Непустых ячеек: '+result.length+'. Выберите букву для проверки.')}
function loadCell(i){pick=i;let v=result[i];g=JSON.parse(JSON.stringify(v.glyph));c=v.c;original=v;fromProfile=null;sel=0;mode='select';history=[];navigate(3);status('Скан не сохраняется автоматически. Примите начертание после проверки.')}
function animateOrPaint(progress=1){let cv=$('#glyphcan');if(!cv||!g)return;const ctx=cv.getContext('2d'),W=cv.width,H=cv.height;ctx.clearRect(0,0,W,H);ctx.fillStyle='#f1f1f1';ctx.fillRect(0,0,W,H);if(!edmat)setupMat();let m=edmat;
function xy(p){return [m.dx+p[0]*m.s,m.dy-p[1]*m.s]}function line(p,col,width=3,dash=[]){if(!p.length)return;ctx.beginPath();let q=xy(p[0]);ctx.moveTo(...q);p.slice(1).forEach(v=>ctx.lineTo(...xy(v)));ctx.strokeStyle=col;ctx.lineWidth=width;ctx.setLineDash(dash);ctx.lineCap='round';ctx.lineJoin='round';ctx.stroke();ctx.setLineDash([]);if(p.length===1){ctx.fillStyle=col;ctx.beginPath();ctx.arc(...q,width/2,0,7);ctx.fill()}}
if(original){let v=original,im=original.bitmap;if(!im){let ca=document.createElement('canvas');ca.width=v.sourceCrop.w;ca.height=v.sourceCrop.h;let cx=ca.getContext('2d'),id=cx.createImageData(ca.width,ca.height);v.gray.forEach((v,i)=>{id.data[i*4]=id.data[i*4+1]=id.data[i*4+2]=v;id.data[i*4+3]=255});cx.putImageData(id,0,0);original.bitmap=ca;im=ca}const q=v.sourceCrop,upp=q.upp,[x,y]=xy([25-q.xmin*upp,q.base*upp]);ctx.globalAlpha=.25;ctx.drawImage(im,x,y,im.width*upp*m.s,im.height*upp*m.s);ctx.globalAlpha=1}
ctx.strokeStyle='#c9c9c9';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(0,m.dy);ctx.lineTo(W,m.dy);ctx.stroke();ctx.font='14px monospace';ctx.fillStyle='#696969';ctx.fillText('BASELINE  0',14,Math.max(18,Math.min(H-8,m.dy-7)));
let n=g.p.reduce((v,p)=>v+p.length,0),remain=Math.ceil(n*progress);g.p.forEach((p,i)=>{if(progress<1)line(p,'#dedede',2);line(p.slice(0,Math.max(0,remain)),i===sel?'#171717':'#686868',i===sel?4:3);remain-=p.length});line(draw,'#101010',4);function marker(q,kind){let [x,y]=xy(q);ctx.lineWidth=3;ctx.strokeStyle=kind<2?'#101010':'#555555';ctx.fillStyle=ctx.strokeStyle;ctx.beginPath();if(kind<2)ctx.arc(x,y,kind?8:5,0,7);else{ctx.moveTo(x,y-10);ctx.lineTo(x+10,y);ctx.lineTo(x,y+10);ctx.lineTo(x-10,y);ctx.closePath()}kind===0?ctx.fill():ctx.stroke()}if(progress===1&&g.p[sel]){marker(g.p[sel][0],0);marker(g.p[sel].at(-1),1);if(g.p[g.entry])marker(g.p[g.entry][0],2);if(g.p[g.exit])marker(g.p[g.exit].at(-1),2)}}
function setupMat(){let xmin=0,xmax=Math.max(600,g.w),ymin=-220,ymax=750;g.p.forEach(p=>p.forEach(([x,y])=>{xmin=Math.min(xmin,x);xmax=Math.max(xmax,x);ymin=Math.min(ymin,y);ymax=Math.max(ymax,y)}));let s=Math.min(890/(xmax-xmin||1),430/(ymax-ymin||1));edmat={s,dx:(1000-(xmax-xmin)*s)/2-xmin*s,dy:(520-(ymax-ymin)*s)/2+ymax*s}}
function remember(){history.push(JSON.stringify(g));if(history.length>35)history.shift()}
function nearestStroke(pt){
  let best=null,dist=Infinity;
  g.p.forEach((path,i)=>{
    const test=(u,v,j)=>{let dx=v[0]-u[0],dy=v[1]-u[1],den=dx*dx+dy*dy,t=den?Math.max(0,Math.min(1,((pt[0]-u[0])*dx+(pt[1]-u[1])*dy)/den)):0;
      let q=[u[0]+t*dx,u[1]+t*dy],d=Math.hypot(q[0]-pt[0],q[1]-pt[1]);if(d<dist){dist=d;best={i,j,t,q,vertex:j+(t>=.5?1:0)}}};
    if(path.length===1)test(path[0],path[0],0);
    for(let j=0;j<path.length-1;j++)test(path[j],path[j+1],j)
  });return best&&dist*edmat.s<=60?best:null
}
function bindEditor(){setupMat();let cv=$('#glyphcan');animateOrPaint();const toPoint=ev=>{let b=cv.getBoundingClientRect();return [Math.round(((ev.clientX-b.left)*cv.width/b.width-edmat.dx)/edmat.s),Math.round((edmat.dy-(ev.clientY-b.top)*cv.height/b.height)/edmat.s)]};cv.onpointerdown=ev=>{
  stop();cv.setPointerCapture(ev.pointerId);let pt=toPoint(ev);
  if(mode==='draw'){draw=[pt];return}
  let hit=nearestStroke(pt);if(!hit){status('Нажмите ближе к линии.');return}
  let {i,j,t,q,vertex}=hit;sel=i;const p=g.p[i],last=p.length-1;
  if(mode==='select'){render();return}
  if(mode==='split'){
    // Insert the projection point on a sparse segment so splitting is possible
    // even when a simplified centreline has no interior stored vertex.
    let at=vertex,points=p;
    if(t>0.015&&t<.985&&last>0){points=[...p.slice(0,j+1),q,...p.slice(j+1)];at=j+1}
    if(at<=0||at>=points.length-1){status('Разрез нужен внутри штриха.');return}
    remember();g.p.splice(i,1,points.slice(0,at+1),points.slice(at));g.marks=(g.marks||[]).flatMap(n=>n===i?[i,i+1]:[n>i?n+1:n]);g.entry=g.exit=null;status('Штрих разделён.');
  }else{
    let start=mode==='start'||mode==='entry',end=mode==='end'||mode==='exit',closed=last>2&&Math.hypot(p[0][0]-p[last][0],p[0][1]-p[last][1])<2;
    if(!closed&&last>0){let a=Math.hypot(p[0][0]-pt[0],p[0][1]-pt[1]),b=Math.hypot(p[last][0]-pt[0],p[last][1]-pt[1]);if(Math.min(a,b)*edmat.s>60){status('Нажмите у начала или конца штриха.');return}vertex=a<=b?0:last}
    if((mode==='entry'||mode==='exit')&&last<1){status('Для стыка нужен направленный штрих, а не точка.');return}
    remember();if(closed){let pts=p.slice(0,-1),at=vertex%pts.length;g.p[i]=[...pts.slice(at),...pts.slice(0,at),pts[at]]}else if(start&&vertex===last||end&&vertex===0)p.reverse();
    if(mode==='entry'||mode==='exit')g.marks=(g.marks||[]).filter(n=>n!==i);
    if(mode==='entry')g.entry=i;if(mode==='exit')g.exit=i;
    status(mode==='entry'?'Вход буквы задан.':mode==='exit'?'Выход буквы задан.':'Порядок обхода обновлён.');
  }render()
};cv.onpointermove=ev=>{if(mode==='draw'&&draw.length){let p=toPoint(ev),q=draw.at(-1);if(Math.hypot(p[0]-q[0],p[1]-q[1])>5){draw.push(p);animateOrPaint()}}};cv.onpointerup=()=>{if(mode==='draw'&&draw.length){remember();g.p.push(draw);sel=g.p.length-1;draw=[];render()}};cv.onpointercancel=()=>{draw=[];animateOrPaint()};$('#advance').onchange=ev=>{let n=Number(ev.target.value);if(Number.isFinite(n)&&n>=1&&n<=20000){remember();g.w=n}else ev.target.value=g.w}}

function swap(to){if(!g.p[to])return;remember();[g.p[sel],g.p[to]]=[g.p[to],g.p[sel]];for(let k of ['entry','exit']){if(g[k]===sel)g[k]=to;else if(g[k]===to)g[k]=sel}g.marks=(g.marks||[]).map(n=>n===sel?to:n===to?sel:n);sel=to}
function word(){let el=$('#word');if(!el)return;
  // Drawing controls redraw the editor DOM, but the committed profile and
  // specimen text are usually unchanged. Cache only this pure presentation.
  const show=v=>{if(v.markup)el.innerHTML=v.value;else el.textContent=v.value};
  const finish=(value,markup=false)=>{wordCache={epoch:profileEpoch,text:inputText,value,markup};show(wordCache)};
  if(wordCache&&wordCache.epoch===profileEpoch&&wordCache.text===inputText){show(wordCache);return}
  try{if(!inputText){finish('Введите слово.');return}let v=D.layout(P.ductus(lib),inputText,{slant:33,paper:148,height:3,softness:15});
    if(v.missing.length){finish('Нет начертаний: '+v.missing.join(' '));return}
    let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity;
    for(let p of v.paths)for(let [x,y] of p){left=Math.min(left,x);right=Math.max(right,x);top=Math.min(top,y);bottom=Math.max(bottom,y)}
    if(!Number.isFinite(left)){finish('Нет видимых штрихов.');return}
    left-=2;top-=2;let width=Math.max(15,right-left+2),height=Math.max(6,bottom-top+2);
    let rendered=D.svg(v).replace(/^<\?xml[^>]+>/,'').replace(/width="[^"]+" height="[^"]+" viewBox="[^"]+"/,'viewBox="'+[left,top,width,height].join(' ')+'" style="max-height:100px;width:100%"').replaceAll('#172c4b','#171717');
    finish('<div class="paper">'+rendered+'</div>',true);
  }catch(ex){finish('Проверка: '+ex.message)}
}

function calc(){try{draft=JSON.parse(draftText);noteView=L.plan(draft,nobj()?lib:undefined);pageNo=Math.min(Math.max(1,pageNo),noteView.pages.length);try{localStorage.setItem('astrid.penlab.draft.v1',draftText)}catch{}showNote()}catch(ex){noteView=null;lastGeom=null;setNoteButtons();$('#diag').textContent=ex.message;$('#notepaper').textContent='Исправьте план.';$('#pn').textContent='—'}}
function noteSvg(geom){let w=geom.widthMm,h=geom.heightMm;return '<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'mm" height="'+h+'mm" viewBox="0 0 '+w+' '+h+'"><g fill="none" stroke="#171717" stroke-width="'+(geom.inkMm||.35)+'" stroke-linecap="round" stroke-linejoin="round">'+geom.paths.map(p=>p.length===1?'<circle cx="'+p[0][0]+'" cy="'+p[0][1]+'" r="'+(geom.inkMm||.35)/2+'" fill="#171717"/>':'<path d="'+S.pathsD(p)+'"/>').join('')+'</g></svg>'}
function setNoteButtons(){const set=(id,off)=>{let b=$('[data-do='+id+']');if(b)b.disabled=off};set('prev',!noteView||pageNo<=1);set('next',!noteView||pageNo>=noteView.pages.length);set('savenote',!noteView);set('saveScene',!lastGeom);set('savesvg',!lastGeom)}
function showNote(){let pg=noteView.pages[pageNo-1],geom=null,err='';try{if(nobj())geom=L.render(draft,lib,pageNo)}catch(ex){err=ex.message}lastGeom=geom;setNoteButtons();$('#pn').textContent=pageNo+' / '+noteView.pages.length;let miss=noteView.diagnostics.missingGlyphs||[];
$('#diag').textContent=geom?'Точные осевые траектории · '+geom.paths.length+' штрихов · '+(geom.diagnostics.joinedPairs||0)+' соединений · размеры в мм.':!nobj()?'Оценочный план. Для экспорта траекторий откройте свой профиль.':miss.length?'Схема размещения, не образец почерка. Нет глифов: '+miss.slice(0,45).map(v=>v.char).join(' ')+(miss.length>45?' …':''):'Экспорт недоступен: '+(err||'проверьте профиль.');
$('#notepaper').innerHTML=geom?noteSvg(geom):'<svg viewBox="0 0 '+pg.widthMm+' '+pg.heightMm+'"><rect width="100%" height="100%" fill="white"/>'+pg.items.map(it=>{let b=it.box;if(!b)return '';return '<rect x="'+b.x+'" y="'+b.y+'" width="'+b.width+'" height="'+b.height+'" fill="'+(it.type==='diagram'?'#bdbdbd':'#ededed')+'"/>'+(it.text?'<text x="'+b.x+'" y="'+(it.baselineMm??b.y+b.height*.8)+'" font-size="'+Math.min(5,b.height*.76)+'" fill="#333">'+e(it.text)+'</text>':'')}).join('')+'</svg>'}

async function choose(accept){return await new Promise(resolve=>{let f=document.createElement('input');f.type='file';f.accept=accept;f.onchange=()=>resolve(f.files[0]);f.oncancel=()=>resolve(null);f.click()})}
async function loadImg(blob,name){if(blob.size>32*1024*1024)throw Error('Максимальный размер файла 32 МБ.');let u=URL.createObjectURL(blob);try{let img=new Image();img.src=u;await img.decode();if(!disposed)newScan(img,name)}finally{URL.revokeObjectURL(u)}}
async function action(id){if(id.startsWith('mode-')){mode=id.slice(5);render();return}if(id==='forms')return navigate(1);if(id==='scanTab')return navigate(2);if(id==='noteTab')return navigate(4);if(id==='backscan')return navigate(2);if(id==='manage')return navigate(3);if(id==='formsvg')return dl('PenLab-A4-'+(sheet+1)+'.svg',S.sheet(sheet),'image/svg+xml');if(id==='print'||id==='printAll'){let f=document.createElement('iframe');f.style.cssText='position:fixed;left:-10000px;top:0;width:210mm;height:297mm';f.onload=()=>{f.contentWindow.focus();f.contentWindow.print();setTimeout(()=>f.remove(),60000)};f.srcdoc='<style>@page{size:A4;margin:0}*{margin:0;padding:0}svg{display:block;width:210mm;height:297mm;break-after:page}svg:last-child{break-after:auto}</style>'+(id==='printAll'?S.titles.map((_,i)=>S.sheet(i)).join(''):S.sheet(sheet));document.body.append(f);return}
if(id==='demo'){await loadImg(new Blob([S.sheet(0,true)],{type:'image/svg+xml'}),'Демоскан · синтетический образец');if(warped)processAll();return}
if(id==='scan'){let f=await choose('image/jpeg,image/png,image/webp');if(f)await loadImg(f,f.name);return}if(id==='corners'){manual=[];warped=null;result=[];manualMode=true;scanWarn='Нажмите центры: верх слева → верх справа → низ справа → низ слева.';render();return}if(id==='process')return processAll();
if(id==='openProfile'){let f=await choose('application/json,.json');if(f){if(f.size>20e6)throw Error('Профиль слишком большой.');let candidate=P.read(JSON.parse(await f.text()));if(nobj()&&!confirm('Заменить открытый профиль? Перед заменой скачайте копию, если нужно.'))return;lib=candidate;g=null;fromProfile=null;save();render();status('Открыт профиль: '+nobj()+' начертаний.')}return}
if(id==='saveProfile')return json('penlab-profile.json',lib);if(id==='legacy')return json('sasha_strokes.json',P.simple(lib));if(id==='ductus'){let o=P.ductus(lib);D.validateLibrary(o);return json('sasha_ductus.json',o)}if(id==='tryword'){inputText=$('#testword').value.slice(0,200);word();return}
if(id==='undo'){if(history.length){g=JSON.parse(history.pop());sel=Math.min(sel,Math.max(0,g.p.length-1));render()}return}
if(id==='play'){stop();let begin=performance.now(),duration=2400;function frame(ts){let f=Math.min(1,(ts-begin)/duration);animateOrPaint(f);if(f<1)raf=requestAnimationFrame(frame)}raf=requestAnimationFrame(frame);return}
if(id==='mark'){if(!g.p[sel])return;remember();let v=new Set(g.marks||[]);if(v.has(sel))v.delete(sel);else{v.add(sel);if(g.entry===sel)g.entry=null;if(g.exit===sel)g.exit=null}g.marks=[...v];render();return}if(id==='noports'){remember();g.entry=g.exit=null;render();return}if(id==='reverse'){if(g.p[sel]){remember();g.p[sel].reverse()}render();return}if(id==='up'){swap(sel-1);render();return}if(id==='down'){swap(sel+1);render();return}
if(id==='delete'){if(g.p[sel]){remember();g.p.splice(sel,1);g.marks=(g.marks||[]).filter(n=>n!==sel).map(n=>n>sel?n-1:n);g.entry=g.exit=null;sel=Math.max(0,Math.min(sel,g.p.length-1))}render();return}
if(id==='join'){let a=g.p[sel],b=g.p[sel+1];if(!a||!b)throw Error('Нет следующего штриха.');let gap=Math.hypot(a.at(-1)[0]-b[0][0],a.at(-1)[1]-b[0][1]);if(gap>180)throw Error('Концы слишком далеко. Измените порядок или разверните штрих.');remember();g.p.splice(sel,2,[...a,...(gap<1?b.slice(1):b)]);g.marks=(g.marks||[]).filter(n=>n!==sel&&n!==sel+1).map(n=>n>sel+1?n-1:n);g.entry=g.exit=null;render();return}
if(id==='commit'){if(!g.p.length)throw Error('Не осталось штрихов.');P.valid(g);g.reviewed=true;if(fromProfile)lib.glyphs[fromProfile]=JSON.parse(JSON.stringify(g));else{if(result[pick]?.saved)throw Error('Ячейка уже добавлена. Откройте сохранённую букву в библиотеке.');P.add(lib,c,g);if(result[pick]){result[pick].saved=true;result[pick].glyph=JSON.parse(JSON.stringify(g))}}save();render();status(storeOK?'Сохранено: '+c+'.':'Скачайте профиль: локальное сохранение недоступно.');return}
if(id==='applyVisual'){let a=JSON.parse(draftText),b=a.blocks[blockPick];
a.page={...(a.page||{}),widthMm:+$('#vw').value,heightMm:+$('#vh').value,marginMm:+$('#vm').value};a.style={...(a.style||{}),emMm:+$('#vem').value,inkMm:+$('#vink').value,joinWriting:$('#vj').checked};b.align=$('#va').value;b.indentMm=+$('#vi').value;b.newPage=$('#vp').checked;if($('#vt')){if(b.type==='list')b.items=$('#vt').value.split('\n').filter(t=>t.trim());else b.text=$('#vt').value}
L.plan(a,nobj()?lib:undefined);draftText=JSON.stringify(a,null,2);editOpen=true;navigate(4);status('Расположение пересчитано.');return}if(id==='plan'){calc();return}if(id==='richnote'){draftText=JSON.stringify({format:'penlab.note/1',title:'Как читать микропрепарат',blocks:[{type:'heading',text:'Как читать микропрепарат'},{type:'paragraph',text:'Сначала рассматривают препарат при малом увеличении: оценивают общий рисунок ткани, границы и расположение слоёв.'},{type:'list',items:['Найти ориентир на малом увеличении.','Перейти к клеткам и межклеточному веществу.','Записать признаки и проверить вывод.']},{type:'space',heightMm:14},{type:'heading',text:'Масштаб'},{type:'formula',text:'M = L / l'},{type:'paragraph',text:'M — увеличение; L — размер изображения; l — размер объекта. Обе длины измеряют в одинаковых единицах.'},{type:'diagram',widthMm:46,heightMm:16,paths:[[[0,8],[6,2],[13,2],[19,8],[13,14],[6,14],[0,8]],[[23,8],[43,8]],[[40,5],[43,8],[40,11]]]}]},null,2);navigate(4);return}if(id==='loadnote'){let f=await choose('.json,application/json');if(f){if(f.size>1e6)throw Error('План больше 1 МБ');draftText=await f.text();navigate(4)}return}if(id==='savenote'){if(!noteView)throw Error('Сначала рассчитайте план.');return json('penlab-note.json',noteView.draft)}
if(id==='prev'||id==='next'){if(noteView){pageNo=Math.max(1,Math.min(noteView.pages.length,pageNo+(id==='next'?1:-1)));showNote()}return}if(id==='saveScene'||id==='savesvg'){if(!lastGeom)throw Error('Сначала рассчитайте точную страницу.');let n=lastGeom;if(id==='savesvg')dl('page-'+pageNo+'.svg',noteSvg(n),'image/svg+xml');else json('scene-page-'+pageNo+'.json',{objects:[{id:'penlab-'+pageNo,name:'Конспект · '+pageNo,visible:true,no_optimize:true,paths:n.paths}]});return}}
navigate(0);if(!storeOK)status('Хранилище браузера недоступно. Сохраняйте профиль вручную.');return ()=>{disposed=true;clearTimeout(timer);stop();shadow.replaceChildren()};
}

const React=require('react');const e=React.createElement;
function Launch(){const ref=React.useRef(null);React.useEffect(()=>()=>{if(ref.current)ref.current.close()},[]);
return e('button',{type:'button',title:'Открыть лабораторию почерка ASTRID', 'aria-label':'Открыть Pen Lab',style:{padding:'6px 12px',border:'1px solid #67676b',borderRadius:8,cursor:'pointer',fontSize:12},onClick:()=>{if(ref.current?.open)return;
const d=document.createElement('dialog'),bar=document.createElement('div'),close=document.createElement('button'),area=document.createElement('div');
d.setAttribute('aria-label','Лаборатория почерка ASTRID');d.style.cssText='position:fixed;inset:0;margin:0;padding:0;width:100vw;max-width:100vw;height:100dvh;max-height:100dvh;border:0;background:#111111;color:#eeeeee;overflow:auto;color-scheme:dark;';close.textContent='← В Harness';close.type='button';bar.style.cssText='display:flex;justify-content:flex-end;align-items:center;padding:7px 16px;background:#181818;border-bottom:1px solid #333;position:sticky;top:0;z-index:3';close.style.cssText='padding:8px 12px;border:1px solid #555;border-radius:8px;background:#232323;color:#eeeeee;cursor:pointer';close.onclick=()=>d.close();
bar.append(close);d.append(bar,area);document.body.appendChild(d);d.showModal();ref.current=d;const dispose=mountPenLab(area,Scan,Profile,Layout,Ductus,theme);d.addEventListener('close',()=>{dispose();d.remove();ref.current=null},{once:true});}},'✎ Pen Lab')}
function Page(){const ref=React.useRef(null);React.useEffect(()=>mountPenLab(ref.current,Scan,Profile,Layout,Ductus,theme),[]);return e('section',{'data-astrid-page':'penlab',style:{minWidth:0,width:'100%',height:'100%',overflow:'auto'}},e('div',{ref}))}
return {inject:['slots','layout'],apply(ctx){
 ctx.effect(()=>ctx.slots.inject('main',()=>{const dispose=ctx.slots.register({name:'main',key:'astrid-penlab'},Page);const section={id:'penlab',label:'Почерк',order:55,icon:'M3 19l4-1 13-13-3-3L4 15zM12 5l4 4',open:()=>ctx.get('layout')?.selectPanel('astrid-penlab')};const announce=()=>window.dispatchEvent(new CustomEvent('astrid:register',{detail:section}));window.addEventListener('astrid:discover',announce);announce();return ()=>{window.removeEventListener('astrid:discover',announce);window.dispatchEvent(new CustomEvent('astrid:unregister',{detail:section}));dispose?.()}}));
 ctx.effect(()=>ctx.slots.inject('sidebar.footer.action',()=>ctx.slots.register({name:'sidebar.footer.action',id:'astrid-penlab-launch',order:30},Launch)))
}}},meta:()=>({})});
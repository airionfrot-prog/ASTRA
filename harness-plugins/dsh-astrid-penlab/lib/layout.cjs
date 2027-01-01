/* PenLab paginated notebook. CJS and a dependency-free browser module. */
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

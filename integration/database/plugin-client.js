window.__ModuleLoader__.load({id:"dsh-astrid-memory",factory(require){
 const React=require('react'),h=React.createElement
 const [id,title,placeholder,action]=["memory","Memory OS","Факт, заметка или ссылка на источник","Добавить запись"]
 function Graph({nodes,edges,active,choose,compact,explain}){
  const [cam,C]=React.useState([0,0,1]),[moves,M]=React.useState({}),drag=React.useRef(null)
  const [x,y,z]=cam, zoom=k=>C([x,y,Math.max(.35,Math.min(4,z*k))])
  function point(e){
   const svg=e.currentTarget.ownerSVGElement||e.currentTarget
   return new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse())
  }
  const pos={}
  const per=nodes.length<=11?10:12
  nodes.forEach((n,i)=>{
   const j=i-1,ring=Math.floor(j/per),a=(j%per)*Math.PI*2/Math.min(per,nodes.length-1-ring*per)+ring*.26
   pos[n.id]=moves[n.id]||(i?[(216+ring*105)*Math.cos(a),(145+ring*100)*Math.sin(a)]:[0,0])
  })
  const outer=Math.max(0,Math.ceil((nodes.length-1)/per)-1)
  const w=285+outer*105,b=205+outer*100
  const bounds=[-w,-b,w*2,b*2].join(' ')
  function down(e,n){
   e.stopPropagation()
   e.currentTarget.setPointerCapture(e.pointerId)
   drag.current={p:point(e),n,origin:n?pos[n.id]:[x,y]}
  }
  function move(e){
   const d=drag.current;if(!d)return
   const p=point(e),dx=p.x-d.p.x,dy=p.y-d.p.y
   if(!d.moved&&Math.hypot(dx,dy)<4)return
   d.moved=true
   if(d.n)M({...moves,[d.n.id]:[d.origin[0]+dx/z,d.origin[1]+dy/z]})
   else C([d.origin[0]+dx,d.origin[1]+dy,z])
  }
  const ref=React.useRef(null)
  React.useEffect(()=>{
   const el=ref.current
   const wheel=e=>{if(compact&&!e.ctrlKey)return;e.preventDefault();C(([a,b,k])=>[a,b,Math.min(4,Math.max(.35,k*Math.exp(-e.deltaY*.0015)))])}
   el.addEventListener('wheel',wheel,{passive:false})
   return ()=>el.removeEventListener('wheel',wheel)
  },[compact])
  return h('div',{className:'canvas',ref},
   h('svg',{viewBox:bounds,onPointerDown:e=>down(e,null),onPointerMove:move,onPointerCancel:()=>drag.current=null,onPointerUp:()=>{const d=drag.current;drag.current=null;if(d?.n&&!d.moved)choose(d.n.id)}},
    h('g',{transform:'translate('+x+' '+y+') scale('+z+')'},
     edges.map(([a,b],i)=>h('g',{key:i},h('line',{x1:pos[a][0],y1:pos[a][1],x2:pos[b][0],y2:pos[b][1],stroke:a===active||b===active?'#cccbd3':'#63636c',strokeDasharray:a===active||b===active?'':'3 5'}),h('line',{x1:pos[a][0],y1:pos[a][1],x2:pos[b][0],y2:pos[b][1],role:'button',tabIndex:0,'aria-label':'Источник '+a+' · '+nodes.find(n=>n.id===b).name,stroke:'white',strokeOpacity:0,strokeWidth:11,onPointerDown:e=>e.stopPropagation(),onClick:()=>explain(a,b),onKeyDown:e=>{if(e.key==='Enter')explain(a,b)}}))),
     nodes.map((n,i)=>{
      const r=i?n.kind===2?25:32:45,selected=n.id===active
      return h('g',{key:n.id,transform:'translate('+pos[n.id].join(' ')+')',role:'button',tabIndex:0,'aria-label':n.name,onKeyDown:e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();choose(n.id)}},onPointerDown:e=>down(e,n)},
       h('title',null,n.name),h('circle',{r:r+5,fill:'none',stroke:selected?'#eee':'#404045'}),
       h('circle',{r,fill:selected?'#fafafa':'#29292e',stroke:'#777780'}),
       h('text',{textAnchor:'middle',y:4,fontSize:n.kind===2?16:i?10:13,fill:selected?'#111':'white'},n.kind===2?'▤':n.name.length<=9?n.name:n.name.slice(0,7)+'…'),
       h('text',{textAnchor:'middle',y:r+20,fontSize:compact?16:outer?15:14,fill:'#fff',stroke:'#19191c',strokeWidth:4,paintOrder:'stroke'},n.kind===2?(n.name.length>12?n.name.slice(0,11)+'…':n.name):n.kind===1?'Контакт':'Тема'))
     }))),
    !compact&&h('div',{className:'tools'},...[['−',()=>zoom(z/1.2)],[Math.round(z*100)+'%',()=>{C([0,0,1]);M({})}],['+',()=>zoom(z*1.2)]].map(([label,onClick])=>h('button',{key:label,onClick},label))))
 }
 const pixel='data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNjAiIGhlaWdodD0iMjIwIiB2aWV3Qm94PSIwIDAgMjYwIDIyMCI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJib2R5LWlkbGUiIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBzdG9wLWNvbG9yPSIjZmZmIi8+PHN0b3Agb2Zmc2V0PSIuNjIiIHN0b3AtY29sb3I9IiNGMkYyRjQiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiNDOEM4Q0QiLz48L2xpbmVhckdyYWRpZW50PjxyYWRpYWxHcmFkaWVudCBpZD0ic2hhZG93LWlkbGUiPjxzdG9wIHN0b3AtY29sb3I9IiMxMTExMTMiIHN0b3Atb3BhY2l0eT0iLjIyIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLW9wYWNpdHk9IjAiLz48L3JhZGlhbEdyYWRpZW50PjxsaW5lYXJHcmFkaWVudCBpZD0ic2NyZWVuLWlkbGUiIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBzdG9wLWNvbG9yPSIjMjkyOTJEIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjMEIwQjBEIi8+PC9saW5lYXJHcmFkaWVudD48L2RlZnM+CjxlbGxpcHNlIGN4PSIxMzAiIGN5PSIxODUiIHJ4PSI4NiIgcnk9IjE1IiBmaWxsPSJ1cmwoI3NoYWRvdy1pZGxlKSIvPjxyZWN0IHg9IjU3IiB5PSI0MCIgd2lkdGg9IjE1MSIgaGVpZ2h0PSIxMjQiIHJ4PSIzOSIgZmlsbD0iI0FEQjBCNSIgc3Ryb2tlPSIjOTk5QkExIi8+PHJlY3QgeD0iNDciIHk9IjM2IiB3aWR0aD0iMTUxIiBoZWlnaHQ9IjEyNCIgcng9IjM5IiBmaWxsPSJ1cmwoI2JvZHktaWRsZSkiIHN0cm9rZT0iI0Q0RDREOCIvPjxyZWN0IHg9IjYxIiB5PSI0OSIgd2lkdGg9IjEyNCIgaGVpZ2h0PSI5MSIgcng9IjI3IiBmaWxsPSJ1cmwoI3NjcmVlbi1pZGxlKSIgc3Ryb2tlPSIjNTc1NzVEIi8+PHBhdGggZD0iTTc0IDU5cTktOCAyMy04aDU3IiBzdHJva2U9IiNmZmYiIG9wYWNpdHk9Ii4xOCIgZmlsbD0ibm9uZSIgc3Ryb2tlLXdpZHRoPSIyIi8+PHJlY3QgeD0iOTEiIHk9Ijc5IiB3aWR0aD0iNSIgaGVpZ2h0PSI1IiByeD0iLjciIGZpbGw9IiNGNUY1RjQiLz48cmVjdCB4PSI5NyIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjEwMyIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjkxIiB5PSI4NSIgd2lkdGg9IjUiIGhlaWdodD0iNSIgcng9Ii43IiBmaWxsPSIjRjVGNUY0Ii8+PHJlY3QgeD0iOTciIHk9Ijg1IiB3aWR0aD0iNSIgaGVpZ2h0PSI1IiByeD0iLjciIGZpbGw9IiNGNUY1RjQiLz48cmVjdCB4PSIxMDMiIHk9Ijg1IiB3aWR0aD0iNSIgaGVpZ2h0PSI1IiByeD0iLjciIGZpbGw9IiNGNUY1RjQiLz48cmVjdCB4PSI5MSIgeT0iOTEiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9Ijk3IiB5PSI5MSIgd2lkdGg9IjUiIGhlaWdodD0iNSIgcng9Ii43IiBmaWxsPSIjRjVGNUY0Ii8+PHJlY3QgeD0iMTAzIiB5PSI5MSIgd2lkdGg9IjUiIGhlaWdodD0iNSIgcng9Ii43IiBmaWxsPSIjRjVGNUY0Ii8+PHJlY3QgeD0iOTEiIHk9Ijk3IiB3aWR0aD0iNSIgaGVpZ2h0PSI1IiByeD0iLjciIGZpbGw9IiNGNUY1RjQiLz48cmVjdCB4PSI5NyIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjEwMyIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE0OCIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE1NCIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE2MCIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE0OCIgeT0iODUiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE1NCIgeT0iODUiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE2MCIgeT0iODUiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE0OCIgeT0iOTEiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE1NCIgeT0iOTEiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE2MCIgeT0iOTEiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE0OCIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE1NCIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE2MCIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxnIGZpbGw9IiM4QzhDOTIiPjxjaXJjbGUgY3g9IjEwNiIgY3k9IjE0OSIgcj0iMS42Ii8+PGNpcmNsZSBjeD0iMTEzIiBjeT0iMTQ5IiByPSIxLjYiLz48Y2lyY2xlIGN4PSIxMjAiIGN5PSIxNDkiIHI9IjEuNiIvPjxjaXJjbGUgY3g9IjEyNyIgY3k9IjE0OSIgcj0iMS42Ii8+PGNpcmNsZSBjeD0iMTM0IiBjeT0iMTQ5IiByPSIxLjYiLz48Y2lyY2xlIGN4PSIxNDEiIGN5PSIxNDkiIHI9IjEuNiIvPjxjaXJjbGUgY3g9IjE0OCIgY3k9IjE0OSIgcj0iMS42Ii8+PC9nPjxyZWN0IHg9IjE5OSIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjIwIiByeD0iMi41IiBmaWxsPSIjNzc3OTgxIi8+PHJlY3QgeD0iMTk5IiB5PSIxMDUiIHdpZHRoPSI1IiBoZWlnaHQ9IjkiIHJ4PSIyLjUiIGZpbGw9IiNFOTM2MzYiLz48Y2lyY2xlIGN4PSIxNzYiIGN5PSIxNDYiIHI9IjIiIGZpbGw9IiM3Nzc5ODEiLz48L3N2Zz4='
 function connectDatabase(){
  const desktop=location.protocol==='dsh-app:'&&location.hostname==='app'
  if(!desktop&&(!['localhost','127.0.0.1','[::1]'].includes(location.hostname)||!/^https?:$/.test(location.protocol)))return
 function canonical(value){
  if(Array.isArray(value))return '['+value.map(canonical).join(',')+']'
  if(value!==null&&typeof value==='object')return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+canonical(value[k])).join(',')+'}'
  return JSON.stringify(value)
 }
 function initialUnion(local,remote){
  const merged=remote.slice()
  for(const item of local){
   if(!item.id)throw Error('missing id')
   const i=merged.findIndex(r=>r.id===item.id||(r.academic==='progress'&&item.academic==='progress'&&r.course===item.course))
   if(i<0){merged.push(item);continue}
   const r=merged[i]
   if(r.academic==='progress'&&item.academic==='progress'){
    const combine=(a=[],b=[])=>{
     let n=0
     while(n<a.length&&n<b.length&&canonical(a[n])===canonical(b[n]))n++
     if(n<Math.min(a.length,b.length))throw Error('conflict')
     return a.length>=b.length?a:b
    }
    const rest=({id,grades,tests,...others})=>others
    if(canonical(rest(item))!==canonical(rest(r)))throw Error('conflict')
    merged[i]={...item,...r,grades:combine(item.grades,r.grades),tests:combine(item.tests,r.tests)}
   }else if(canonical(r)!==canonical(item))throw Error('conflict')
  }
  return merged
 }

  const keys={memory:'astrid.v1.memory',organizer:'astrid.v1.organizer',study:'astrid.v1.study',workspace:'astrid.v1.workspace',widgets:'astrid.companion.widgets.v1',navigation:'astrid.navigation.v2'}
  const meta='astrid.db.revisions.v1',names=Object.keys(keys),seen={},rev={},blocked=new Set()
  const uncertainKey='astrid.db.uncertain.v1'
  const uncertain=new Set()
  try{for(const k of JSON.parse(localStorage.getItem(uncertainKey)||'[]'))if(names.includes(k)){uncertain.add(k);blocked.add(k)}}catch{}
  const uncertainError=e=>['mutation_status_unknown','request_conflict','409'].includes(e?.message)
  function rememberUncertain(keysToBlock){for(const k of keysToBlock){uncertain.add(k);blocked.add(k)}try{localStorage.setItem(uncertainKey,JSON.stringify([...uncertain]))}catch{}report('uncertain')}
  let uncertainCheckedAt=0
  async function reconcileUncertain(){
   if(!uncertain.size||Date.now()-uncertainCheckedAt<10000)return
   uncertainCheckedAt=Date.now()
   const remote=await rpc({op:'read',names:[...uncertain]})
   if(closed)return
   for(const k of [...uncertain]){
    const current=get(k),db=remote[k]
    // Only confirmed identical content releases the block. Divergence retains both local and remote data.
    if(!db)continue
    try{if(canonical(JSON.parse(current??'[]'))!==canonical(db.data))continue}catch{continue}
    rev[k]=db.rev;seen[k]=current;uncertain.delete(k);blocked.delete(k)
   }
   try{localStorage.setItem(uncertainKey,JSON.stringify([...uncertain]))}catch{}
   report(uncertain.size?'uncertain':blocked.size?'conflict':'synced')
  }
  let lastRead=0,serial=-1,busy=false,closed=false,retry=0
  function report(status){
   document.documentElement.dataset.astridStorage=status
   window.dispatchEvent(new CustomEvent('astrid:database',{detail:{status,conflicts:[...blocked]}}))
  }
  async function rpc(body){
   let res
   try{res=await fetch('/api/astrid-local/v1',{method:'POST',headers:{'Content-Type':'application/json','X-Astrid-Local':desktop?'desktop-v1':'1'},body:JSON.stringify(body),redirect:'error',cache:'no-store'})}catch(error){if(body.op==='sync')throw Error('mutation_status_unknown');throw error}
   const r=await res.json().catch(()=>null)
   if(!res.ok||!r?.ok){if(body.op==='sync'&&(!r||res.status>=500||res.status===408))throw Error('mutation_status_unknown');throw Error(r?.error||String(res.status)||'offline')}
   return r.value
  }
  const get=k=>localStorage.getItem(keys[k])
  async function tick(){
   if(closed||busy||Date.now()<retry)return
   busy=true
   try{
    const pulse=await rpc({op:'pulse'})
    const saved=JSON.parse(localStorage.getItem(meta)||'{}')
    const missing=names.filter(k=>!(k in rev))
    if(missing.length){
     const remote=await rpc({op:'read',names:missing})
     if(closed)return
     let hydrated=false
     for(const k of missing){
      const db=remote[k]
      if(uncertain.has(k)){rev[k]=db.rev;continue}
      if(db.rev&&!saved[k]&&get(k)!==null&&['memory','study','workspace','organizer'].includes(k)){
       try{
        const raw=get(k),merged=initialUnion(JSON.parse(raw),db.data)
        if(raw!==JSON.stringify(merged)){
         localStorage.setItem('astrid.pre-sqlite.'+k,raw)
         localStorage.setItem(keys[k],JSON.stringify(merged))
         hydrated=true
        }
        rev[k]=db.rev
        continue
       }catch{blocked.add(k);rev[k]=0;continue}
      }
      if(db.rev&&get(k)===null){
       const raw=JSON.stringify(db.data)
       localStorage.setItem(keys[k],raw)
       seen[k]=raw;hydrated=true
      }
      rev[k]=db.rev&&get(k)!==null&&!seen[k]?(saved[k]||0):db.rev
     }
     if(hydrated)window.dispatchEvent(new Event('astrid:data'))
    }
    await reconcileUncertain()
    if(closed)return
    const raw={},changes={}
    for(const k of names){
     if(blocked.has(k))continue
     const value=get(k)
     if(value===null&&!rev[k]&&['memory','study','workspace','organizer'].includes(k)){
      changes[k]={data:[],rev:0};raw[k]=null;continue
     }
     if(value===null||seen[k]===value||blocked.has(k))continue
     raw[k]=value
     changes[k]={data:JSON.parse(value),rev:rev[k]}
    }
    const dirty=Object.keys(changes)
    if(dirty.length){
     try{
      const result=await rpc({op:'sync',changes})
      if(closed)return
      Object.assign(rev,result);Object.assign(seen,raw)
     }catch(e){
      if(uncertainError(e)){rememberUncertain(dirty)}
      else if(e.message!=='conflict')throw e
      else for(const k of dirty){
       try{const r=await rpc({op:'sync',changes:{[k]:changes[k]}});rev[k]=r[k];seen[k]=raw[k]}
       catch(err){if(uncertainError(err))rememberUncertain([k]);else if(err.message==='conflict')blocked.add(k);else throw err}
      }
     }
    }
    if(pulse!==serial||Date.now()-lastRead>30000){
     const remote=await rpc({op:'read',names})
     if(closed)return
     let refreshed=false
     for(const k of names){
      const db=remote[k]
      if(db.rev<=rev[k]||blocked.has(k)||get(k)!==seen[k])continue
      const next=JSON.stringify(db.data)
      localStorage.setItem(keys[k],next)
      seen[k]=next;rev[k]=db.rev;refreshed=true
     }
     if(refreshed)window.dispatchEvent(new Event('astrid:data'))
     serial=pulse;lastRead=Date.now()
     localStorage.setItem(meta,JSON.stringify(rev))
    }
    if(dirty.length||missing.length){
     localStorage.setItem(meta,JSON.stringify(rev))
     report(uncertain.size?'uncertain':blocked.size?'conflict':'synced')
    }
   }catch{retry=Date.now()+15000;report(uncertain.size?'uncertain':'local-only')}
   finally{busy=false}
  }
  const flush=()=>{retry=0;uncertainCheckedAt=0;tick()}
  window.addEventListener('astrid:flush',flush)
  const timer=setInterval(tick,2000)
  const flushOnHide=()=>{tick().catch(()=>{})}
  window.addEventListener('pagehide',flushOnHide)
  tick()
  return ()=>{closed=true;clearInterval(timer);window.removeEventListener('astrid:flush',flush);window.removeEventListener('pagehide',flushOnHide)}
 }

 function apply(ctx){
  ctx.effect(connectDatabase)
  function Page(){
   const key='astrid.v1.'+id
   function read(){
    const items=JSON.parse(localStorage.getItem(key)||'[]')
    if(!Array.isArray(items))throw Error()
    return items
   }
   const [personal,setItems]=React.useState(()=>{try{return read()}catch{return []}})


const demoKey=key+'.samples.v1'
   const samples=()=>[
    [30,'Конспект','Проводящие пути спинного мозга. Нарисовать схему и сверить подписи с атласом. #анатомия #экзамен @Алексей'],
    [30,'Заметка','На встрече с @Лера выбрали шесть видов памяти. Проверить, сохраняется ли поиск при переключении. #ASTRID #дизайн'],
    [29,'Фото','Микропрепарат №12. К следующему занятию подписать слои на снимке. #гистология @Катя'],
    [28,'Документ','Билеты к зачёту. Вопросы 1–12 готовлю я, 13–24 берёт @Алексей. #экзамен #анатомия'],
    [27,'Аудио','Запись семинара · 18:40 — начало разбора эпителиальных тканей. #гистология #лекции @Катя'],
    [26,'Ссылка','Поиск научных публикаций — https://pubmed.ncbi.nlm.nih.gov/ · подобрать материалы для доклада. #исследование @Марк'],
    [24,'Заметка','Собрать обратную связь по поиску в памяти. @Лера проверит фильтры, @Марк — хронологию. #ASTRID'],
    [22,'Конспект','План повторения. Сначала пройти карточки, затем объяснить тему без подсказок. #экзамен #гистология'],
    [21,'Документ','Макеты Memory OS · версия 2. Сравнить плотность карточек на небольшом экране. #дизайн #ASTRID @Лера'],
    [19,'Фото','Схема черепа с практикума. Перенести подписи в карточки. #анатомия @Катя'],
    [18,'Аудио','Диктофон · 06:12. Идея голосового добавления заметок во входящие. #ASTRID @Марк'],
    [15,'Ссылка','Коллекция учебных иллюстраций — https://commons.wikimedia.org/ · проверить лицензии перед публикацией. #исследование #анатомия'],
    [30,'Заметка','Добавить в план совместный разбор билетов с @Алексей. #экзамен',true],
    [29,'Документ','Проверить новую версию расписания практикумов. #гистология',true],
    [28,'Конспект','Объединить заметки о строении черепа в один конспект. #анатомия',true],
    [27,'Заметка','Обсудить с @Лера цветовые метки коллекций. #ASTRID #дизайн',true]
   ].map(([day,type,text,pending=false],i)=>({id:'astrid-sample-v1-'+i,date:'2026-12-'+day,type,text,pending,sample:true}))
   function readDemo(){
    const raw=localStorage.getItem(demoKey)
    const rows=raw===null?samples():JSON.parse(raw)
    if(!Array.isArray(rows))throw Error()
    return rows
   }
   const [demo,setDemo]=React.useState(()=>{try{return readDemo()}catch{return []}})
   const proposals=[
['Термин','Проводящие пути спинного мозга. #анатомия #нейрон','Лекция · 09:42','Словарь терминов','На следующем занятии разберём проводящие пути спинного мозга.'],
['Связь','Нервная ткань связывает две дисциплины. #анатомия #гистология','Конспект · 23 декабря','Граф знаний','Нервную ткань рассматриваем на гистологии и анатомии.'],
['Предпочтение','Использовать латинские термины в конспектах. #учёба','Диалог · 15:10','Профиль пользователя','Добавляй к русским названиям термины на латыни.'],
['Задача','Подготовить презентацию к следующему занятию. #учёба','Лекция · 01:12:34','Organizer','К следующей паре подготовьте короткую презентацию.']]
   const items=[...personal,...demo.map(r=>{
    const i=Number(r.id.split('-').pop())-12
    if(!r.pending||r.proposal||!proposals[i]||r.text!==samples()[i+12].text)return r
    const [proposal,text,origin,destination,quote]=proposals[i]
    return {...r,proposal,text,origin,destination,quote}
   })]
   function toggleDemo(){
    try{
     const next=demo.length?[]:samples()
     localStorage.setItem(demoKey,JSON.stringify(next))
     setDemo(next);J(null);setQuery('');go(0)
    }catch{setNotice('Не удалось изменить тестовый набор')}
   }
   const [query,setQuery]=React.useState('')
   const [notice,setNotice]=React.useState('')



   React.useEffect(()=>{
    const update=()=>{try{setItems(read())}catch{setNotice('Не удалось перечитать записи')}}
    window.addEventListener('astrid:data',update)
    return ()=>window.removeEventListener('astrid:data',update)
   },[])
   function save(transform,sample=false){
    try{
     const next=transform(sample?readDemo():read())
     localStorage.setItem(sample?demoKey:key,JSON.stringify(next))
     if(sample)setDemo(next);else setItems(next);setNotice('Сохранено на этом компьютере');window.dispatchEvent(new Event('astrid:data'))
     return true
    }catch{setNotice('Ошибка сохранения. Скопируйте текст перед закрытием.');return false}
   }
   function openPanel(pattern){
    const row=[...document.querySelectorAll('.wtg9ga_panelEntry')].find(r=>pattern.test(r.querySelector('.wtg9ga_panelTitle')?.textContent.trim()||''))
    if(row?.querySelector('button'))row.querySelector('button').click()
    else setNotice('Раздел доступен через список плагинов.')
   }
   const views=['Обзор','Хронология','Библиотека','Связи','Люди','Входящие','Как это работает']
   const [view,change]=React.useState(0),[filter,pick]=React.useState(''),[form,edit]=React.useState(null)
   const types=['Заметка','Конспект','Документ','Ссылка','Аудио','Фото']
   const go=(i,f='')=>{U('Все');K('');X(null);R('');change(i);pick(f);F(f);H(null);setNotice('')}
   const btn=(s,fn,on=false)=>h('button',{type:'button',onClick:fn,'aria-pressed':on,key:s},s)
   const line=(...children)=>h('div',{className:'ml'},...children)
   const tags=r=>[...new Set(r.text.match(/[#@][\p{L}\p{N}_-]+/gu)||[])]
   const data=items.filter(r=>!r.rejected&&query.trim().toLowerCase().split(/\s+/).every(q=>[r.text,r.type,r.date,r.collection,r.origin,r.quote,r.destination].join(' ').toLowerCase().includes(q)))
   const rows=data.filter(r=>!r.pending), inbox=data.filter(r=>r.pending)
   const groups=prefix=>[...new Set(rows.flatMap(tags).filter(t=>t.startsWith(prefix)))]
   const topics=groups('#'),people=groups('@')
   const dateOf=r=>r.date?r.date.split('-').reverse().join('.'):'Без даты'
   const create=()=>edit({collection:view===2?collection:'',text:filter.startsWith('@')||filter.startsWith('#')?filter+' ':'',type:types.includes(filter)?filter:types[0],pending:view===5,date:new Date().toLocaleDateString('sv-SE')})
   function commit(e){
    e.preventDefault()
    if(!form.text.trim())return
    const item={...form,id:form.id||crypto.randomUUID(),text:form.text.trim()}
    if(save(list=>form.id?list.map(r=>r.id===item.id?item:r):[item,...list],item.sample)){
     edit(null);H(null);K('');X(null);F('');setQuery('');pick('');if(item.pending)change(5);else if(view===5||view===3||view===4)change(2)
    }
   }
   const field=k=>({value:form[k]||'',onChange:e=>edit({...form,[k]:e.target.value})})
   const [focus,F]=React.useState(''),[month,D]=React.useState(''),[day,Y]=React.useState(''),[detail,H]=React.useState(null)
   const div=(c,...a)=>h('div',{className:c},...a),cap=t=>h('small',null,t),title=t=>h('h2',null,t)
   const short=r=>r.text.split(' — http')[0].split(/[.\n·]/)[0].slice(0,62)||r.text.slice(0,55)
   const meta=r=>(r.sample?'ДЕМО · ':'')+(r.type||types[0])+' · '+dateOf(r)
   const empty=t=>div('empty',query?'Нет совпадений':t)
   const link=r=>h('button',{key:r.id,className:'record',onClick:()=>H(r)},short(r),cap(meta(r)))
   const list=a=>a.length?a.map(link):empty('Нет материалов')
   const num=n=>String(n).padStart(2,'0')
   const sorted=[...rows].sort((a,b)=>(b.date||'').localeCompare(a.date||''))
   const [facet,U]=React.useState('Все'),[collection,K]=React.useState(''),[edge,X]=React.useState(null),[depth,Z]=React.useState(2),[result,R]=React.useState(''),[last,J]=React.useState(null)
   const distinct=a=>[...new Set(a)],many=(n,f)=>Array.from({length:n},(_,i)=>f(i))
   const category=r=>r.collection||(/анатом|лекци|гистолог|экзамен|исследован|семинар|нейрон|мозг/i.test(r.text)?'Медицина':/astrid|дизайн/i.test(r.text)?'ASTRID':'Личное')
   const section=rows.filter(r=>view!==3||facet==='Все'||(facet==='Учёба'?category(r)==='Медицина':facet==='Термины'?tags(r).some(t=>t.startsWith('#')):facet==='Документы'?r.type==='Документ':['Заметка','Конспект','Аудио'].includes(r.type||'Заметка')))
   const tagsUsed=distinct(section.flatMap(tags))
   const nodes=tagsUsed.map(id=>({id,name:id.slice(1),kind:id.startsWith('@')?1:0})).concat(section.map(r=>({id:r.id,name:short(r),kind:2,r})))
   const edges=section.flatMap(r=>tags(r).map(t=>[t,r.id]))
   const related=t=>section.filter(r=>tags(r).includes(t))
   const act=nodes.find(n=>n.id===focus)||nodes[0],selected=act?.r?[act.r]:related(act?.id)
   function graph(compact){
    if(!nodes.length)return empty('Нет объектов. Смените фильтр или добавьте материал.')
    const center=nodes.find(n=>n.id===filter)||nodes[0]
    const near=new Set(center.r?tags(center.r):related(center.id).map(r=>r.id))
    const linked=new Set(edges.flatMap(([t,r])=>near.has(r)?[t]:near.has(t)?[r]:[]))
    const rank=n=>near.has(n.id)?0:linked.has(n.id)?1:2
    const ordered=[center,...nodes.filter(n=>n!==center).sort((a,b)=>rank(a)-rank(b))]
    const visible=compact?ordered.filter(n=>n===center||rank(n)<2).slice(0,10):filter?ordered.filter(n=>n===center||rank(n)<depth):ordered
    const ids=new Set(visible.map(n=>n.id))
    return h(Graph,{key:center.id+':'+visible.length,nodes:visible,edges:edges.filter(e=>e.every(k=>ids.has(k))),active:act.id,compact,choose:k=>{if(compact)go(3,k);F(k);X(null)},explain:(t,r)=>{if(compact)go(3,t);F(t);X([t,r])}})
   }
   function agent(context,a){
    const text=distinct(a.flatMap(tags)).join(' · '),matches=rows.filter(r=>!a.includes(r)&&tags(r).some(t=>a.some(x=>tags(x).includes(t)))).slice(0,3)
    return div('agent',h('img',{src:pixel,alt:'Pixel Mini'}),div('stack',cap('ASTRID / '+context),title('Что здесь связано?'),btn(result?'Свернуть':'Показать контекст',()=>R(result?'':text||'У этих материалов пока нет общих меток.')),result&&div('source',h('p',null,text||'Нет меток'),matches.length?cap('Похожие записи'):null,...matches.map(link))))
   }
   function decide(r,accept){
    const next={...r,collection:r.destination||r.collection,pending:false,rejected:!accept}
    if(save(a=>a.map(x=>x.id===r.id?next:x),r.sample)){
     J(r);F('');setNotice(accept?'Сохранено в памяти · '+(r.destination||category(r)):'Предложение отклонено')
    }
   }
   function review(r,i){
    const open=focus===r.id
    return h('article',{key:r.id},cap((r.proposal||'Материал')+' / '+num(i+1)+(r.sample?' · ДЕМО':'')),title(short(r)),cap('Источник · '+(r.origin||dateOf(r))),
      open&&div('source',cap('Исходный фрагмент'),h('p',null,r.quote||r.text),cap('Предполагаемое место сохранения'),title(r.destination||category(r)),h('p',null,tags(r).join(' · ')),btn('Изменить',()=>edit(r))),
      line(btn(open?'Свернуть':'Проверить',()=>F(open?'':r.id)),btn('Отклонить',()=>decide(r,false)),btn('✓ Сохранить',()=>decide(r,true))))
   }
   function personMap(a,current,select){
    const ps=a.slice(0,9)
    return div('network',h('svg',{viewBox:'0 0 300 300'},ps.map((t,i)=>{const angle=i*6.283/ps.length-.785
     return h('line',{key:t,x1:150,y1:150,x2:150+106*Math.cos(angle),y2:150+106*Math.sin(angle),stroke:'#707077',strokeDasharray:'3 4'})})),div('me','Я'),ps.map((t,i)=>{const angle=i*6.283/ps.length-.785
      return h('button',{key:t,title:t,'aria-label':t,'aria-pressed':current===t,style:{left:50+35.33*Math.cos(angle)+'%',top:50+35.33*Math.sin(angle)+'%'},onClick:()=>select(t)},t.slice(1,3).toUpperCase())}))
   }
   function preview(r){
    const audio=r.type==='Аудио',photo=r.type==='Фото'
    return div('preview',audio?div('wave',...Array.from({length:34},(_,i)=>h('i',{key:i,style:{height:12+Math.abs(Math.sin(i*.27)*Math.cos(i*.17))*54}}))):photo?div('photo',['◉ ◉ ◉','◉ ◉ ◉','◉ ◉ ◉'].join('\n')):div('paper',cap(r.type||types[0]),...Array.from({length:7},(_,i)=>h('i',{key:i,style:{width:i%3===0?'57%':'95%'}}))))
   }
   const copy=async r=>{try{await navigator.clipboard.writeText(r.text);setNotice('Скопировано')}catch{setNotice('Скопируйте текст вручную')}}
   const info=r=>r&&div('box',cap('Свойства материала'),title(short(r)),preview(r),cap(meta(r)),h('p',null,r.text),r.quote&&div('source',cap(r.origin),h('p',null,r.quote)),line(btn('Изменить',()=>edit(r)),btn('Копировать',()=>copy(r))),line(...tags(r).map(t=>btn(t,()=>{go(3,t);F(t)}))))
   function body(){
    if(!view){
     const end=new Date((sorted[0]?.date||new Date().toLocaleDateString('sv-SE'))+'T12:00')
     const dates=many(90,i=>{const d=new Date(end);d.setDate(d.getDate()-89+i);return d.toLocaleDateString('sv-SE')})
     const counts=dates.map(s=>rows.filter(r=>r.date===s).length)
     const last30=counts.slice(-30)
     return div('stack',div('summaries',
      div('box light',cap('MEMORY CAPACITY / INDEX'),h('b',null,rows.length.toLocaleString('ru')),h('span',null,'Объектов в твоей памяти'),div('stripes',...many(32,i=>h('i',{key:i,style:{opacity:i<Math.min(rows.length,32)?1:.15}}))),cap(num(edges.length)+' связей · '+num(people.length)+' контактов')),
      div('box',cap('MEMORY RHYTHM / 90 DAYS'),title('Активность памяти'),div('heat',...dates.map((s,i)=>h('button',{key:s,title:s+' · '+counts[i],style:{opacity:counts[i]?Math.min(1,.35+counts[i]*.26):.11},onClick:()=>{D(s.slice(0,7));Y(s);go(1)}}))),cap(dates[0]+'   —   '+dates[89])),
      div('box',cap('KNOWLEDGE GROWTH'),h('b',null,'+'+last30.reduce((s,n)=>s+n,0)),cap('Новых объектов за 30 дней'),div('growth',...last30.map((n,i)=>h('i',{key:i,title:dates[i+60]+' · '+n,style:{height:4+last30.slice(0,i+1).reduce((s,k)=>s+k,0)*90/Math.max(1,last30.reduce((s,k)=>s+k,0))+'%'}}))))),
      div('split',div('box mini',div('pair',div('',cap('KNOWLEDGE UNIVERSE'),title('Вселенная знаний')),btn('Открыть граф ↗',()=>go(3))),graph(true)),
       div('stack',div('box',cap('MEMORY INBOX'),div('pair',title('На рассмотрении'),btn(num(inbox.length)+' ↗',()=>go(5))),inbox.length?inbox.slice(0,3).map(r=>btn(short(r)+'  ↗',()=>go(5,r.id))):empty('Всё разобрано')),agent('RECALL',selected))))
    }
    if(view===3){
     const src=edge&&section.find(r=>r.id===edge[1]),neighbors=distinct(selected.flatMap(tags)).filter(t=>t!==act?.id)
     return div('stack',line(...['Все','Учёба','Термины','Записи','Документы'].map(t=>btn(t,()=>{U(t);pick('');F('');X(null)},facet===t)),btn('Весь граф',()=>{pick('');F('');X(null)})),
      div('split',div('box big',cap('DYNAMIC KNOWLEDGE / LOCAL VIEW'),graph(false)),
       act&&div('stack',div('box',cap('OBJECT / INSPECTOR'),div('light',cap(['Тема','Человек','Материал'][act.kind]),title(act.name),cap(num(act.r?tags(act.r).length:selected.length)+' прямых связей')),
        line(btn('В центр',()=>{pick(act.id);X(null)},true),btn('Глубина '+depth,()=>{Z(depth===1?2:1);pick(act.id)})),
        cap('Происхождение связи'),src?div('source',title(edge[0]),h('p',null,'Прямое упоминание в тексте · '+meta(src)),h('p',null,src.text),btn('Открыть источник',()=>H(src))):h('p',null,'Выберите линию, чтобы проверить упоминание в источнике.'),
        cap('Связанные объекты'),line(...neighbors.map(t=>btn(t,()=>{pick(t);F(t);X(null)}))),list(selected)),agent('GRAPH',selected))))
    }
    if(view===1){
     const m=month||sorted[0]?.date?.slice(0,7)||new Date().toLocaleDateString('sv-SE').slice(0,7)
     const [yr,mo]=m.split('-').map(Number),days=new Date(yr,mo,0).getDate()
     const s=day||sorted.find(r=>r.date?.startsWith(m))?.date||m+'-01'
     const a=sorted.filter(r=>s==='none'?!r.date:r.date===s)
     const ts=distinct(a.flatMap(tags))
     return div('stack',div('box',line(h('input',{type:'month',value:m,onChange:e=>{D(e.target.value);Y('')}}),rows.some(r=>!r.date)&&btn('Без даты',()=>Y('none'))),
      div('days',...many(days,i=>{const k=m+'-'+num(i+1);return h('button',{key:k,'aria-pressed':s===k,onClick:()=>Y(k)},i+1,cap('•'.repeat(Math.min(4,rows.filter(r=>r.date===k).length))))}))),
      div('life',div('box light',cap('DAY / SNAPSHOT'),h('b',null,s==='none'?'—':s.slice(-2)),title(s==='none'?'Без даты':new Date(s+'T12:00').toLocaleDateString('ru',{month:'long',weekday:'long'})),...types.map(t=>div('pair',num(a.filter(r=>(r.type||types[0])===t).length),t))),
       div('box',cap('EPISODIC MEMORY'),div('timeline',list(a))),div('stack',div('box',cap('DAILY KNOWLEDGE'),title('Что ты изучил'),line(...ts.map(t=>btn(t,()=>go(3,t))))),agent('RECONSTRUCT',a))))
    }
    if(view===2){
     const groups=distinct(['Медицина','ASTRID','Личное',...rows.map(category)])
     const a=rows.filter(r=>(!collection||category(r)===collection)&&(!filter||(r.type||types[0])===filter))
     return div('stack',div('collections',...groups.map((c,i)=>h('button',{key:c,'aria-pressed':collection===c,onClick:()=>{K(collection===c?'':c);pick('')}},cap('COLLECTION / '+num(i+1)),title(c),cap(num(rows.filter(r=>category(r)===c).length)+' объектов'),div('pattern')))),
      line(...['',...types].map(t=>btn(t||'Все',()=>pick(t),filter===t))),div('split',div('tiles',a.length?a.map(r=>h('button',{key:r.id,'aria-pressed':focus===r.id,onClick:()=>F(r.id)},preview(r),cap(meta(r)),short(r))):empty('Нет материалов')),a.length>0&&div('stack',info(a.find(r=>r.id===focus)||a[0]),agent('MATERIAL',[a.find(r=>r.id===focus)||a[0]]))))
    }
    if(view===4){
     const p=people.includes(filter)?filter:people[0],a=related(p)
     return !p?empty('Добавьте @имя в текст записи'):div('split contacts',div('box',cap('PEOPLE NETWORK'),personMap(people,p,pick),line(...people.map(t=>btn(t,()=>pick(t),t===p)))),
      div('stack',div('light pair',div('avatar',p.slice(1,3).toUpperCase()),title(p.slice(1)),div('',title(num(a.length)),cap('Материалы')),div('',title(num(distinct(a.map(category)).length)),cap('Коллекции')),div('',title(num(a.filter(r=>/обещ|договор|встреч/i.test(r.text)).length)),cap('Договорённости'))),
      div('split',div('box',cap('SHARED HISTORY'),title('Совместная деятельность'),list(a)),div('stack',div('box',cap('CONTACT INTELLIGENCE'),title('Контекст человека'),line(...distinct(a.flatMap(tags)).filter(t=>t!==p).map(t=>btn(t,()=>go(3,t)))),btn('Посмотреть связи',()=>go(3,p))),agent('PEOPLE',a)))))
    }
    if(view===5)return div('split',div('box',cap('MEMORY / INBOX'),title(num(inbox.length)),inbox.length?inbox.map(review):empty('Всё разобрано')),
      div('box light',cap('MEMORY CONTROL'),title('Ты управляешь памятью.'),h('p',null,'Проверяй новые знания перед сохранением. Демопримеры не меняют профиль и задачи.'),last&&btn('Отменить последнее решение',()=>{if(save(a=>a.map(r=>r.id===last.id?last:r),last.sample))J(null)}),btn('Как пополняется память →',()=>go(6))))
    return div('box pipeline',cap('CONTINUOUS MEMORY PIPELINE'),line(...['Аудио','Документы','Диалоги','Календарь','Фотографии'].map(t=>div('source',t))),title('↓'),div('light',title('ASTRID / Intelligence Layer'),cap('Извлечение · Классификация · Поиск связей')),title('↓'),line(...['Факты','Термины','События','Связи','Задачи'].map(t=>div('source',t))),cap('Схема работы · внешние источники не подключены'),btn('Проверить входящие',()=>go(5),true))
   }
   const modal=React.useRef(null)
   React.useEffect(()=>{if(form||detail)modal.current?.showModal();else modal.current?.close()},[form,detail])
   function close(){edit(null);H(null)}
   return h('section',{className:'mos','data-astrid-page':id},
    h('style',null,".mos{height:100%;width:100%;min-height:0;box-sizing:border-box;overflow:auto;scrollbar-width:thin;background:#101012;color:#f6f6f7;padding:22px clamp(14px,2vw,38px);font:14px/1.45 \"Segoe UI\",sans-serif;color-scheme:dark;container-type:inline-size}\n.mos *{box-sizing:border-box;min-width:0;overflow-wrap:anywhere}\n.mos .stack,.mos .box{display:flex;flex-direction:column;gap:12px}\n.mos .stack{max-width:1450px;margin:auto}\n.mos .box,.mos article,.mos form{background:#1d1d20;border-radius:13px;padding:16px}\n.mos .ml,.mos nav,.mos header,.mos .count,.mos .tools{display:flex;align-items:center;gap:7px;flex-wrap:wrap}\n.mos header,.mos .count{justify-content:space-between}\n.mos h1,.mos h2,.mos p{margin:0;white-space:pre-wrap}\n.mos h1{font-size:clamp(23px,3cqw,32px);letter-spacing:-.9px;font-weight:600}\n.mos h2{font-size:17px;font-weight:600}\n.mos small{display:block;color:#a8a8b2;font:11px/1.5 \"Segoe UI\",sans-serif;letter-spacing:.35px}\n.mos header small,.mos .box>small,.mos .stats small{letter-spacing:1.35px;text-transform:uppercase;font-size:10px;font-weight:600}\n.mos button,.mos input,.mos textarea,.mos select{border:1px solid transparent;border-radius:8px;background:#29292e;color:#eee;font:inherit;padding:9px 13px;max-width:100%}\n.mos button{cursor:pointer;transition:background .15s;font-size:13px}\n.mos button:hover:not(:disabled){background:#414147}\n.mos button:disabled{cursor:default}\n.mos button[aria-pressed=true],.mos button[type=submit],.mos header button,.mos button[aria-pressed=true]:hover:not(:disabled){background:#f6f6f7;color:#121214}\n.mos header button:hover:not(:disabled),.mos button[type=submit]:hover:not(:disabled){background:#ddd}\n.mos input[type=search]{width:clamp(160px,30cqw,360px);background:#1c1c1f;border-color:#343439}\n.mos nav{background:#1d1d20;padding:6px;border-radius:11px;gap:4px}\n.mos nav button{flex:1 1 98px;background:transparent}\n.mos .split{display:grid;grid-template-columns:minmax(0,2fr) minmax(240px,1fr);gap:12px;align-items:start}\n.mos .contacts{grid-template-columns:minmax(200px,1fr) 2fr}\n.mos .contacts>.box:first-child button,.mos .record{text-align:left;padding:13px}\n.mos .avatar{background:white;color:#111;display:grid;place-items:center;width:68px;height:68px;border-radius:50%;font-size:22px;font-weight:600}\n.mos .stats{display:grid;grid-auto-columns:1fr;grid-auto-flow:column;gap:10px}\n.mos .stats button{text-align:left;background:#1d1d20;padding:14px 18px;border-radius:12px}\n.mos .box .stats button{background:#29292e}\n.mos .stats button:first-child:enabled{background:#fafafa;color:#151518}\n.mos .stats button:first-child:enabled small{color:#444}\n.mos strong{display:block;font:400 29px/1.5 monospace;margin-top:3px}\n.mos .canvas{position:relative;background:radial-gradient(#39393e .8px,transparent 1px) 0 0/19px 19px;overflow:hidden;border-radius:10px}\n.mos .canvas svg{display:block;width:100%;height:clamp(370px,60vh,700px);touch-action:none;cursor:grab;user-select:none}\n.mos .mini svg{height:clamp(240px,34vh,410px)}\n.mos .canvas g[role]{cursor:pointer}\n.mos .canvas g[role]:hover circle{stroke:white;stroke-width:2}\n.mos .tools{position:absolute;left:8px;bottom:8px;gap:3px}\n.mos .tools button{padding:6px 12px}\n.mos .heat,.mos .days,.mos .tiles{display:grid;grid-template-columns:repeat(30,1fr);gap:4px}\n.mos .heat button{padding:0;aspect-ratio:1;border-radius:2px;background:#fff}\n.mos .days{grid-template-columns:repeat(auto-fit,minmax(23px,1fr))}\n.mos .days button{padding:6px 0;height:48px;font:12px monospace}\n.mos .days small{height:13px}\n.mos .timeline{border-left:1px solid #444;margin:8px;display:grid;gap:10px;padding-left:18px}\n.mos .timeline button{position:relative}\n.mos .timeline button:before{content:'';position:absolute;left:-23px;top:17px;width:7px;height:7px;border-radius:50%;background:white}\n.mos .tiles{grid-template-columns:repeat(auto-fit,minmax(min(158px,100%),1fr));gap:10px}\n.mos .tiles button{background:#1d1d20;padding:11px;text-align:left;color:white;max-width:340px}\n.mos .tiles button[aria-pressed=true]{border-color:#ccc;background:#242428;color:white}\n.mos .tiles small,.mos .record small{margin:7px 0 4px}\n.mos .preview{height:148px;display:grid;place-items:center;border-radius:8px;background:#29292e}\n.mos .paper{width:77px;height:107px;padding:10px;background:#19191c;border:1px solid #414145}\n.mos .paper i{display:block;height:2px;background:#64646a;margin-top:6px}\n.mos .wave{display:flex;align-items:center;gap:2px}\n.mos .wave i{background:#adadb4;width:2px}\n.mos .photo{width:85px;white-space:pre-wrap;word-spacing:5px;font:21px/1.4 monospace;color:#aaa}\n.mos article{background:#29292e;display:grid;gap:10px}\n.mos article button{background:#19191d}\n.mos .empty{color:#aaa;padding:25px}\n.mos textarea{width:100%;min-height:115px;margin-bottom:12px}\n.mos dialog{background:#1d1d20;border:1px solid #444;border-radius:16px;padding:16px;width:min(540px,90vw);max-height:85vh;margin:auto;color:white}\n.mos dialog::backdrop{background:#0009}\n@container(max-width:720px){.mos .split{grid-template-columns:1fr}.mos .stats{grid-template-columns:1fr 1fr;grid-auto-flow:row}.mos .heat{grid-template-columns:repeat(15,1fr)}.mos .tiles{grid-template-columns:1fr 1fr}}\n.mos .stack{width:100%;margin:0 auto}\n.mos .split>.stack{margin:0}\n.mos .box{gap:10px}\n.mos .mini svg{height:clamp(205px,31vh,340px)}\n.mos .mini .canvas svg{overflow:visible}\n.mos .record{padding:10px}\n.mos .mini{gap:4px}\n.mos .big{position:sticky;top:0}\n.mos .box .ml button{max-width:100%}\n.mos .big svg{height:clamp(340px,57vh,750px)}\n.mos .canvas svg text{font-weight:500}\n@container(max-width:720px){.mos .big{position:static}}\n\n.mos .photo{width:110px;text-align:center;word-spacing:2px}.mos .tiles{grid-template-columns:repeat(auto-fit,minmax(min(180px,100%),1fr))}.mos .box:has(>.preview){position:sticky;top:0}.mos .stats button:disabled{opacity:1}.mos .count{padding:5px;border-bottom:1px solid #333}.mos .contacts>.box:first-child button:before{content:\"●\";margin-right:10px}.mos .contacts>.box:first-child button{min-height:53px}.mos{padding:18px 19px;scrollbar-width:thin}\n.mos header h1{font-size:clamp(28px,3.2cqw,42px);letter-spacing:-1.6px;line-height:1.22;margin:7px 0}\n.mos nav{border:0;border-radius:32px}\n.mos nav button,.mos header button,.mos input[type=search],.mos .ml button{border-radius:40px;padding:10px 15px}\n.mos .box,.mos article,.mos .agent,.mos .light,.mos .collections button,.mos .tiles button{border-radius:21px;padding:17px}\n.mos .box h2,.mos .light h2{font-size:19px;letter-spacing:-.4px}\n.mos .box>small,.mos header small,.mos .light small,.mos .agent small{letter-spacing:1.6px;font-size:10px}\n.mos .summaries,.mos .life,.mos .collections{display:grid;grid-template-columns:1fr 1.26fr 1fr;gap:12px}\n.mos .life{grid-template-columns:.73fr 2fr 1fr}\n.mos .collections{grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}\n.mos .collections button{position:relative;text-align:left;background:#1d1d20;display:grid;gap:11px}\n.mos .collections button[aria-pressed=true],.mos .light,.mos .paper{color:#121214;background:#f4f4f6}\n.mos .pattern{width:48px;height:48px;background:radial-gradient(currentColor 1.3px,transparent 2px) 0 0/7px 7px;position:absolute;right:17px;top:24px}\n.mos .light small,.mos .paper small,.mos .collections button[aria-pressed=true] small{color:#4f4f5c}\n.mos .light .avatar{background:#121214;color:white}\n.mos .light b,.mos .summaries b{font:300 46px/1 \"Segoe UI Light\",sans-serif}\n.mos .life b{font-size:78px}\n.mos .heat{grid-template-columns:repeat(18,1fr);gap:4px;max-width:100%}\n.mos .heat button{max-height:14px;width:100%}\n.mos .stripes,.mos .growth,.mos .pair,.mos .agent{display:flex;align-items:center;gap:4px;justify-content:space-between}\n.mos .pair{gap:9px;flex-wrap:wrap}\n.mos .growth{height:55px;align-items:end}\n.mos .growth i,.mos .stripes i{background:currentColor;flex:1;border-radius:4px;opacity:.5;height:22px}\n.mos .growth i:last-child{opacity:1}\n.mos .mini svg{height:clamp(300px,42vh,520px)}\n.mos .mini .canvas,.mos .big .canvas{background:radial-gradient(#39393f .85px,transparent 1px) center/14px 14px}\n.mos .canvas svg line[role]{cursor:help;pointer-events:stroke}\n.mos .canvas svg line[role]:hover,.mos .canvas svg line[role]:focus{stroke:#fff;stroke-opacity:.65}\n.mos .agent{gap:10px;background:#1d1d20;border:1px solid #333}\n.mos .agent img{width:28%;max-width:100px}\n.mos .agent .stack{gap:6px}\n.mos .agent h2{font-size:15px}\n.mos .source{padding:13px;border-radius:13px;background:#111114;display:grid;gap:10px}\n.mos .network{position:relative;aspect-ratio:1}\n.mos .network svg{width:100%;height:100%}\n.mos .network button,.mos .me{position:absolute;transform:translate(-50%,-50%);width:20%;aspect-ratio:1;display:grid;place-items:center;border:1px solid #777;border-radius:50%;padding:0}\n.mos .me{left:50%;top:50%;background:white;color:#111;width:25%}\n.mos .pipeline{text-align:center;align-items:stretch;gap:22px}\n.mos .pipeline .ml{justify-content:center}\n.mos .pipeline .source{flex:1;min-width:105px;padding:28px 8px}\n.mos .pipeline .light{width:min(540px,100%);margin:auto}\n.mos .wave i{background:#eee}\n.mos .box .record{border-radius:12px}\n.mos .days button{height:64px}\n.mos .days button small{writing-mode:vertical-rl;margin:auto}\n.mos .tiles button[aria-pressed=true]:hover{color:#111}\n.mos .light button{background:#242429;color:#fff}\n.mos .light .pair{border-bottom:1px solid #ccc;padding:8px 0}\n@container(max-width:850px){.mos .life,.mos .summaries,.mos .split{grid-template-columns:1fr}.mos .network{max-width:320px;width:100%;margin:auto}.mos .big{position:static}.mos nav{border-radius:18px}}\n.mos .light .pair{justify-content:flex-start;gap:14px}\n.mos .mini .canvas svg{height:clamp(230px,39vh,470px)}\n.mos .mini .canvas{height:auto}\n.mos .paper{overflow:hidden}\n.mos .agent img{animation:astridFloat 5s ease-in-out infinite}\n@keyframes astridFloat{0%,100%{transform:translateY(-2px) rotate(-5deg)}50%{transform:translateY(3px) rotate(2deg)}}\n@media(prefers-reduced-motion:reduce){.mos .agent img{animation:none}}\n@media(max-height:790px){\n.mos{padding-top:12px}\n.mos header h1{font-size:32px;margin:4px 0}\n.mos .stack{gap:9px}\n.mos .summaries .box{padding:13px 15px;gap:6px}\n.mos .summaries b{font-size:38px}\n.mos .mini .canvas svg{height:clamp(190px,calc(100vh - 452px),335px)}\n.mos .mini{padding:13px}\n.mos .heat button{max-height:11px}\n.mos .agent{padding:10px}\n.mos .box{gap:8px}\n}\n.mos .source p{white-space:pre-wrap}\n.mos .source .record{background:#36363b}\n.mos .canvas svg g[role] text{pointer-events:none}\n.mos .canvas svg line[role]{stroke-opacity:.025}\n.mos .agent .stack{min-width:0}\n.mos .agent .stack button{padding:8px}\n.mos .network{max-width:380px}\nbody:has(.mos) .as-sidebar:not(.as-history-open){width:66px!important;min-width:66px!important;max-width:66px!important;flex:0 0 66px!important;padding:8px!important;border-radius:22px!important;display:flex!important;flex-direction:column!important;gap:8px}\nbody:has(.mos) .as-sidebar:not(.as-history-open) :is(.wtg9ga_brand,.an-heading,.an-btn span,.wtg9ga_newSessionLabel,.an-tool-start,.an-tool-start~button){display:none!important}\nbody:has(.mos) .as-sidebar:not(.as-history-open) :is(.an-btn:not(.an-back),.wtg9ga_newSession){width:44px!important;height:44px!important;justify-content:center!important;margin:4px auto!important;padding:0!important;border-radius:13px!important;font-size:0!important}\nbody:has(.mos) .as-sidebar:not(.as-history-open) .an-btn svg{width:23px!important;height:23px!important}\nbody:has(.mos) .as-sidebar .an-btn[aria-current=page]{background:#fafafa!important;color:#111!important}\nbody:has(.mos) aside.as-sidebar:not(.as-history-open){left:10px;top:12px;height:calc(100vh - 24px)}\nbody:has(.mos) aside.as-sidebar:not(.as-history-open)~main{margin-left:80px}\nbody:has(.mos) aside.as-sidebar .wtg9ga_newSession{order:-2}\nbody:has(.mos) aside.as-sidebar .wtg9ga_newSession:after{content:'＋';font-size:25px}\nbody:has(.mos) aside.as-sidebar .wtg9ga_footArea{margin-top:auto}\nbody:has(.mos) .as-sidebar:not(.as-history-open) .an-btn[aria-current=page] svg{stroke:#121214!important;color:#121214!important}\nbody:has(.mos) aside.as-sidebar:not(.as-history-open) .wtg9ga_newSession{display:grid!important;place-items:center!important;text-align:center!important}"),
    div('stack',
     h('header',null,div('',cap(['01 / PERSONAL KNOWLEDGE ENVIRONMENT','03 / LIFE TIMELINE','04 / KNOWLEDGE LIBRARY','02 / KNOWLEDGE GRAPH','06 / PERSONAL CONNECTIONS','05 / MEMORY INBOX','07 / MEMORY PIPELINE'][view]),h('h1',null,['Твоя память.','История твоих дней.','Твои материалы.','Пространство знаний.','Люди вокруг тебя.','На рассмотрении.','Как память пополняется.'][view])),
       line(h('input',{type:'search',placeholder:'Найти знания, события, материалы…',value:query,onChange:e=>{setQuery(e.target.value);X(null);F('');pick('');K('');U('Все');Y('');D('')}}),btn('＋ Добавить',create))),
     h('nav',{'aria-label':'Виды Memory OS'},...[0,3,1,2,5,4].map(i=>btn(views[i]+(i===5&&inbox.length?' · '+inbox.length:''),()=>go(i),view===i))),
     notice&&h('small',{role:'status'},notice),body(),
     line(btn(demo.length?'Убрать демоданные ('+demo.length+')':'Добавить демоданные',toggleDemo),btn('Как пополняется память',()=>go(6)),cap('Локальная память'))),
    h('dialog',{ref:modal,onCancel:close},btn('Закрыть',close),form?h('form',{onSubmit:commit},h('input',{...field('collection'),placeholder:'Коллекция'}),h('textarea',{...field('text'),autoFocus:true,maxLength:16000,placeholder:'Текст или ссылка, #тема и @имя','aria-label':'Текст записи'}),
     line(h('select',{...field('type'),'aria-label':'Тип материала'},types.map(t=>h('option',{key:t},t))),h('input',{...field('date'),type:'date','aria-label':'Дата'}),
     h('label',null,h('input',{type:'checkbox',checked:!!form.pending,onChange:e=>edit({...form,pending:e.target.checked})}),' Во входящие'),h('button',{type:'submit',disabled:!form.text.trim()},'Сохранить'),btn('Отмена',close))):info(detail)))
  }
  ctx.effect(()=>ctx.slots.inject('main',()=>{
   const dispose=ctx.slots.register({name:'main',key:'astrid-'+id},Page)
   const open=()=>ctx.get('layout')?.selectPanel('astrid-'+id)
   const section={...{"id":"memory","label":"Memory OS","icon":"M9 5a4 4 0 1 0-5 6 4 4 0 0 0 2 7 3 3 0 0 0 6 0V6a3 3 0 0 0-3-3M15 5a4 4 0 1 1 5 6 4 4 0 0 1-2 7 3 3 0 0 1-6 0M6 10l2 2m10-2-2 2","order":10},open}

   function announce(){window.dispatchEvent(new CustomEvent('astrid:register',{detail:section}))}
   window.addEventListener('astrid:discover',announce)
   announce()
   return ()=>{
    window.removeEventListener('astrid:discover',announce)
    window.dispatchEvent(new CustomEvent('astrid:unregister',{detail:section}))
    dispose?.()
   }
  }))
 }
 return {inject:['slots','layout'],apply}
}})

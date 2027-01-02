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
 const pixel="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMDAgOTQiIHdpZHRoPSIxMDAiIGhlaWdodD0iOTQiPjxkZWZzPjxsaW5lYXJHcmFkaWVudCBpZD0iY2VyYW1pYyIgeDE9IjAuMSIgeTE9IjAiIHgyPSIwLjkiIHkyPSIxIj48c3RvcCBzdG9wLWNvbG9yPSIjZmZmIiAvPjxzdG9wIG9mZnNldD0iLjQ2IiBzdG9wLWNvbG9yPSIjZTRlNGU0IiAvPjxzdG9wIG9mZnNldD0iMSIgc3RvcC1jb2xvcj0iIzhmOGY4ZiIgLz48L2xpbmVhckdyYWRpZW50PjxsaW5lYXJHcmFkaWVudCBpZD0iZ2xhc3MiIHgxPSIwIiB5MT0iMCIgeDI9IjAiIHkyPSIxIj48c3RvcCBzdG9wLWNvbG9yPSIjMzAzMDMwIiAvPjxzdG9wIG9mZnNldD0iMSIgc3RvcC1jb2xvcj0iIzA4MDgwOCIgLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48Zz48ZWxsaXBzZSBjeD0iNTAiIGN5PSI4NCIgcng9IjM0IiByeT0iNSIgZmlsbD0iIzA3MDcwNyIgb3BhY2l0eT0iLjY1IiAvPjxwYXRoIGQ9Ik0xOSAzNVEyMCAxMSA0OSA5UTgxIDggODIgMzVMODMgNTJRODIgNzQgNTIgNzVRMjIgNzUgMTggNTNaIiBmaWxsPSJ1cmwoI2NlcmFtaWMpIiBzdHJva2U9IiNkM2QzZDMiIHN0cm9rZS13aWR0aD0iLjciIC8+PHJlY3QgeD0iMjQiIHk9IjIyIiB3aWR0aD0iNTUiIGhlaWdodD0iNDIiIHJ4PSIxNyIgZmlsbD0idXJsKCNnbGFzcykiIHN0cm9rZT0iIzRjNGM0YyIgLz48cGF0aCBkPSJNMzEgMjZRNDkgMjAgNjkgMjYiIHN0cm9rZT0iIzY4Njg2OCIgc3Ryb2tlLXdpZHRoPSIwLjgiIGZpbGw9Im5vbmUiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgLz48cmVjdCB4PSIxNCIgeT0iMzIiIHdpZHRoPSI1IiBoZWlnaHQ9IjIxIiByeD0iMiIgZmlsbD0iI2IxYjFiMSIgc3Ryb2tlPSIjZTFlMWUxIiAvPjxyZWN0IHg9IjgwIiB5PSIzMiIgd2lkdGg9IjUiIGhlaWdodD0iMjEiIHJ4PSIyIiBmaWxsPSIjYjFiMWIxIiBzdHJva2U9IiNlZmVmZWYiIC8+PGNpcmNsZSBjeD0iNDAiIGN5PSI2OSIgcj0iMC42NSIgZmlsbD0iIzczNzM3MyIgc3Ryb2tlPSJub25lIiBzdHJva2Utd2lkdGg9IjEiIC8+PGNpcmNsZSBjeD0iNDQiIGN5PSI2OSIgcj0iMC42NSIgZmlsbD0iIzczNzM3MyIgc3Ryb2tlPSJub25lIiBzdHJva2Utd2lkdGg9IjEiIC8+PGNpcmNsZSBjeD0iNDgiIGN5PSI2OSIgcj0iMC42NSIgZmlsbD0iIzczNzM3MyIgc3Ryb2tlPSJub25lIiBzdHJva2Utd2lkdGg9IjEiIC8+PGNpcmNsZSBjeD0iNTIiIGN5PSI2OSIgcj0iMC42NSIgZmlsbD0iIzczNzM3MyIgc3Ryb2tlPSJub25lIiBzdHJva2Utd2lkdGg9IjEiIC8+PGNpcmNsZSBjeD0iNTYiIGN5PSI2OSIgcj0iMC42NSIgZmlsbD0iIzczNzM3MyIgc3Ryb2tlPSJub25lIiBzdHJva2Utd2lkdGg9IjEiIC8+PGNpcmNsZSBjeD0iNjAiIGN5PSI2OSIgcj0iMC42NSIgZmlsbD0iIzczNzM3MyIgc3Ryb2tlPSJub25lIiBzdHJva2Utd2lkdGg9IjEiIC8+PGcgY2xhc3M9ImZhY2Utc3RhdGUiIGRhdGEtZmFjZT0iaWRsZSI+PGNpcmNsZSBjeD0iNDEiIGN5PSI0MyIgcj0iMi40IiBmaWxsPSIjZjVmNWY1IiBzdHJva2U9Im5vbmUiIHN0cm9rZS13aWR0aD0iMSIgLz48Y2lyY2xlIGN4PSI2MSIgY3k9IjQzIiByPSIyLjQiIGZpbGw9IiNmNWY1ZjUiIHN0cm9rZT0ibm9uZSIgc3Ryb2tlLXdpZHRoPSIxIiAvPjwvZz48L2c+PC9zdmc+"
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

  const keys={library:'astrid.v1.library',memory:'astrid.v1.memory',organizer:'astrid.v1.organizer',study:'astrid.v1.study',workspace:'astrid.v1.workspace',widgets:'astrid.companion.widgets.v1',navigation:'astrid.navigation.v2'}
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
  const assetRPC=(action,ref,extra={})=>rpc({op:'asset',action,ref,...extra})
  const bytesOf=v=>v instanceof Uint8Array?v:new Uint8Array(v)
  const hash=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('')
  const cacheRef=async(id,key,text)=>'cache:'+id+':'+await hash(new TextEncoder().encode(JSON.stringify([key||'',text])))
  const partSize=768*1024
  let chain=Promise.resolve(),scanLast=null
  const inflight=new Map()
  function publish(ref,input,mime='application/octet-stream'){
   if(inflight.has(ref))return inflight.get(ref)
   const task=chain.then(async()=>{
    const bytes=bytesOf(input)
    if(!bytes.length||bytes.length>134217728)throw Error('Размер файла должен быть от 1 байта до 128 МБ.')
    const digest=await hash(bytes),old=await assetRPC('stat',ref)
    if(old){if(old.digest!==digest)throw Error('conflict');return}
    for(let i=0;i<bytes.length;i+=partSize){
     if(closed)throw Error('closed')
     const part=bytes.subarray(i,i+partSize)
     let str=''
     for(let j=0;j<part.length;j+=16384)str+=String.fromCharCode(...part.subarray(j,j+16384))
     await assetRPC('put',ref,{part:i/partSize,size:bytes.length,mime,digest,data:btoa(str)})
    }
    await assetRPC('finish',ref,{digest})
   }).finally(()=>inflight.delete(ref))
   inflight.set(ref,task)
   chain=task.catch(()=>{scanLast=null;document.documentElement.dataset.astridFiles='retry'})
   return task
  }
  async function restore(ref){
   if(inflight.has(ref))await inflight.get(ref)
   const info=await assetRPC('stat',ref)
   if(!info)return null
   const bytes=new Uint8Array(info.size)
   for(let part=0;part<info.parts;part++){
    const s=atob(await assetRPC('get',ref,{part}))
    for(let j=0;j<s.length;j++)bytes[part*partSize+j]=s.charCodeAt(j)
   }
   if(await hash(bytes)!==info.digest)throw Error('checksum')
   return {bytes,mime:info.mime}
  }
  async function getLocal(type,id){
   const ppt=type==='ppt'
   return new Promise((ok,fail)=>{
    const req=indexedDB.open(ppt?'astrid.office.v1':'astrid-documents-v1',1),store=ppt?'sources':'docx'
    req.onupgradeneeded=()=>req.result.createObjectStore(store)
    req.onerror=()=>fail(req.error)
    req.onsuccess=()=>{const db=req.result,t=db.transaction(store),q=t.objectStore(store).get(id);t.oncomplete=()=>{db.close();ok(q.result)};t.onabort=()=>{db.close();fail(t.error)}}
   })
  }
  const mirrored=new Set()
  let scanning=false,delayed=0
  async function scanFiles(){
   if(closed||scanning||Date.now()<delayed)return
   const raw=get('workspace')
   if(!raw||raw===scanLast)return
   scanning=true
   try{
    for(const r of JSON.parse(raw)){
     for(const a of [r,...(r.history||[])]){
      for(const [kind,id] of [['ppt',a.sourceId],['doc',a.docKey]]){
       if(!id||mirrored.has(kind+':'+id))continue
       const v=await getLocal(kind,id)
       if(v)await publish(kind+':'+id,kind==='ppt'?v:v.bytes)
       else if(!await assetRPC('stat',kind+':'+id)){document.documentElement.dataset.astridFiles='missing';continue}
       mirrored.add(kind+':'+id)
      }
     }
     if(r.tool===0){
      const v=await getLocal('doc','cache:'+r.id)
      if(v&&v.text===r.text&&v.base===r.docKey){
       const ref=await cacheRef(r.id,r.docKey,r.text)
       if(!mirrored.has(ref)){await publish(ref,v.bytes);mirrored.add(ref)}
      }
     }
    }
    scanLast=raw
    if(document.documentElement.dataset.astridFiles!=='missing')document.documentElement.dataset.astridFiles='ready'
   }catch{delayed=Date.now()+15000;document.documentElement.dataset.astridFiles='retry'}
   finally{scanning=false}
  }
  const filesAPI={search:query=>rpc({op:"retrieve",query}),restore,cacheRef,publish,async putMedia(file){
   if(!file.size||file.size>134217728)throw Error('Максимальный размер файла — 128 МБ.')
   const mime=file.type.startsWith('audio/')?file.type:'application/pdf'
   const bytes=new Uint8Array(await file.arrayBuffer()),id=await hash(bytes)
   if(mime==='application/pdf'&&!new TextDecoder().decode(bytes.subarray(0,1024)).includes('%PDF-'))throw Error('Некорректный PDF.')
   await publish('media:'+id,bytes,mime)
   return id
  },async media(id){
   const data=await restore('media:'+id)
   if(!data)throw Error('Вложение не найдено')
   return URL.createObjectURL(new Blob([data.bytes],{type:data.mime}))
  }}
  window.astridFilesV10=filesAPI


  function mergeRecords(base,local,remote){
   if(![base,local,remote].every(a=>Array.isArray(a)&&a.every(x=>x?.id)))throw Error('conflict')
   const [b,l,r]=[base,local,remote].map(a=>new Map(a.map(x=>[x.id,x])))
   const output=[]
   for(const id of new Set([...l.keys(),...r.keys()])){
    const before=canonical(b.get(id)),left=canonical(l.get(id)),right=canonical(r.get(id))
    if(left!==before&&right!==before&&left!==right)throw Error('conflict')
    const row=left!==before?l.get(id):r.get(id)
    if(row)output.push(row)
   }
   return output
  }
  async function rebase(k,raw){
   if(!seen[k]||!['memory','study','workspace','organizer','library'].includes(k))throw Error('conflict')
   const db=(await rpc({op:'read',names:[k]}))[k]
   if(get(k)!==raw)throw Error('conflict')
   const merged=mergeRecords(JSON.parse(seen[k]),JSON.parse(raw),db.data)
   const result=await rpc({op:'sync',changes:{[k]:{rev:db.rev,data:merged}}})
   if(get(k)!==raw)throw Error('conflict')
   const next=JSON.stringify(merged)
   localStorage.setItem(keys[k],next)
   rev[k]=result[k];seen[k]=next
   window.dispatchEvent(new Event('astrid:data'))
  }
  const stamps=meta+'.fingerprints'
  const stamp=async raw=>hash(new TextEncoder().encode(raw))
  async function metadata(){
   const version=JSON.stringify(rev)
   const pairs=await Promise.all(names.filter(k=>typeof seen[k]==='string'&&!blocked.has(k)).map(async k=>[k,await stamp(seen[k])]))
   localStorage.setItem(stamps,JSON.stringify(Object.fromEntries(pairs)))
   localStorage.setItem(meta,version)
  }


  let ready=false
  async function bootstrap(){
   const {epoch}=await rpc({op:'read',names:[],bootstrap:true})
   if(closed)return false
   const marker='astrid.reset.epoch'
   if(epoch&&localStorage.getItem(marker)!==epoch){
    const remove=new Set([...Object.values(keys),meta,stamps,'astrid.v1.memory.samples.v1','astrid.v1.organizer.demo'])
    for(const k of Object.keys(localStorage))if(remove.has(k)||k.startsWith('astrid.office.chat.v1.')||k.startsWith('astrid.pre-sqlite.'))localStorage.removeItem(k)
    await Promise.all(['astrid-documents-v1','astrid.office.v1'].map(name=>new Promise((resolve,reject)=>{
     const q=indexedDB.deleteDatabase(name)
     q.onsuccess=resolve;q.onerror=()=>reject(q.error);q.onblocked=()=>report('local-only')
    })))
    localStorage.setItem(marker,epoch)
    closed=true
    location.reload()
    return false
   }
   return true
  }
  async function tick(known){
   if(closed||busy||Date.now()<retry)return
   busy=true
   try{
    if(!ready){ready=await bootstrap();if(!ready)return}
    const pulse=typeof known==='number'?known:await rpc({op:'pulse'})
    const saved=JSON.parse(localStorage.getItem(meta)||'{}')
    const missing=names.filter(k=>!(k in rev))
    if(missing.length){
     const remote=await rpc({op:'read',names:missing})
     if(closed)return
     let hydrated=false
     for(const k of missing){
      const db=remote[k]
      if(uncertain.has(k)){rev[k]=db.rev;continue}
      if(!db.rev&&get(k)===null&&['memory','study','workspace','organizer','library'].includes(k)){localStorage.setItem(keys[k],'[]');if(k==='library')seen[k]='[]'}
      if(db.rev&&!saved[k]&&get(k)!==null&&['memory','study','workspace','organizer','library'].includes(k)){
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
      const value=get(k),clean=value!==null&&saved[k]&&saved[k]<db.rev&&JSON.parse(localStorage.getItem(stamps)||'{}')[k]===await stamp(value)
      if(db.rev&&(get(k)===null||clean&&value===get(k))){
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
     if(value===null&&seen[k]!==null&&!rev[k]&&['memory','study','workspace','organizer','library'].includes(k)){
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
       catch(err){if(uncertainError(err)){rememberUncertain([k])}else if(err.message==='conflict'){try{await rebase(k,raw[k])}catch(rebaseError){if(uncertainError(rebaseError))rememberUncertain([k]);else blocked.add(k)}}else throw err}
      }
     }
    }
    if(pulse!==serial||Date.now()-lastRead>30000){
     const remote=await rpc({op:'read',names,known:rev})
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
     await metadata()
    }
    if(dirty.length||missing.length){
     await metadata()
     report(uncertain.size?'uncertain':blocked.size?'conflict':'synced')
    }
    void scanFiles()
   }catch{retry=Date.now()+15000;report(uncertain.size?'uncertain':'local-only')}
   finally{busy=false}
  }
  let watching=false
  async function watch(){
   if(watching||closed||serial<0)return
   watching=true
   try{
    while(!closed&&document.querySelector('.awWriterFrame')&&Date.now()>=retry){
     const t=Date.now(),before=serial
     const n=await rpc({op:'pulse',since:before})
     if(closed)return
     if(n!==serial&&!busy)await tick(n)
     if(Date.now()-t<110&&n===before)await new Promise(r=>setTimeout(r,300))
    }
   }catch{}finally{watching=false}
  }
  const flush=()=>{retry=0;uncertainCheckedAt=0;tick(serial>=0?serial:undefined);watch()}
  window.addEventListener('astrid:flush',flush)

  let lastPulse=0
  const timer=setInterval(()=>{
   if(Date.now()-lastPulse<(document.querySelector('.goEdit,#astridWatcher')?450:1900))return
   lastPulse=Date.now();if(document.querySelector('.awWriterFrame')&&serial>=0){watch();tick(serial)}else tick()
  },500)
  window.addEventListener('astrid:data',flush)
  const flushOnHide=()=>{tick().catch(()=>{})}
  window.addEventListener('pagehide',flushOnHide)
  tick()
  return ()=>{closed=true;if(window.astridFilesV10===filesAPI)delete window.astridFilesV10;window.removeEventListener('astrid:data',flush);window.removeEventListener('astrid:flush',flush);clearInterval(timer);window.removeEventListener('pagehide',flushOnHide)}
 }


 const libraryCourses=['Анатомия','Гистология','Биомеханика','Латинский язык','Иностранный язык','История медицины','Безопасность жизнедеятельности','История России','Биохимия','Физиология','Философия','Пропедевтика','Физическая культура','Прикладная химия','Физическая подготовка','Научный стиль речи']
 function Shelf({query,edit,scope,setScope,jump,agent}){
  const courses=libraryCourses,types=['Docs','Slides','Sheets','PDF','Browser','HTML','Рисунок','Код','График','Аудио']
  const st=React.useState,[marked,mark]=st(''),[mode,setMode]=st(''),[name,rename]=st(''),[parent,move]=st(''),[error,warn]=st(''),[sort,order]=st('date'),[shown,show]=st(40)
  const key=k=>'astrid.v1.'+k, raw={},read=k=>JSON.parse(raw[k]=localStorage.getItem(key(k))||'[]')
  let tree,all=[]
  try{
   tree=read('library')
   for(const k of ['memory','study','workspace','organizer']){
    for(const r of read(k)){
     if(r.sample||r.pending||r.rejected)continue
     const section=(k==='memory'&&(r.course||r.academic))?'study':k
     const area=({memory:'Memory OS',study:'Study OS',workspace:'Workspace',organizer:'Органайзер'})[section]
     const group=String(section==='study'?courses[Number(String(r.course).split('-')[1])-1]||r.subject||r.collection||'Общее':section==='memory'?r.collection||'Без коллекции':r.project||'Без проекта')
     const title=String(r.name||r.title||r.la||r.text||'Без названия').split('\n')[0].slice(0,130)
     const kind=section==='workspace'?types[r.tool]||'Документ':r.type||({2:'Задача',3:'Заметка'}[r.kind]||'Запись')
     all.push({r,k,id:k+':'+r.id,title,area,section,group,kind,folder:r.folderId||'',time:Number(r.updated)||Date.parse(r.date)||0})
    }
   }
  }catch{return h('p',null,'Не удалось прочитать библиотеку. Данные не изменены.')}
  const index=new Map(tree.map(f=>[f.id,f]))
  const path=id=>{let a=[];while(index.has(id)&&!a.includes(index.get(id))){a.unshift(index.get(id));id=index.get(id).parent}return a}
  const children=id=>tree.filter(f=>f.parent===id).sort((a,b)=>a.name.localeCompare(b.name,'ru'))
  const here=index.get(scope.folder),fid=here?.id||'',crumbs=path(fid)
  const sections={projects:'Все проекты',study:'Study OS',workspace:'Workspace',organizer:'Органайзер',memory:'Memory OS'}
  const words=query.toLowerCase().trim().split(/\s+/).filter(Boolean)
  const courseName=x=>courses[Number(String(x.r.course).split('-')[1])-1]
  const rows=all.filter(x=>(scope.source==='projects'?!!x.r.project&&(!scope.group||x.r.project===scope.group):(!scope.source||scope.source===x.section||scope.source==='study'&&x.section==='workspace'&&courseName(x))&&(!scope.group||scope.group===(scope.source==='study'?courseName(x)||x.group:x.group)))&&(!fid||path(x.folder).includes(here))&&(!scope.loose||!index.has(x.folder))&&(!words.length||words.every(q=>[x.title,x.group,x.kind,x.area,x.r.project,x.r.text,x.r.ru,x.r.en,x.r.source,...path(x.folder).map(f=>f.name)].join(' ').toLowerCase().includes(q))))
  rows.sort((a,b)=>sort==='date'?b.time-a.time:a.title.localeCompare(b.title,'ru'))
  const chosen=rows.find(x=>x.id===marked)
  const cancel=()=>{setMode('');warn('')}
  const select=next=>{cancel();mark('');setScope(next);show(40)}
  const start=(type,f)=>{cancel();setMode(type);rename(f?.name||'');move(type==='file'?chosen.folder:f?f.parent:fid)}
  const el=(cls,...kids)=>h('div',{className:'al-'+cls},...kids)
  const btn=(label,fn,cls='',props={})=>h('button',{className:'al-'+cls,type:'button',onClick:fn,...props},label)
  const icon=(folder=false)=>h('svg',{width:19,height:19,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',strokeWidth:1.55,strokeLinejoin:'round','aria-hidden':true},h('path',{d:folder?'M2.5 6q0-2 2-2H10l2.5 3h7q2 0 2 2v9q0 2-2 2h-15q-2 0-2-2z M3 10h18':'M5 3h9l5 5v13H5z M14 3v6h5 M8 13h8m-8 4h6'}))
  const nav=(label,next,count,yes,level=0,folder=false)=>btn([folder?icon(true):null,h('span',{title:label},label),h('small',null,count)],()=>select(next),'nav',{key:JSON.stringify(next),'aria-pressed':yes,style:{paddingLeft:10+Math.min(level,4)*12}})
  function write(changes){
   const done=[]
   try{
    for(const k in raw)if((localStorage.getItem(key(k))||'[]')!==raw[k])throw Error()
    for(const k in changes){localStorage.setItem(key(k),JSON.stringify(changes[k]));done.push(k)}
   }catch{for(const k of done)localStorage.setItem(key(k),raw[k]);warn('Библиотека изменилась или недостаточно места. Откройте её заново.');return false}
   window.dispatchEvent(new Event('astrid:data'))
   return true
  }
  function submit(e){
   e.preventDefault()
   if((mode==='drop'||mode==='edit')&&!here)return cancel()
   if(mode==='drop'&&here){
    const changes={library:tree.filter(f=>f.id!==fid).map(f=>f.parent===fid?{...f,parent:here.parent}:f)}
    for(const k of Object.keys(raw).filter(k=>k!=='library')){
     const items=JSON.parse(raw[k])
     if(items.some(r=>r.folderId===fid))changes[k]=items.map(r=>r.folderId===fid?{...r,folderId:here.parent}:r)
    }
    if(write(changes))select({folder:here.parent})
   }else if(mode==='file'||mode==='erase'){
    if(!chosen)return
    const {k,r}=chosen,items=JSON.parse(raw[k])
    if(write({[k]:mode==='erase'?items.filter(v=>v.id!==r.id):items.map(v=>v.id===r.id?{...v,folderId:parent}:v)})){
     if(mode==='file')select({folder:parent})
     else {cancel();mark('')}
    }
   }else{
    const title=name.trim(),id=mode==='add'?crypto.randomUUID():fid
    if(!title||!id)return warn('Введите название папки')
    if(tree.some(f=>f.id!==id&&f.parent===parent&&f.name.toLowerCase()===title.toLowerCase()))return warn('Такая папка здесь уже есть')
    if(parent&&(!index.has(parent)||path(parent).some(f=>f.id===id)))return warn('Выберите другую папку')
    if(write({library:[...tree.filter(f=>f.id!==id),{id,name:title,parent}]}))select({folder:id})
   }
  }
  const ask=mode&&h('form',{className:'al-ask',onSubmit:submit},
   h('strong',null,({file:'Поместить в папку',erase:'Удалить материал из раздела «'+chosen?.area+'» и библиотеки?',drop:'Удалить папку «'+here?.name+'»? Вложенные папки и материалы останутся на уровень выше.',add:'Новая папка',edit:'Свойства папки'})[mode]),
   (mode==='add'||mode==='edit')&&h('input',{autoFocus:true,value:name,placeholder:'Название папки',required:true,maxLength:100,onChange:e=>rename(e.target.value)}),
   !['drop','erase'].includes(mode)&&h('select',{'aria-label':'Родительская папка',value:parent,onChange:e=>move(e.target.value)},h('option',{value:''},mode==='file'?'Без папки':'Мои папки'),tree.filter(f=>mode!=='edit'||!path(f.id).includes(here)).map(f=>h('option',{value:f.id,key:f.id},path(f.id).map(t=>t.name).join(' / ')))),
   error&&h('div',{role:'alert'},error),el('row',btn('Отмена',cancel),h('button',{className:'al-primary',type:'submit'},mode==='erase'||mode==='drop'?'Подтвердить удаление':'Сохранить')))
  const branch=(id,level=0)=>children(id).map(f=>h(React.Fragment,{key:f.id},nav(f.name,{folder:f.id},all.filter(x=>path(x.folder).includes(f)).length,fid===f.id,level,true),crumbs.includes(f)&&branch(f.id,level+1)))
  const details=x=>el('detail',
   el('meta',x.area+'   /   '+x.group+'   ·   '+x.kind),
   h('p',null,[x.r.text,x.r.ru,x.r.en,x.r.context,x.r.quote,x.r.grades?.length?'Оценки · '+x.r.grades.join('   '):''].filter(Boolean).join('\n').slice(0,5000)||x.title),
   el('row',x.section!=='memory'&&btn('Открыть в '+x.area,()=>jump(x),'primary'),x.k==='memory'&&(!x.r.academic||x.r.academic==='material')&&btn('Изменить',()=>edit(x.r)),btn('В папку',()=>start('file')),btn('Удалить',()=>start('erase'),'danger')),
   mode==='file'||mode==='erase'?ask:null,agent('MATERIAL',[{...x.r,text:x.r.text||x.title}]))
  return el('layout',el('panel',
   nav('Все материалы',{},all.length,!fid&&!scope.source&&!scope.loose),
   el('meta','ПРОСТРАНСТВА'),
   ...Object.entries(sections).map(([k,label])=>{
    const a=k==='projects'?all.filter(x=>x.r.project).map(x=>({...x,group:x.r.project})):all.filter(x=>x.section===k||k==='study'&&x.section==='workspace'&&courseName(x)).map(x=>k==='study'?{...x,group:courseName(x)||x.group}:x),groups=Array.from(new Set(a.map(x=>x.group))).sort((a,b)=>a.localeCompare(b,'ru'))
    return h(React.Fragment,{key:k},nav(label,{source:k},a.length,scope.source===k&&!scope.group),scope.source===k&&groups.map(g=>nav(g,{source:k,group:g},a.filter(x=>x.group===g).length,scope.group===g,1,true)))
   }),
   el('meta','МОИ ПАПКИ'),nav('Без папки',{loose:true},all.filter(x=>!index.has(x.folder)).length,!!scope.loose),branch(''),btn('＋ Новая папка',()=>start('add'),'new')),
   el('body',el('row',btn('Библиотека',()=>select({}),'crumb'),...crumbs.map(f=>btn('/ '+f.name,()=>select({folder:f.id}),'crumb',{key:f.id})),scope.source&&btn('/ '+sections[scope.source],()=>select({source:scope.source}),'crumb'),scope.group&&h('span',null,'/ '+scope.group),scope.loose&&' / Без папки'),
   el('bar',h('strong',null,here?.name||scope.group||sections[scope.source]||(scope.loose?'Без папки':'Все материалы'),' · ',rows.length),h('select',{'aria-label':'Сортировка',value:sort,onChange:e=>order(e.target.value)},h('option',{value:'date'},'Сначала новые'),h('option',{value:'name'},'По названию'))),
   here&&el('row',btn('＋ Подпапка',()=>start('add')),btn('Переименовать или переместить',()=>start('edit',here)),btn('Удалить папку',()=>start('drop'),'danger')),
   !['file','erase'].includes(mode)&&ask,
   scope.source==='study'&&!scope.group&&!words.length&&el('folders',...courses.map((c,i)=>btn([icon(true),h('span',null,c),h('small',null,rows.filter(x=>(courseName(x)||x.group)===c).length)],()=>select({source:'study',group:c}),'folder',{key:c}))),
   !scope.source&&!scope.loose&&!words.length&&el('folders',...children(fid).map(f=>btn([icon(true),h('span',null,f.name)],()=>select({folder:f.id}),'folder',{key:f.id}))),
   rows.length?rows.slice(0,shown).map(x=>h('div',{key:x.id,className:'al-item'},btn([icon(),el('label',h('strong',null,x.title),h('small',null,[x.area,x.group,x.r.project!==x.group?x.r.project:null,x.kind,...path(x.folder).map(t=>t.name)].filter(Boolean).join('  ·  '))),h('small',null,x.r.date||'')],()=>{cancel();mark(x===chosen?'':x.id)},'entry',{'aria-expanded':chosen===x}),chosen===x&&details(x))):scope.source==='study'&&!scope.group&&!words.length?null:el('empty',icon(true),h('strong',null,words.length?'Совпадений нет':'Здесь пока пусто'),h('small',null,words.length?'Измените запрос или выберите другое пространство.':'Добавьте материал или переместите его сюда из общей библиотеки.')),
   rows.length>shown&&btn('Показать ещё',()=>show(shown+40))))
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
    const rows=raw===null?[]:JSON.parse(raw)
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
   const [dbStatus,setDbStatus]=React.useState(()=>document.documentElement.dataset.astridStorage||'loading')
   React.useEffect(()=>{const update=()=>setDbStatus(document.documentElement.dataset.astridStorage||'loading');window.addEventListener('astrid:database',update);update();return()=>window.removeEventListener('astrid:database',update)},[])
   const dbLabel={loading:'Проверяем локальную базу. Пока показаны сохранённые в браузере записи.',uncertain:'Результат сохранения не подтверждён. Повторная запись остановлена.',conflict:'Есть конфликт версий; обе копии сохранены. Не очищайте данные браузера.', 'local-only':'База пока недоступна. Показаны локальные записи браузера.'}[dbStatus]



   React.useEffect(()=>{
    const update=()=>{try{setItems(read())}catch{setNotice('Не удалось перечитать записи')}}
    window.addEventListener('astrid:data',update);window.addEventListener('astrid:libraryRefresh',update)
    return ()=>{window.removeEventListener('astrid:data',update);window.removeEventListener('astrid:libraryRefresh',update)}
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
   const [scope,setScope]=React.useState({})
   const create=()=>edit({...(view===2&&scope.source==='study'&&libraryCourses.includes(scope.group)?{academic:'material',course:'study-'+(libraryCourses.indexOf(scope.group)+1)}:{}),folderId:view===2?scope.folder||'':'',collection:view===2&&scope.group&&['memory','study'].includes(scope.source)?scope.group:view===2?collection:'',text:filter.startsWith('@')||filter.startsWith('#')?filter+' ':'',type:types.includes(filter)?filter:types[0],pending:view===5,date:new Date().toLocaleDateString('sv-SE')})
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
    return div('agent',div('stack',title('Связанные записи'),btn(result?'Свернуть':'Показать контекст',()=>R(result?'':text||'У этих материалов пока нет общих меток.')),result&&div('source',h('p',null,text||'Нет меток'),matches.length?cap('Похожие записи'):null,...matches.map(link))))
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
   const info=r=>r&&div('box',cap('Свойства материала'),title(short(r)),preview(r),cap(meta(r)),h('p',null,r.text),r.quote&&div('source',cap(r.origin),h('p',null,r.quote)),line(btn('Изменить',()=>edit(r)),btn('Копировать',()=>copy(r)),btn('Удалить',()=>{if(confirm('Удалить запись из памяти и связанных разделов?')&&save(a=>a.filter(t=>t.id!==r.id),r.sample)){H(null);F('');X(null);pick('')}})),line(...tags(r).map(t=>btn(t,()=>{go(3,t);F(t)}))))
   function body(){
    if(!view){
     const end=new Date((sorted[0]?.date||new Date().toLocaleDateString('sv-SE'))+'T12:00')
     const dates=many(90,i=>{const d=new Date(end);d.setDate(d.getDate()-89+i);return d.toLocaleDateString('sv-SE')})
     const counts=dates.map(s=>rows.filter(r=>r.date===s).length)
     const last30=counts.slice(-30)
     if(!rows.length&&!inbox.length)return div('frid-empty-memory',title(dbStatus==='synced'?'Здесь пока нет записей.':'Нет локальных записей.'),h('p',null,'Добавь заметку, ссылку или материал. Новые записи появятся в библиотеке и хронологии.'),line(btn('Добавить запись',create),btn('Открыть библиотеку',()=>go(2))))
     const created=last30.reduce((s,n)=>s+n,0)
     return div('stack frid-overview',
      div('frid-metrics',div('',h('b',null,rows.length.toLocaleString('ru')),h('span',null,'Записей')),div('',h('b',null,'+'+created),h('span',null,'За 30 дней')),div('',h('b',null,num(edges.length)),h('span',null,'Связей')),div('',h('b',null,num(people.length)),h('span',null,'Контактов'))),
      rows.length?div('box frid-activity',title('Активность за 90 дней'),div('heat',...dates.map((s,i)=>h('button',{key:s,title:s+' · '+counts[i],style:{opacity:counts[i]?Math.min(1,.35+counts[i]*.26):.11},onClick:()=>{D(s.slice(0,7));Y(s);go(1)}}))),cap(dates[0]+' — '+dates[89]),div('growth',...last30.map((n,i)=>h('i',{key:i,title:dates[i+60]+' · '+n,style:{height:4+last30.slice(0,i+1).reduce((s,k)=>s+k,0)*90/Math.max(1,created)+'%'}})))):null,
      div('split',div('box mini',div('pair',title('Связи'),btn('Открыть граф',()=>go(3))),graph(true)),
       div('stack',div('box',div('pair',title('На рассмотрении'),btn(num(inbox.length),()=>go(5))),inbox.length?inbox.slice(0,3).map(r=>btn(short(r),()=>go(5,r.id))):empty('Нет входящих в показанных данных')),rows.length?agent('RECALL',selected):null)))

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
      div('life',div('box light',cap('Сводка дня'),h('b',null,s==='none'?'—':s.slice(-2)),title(s==='none'?'Без даты':new Date(s+'T12:00').toLocaleDateString('ru',{month:'long',weekday:'long'})),...types.map(t=>div('pair snapshot-count',h('span',{className:'snapshot-number'},num(a.filter(r=>(r.type||types[0])===t).length)),h('span',null,t)))),
       div('box',cap('Записи дня'),div('timeline',list(a))),div('stack',div('box',cap('Темы в записях'),line(...ts.map(t=>btn(t,()=>go(3,t))))),agent('RECONSTRUCT',a))))
    }
    if(view===2)return h(Shelf,{query,edit,scope,setScope,agent,jump:x=>{const panel='astrid-'+x.section;if(!ctx.slots.entriesOfSlot('main').some(v=>v.options.key===panel)){setNotice('Раздел назначения не установлен в этом профиле. Запись сохранена в библиотеке.');return}window.astridLibraryOpen={section:x.section,id:x.r.id,course:x.r.course,academic:x.r.academic};ctx.layout.selectPanel(panel);window.dispatchEvent(new Event('astrid:openItem'))}})
    if(view===4){
     const p=people.includes(filter)?filter:people[0],a=related(p)
     return !p?empty('Добавьте @имя в текст записи'):div('split contacts',div('box',cap('PEOPLE NETWORK'),personMap(people,p,pick),line(...people.map(t=>btn(t,()=>pick(t),t===p)))),
      div('stack',div('light pair',div('avatar',p.slice(1,3).toUpperCase()),title(p.slice(1)),div('',title(num(a.length)),cap('Материалы')),div('',title(num(distinct(a.map(category)).length)),cap('Коллекции')),div('',title(num(a.filter(r=>/обещ|договор|встреч/i.test(r.text)).length)),cap('Договорённости'))),
      div('split',div('box',cap('SHARED HISTORY'),title('Совместная деятельность'),list(a)),div('stack',div('box',cap('CONTACT INTELLIGENCE'),title('Контекст человека'),line(...distinct(a.flatMap(tags)).filter(t=>t!==p).map(t=>btn(t,()=>go(3,t)))),btn('Посмотреть связи',()=>go(3,p))),agent('PEOPLE',a)))))
    }
    if(view===5)return div('split',div('box',cap('MEMORY / INBOX'),title(num(inbox.length)),inbox.length?inbox.map(review):empty('Нет входящих в показанных данных')),
      div('box light',cap('MEMORY CONTROL'),title('Ты управляешь памятью.'),h('p',null,'Проверяй новые знания перед сохранением. Демопримеры не меняют профиль и задачи.'),last&&btn('Отменить последнее решение',()=>{if(save(a=>a.map(r=>r.id===last.id?last:r),last.sample))J(null)}),btn('Как пополняется память →',()=>go(6))))
    return div('box pipeline',cap('CONTINUOUS MEMORY PIPELINE'),line(...['Аудио','Документы','Диалоги','Календарь','Фотографии'].map(t=>div('source',t))),title('↓'),div('light',title('ASTRID / Intelligence Layer'),cap('Извлечение · Классификация · Поиск связей')),title('↓'),line(...['Факты','Термины','События','Связи','Задачи'].map(t=>div('source',t))),cap('Схема работы · внешние источники не подключены'),btn('Проверить входящие',()=>go(5),true))
   }
   const modal=React.useRef(null)
   React.useEffect(()=>{if(form||detail)modal.current?.showModal();else modal.current?.close()},[form,detail])
   function close(){edit(null);H(null)}
   return h('section',{className:'mos frid-memory','data-astrid-page':id},
    h('style',null,`.mos.frid-memory{background:radial-gradient(ellipse at 22% 15%,#202020 0,transparent 58%),#121212;color:#efefef;font-family:system-ui,sans-serif}
.mos.frid-memory :is(.box,.al-panel,.al-body,.al-detail,.agent,.source,.summaries .box,nav){background:#191919;border:1px solid #333;border-radius:15px;box-shadow:none}
.mos.frid-memory :is(.box,.al-panel,.al-body,.al-detail).light,.mos.frid-memory .light{background:#eeeeee;color:#171717;border-color:#eeeeee}
.mos.frid-memory button{border:1px solid #383838;background:#242424;color:#e8e8e8;border-radius:9px}
.mos.frid-memory button:hover:not(:disabled){background:#343434;border-color:#676767}
.mos.frid-memory button[aria-pressed=true],.mos.frid-memory .al-primary{background:#ededed;color:#171717;border-color:#ededed}
.mos.frid-memory :is(input,textarea,select){border:1px solid #424242;background:#242424;color:#ededed;border-radius:10px}
.mos.frid-memory :is(button,input,textarea,select):focus-visible{outline:2px solid #dedede;outline-offset:2px}
.mos.frid-memory .agent img{width:62px;height:62px;object-fit:contain}
.mos.frid-memory .frid-sync-notice{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 14px;border:1px solid #474747;border-radius:10px;background:#1f1f1f;color:#dedede;flex-wrap:wrap}
.mos.frid-memory .frid-empty-memory{min-height:44vh;display:flex;flex-direction:column;align-items:flex-start;justify-content:center;max-width:680px;margin:12px auto;padding:30px 20px;gap:14px}
.mos.frid-memory .frid-empty-memory h2{font-size:clamp(21px,3vw,31px);font-weight:620;letter-spacing:-.025em}
.mos.frid-memory .frid-empty-memory p{color:#aaa;font-size:15px;line-height:1.55;max-width:480px}
.mos.frid-memory .frid-empty-memory .ml{margin-top:5px}
.mos.frid-memory .frid-metrics{display:flex;flex-wrap:wrap;gap:30px;padding:13px 10px;border-bottom:1px solid #333}
.mos.frid-memory .frid-metrics>div{display:flex;flex-direction:column;gap:3px;min-width:85px}
.mos.frid-memory .frid-metrics b{font-size:26px;font-weight:650;line-height:1.25}
.mos.frid-memory .frid-metrics span{color:#aaa;font-size:12px}
.mos.frid-memory .frid-activity{border-radius:13px}
.mos.frid-memory .frid-activity .growth{height:28px;opacity:.65}
.mos.frid-memory nav{background:transparent;border:0;border-bottom:1px solid #353535;border-radius:0;padding:0 0 10px}
.mos.frid-memory nav button{border:0;background:transparent}
.mos.frid-memory .frid-sync-notice{border:0;border-bottom:1px solid #343434;border-radius:0;background:transparent;padding:7px 2px 13px}
.mos.frid-memory .frid-sync-notice button{background:transparent;border-color:#444}
.mos.frid-memory .agent{display:block;background:transparent;border-color:#333}
.mos.frid-memory h1{letter-spacing:-.03em}.mos.frid-memory .record{border-color:#303030}.mos.frid-memory svg{filter:grayscale(1)}
`),
    h('style',null,"\n.mos .al-layout{display:grid;grid-template-columns:clamp(182px,22%,265px) minmax(0,1fr);gap:14px;align-items:start;container-type:normal}\n.mos .al-panel,.mos .al-body{background:#1b1b1e;border-radius:18px;min-width:0;padding:12px;display:flex;flex-direction:column;gap:4px}\n.mos .al-body{padding:16px 20px;gap:10px}\n.mos .al-layout button,.mos .al-layout select{font-size:13px;font-weight:450;border:0;background:#2c2c31;padding:10px 12px;min-width:0;height:auto;border-radius:10px;color:#eee;white-space:normal;overflow-wrap:anywhere;line-height:1.35}\n.mos .al-layout button:hover,.mos .al-layout button[aria-expanded=true]{background:#36363c}\n.mos .al-layout .al-nav,.mos .al-layout .al-entry,.mos .al-layout .al-folder{display:flex;align-items:center;text-align:left;gap:10px;width:100%;background:transparent}\n.mos .al-layout .al-folder{background:#29292d;padding:15px}\n.mos .al-layout svg{flex:none}\n.mos .al-layout .al-nav span,.mos .al-label{flex:1;min-width:0}\n.mos .al-layout .al-nav[aria-pressed=true],.mos .al-layout .al-primary{color:#141416;background:#f2f2f3}\n.mos .al-layout .al-primary:hover{background:#fff}\n.mos .al-meta{font-size:10px;color:#a6a6ae;letter-spacing:1.3px;font-weight:600;margin:16px 10px 5px}\n.mos .al-layout small{color:inherit;opacity:.67;font-size:12px}\n.mos .al-layout .al-danger{color:#ffbdbb}\n.mos .al-row,.mos .al-bar{display:flex;gap:6px;flex-wrap:wrap;align-items:center;overflow-wrap:anywhere}\n.mos .al-bar{justify-content:space-between;font-size:21px;letter-spacing:-.6px}\n.mos .al-layout .al-crumb{background:transparent;color:#aaaab1;padding:3px 4px}\n.mos .al-layout .al-new{margin-top:7px}\n.mos .al-folders{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(170px,100%),1fr));gap:8px}\n.mos .al-folders:empty{display:none}\n.mos .al-label{display:grid;gap:5px}\n.mos .al-label strong{font-size:15px;font-weight:550;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n.mos .al-item{border-top:1px solid #ffffff0f;padding-top:6px}\n.mos .al-detail,.mos .al-ask,.mos .al-empty{padding:18px 14px;display:flex;gap:12px;flex-direction:column;border-radius:14px;background:#232326;overflow-wrap:anywhere}\n.mos .al-detail p{white-space:pre-wrap;max-height:260px;overflow:auto;line-height:1.55;font-size:15px}\n.mos .al-detail .al-meta{margin:0}\n.mos .al-empty{text-align:center;align-items:center;padding:56px 18px}\n.mos .al-empty svg{width:38px;height:38px;color:#9999a3}\n.mos .al-layout .al-ask{background:#303035}\n.mos .al-ask select,.mos .al-ask input{background:#19191c;width:100%;border-radius:8px;padding:12px}\n@media(max-width:850px){.mos .al-layout{grid-template-columns:1fr}.mos .al-panel{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.mos .al-panel .al-meta{grid-column:1/-1}}\n\n\n.mos .al-layout strong{font:600 16px/1.35 \"Segoe UI\",sans-serif;letter-spacing:-.25px}.mos .al-bar strong{font-size:23px}.mos .al-label strong{font-size:15px}.mos .al-folder span{flex:1}.mos .al-layout .al-ask{display:flex;flex-direction:column;align-items:stretch}.mos .al-layout .al-label small{max-width:100%;text-overflow:ellipsis;white-space:nowrap;overflow:hidden}\n"+".mos{height:100%;width:100%;min-height:0;box-sizing:border-box;overflow:auto;scrollbar-width:thin;background:#101012;color:#f6f6f7;padding:22px clamp(14px,2vw,38px);font:14px/1.45 \"Segoe UI\",sans-serif;color-scheme:dark;container-type:inline-size}\n.mos *{box-sizing:border-box;min-width:0;overflow-wrap:anywhere}\n.mos .stack,.mos .box{display:flex;flex-direction:column;gap:12px}\n.mos .stack{max-width:1450px;margin:auto}\n.mos .box,.mos article,.mos form{background:#1d1d20;border-radius:13px;padding:16px}\n.mos .ml,.mos nav,.mos header,.mos .count,.mos .tools{display:flex;align-items:center;gap:7px;flex-wrap:wrap}\n.mos header,.mos .count{justify-content:space-between}\n.mos h1,.mos h2,.mos p{margin:0;white-space:pre-wrap}\n.mos h1{font-size:clamp(23px,3cqw,32px);letter-spacing:-.9px;font-weight:600}\n.mos h2{font-size:17px;font-weight:600}\n.mos small{display:block;color:#a8a8b2;font:11px/1.5 \"Segoe UI\",sans-serif;letter-spacing:.35px}\n.mos header small,.mos .box>small,.mos .stats small{letter-spacing:1.35px;text-transform:uppercase;font-size:10px;font-weight:600}\n.mos button,.mos input,.mos textarea,.mos select{border:1px solid transparent;border-radius:8px;background:#29292e;color:#eee;font:inherit;padding:9px 13px;max-width:100%}\n.mos button{cursor:pointer;transition:background .15s;font-size:13px}\n.mos button:hover:not(:disabled){background:#414147}\n.mos button:disabled{cursor:default}\n.mos button[aria-pressed=true],.mos button[type=submit],.mos header button,.mos button[aria-pressed=true]:hover:not(:disabled){background:#f6f6f7;color:#121214}\n.mos header button:hover:not(:disabled),.mos button[type=submit]:hover:not(:disabled){background:#ddd}\n.mos input[type=search]{width:clamp(160px,30cqw,360px);background:#1c1c1f;border-color:#343439}\n.mos nav{background:#1d1d20;padding:6px;border-radius:11px;gap:4px}\n.mos nav button{flex:1 1 98px;background:transparent}\n.mos .split{display:grid;grid-template-columns:minmax(0,2fr) minmax(240px,1fr);gap:12px;align-items:start}\n.mos .contacts{grid-template-columns:minmax(200px,1fr) 2fr}\n.mos .contacts>.box:first-child button,.mos .record{text-align:left;padding:13px}\n.mos .avatar{background:white;color:#111;display:grid;place-items:center;width:68px;height:68px;border-radius:50%;font-size:22px;font-weight:600}\n.mos .stats{display:grid;grid-auto-columns:1fr;grid-auto-flow:column;gap:10px}\n.mos .stats button{text-align:left;background:#1d1d20;padding:14px 18px;border-radius:12px}\n.mos .box .stats button{background:#29292e}\n.mos .stats button:first-child:enabled{background:#fafafa;color:#151518}\n.mos .stats button:first-child:enabled small{color:#444}\n.mos strong{display:block;font:400 29px/1.5 monospace;margin-top:3px}\n.mos .canvas{position:relative;background:radial-gradient(#39393e .8px,transparent 1px) 0 0/19px 19px;overflow:hidden;border-radius:10px}\n.mos .canvas svg{display:block;width:100%;height:clamp(370px,60vh,700px);touch-action:none;cursor:grab;user-select:none}\n.mos .mini svg{height:clamp(240px,34vh,410px)}\n.mos .canvas g[role]{cursor:pointer}\n.mos .canvas g[role]:hover circle{stroke:white;stroke-width:2}\n.mos .tools{position:absolute;left:8px;bottom:8px;gap:3px}\n.mos .tools button{padding:6px 12px}\n.mos .heat,.mos .days,.mos .tiles{display:grid;grid-template-columns:repeat(30,1fr);gap:4px}\n.mos .heat button{padding:0;aspect-ratio:1;border-radius:2px;background:#fff}\n.mos .days{grid-template-columns:repeat(auto-fit,minmax(23px,1fr))}\n.mos .days button{padding:6px 0;height:48px;font:12px monospace}\n.mos .days small{height:13px}\n.mos .timeline{border-left:1px solid #444;margin:8px;display:grid;gap:10px;padding-left:18px}\n.mos .timeline button{position:relative}\n.mos .timeline button:before{content:'';position:absolute;left:-23px;top:17px;width:7px;height:7px;border-radius:50%;background:white}\n.mos .tiles{grid-template-columns:repeat(auto-fit,minmax(min(158px,100%),1fr));gap:10px}\n.mos .tiles button{background:#1d1d20;padding:11px;text-align:left;color:white;max-width:340px}\n.mos .tiles button[aria-pressed=true]{border-color:#ccc;background:#242428;color:white}\n.mos .tiles small,.mos .record small{margin:7px 0 4px}\n.mos .preview{height:148px;display:grid;place-items:center;border-radius:8px;background:#29292e}\n.mos .paper{width:77px;height:107px;padding:10px;background:#19191c;border:1px solid #414145}\n.mos .paper i{display:block;height:2px;background:#64646a;margin-top:6px}\n.mos .wave{display:flex;align-items:center;gap:2px}\n.mos .wave i{background:#adadb4;width:2px}\n.mos .photo{width:85px;white-space:pre-wrap;word-spacing:5px;font:21px/1.4 monospace;color:#aaa}\n.mos article{background:#29292e;display:grid;gap:10px}\n.mos article button{background:#19191d}\n.mos .empty{color:#aaa;padding:25px}\n.mos textarea{width:100%;min-height:115px;margin-bottom:12px}\n.mos dialog{background:#1d1d20;border:1px solid #444;border-radius:16px;padding:16px;width:min(540px,90vw);max-height:85vh;margin:auto;color:white}\n.mos dialog::backdrop{background:#0009}\n@container(max-width:720px){.mos .split{grid-template-columns:1fr}.mos .stats{grid-template-columns:1fr 1fr;grid-auto-flow:row}.mos .heat{grid-template-columns:repeat(15,1fr)}.mos .tiles{grid-template-columns:1fr 1fr}}\n.mos .stack{width:100%;margin:0 auto}\n.mos .split>.stack{margin:0}\n.mos .box{gap:10px}\n.mos .mini svg{height:clamp(205px,31vh,340px)}\n.mos .mini .canvas svg{overflow:visible}\n.mos .record{padding:10px}\n.mos .mini{gap:4px}\n.mos .big{position:sticky;top:0}\n.mos .box .ml button{max-width:100%}\n.mos .big svg{height:clamp(340px,57vh,750px)}\n.mos .canvas svg text{font-weight:500}\n@container(max-width:720px){.mos .big{position:static}}\n\n.mos .photo{width:110px;text-align:center;word-spacing:2px}.mos .tiles{grid-template-columns:repeat(auto-fit,minmax(min(180px,100%),1fr))}.mos .box:has(>.preview){position:sticky;top:0}.mos .stats button:disabled{opacity:1}.mos .count{padding:5px;border-bottom:1px solid #333}.mos .contacts>.box:first-child button:before{content:\"●\";margin-right:10px}.mos .contacts>.box:first-child button{min-height:53px}.mos{padding:18px 19px;scrollbar-width:thin}\n.mos header h1{font-size:clamp(28px,3.2cqw,42px);letter-spacing:-1.6px;line-height:1.22;margin:7px 0}\n.mos nav{border:0;border-radius:32px}\n.mos nav button,.mos header button,.mos input[type=search],.mos .ml button{border-radius:40px;padding:10px 15px}\n.mos .box,.mos article,.mos .agent,.mos .light,.mos .collections button,.mos .tiles button{border-radius:21px;padding:17px}\n.mos .box h2,.mos .light h2{font-size:19px;letter-spacing:-.4px}\n.mos .box>small,.mos header small,.mos .light small,.mos .agent small{letter-spacing:1.6px;font-size:10px}\n.mos .summaries,.mos .life,.mos .collections{display:grid;grid-template-columns:1fr 1.26fr 1fr;gap:12px}\n.mos .life{grid-template-columns:.73fr 2fr 1fr}\n.mos .collections{grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}\n.mos .collections button{position:relative;text-align:left;background:#1d1d20;display:grid;gap:11px}\n.mos .collections button[aria-pressed=true],.mos .light,.mos .paper{color:#121214;background:#f4f4f6}\n.mos .pattern{width:48px;height:48px;background:radial-gradient(currentColor 1.3px,transparent 2px) 0 0/7px 7px;position:absolute;right:17px;top:24px}\n.mos .light small,.mos .paper small,.mos .collections button[aria-pressed=true] small{color:#4f4f5c}\n.mos .light .avatar{background:#121214;color:white}\n.mos .light b,.mos .summaries b{font:300 46px/1 \"Segoe UI Light\",sans-serif}\n.mos .life b{font-size:78px}\n.mos .heat{grid-template-columns:repeat(18,1fr);gap:4px;max-width:100%}\n.mos .heat button{max-height:14px;width:100%}\n.mos .stripes,.mos .growth,.mos .pair,.mos .agent{display:flex;align-items:center;gap:4px;justify-content:space-between}\n.mos .pair{gap:9px;flex-wrap:wrap}\n.mos .growth{height:55px;align-items:end}\n.mos .growth i,.mos .stripes i{background:currentColor;flex:1;border-radius:4px;opacity:.5;height:22px}\n.mos .growth i:last-child{opacity:1}\n.mos .mini svg{height:clamp(300px,42vh,520px)}\n.mos .mini .canvas,.mos .big .canvas{background:radial-gradient(#39393f .85px,transparent 1px) center/14px 14px}\n.mos .canvas svg line[role]{cursor:help;pointer-events:stroke}\n.mos .canvas svg line[role]:hover,.mos .canvas svg line[role]:focus{stroke:#fff;stroke-opacity:.65}\n.mos .agent{gap:10px;background:#1d1d20;border:1px solid #333}\n.mos .agent img{width:28%;max-width:100px}\n.mos .agent .stack{gap:6px}\n.mos .agent h2{font-size:15px}\n.mos .source{padding:13px;border-radius:13px;background:#111114;display:grid;gap:10px}\n.mos .network{position:relative;aspect-ratio:1}\n.mos .network svg{width:100%;height:100%}\n.mos .network button,.mos .me{position:absolute;transform:translate(-50%,-50%);width:20%;aspect-ratio:1;display:grid;place-items:center;border:1px solid #777;border-radius:50%;padding:0}\n.mos .me{left:50%;top:50%;background:white;color:#111;width:25%}\n.mos .pipeline{text-align:center;align-items:stretch;gap:22px}\n.mos .pipeline .ml{justify-content:center}\n.mos .pipeline .source{flex:1;min-width:105px;padding:28px 8px}\n.mos .pipeline .light{width:min(540px,100%);margin:auto}\n.mos .wave i{background:#eee}\n.mos .box .record{border-radius:12px}\n.mos .days button{height:64px}\n.mos .days button small{writing-mode:vertical-rl;margin:auto}\n.mos .tiles button[aria-pressed=true]:hover{color:#111}\n.mos .light button{background:#242429;color:#fff}\n.mos .light .pair{border-bottom:1px solid #ccc;padding:8px 0}\n@container(max-width:850px){.mos .life,.mos .summaries,.mos .split{grid-template-columns:1fr}.mos .network{max-width:320px;width:100%;margin:auto}.mos .big{position:static}.mos nav{border-radius:18px}}\n.mos .light .pair{justify-content:flex-start;gap:14px}\n.mos .light .snapshot-count{flex-wrap:nowrap;gap:10px}\n.mos .snapshot-number{min-width:2ch;font-variant-numeric:tabular-nums}\n.mos .mini .canvas svg{height:clamp(230px,39vh,470px)}\n.mos .mini .canvas{height:auto}\n.mos .paper{overflow:hidden}\n.mos .agent img{animation:astridFloat 5s ease-in-out infinite}\n@keyframes astridFloat{0%,100%{transform:translateY(-2px) rotate(-5deg)}50%{transform:translateY(3px) rotate(2deg)}}\n@media(prefers-reduced-motion:reduce){.mos .agent img{animation:none}}\n@media(max-height:790px){\n.mos{padding-top:12px}\n.mos header h1{font-size:32px;margin:4px 0}\n.mos .stack{gap:9px}\n.mos .summaries .box{padding:13px 15px;gap:6px}\n.mos .summaries b{font-size:38px}\n.mos .mini .canvas svg{height:clamp(190px,calc(100vh - 452px),335px)}\n.mos .mini{padding:13px}\n.mos .heat button{max-height:11px}\n.mos .agent{padding:10px}\n.mos .box{gap:8px}\n}\n.mos .source p{white-space:pre-wrap}\n.mos .source .record{background:#36363b}\n.mos .canvas svg g[role] text{pointer-events:none}\n.mos .canvas svg line[role]{stroke-opacity:.025}\n.mos .agent .stack{min-width:0}\n.mos .agent .stack button{padding:8px}\n.mos .network{max-width:380px}\nbody:has(.mos) .as-sidebar:not(.as-history-open){width:66px!important;min-width:66px!important;max-width:66px!important;flex:0 0 66px!important;padding:8px!important;border-radius:22px!important;display:flex!important;flex-direction:column!important;gap:8px}\nbody:has(.mos) .as-sidebar:not(.as-history-open) :is(.wtg9ga_brand,.an-heading,.an-btn span,.wtg9ga_newSessionLabel,.an-tool-start,.an-tool-start~button){display:none!important}\nbody:has(.mos) .as-sidebar:not(.as-history-open) :is(.an-btn:not(.an-back),.wtg9ga_newSession){width:44px!important;height:44px!important;justify-content:center!important;margin:4px auto!important;padding:0!important;border-radius:13px!important;font-size:0!important}\nbody:has(.mos) .as-sidebar:not(.as-history-open) .an-btn svg{width:23px!important;height:23px!important}\nbody:has(.mos) .as-sidebar .an-btn[aria-current=page]{background:#fafafa!important;color:#111!important}\nbody:has(.mos) aside.as-sidebar:not(.as-history-open){left:10px;top:12px;height:calc(100vh - 24px)}\nbody:has(.mos) aside.as-sidebar:not(.as-history-open)~main{margin-left:80px}\nbody:has(.mos) aside.as-sidebar .wtg9ga_newSession{order:-2}\nbody:has(.mos) aside.as-sidebar .wtg9ga_newSession:after{content:'＋';font-size:25px}\nbody:has(.mos) aside.as-sidebar .wtg9ga_footArea{margin-top:auto}\nbody:has(.mos) .as-sidebar:not(.as-history-open) .an-btn[aria-current=page] svg{stroke:#121214!important;color:#121214!important}\nbody:has(.mos) aside.as-sidebar:not(.as-history-open) .wtg9ga_newSession{display:grid!important;place-items:center!important;text-align:center!important}"),
    div('stack',
     h('header',null,div('',h('h1',null,['Память','Хронология','Библиотека','Связи','Люди','Входящие','Как память пополняется'][view])),
       line(h('input',{type:'search',placeholder:'Найти знания, события, материалы…',value:query,onChange:e=>{setQuery(e.target.value);X(null);F('');pick('');K('');U('Все');Y('');D('')}}),btn('＋ Добавить',create))),
     h('nav',{'aria-label':'Виды Memory OS'},...[0,3,1,2,5,4].map(i=>btn(views[i]+(i===5&&inbox.length?' · '+inbox.length:''),()=>go(i),view===i))),
     dbLabel&&div('frid-sync-notice',h('small',{role:'status'},dbLabel),btn('Обновить данные',()=>window.dispatchEvent(new Event('astrid:flush')))),notice&&h('small',{role:'status'},notice),body(),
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

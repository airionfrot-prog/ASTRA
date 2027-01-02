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

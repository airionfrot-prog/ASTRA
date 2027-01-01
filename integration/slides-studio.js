function SlidesStudio({r,update}){
 const context=React.useContext(OfficeContext)
 const [status,setStatus]=React.useState("Открываю презентацию…"),[error,setError]=React.useState(""),[basic,setBasic]=React.useState(false),[url,setUrl]=React.useState("")
 const iframe=React.useRef(null),live=React.useRef(null),bridge=React.useRef(null)
 live.current={r,update,context}

 React.useEffect(()=>{
  if(basic)return
  let mounted=true,session=null,revision=r.sourceId,text=r.text,notes=r.notes
  let saveQueue=Promise.resolve()
  const outstanding=new Map()
  const request=async (action,args={})=>{
   const response=await fetch('/api/astrid-local/v1',{method:'POST',headers:{'Content-Type':'application/json','X-Astrid-Local':location.protocol==='dsh-app:'?'desktop-v1':'1'},body:JSON.stringify({op:'slides_studio',action,...args}),signal:AbortSignal.timeout(35000)})
   const result=await response.json()
   if(!response.ok||result.error)throw Error(result.error||'GenOffice Slides недоступен')
   return result
  }
  const send=(type,details={})=>iframe.current?.contentWindow?.postMessage({type,channelId:session.token,...details},new URL(session.url).origin)
  function record(){
   return read(key).find(item=>item.id===r.id)
  }
  const flush=()=>new Promise(resolve=>{
   if(!session){resolve(false);return}
   const requestId=crypto.randomUUID()
   const timer=setTimeout(()=>{outstanding.delete(requestId);resolve(false)},30000)
   outstanding.set(requestId,ok=>{clearTimeout(timer);outstanding.delete(requestId);resolve(ok)})
   send('astrid-slides-flush',{requestId})
  })
  const onMessage=event=>{
   if(!session||event.source!==iframe.current?.contentWindow||event.origin!==new URL(session.url).origin||event.data?.channelId!==session.token)return
   const {type,requestId,bytes,ok}=event.data
   if(type==='astrid-slides-flushed'){outstanding.get(requestId)?.(ok);return}
   if(type==='astrid-slides-download'){
    const doc=record()
    if(doc)exportOffice(doc)
    return
   }
   if(type!=='astrid-slides-save'||!(bytes instanceof ArrayBuffer)||bytes.byteLength>12e6)return
   saveQueue=saveQueue.then(async ()=>{
    try{
     if(mounted)setStatus('Сохраняю…')
     const current=record()
     if(!current||current.sourceId!==revision||current.text!==text||JSON.stringify(current.notes)!==JSON.stringify(notes))throw Error('Презентация изменилась в Workspace. Сохраните локальную копию.')
     const data=await OfficeIO.read(new File([bytes],'Workspace.pptx'),1)
     const latest=record()
     if(!latest||latest.sourceId!==revision||latest.text!==text||JSON.stringify(latest.notes)!==JSON.stringify(notes))throw Error('Презентация изменилась во время сохранения.')
     if(!mounted)throw Error('Редактор закрыт')
     live.current.context.saveDoc(data)
     revision=data.sourceId;text=data.text;notes=data.notes
     send('astrid-slides-saved',{requestId})
     setStatus('Сохранено в Workspace')
    }catch(error){
     if(mounted){
      bridge.current.recovery=bytes
      setStatus(error.message)
      send('astrid-slides-saved',{requestId,error:error.message})
     }
    }
   })
  }
  window.addEventListener('message',onMessage)
  bridge.current={flush,recovery:null}
  ;(async()=>{
   try{
    const bytes=await OfficeIO.outputSlides(r)
    if(!mounted)return
     const content=new Uint8Array(bytes)
     const encoded=typeof content.toBase64==='function'?content.toBase64():btoa(Array.from(content,byte=>String.fromCharCode(byte)).join(''))
     session=await request('open',{bytes:encoded})
    if(!mounted){void request('close',{token:session.token}).catch(()=>{});return}
    if(!/^http:\/\/127\.0\.0\.1:\d+\/[a-f0-9]{48}\/$/.test(session.url))throw Error('Некорректный адрес редактора')
    setUrl(session.url)
    setStatus('')
   }catch(error){if(mounted)setError(error.message)}
  })()
  return()=>{
   mounted=false
   bridge.current=null
   window.removeEventListener('message',onMessage)
   for(const complete of outstanding.values())complete(false)
   if(session)void request('close',{token:session.token}).catch(()=>{})
  }
 },[r.id,basic])
 if(basic)return h(SlidesReady,{r,update})
 const exportSaved=async()=>{
  if(bridge.current?.recovery){download(r.name+' — локальная копия.pptx',bridge.current.recovery);return}
  if(await bridge.current?.flush())await exportOffice(read(key).find(item=>item.id===r.id)||r)
 }
 return d('awWriter awSlidesStudio',d('awWriterTop',context.switcher||h('input',{'aria-label':'Имя презентации',value:r.name,onChange:e=>context.saveName(e.target.value)}),small(status),
  btn('↓ PPTX',exportSaved,'',{disabled:!url}),context.primary&&btn(context.chatOpen?'Скрыть чат':'Чат ASTRID',context.toggle),
  h('details',null,h('summary',null,'Ещё'),d('awWriterMore',context.upload(),context.project,btn('Сохранить версию',context.version),context.pair))),
  error?d('notice',error,btn('Открыть базовый редактор',()=>setBasic(true))):url?h('iframe',{ref:iframe,className:'awWriterFrame',title:'GenOffice Slides',src:url,allow:'fullscreen',allowFullScreen:true}):small('Подготовка редактора…'))
}

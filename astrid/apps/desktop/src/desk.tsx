import React,{useEffect,useRef,useState} from 'react'
import {Glyph} from './art'

export type EntryFile={id:string,name:string,kind:'note'|'audio'|'image'|'link',text:string,blob?:Blob,updated:number,marks?:{x:number,y:number,title:string}[]}
export function fresh(kind:EntryFile['kind']):EntryFile{
 return {kind,id:crypto.randomUUID(),name:'',text:'',updated:Date.now()}
}
// Binary originals remain in the local WebView profile. Never mix review and demo data.
export function shelf(profile:string,item?:EntryFile):Promise<EntryFile[]>{
 return new Promise((resolve,reject)=>{
  const conn=indexedDB.open('astrid-shelf-'+profile,1)
  conn.onupgradeneeded=()=>conn.result.createObjectStore('files',{keyPath:'id'})
  conn.onerror=()=>reject(conn.error)
  conn.onsuccess=()=>{
    const db=conn.result, tx=db.transaction('files',item?'readwrite':'readonly')
    const store=tx.objectStore('files')
    if(item)store.put({...item,updated:Date.now()})
    const result=store.getAll()
    tx.oncomplete=()=>{db.close();resolve(result.result.sort((a,b)=>b.updated-a.updated))}
    tx.onabort=()=>{db.close();reject(tx.error)}
  }
 })
}
export function MediaDesk({file,save,close}:{file:EntryFile,save:(x:EntryFile)=>Promise<void>,close:()=>void}){
 const [draft,set]=useState(file)
 const [url,setUrl]=useState('')
 const [visible,toggle]=useState(true)
 const [tag,setTag]=useState('')
 const [busy,working]=useState(false)
 const [status,notify]=useState('')
 const audio=useRef<HTMLAudioElement>(null)
 useEffect(()=>{
   if(!file.blob)return
   const u=URL.createObjectURL(file.blob)
   setUrl(u)
   return ()=>URL.revokeObjectURL(u)
 },[file.blob])
 const link=draft.kind==='link'
 return <form className="deskForm" onSubmit={async e=>{
   e.preventDefault()
   if(!draft.name.trim()){notify('Укажите название');return}
   if(link&&!/^https?:\/\//i.test(draft.text)){notify('Укажите адрес https:// или http://');return}
   working(true)
   try{await save(draft);close()}catch{notify('Не удалось сохранить. Проверьте свободное место.')}finally{working(false)}
 }}>
 <input autoFocus aria-label="Название" required placeholder="Название" maxLength={180} value={draft.name} onChange={e=>set({...draft,name:e.target.value})}/>
 {draft.kind==='audio'&&<>
  <audio controls ref={audio} src={url}/>
  <button type="button" onClick={()=>{
   const t=Math.floor(audio.current?.currentTime||0)
   set({...draft,text:draft.text+'\n['+Math.floor(t/60)+':'+String(t%60).padStart(2,'0')+'] '})
  }}>+ Отметить время</button>
 </>}
 {draft.kind==='image'&&<>
  <div className="stationTools"><input aria-label="Подпись метки" value={tag} onChange={e=>setTag(e.target.value)} placeholder="Введите подпись и нажмите на изображение"/>
   <button type="button" onClick={()=>toggle(!visible)}>{visible?'Скрыть':'Показать'} подписи</button>
   <button type="button" disabled={!draft.marks?.length} onClick={()=>set({...draft,marks:draft.marks?.slice(0,-1)})}>Убрать метку</button>
  </div>
  <div className="slideImage"><img src={url} alt={draft.name} onClick={e=>{
    if(!tag.trim()){notify('Сначала введите подпись');return}
    const r=e.currentTarget.getBoundingClientRect()
    set({...draft,marks:[...(draft.marks||[]),{x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height,title:tag}]})
    setTag('');notify('');toggle(true)
  }}/>
  {(draft.marks||[]).map((m,i)=><span key={i} style={{left:m.x*100+'%',top:m.y*100+'%'}}>{visible?m.title:i+1}</span>)}</div>
 </>}
 {link?<><input required aria-label="Адрес" type="url" placeholder="https://" value={draft.text} onChange={e=>set({...draft,text:e.target.value})}/>
 <button type="button" onClick={async()=>{try{await navigator.clipboard.writeText(draft.text);notify('Адрес скопирован')}catch{notify('Выделите адрес и нажмите Ctrl+C')}}}>Копировать адрес</button></>:
 <textarea rows={draft.kind==='note'?12:4} aria-label="Текст" placeholder="Текст заметки…" value={draft.text} onChange={e=>set({...draft,text:e.target.value})}/>}
 <div className="stationTools"><button className="primary" disabled={busy}>Сохранить</button>
 {url&&<a href={url} download={file.name}>Скачать оригинал</a>}<p role="status">{status}</p></div>
 </form>
}

export function Plotter(){
 const [page,setPage]=useState('A4')
 const [text,setText]=useState('ASTRID')
 const [size,resize]=useState(7)
 const svg=useRef<SVGSVGElement>(null)
 const width=page==='A4'?210:148,height=page==='A4'?297:210
 const lines=text.split('\n').flatMap(l=>l.match(new RegExp('.{1,'+Math.floor((width-26)/(size*.65))+'}','gu'))||[''])
 const full=lines.length*size*1.6>height-24
 return <div className="plot"><div className="deskForm">
 <select aria-label="Размер листа" value={page} onChange={e=>setPage(e.target.value)}><option>A4</option><option>A5</option></select>
 <label>Высота букв · {size} мм<input type="range" min="3" max="14" value={size} onChange={e=>resize(Number(e.target.value))}/></label>
 <textarea rows={8} aria-label="Надпись" maxLength={4000} value={text} onChange={e=>setText(e.target.value)}/>
 {full&&<p>Текст выходит за поля</p>}
 <button type="button" className="primary" disabled={full||!text.trim()} onClick={()=>{
  const url=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg.current!)],{type:'image/svg+xml'}))
  const a=document.createElement('a');a.href=url;a.download='ASTRID-'+page+'.svg';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)
 }}>Скачать SVG <Glyph name="arrow"/></button>
 <small>Макет с текстом · без отправки на устройство</small>
 </div><svg xmlns="http://www.w3.org/2000/svg" ref={svg} width={width+'mm'} height={height+'mm'} viewBox={'0 0 '+width+' '+height}>
 {lines.map((l,i)=><text key={i} x="12" y={12+size*(1+i*1.6)} fontSize={size} fontFamily="monospace">{l}</text>)}</svg></div>
}

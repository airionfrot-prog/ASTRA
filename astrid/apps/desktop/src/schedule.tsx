import React, {useRef,useState} from 'react'
import {invoke} from '@tauri-apps/api/core'

export type Entry = {
  id:string, revision:number, minutes:number, start:string, end:string, name:string, room:string,
  group:string, subgroup:string, recurring:boolean, allDay:boolean, anchor:string, editable:boolean
}
type Form = Record<string,string>
type Plan = {token:string, lines:string[], warnings:string[], summary:string, count:number}
type Props = {disabled:boolean, date:string, done:(date:string,message:string)=>void}
type Command = 'create'|'move'|'skip'|'import'|'export'
type Source = {key:string,label:string}
async function rpc<T>(action:string,fields:Form={}):Promise<T>{
  const r=await invoke<T&{error?:string;detail?:string}>('calendar',{request:{action,...fields}})
  if(!r||typeof r!=='object')throw Error('Ядро не вернуло ответ'); if(r.error) throw Error(r.detail||r.error)
  return r
}
const headings={create:'Новое событие',move:'Перенести занятие',skip:'Исключить занятие',import:'Импорт ICS',export:'Экспорт ICS'}
const format=(s:string)=>s.slice(0,10).split('-').reverse().join('.')
const plusDay=(s:string)=>{
 const d=new Date(s.slice(0,10)+'T12:00Z')
 d.setUTCDate(d.getUTCDate()+1)
 return isNaN(d.getTime())?'':d.toISOString().slice(0,10)
}

function shiftEnd(start:string,entry:Entry){
 const d=new Date(Date.parse(start)+Date.parse(entry.end)-Date.parse(entry.start))
 return isNaN(d.getTime())?'':d.toISOString().slice(0,10)
}

export function Schedule({disabled,date,done,mode,entry}:{mode:Command,entry?:Entry}&Props){
 const modal=useRef<HTMLDialogElement>(null)
 const [busy,setBusy]=useState(false)
 const [message,setMessage]=useState('')
 const [error,setError]=useState('')
 const [plan,setPlan]=useState<Plan>()
 const dialogTop=useRef<HTMLHeadingElement>(null)
 const [payload,setPayload]=useState('')
 const [sources,setSources]=useState<Source[]>([])
 const [allDay,setAllDay]=useState(!!entry?.allDay)
 const [repeat,setRepeat]=useState(false)
 const [instance,setInstance]=useState(0)
 const [startDate,setStartDate]=useState(date)
 const creating=mode==='create'
 const exporting=mode==='export'
 const importing=mode==='import'
 const label=creating?'+ Учебная серия':mode==='move'?'Перенести':mode==='skip'?'Исключить дату':headings[mode]
 async function open(){
   setPlan(undefined);setError('');setMessage('');setPayload('')
   setStartDate(entry?.start.slice(0,10)||date)
   setAllDay(!!entry?.allDay);setRepeat(false);setInstance(n=>n+1)
   modal.current?.showModal()
   if(exporting){
     setBusy(true)
     try{setSources((await rpc<{sources:Source[]}>('calendar_sources')).sources)}
     catch(e){setError(String(e))}
     finally{setBusy(false)}
   }
 }
 async function submit(form:HTMLFormElement){
   const data=new FormData(form)
   setBusy(true);setError('');setMessage('')
   try{
     if(exporting){
       const result=await rpc<{path:string,count:number}>('ics_export',{source:String(data.get('source'))})
       setMessage('Сохранено событий и серий · '+result.count+'\n'+result.path)
       return
     }
     if(plan){
       const result=await rpc<{date:string,message:string}>('series_commit',{payload,token:plan.token})
       modal.current?.close();done(result.date,result.message)
       return
     }
     let input:Form={}
     if(importing){
       const file=data.get('file') as File
       if(file.size>262144)throw Error('Максимальный размер файла — 256 КиБ.')
       const bytes=new Uint8Array(await file.arrayBuffer())
       input={feed:String(data.get('feed')),text:new TextDecoder('utf-8',{fatal:true}).decode(bytes)}
     }else if(entry){
       input={id:entry.id,revision:String(entry.revision)}
     }
     for(const [k,v] of data.entries())if(typeof v==='string')input[k]=v
     const value=JSON.stringify({...input,mode})
     const preview=await rpc<Plan>('series_preview',{payload:value})
     setPayload(value);setPlan(preview);modal.current?.scrollTo(0,0);dialogTop.current?.focus()
   }catch(e){setError(String(e))}
   finally{setBusy(false)}
 }
 return <>
   <button className={creating?'primary':''} disabled={disabled||busy} onClick={open}>{label}</button>
   <dialog className="reader schedule" aria-label={headings[mode]} ref={modal} onCancel={e=>{if(busy)e.preventDefault()}}>
     <button className="close" disabled={busy} aria-label="Закрыть" onClick={()=>modal.current?.close()}>×</button>

     <h2 ref={dialogTop} tabIndex={-1}>{headings[mode]}</h2>
     <form key={instance} onSubmit={e=>{e.preventDefault();void submit(e.currentTarget)}}>
       <div hidden={!!plan}>
         {exporting?<><label>Календарь<select name="source" required>{sources.map(s=><option key={s.key} value={s.key}>{s.label}</option>)}</select></label>
           <p>{sources.length?'В файл войдут названия, группы, даты, места и исключения выбранного календаря.':'Нет событий для выгрузки.'}</p></>:
         importing?<><label>Название источника<input name="feed" required maxLength={70} defaultValue="Учебный календарь"/></label>
           <label>Файл iCalendar · UTF-8<input type="file" name="file" accept=".ics,text/calendar" required/></label>
           <p>До 256 КиБ. Используйте одно название для обновлений. Напоминания, приглашения и вложения не загружаются.</p></>:
         <>
           {entry&&<p>{entry.name} · {format(entry.start)} · {entry.allDay?'Весь день':entry.start.slice(11,16)}</p>}
           {mode==='skip'?<p>Исключается только эта дата серии. Остальные занятия сохранятся.</p>:<>
             {creating&&<><label>Название<input name="name" required maxLength={100}/></label>
               <label><input type="checkbox" name="all_day" checked={allDay} onChange={e=>setAllDay(e.target.checked)}/> Весь день</label></>}
             <div className="pair">
               <label>Дата начала<input name="day" type="date" required value={startDate} onChange={e=>setStartDate(e.target.value)}/></label>
               {allDay?<label>До (не включая)<input key={startDate} name="until_day" type="date" required min={startDate?plusDay(startDate):undefined} defaultValue={entry&&entry.allDay&&startDate?shiftEnd(startDate,entry):startDate?plusDay(startDate):''}/></label>:
                <div className="pair"><label>Начало<input name="start" type="time" required defaultValue={entry?.start.slice(11,16)||'10:10'}/></label>
                <label>Конец<input name="end" type="time" required defaultValue={entry?.end.slice(11,16)||'11:45'}/></label></div>}
             </div>
             <label>Место<input name="room" maxLength={100} defaultValue={entry?.room}/></label>
             {creating&&<>
               <label>Повторение<select name="frequency" onChange={e=>setRepeat(!!e.target.value)}>
                 <option value="">Не повторять</option><option value="WEEKLY">Каждую неделю</option>
                 <option value="BIWEEKLY">Через неделю</option><option value="DAILY">Каждый день</option>
               </select></label>
               {repeat&&<label>Число занятий с учётом первого<input type="number" name="count" min="2" max="104" required defaultValue="8"/></label>}
               <details className="info"><summary>Группа и семестр</summary>
               <div className="pair"><label>Группа<input name="group" maxLength={100} defaultValue="DEMO-06"/></label><label>Подгруппа<input name="subgroup" maxLength={50}/></label></div>
               <label>Первый понедельник семестра<input type="date" name="anchor"/></label>
               </details>
             </>}
           </>}
         </>}
       </div>
       {plan&&<div className="review"><b>{plan.summary}</b>
         {plan.warnings.map((w,i)=><p key={i} className="warning">{w}</p>)}
         {plan.lines.map((l,i)=><div className="line" key={i}>{l}</div>)}</div>}
       <div className="tools">
         {plan&&<button type="button" disabled={busy} onClick={()=>{setPlan(undefined);setError('')}}>Назад</button>}
         <button className="primary" disabled={busy||(exporting&&!sources.length)||plan?.count===0}>
           {busy?'Обработка…':exporting?'Сохранить ICS':plan?'Подтвердить':'Предпросмотр'}
         </button>
       </div>
     </form>
     <div role="alert">{error}</div><div role="status">{message}</div>
   </dialog>
 </>
}

type Reminder={id:string,revision:number,name:string,when:string,room:string}
export function Alerts({refresh}:{refresh:unknown}){
 const [rows,setRows]=useState<Reminder[]>([])
 const [error,setError]=useState('')
 const generation=useRef(0)
 async function update(item?:Reminder){
   const tick=++generation.current
   try{
     const result=await rpc<{reminders:Reminder[]}>(item?'dismiss':'due',item?{id:item.id,revision:String(item.revision)}:{})
     if(tick===generation.current){setRows(result.reminders);setError('')}
   }catch{if(tick===generation.current)setError('Напоминания временно недоступны.')}
 }
 React.useEffect(()=>{
   void update()
   const timer=setInterval(()=>void update(),30000)
   return ()=>{clearInterval(timer);generation.current++}
 },[refresh])
 return <div aria-live="polite">
   {error&&<p>{error}</p>}
   {rows.map(item=><div className="alertRow" key={item.id}>
     <small>Напоминание · {format(item.when)} · {item.when.slice(11,16)}</small>
     <b>{item.name} {item.room}</b><button onClick={()=>update(item)}>Понятно</button>
   </div>)}
 </div>
}

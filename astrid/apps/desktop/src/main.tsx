import React, {useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import {invoke} from '@tauri-apps/api/core'
import '../../../packages/astrid-theme/base.css'
import './style.css'
import {Alerts, Schedule, type Entry} from './schedule'
import {Materials,CsvImport,FindMaterials} from './files'
import {Station} from './station'
import {StudyCenter} from './study'

function describe([group,name,room,start,end]:string[]){
 const [year,month,day]=start.slice(0,10).split('-')
 return name+' · '+group+' · '+[day,month,year].join('.')+' · '+start.slice(11,16)+'–'+end.slice(11,16)+' · '+room
}
type View={entries?:Entry[],details?:[string,string,number,string][],today?:string,freeGB?:number,previewProfile?:boolean,changes?:{before:string[]|null,after:string[]}[],date:string,rows:string[][],overview?:string[][],counts?:number[],backup?:string,error?:string,studyBlocks?:{id:string,date:string,start:string,end:string,minutes:number,status:string}[]}
function App(){
 const [view,setView]=useState<View>({date:'',rows:[]})

 const [menu,setMenu]=useState(false)
 const tools=React.useRef<HTMLDivElement>(null)
 const menuButton=React.useRef<HTMLButtonElement>(null)
 const picker=React.useRef<HTMLInputElement>(null)
 useEffect(()=>{
   if(!menu)return
   const outside=(e:PointerEvent)=>{if(!tools.current?.contains(e.target as Node))setMenu(false)}
   const escape=(e:KeyboardEvent)=>{if(e.key==='Escape'){setMenu(false);menuButton.current?.focus()}}
   document.addEventListener('pointerdown',outside)
   document.addEventListener('keydown',escape)
   return ()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape)}
 },[menu])
 const [expanded,setExpanded]=useState('')
 const [busy,setBusy]=useState(false)
 const [notice,setNotice]=useState('')
 const [pending,setPending]=useState('')
 async function send(action:string, fields:Record<string,string>={}){
   if(busy)return false
   setBusy(true)
   setPending('')
   try{
     const r=await invoke<View>('calendar',{request:{action,date:view.date,...fields}})
     if(r.error){setNotice(r.error);return false}
     setView(r)
     let msg=r.backup?'Копия сохранена · '+r.backup:action==='reminder'?(fields.minutes==='0'?'Напоминание отключено':'Напоминание появится в открытом приложении'):''
     if(r.counts){
       const [a,b,c]=r.counts
       msg=a+b+c===0?'Пустой снимок. Расписание сохранено.':`Новых ${a} · Изменено ${b} · Без изменений ${c}`
       if(action==='preview' && a+b)setPending(fields.fixture)
       if(action==='apply')msg='Применено. '+msg
     }
     setNotice(msg)
     return true
   }catch(e){setNotice(String(e));return false}
   finally{setBusy(false)}
 }
 useEffect(()=>{void send('day')},[])
 const date=view.date && new Date(view.date+'T12:00:00').toLocaleDateString('ru',{weekday:'long',day:'numeric',month:'long',year:view.date.slice(0,4)!==view.today?.slice(0,4)?'numeric':undefined})
 const [mode,setMode]=useState(0)
 const [home,setHome]=useState(true)
 const dictionaryRef=React.useRef<(()=>void)|null>(null)
 const reviewRef=React.useRef<(()=>void)|null>(null)
 // Оба окна возвращают UUID пары: перенос меняет дату, но сохраняет связь с материалами.
 async function openLesson(date:string,lesson:string){
   if(!await send('day',{date}))return
   setHome(false)
   setMode(0)
   setExpanded(lesson)
   // Строка появится только после отрисовки дня, особенно при переходе из месяца.
   requestAnimationFrame(()=>document.getElementById(lesson)?.scrollIntoView({block:'center'}))
 }
 const scheduleProps={date:view.date,disabled:busy||!view.date||!!pending,done:async(date:string,message:string)=>{
   setMode(0);setExpanded('')
   if(await send('day',{date}))setNotice(message)
 }}
 const current=new Date((view.date||'2000-01-01')+'T12:00Z')
 const iso=(d:Date)=>d.toISOString().slice(0,10)
 function shift(delta:number){
   const d=new Date(current)
   if(mode===2){
     d.setUTCDate(1)
     d.setUTCMonth(d.getUTCMonth()+delta)
   }else d.setUTCDate(d.getUTCDate()+delta*(mode?7:1))
   if(d.getUTCFullYear()>0 && d.getUTCFullYear()<10000)void send('day',{date:iso(d)})
 }
 const start=new Date(current)
 if(mode===2)start.setUTCDate(1)
 const pad=(start.getUTCDay()+6)%7
 const last=new Date(start)
 last.setUTCMonth(last.getUTCMonth()+1,0)
 const days=Array.from({length:mode===2?last.getUTCDate():7},(_,i)=>{
   const d=new Date(start)
   d.setUTCDate(d.getUTCDate()+i-(mode===2?0:pad))
   return d
 })
 const fmt=(d:Date,options:Intl.DateTimeFormatOptions)=>d.toLocaleDateString('ru-RU',{...options,timeZone:'UTC'})
 const title=mode===2?fmt(current,{month:'long',year:'numeric'}):mode===1?
   [days[0],days[6]].map(d=>fmt(d,{day:'numeric',month:'short'})).join(' — '):date
 // Keep the calendar mounted only when visible. Both routes use the same lesson lookup.
 if(home&&view.date)return <>
   <div className="stationStudy"><StudyCenter reviewRef={reviewRef} dictionaryRef={dictionaryRef} disabled={busy} jump={openLesson}
    onPlan={date=>{if(view.date===date)void send('day',{date})}}/></div>
   <Alerts refresh={view}/>
   <Station profile={view.previewProfile?'review':'demo'} today={view.today||view.date} lessons={view.rows}
     calendar={()=>setHome(false)} jump={openLesson} study={()=>reviewRef.current?.()} dictionary={()=>dictionaryRef.current?.()}/>
 </>
 return <>
 <header><svg xmlns="http://www.w3.org/2000/svg" viewBox="-24 -24 48 48"><g fill="#174ef4"><rect x="-3" y="-22" width="6" height="44" transform="rotate(0)"/><rect x="-3" y="-22" width="6" height="44" transform="rotate(30)"/><rect x="-3" y="-22" width="6" height="44" transform="rotate(60)"/><rect x="-3" y="-22" width="6" height="44" transform="rotate(90)"/><rect x="-3" y="-22" width="6" height="44" transform="rotate(120)"/><rect x="-3" y="-22" width="6" height="44" transform="rotate(150)"/></g></svg>
<button className="toHome" aria-label="На обзор ASTRID" disabled={busy||!!pending} onClick={async()=>{if(await send('day',{date:''})){setMode(0);setHome(true);window.scrollTo(0,0)}}}>ASTRID <span>← Обзор</span></button>
 <nav aria-label="Вид календаря">{['День','Неделя','Месяц'].map((name,i)=><button key={name} aria-pressed={mode===i} onClick={()=>setMode(i)}>{name}</button>)}</nav>
 <div className="actions">
 <StudyCenter reviewRef={reviewRef} disabled={busy||!!pending} jump={openLesson}
   onPlan={date=>{if(view.date===date)void send('day',{date})}}/>
 <FindMaterials disabled={busy||!!pending} jump={openLesson}/>
 <Schedule mode="create" {...scheduleProps}/>
 <div className="more" ref={tools} onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))setMenu(false)}}>
 <button ref={menuButton} className="icon" aria-label="Ещё" title="Ещё" aria-expanded={menu} aria-controls="more-actions" onClick={()=>setMenu(!menu)}>
 <svg viewBox="0 0 24 24" fill="currentColor">{[5,12,19].map(x=><circle key={x} cx={x} cy="12" r="1.7"/>)}</svg></button>
 <div id="more-actions" className={menu?'popover active':'popover'} onClick={e=>{if((e.target as Element).closest('button'))setMenu(false)}}>
 <CsvImport disabled={busy||!!pending} onDone={async(date,count)=>{
   setMode(0)
   if(await send('day',{date}))setNotice('Применено изменений · '+count)
 }}/>
 <Schedule mode="import" {...scheduleProps}/>
 <Schedule mode="export" {...scheduleProps}/>
 <button disabled={busy} onClick={()=>send('backup')}>Создать копию</button>
 <details><summary>Учебные снимки</summary>
 {['Расписание','Перенос пары','Пустой снимок'].map((label,i)=>
 <button key={label} disabled={busy} onClick={()=>send('preview',{fixture:['first','moved','empty'][i]})}>{label}</button>)}
 </details>
 <small>Москва · {view.freeGB!==undefined?'Свободно '+view.freeGB+' ГиБ':'Локально'}</small>
 </div></div></div></header>
 <main aria-label="Календарь" aria-busy={busy}>
 <Alerts refresh={view}/>
 <section className="period">
 <h1>{view.date && title || 'Календарь'}</h1>
 <button className="icon calendar" disabled={busy} aria-label="Выбрать дату" title="Выбрать дату" onClick={()=>picker.current?.showPicker()}>
 <svg viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.6" fill="none"><path d="M4 5h16v16H4zM4 10h16M8 3v5m8-5v5"/></svg></button>
 <input ref={picker} aria-label="Дата" tabIndex={-1} type="date" min="0001-01-01" max="9999-12-31" disabled={busy} value={view.date} onChange={e=>{if(e.target.value)void send('day',{date:e.target.value})}}/>
 <div className="steps">
 <button disabled={busy} onClick={()=>send('day',{date:''})}>Сегодня</button>
 {[-1,1].map(n=><button key={n} className="icon" disabled={busy||!view.date} aria-label={n<0?'Назад':'Вперёд'} onClick={()=>shift(n)}>
 <svg viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.7" fill="none"><path d={n<0?'M15 5l-7 7 7 7':'M9 5l7 7-7 7'}/></svg></button>)}</div></section>
 <div role="status">{notice}{pending&&<>{view.changes?.map(({before,after},i)=><article key={i}>
 {before?<><del>{describe(before)}</del> → </>:<b>Новая пара</b>}
 <span>{describe(after)}</span></article>)}<button onClick={()=>send('apply',{fixture:pending})}>Применить</button>
 <button onClick={()=>{setPending('');setNotice('Отменено')}}>Отмена</button></>}</div>
  {view.date && <div className={['strip','week','grid'][mode]}>
 {mode===2 && ['Пн','Вт','Ср','Чт','Пт','Сб','Вс'].map(x=><small key={x}>{x}</small>)}
 {mode===2 && Array.from({length:pad},(_,i)=><span key={i}/>)}
 {days.map(d=>{
   const key=iso(d)
   const lessons=view.overview?.filter(row=>row[0]===key)||[]
   const caption=fmt(d,{weekday:'long',day:'numeric',month:'long'})
   return <button key={key} disabled={busy||d.getUTCFullYear()<1||d.getUTCFullYear()>9999} aria-pressed={view.date===key}
    aria-label={caption+', событий: '+lessons.length} aria-current={key===view.today?'date':undefined}
    onClick={async()=>{if(await send('day',{date:key}))setMode(0)}}>
    {mode===0&&<small>{fmt(d,{weekday:'short'})}</small>}
    <b>{mode===1?fmt(d,{weekday:'short',day:'numeric',month:'short'}):d.getUTCDate()}</b>
    {mode===0&&lessons.length>0&&<i/>}
    {mode!==0&&lessons.slice(0,mode===2?2:lessons.length).map(([,time,name,room],i)=><span key={i} title={[time,name,room].filter(Boolean).join(' · ')}>
      <time>{time==='Весь день'&&mode===2?'':time}</time> {name}{mode===1&&room?' · '+room:''}</span>)}
    {mode===2&&lessons.length>2&&<em>+{lessons.length-2}</em>}
   </button>
 })}
 </div>}
 {mode===0&&<div className="agenda">
 {!busy && view.date && !view.rows.length && !view.studyBlocks?.length && <p className="empty">На этот день занятий нет</p>}
 {view.rows.map(([from,to,title,room,group],i)=>{
 const detail=view.details?.[i]
 const entry=view.entries?.[i]
 const week=entry?.anchor?1+Math.floor((Date.parse(view.date)-Date.parse(entry.anchor))/604800000):0
 return <details id={detail?.[3]} key={detail?.[3]||i} open={!!detail&&expanded===detail[3]}
 onToggle={e=>{const opened=e.currentTarget.open;if(detail)setExpanded(prev=>opened?detail[3]:prev===detail[3]?'':prev)}}><summary><time>{entry?.allDay?'Весь день':from+'–'+to}</time> <b>{title}</b> <span>{room}</span></summary>
 {detail&&<details className="info"><summary>Подробности</summary><article>{[group,entry?.subgroup].filter(Boolean).join(' / ')} · {detail[0]==='manual'?'Вручную':detail[0]==='fixture'?'Учебный CSV':detail[0].slice(4)} · Редакция {detail[2]}<br/>
 Изменено {new Date(detail[1]).toLocaleString('ru-RU',{timeZone:'Europe/Moscow'})} МСК</article></details>}
 {entry&&expanded===entry.id&&<div className="controls">
   {entry.recurring&&<small>Серия</small>}{week>0&&<small>Учебная неделя {week} · {week%2?'нечётная':'чётная'}</small>}
   {!entry.allDay&&<label>В приложении <select aria-label="Напоминание в приложении" disabled={busy||!!pending} value={entry.minutes}
     onChange={e=>send('reminder',{lesson:entry.id,revision:String(entry.revision),minutes:e.target.value})}>
     <option value="0">Без напоминания</option>
     {[5,10,15,20,30,60,1440].map(m=><option key={m} value={m}>{m===1440?'За сутки':'За '+m+' мин'}</option>)}
   </select></label>}
   {entry.editable&&<Schedule mode="move"  entry={entry} {...scheduleProps}/>}
   {entry.editable&&entry.recurring&&<Schedule mode="skip" entry={entry} {...scheduleProps}/>}
 </div>}
 {detail&&expanded===detail[3]&&<Materials lesson={detail[3]}/>}</details>})}
 </div>}
 {mode===0&&view.studyBlocks&&view.studyBlocks.length>0&&<section className="study-blocks" aria-label="Блоки повторения">
   <div className="study-blocks-head"><small>Повторение</small>
     <button className="primary" disabled={busy||!!pending} onClick={()=>reviewRef.current?.()}>К карточкам →</button>
   </div>
   {view.studyBlocks.map(block=><div className="study-block-row" key={block.id}>
     <time>{block.start}–{block.end}</time><b>{block.minutes} мин</b>
   </div>)}
 </section>}
 </main></>
}
createRoot(document.getElementById('root')!).render(<App/>)

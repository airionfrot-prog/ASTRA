import React, {useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import {invoke} from '@tauri-apps/api/core'
import '../../../packages/astrid-theme/base.css'
import './style.css'
import {Alerts, Schedule, type Entry} from './schedule'
import {Materials,CsvImport,FindMaterials} from './files'
import {Station} from './station'
import {StudyCenter} from './study'
import {CalendarWorkspace} from './calendar-workspace'
import {FridShell,type FridRoute} from './frid-shell'
import './desktop-polish.css'

// The OS is followed only if the user explicitly selected the system theme.
const mq=window.matchMedia('(prefers-color-scheme: light)');
function applyShellTheme(){try{const v=localStorage.getItem('astrid-field-theme')||'dark';document.documentElement.dataset.astridTheme=(v==='system'?(mq.matches?'light':'dark'):v)}catch{}}
applyShellTheme();mq.addEventListener('change',applyShellTheme);window.addEventListener('astrid:theme',applyShellTheme);
function describe([group,name,room,start,end]:string[]){
 const [year,month,day]=start.slice(0,10).split('-')
 return name+' · '+group+' · '+[day,month,year].join('.')+' · '+start.slice(11,16)+'–'+end.slice(11,16)+' · '+room
}
type View={entries?:Entry[],details?:[string,string,number,string][],today?:string,freeGB?:number,previewProfile?:boolean,changes?:{before:string[]|null,after:string[]}[],date:string,rows:string[][],overview?:string[][],counts?:number[],backup?:string,error?:string,detail?:string,studyBlocks?:{id:string,date:string,start:string,end:string,minutes:number,status:string}[]}
function App(){
 const [view,setView]=useState<View>({date:'',rows:[]})

 const [menu,setMenu]=useState(false)
 const tools=React.useRef<HTMLDivElement>(null)
 const menuButton=React.useRef<HTMLButtonElement>(null)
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
 const inFlight=React.useRef(false)
 const [notice,setNotice]=useState('')
 const [pending,setPending]=useState('')
 async function send(action:string, fields:Record<string,string>={}){
   if(inFlight.current)return false
   inFlight.current=true;setBusy(true)
   setPending('')
   try{
     const r=await invoke<View>('calendar',{request:{action,date:view.date,...fields}})
     if(r?.error){setNotice(r.detail||r.error);return false}
     if(!r||!r.date||!Array.isArray(r.rows))throw Error('Ядро не вернуло ожидаемую дату и записи')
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
   finally{inFlight.current=false;setBusy(false)}
 }
 useEffect(()=>{void send('day')},[])
 const legacy=React.useRef<HTMLDetailsElement>(null)
 const [legacyOpen,setLegacyOpen]=useState(false)
 const [home,setHome]=useState(true)
 const [stationTarget,setStationTarget]=useState<{route:FridRoute,query?:string}>({route:'home'})
 async function openStation(route:FridRoute,query?:string){if(route==='calendar')return;if(pending){setNotice('Подтвердите или отмените предварительный просмотр расписания.');return}if(await send('day',{date:''})){setStationTarget({route,query});setExpanded('');setHome(true);window.scrollTo(0,0)}}
 const dictionaryRef=React.useRef<(()=>void)|null>(null)
 const reviewRef=React.useRef<(()=>void)|null>(null)
 // Оба окна возвращают UUID пары: перенос меняет дату, но сохраняет связь с материалами.
 async function openLesson(date:string,lesson:string){
   if(!await send('day',{date}))return
   setHome(false)
   setExpanded(lesson);setLegacyOpen(true)
   // Строка появится только после отрисовки дня, особенно при переходе из месяца.
   requestAnimationFrame(()=>{if(legacy.current)legacy.current.open=true;requestAnimationFrame(()=>document.getElementById(lesson)?.scrollIntoView({block:'center'}))})
 }
 const scheduleProps={date:view.date,disabled:busy||!view.date||!!pending,done:async(date:string,message:string)=>{
   setExpanded('')
   if(await send('day',{date}))setNotice(message)
 }}
 // Keep the calendar mounted only when visible. Both routes use the same lesson lookup.
 if(home&&view.date)return <>
   <div className="stationStudy"><StudyCenter reviewRef={reviewRef} dictionaryRef={dictionaryRef} disabled={busy} jump={openLesson}
    onPlan={date=>{if(view.date===date)void send('day',{date})}}/></div>
   <Alerts refresh={view}/>
   <Station profile={view.previewProfile?'review':'demo'} today={view.today||view.date} lessons={view.rows}
     initialRoute={stationTarget.route} initialQuery={stationTarget.query} calendar={()=>setHome(false)} jump={openLesson} study={()=>reviewRef.current?.()} dictionary={()=>dictionaryRef.current?.()}/>
 </>
 if(!view.date)return <main className="appBoot"><section><small>ASTRID / APP</small><h1>{busy?'Подключение к ядру…':'Не удалось открыть календарь'}</h1><p role="status">{notice||'Локальная рабочая база'}</p><button disabled={busy} onClick={()=>void send('day')}>Повторить подключение</button></section></main>
 const calendarActions=<div className="actions">
 <StudyCenter reviewRef={reviewRef} disabled={busy||!!pending} jump={openLesson}
   onPlan={date=>{if(view.date===date)void send('day',{date})}}/>
 <FindMaterials disabled={busy||!!pending} jump={openLesson}/>
 <Schedule mode="create" {...scheduleProps}/>
 <div className="more" ref={tools} onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))setMenu(false)}}>
 <button ref={menuButton} className="icon" aria-label="Ещё" title="Ещё" aria-expanded={menu} aria-controls="more-actions" onClick={()=>setMenu(!menu)}>
 <svg viewBox="0 0 24 24" fill="currentColor">{[5,12,19].map(x=><circle key={x} cx={x} cy="12" r="1.7"/>)}</svg></button>
 <div id="more-actions" className={menu?'popover active':'popover'} onClick={e=>{if((e.target as Element).closest('button'))setMenu(false)}}>
 <CsvImport disabled={busy||!!pending} onDone={async(date,count)=>{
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
 </div></div></div>
 return <FridShell active="calendar" heading="Календарь / Рабочее пространство" profile={view.previewProfile?'review':'demo'} onNavigate={route=>void openStation(route)} onSearch={q=>void openStation('files',q)} actions={calendarActions}><div className="calendar-shell">
 <main aria-label="Календарь" aria-busy={busy}>
 <Alerts refresh={view}/>
 <div role="status">{notice}{pending&&<>{view.changes?.map(({before,after},i)=><article key={i}>
 {before?<><del>{describe(before)}</del> → </>:<b>Новая пара</b>}
 <span>{describe(after)}</span></article>)}<button onClick={()=>send('apply',{fixture:pending})}>Применить</button>
 <button onClick={()=>{setPending('');setNotice('Отменено')}}>Отмена</button></>}</div>
 <CalendarWorkspace date={view.date} profile={view.previewProfile?'review':'demo'} changeDate={date=>{if(!busy&&!pending){setExpanded('');void send('day',{date})}}}
   onLesson={openLesson} refreshLegacy={()=>{if(!busy&&!pending)void send('day',{date:view.date})}} revision={view} legacyDisabled={busy||!!pending}/>
 <details className="legacySchedule" ref={legacy} open={legacyOpen} onToggle={e=>setLegacyOpen(e.currentTarget.open)}>
   <summary>Учебное расписание и материалы <small>{view.rows.length} записей · МСК</small></summary>
   <p>Здесь доступны материалы пары, напоминания, переносы и исключения учебных серий. В основном календаре время показывается в выбранном часовом поясе.</p>
   <div className="agenda">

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
 {detail&&expanded===detail[3]&&<Materials lesson={detail[3]} profile={view.previewProfile?'review':'demo'}/>}</details>})}
 </div>
 {view.studyBlocks&&view.studyBlocks.length>0&&<section className="study-blocks" aria-label="Блоки повторения">
   <div className="study-blocks-head"><small>Повторение</small>
     <button className="primary" disabled={busy||!!pending} onClick={()=>reviewRef.current?.()}>К карточкам →</button>
   </div>
   {view.studyBlocks.map(block=><div className="study-block-row" key={block.id}>
     <time>{block.start}–{block.end}</time><b>{block.minutes} мин</b>
   </div>)}
 </section>}
 </details>
 </main></div></FridShell>
}
createRoot(document.getElementById('root')!).render(<App/>)

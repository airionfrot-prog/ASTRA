import React,{useEffect,useMemo,useRef,useState} from 'react'
import {addDays,calendarRpc,civil, eventMoment,eventTime, MOSCOW,rangeFor,readable,localArray,shiftPeriod,todayIn,touchesDay,validZone,wallOffsets,type CalendarEvent,type CalendarTask,type CalendarMode,type CalendarRange} from './calendar-api'
import './calendar-workspace.css'

type LegacyTask={id:string;title:string;done:boolean}
type Edit={kind:'event'|'task';date:string;event?:CalendarEvent;task?:CalendarTask}
const desc={weekday:'long',day:'numeric',month:'long'} as const
const zoneChoices=['Europe/Moscow','Europe/Volgograd','UTC','Europe/Berlin','Asia/Yekaterinburg','Asia/Novosibirsk','Asia/Vladivostok','America/New_York']
function personal(e:CalendarEvent){return e.editable&&!e.recurring&&e.source==='manual'}
function errorText(e:unknown){return e instanceof Error?e.message:String(e)}
const freshRange=(range:{start:string,end:string},timezone:string):CalendarRange=>({...range,timezone,events:[],tasks:[]})

function ItemDialog({edit,zone,onClose,onSaved}:{edit:Edit;zone:string;onClose:()=>void;onSaved:()=>void}){
 const ref=useRef<HTMLDialogElement>(null)
 const item=edit.event||edit.task
 const event=edit.event,task=edit.task
 const [title,setTitle]=useState(item?.title||'')
 const [allDay,setAllDay]=useState(!!event?.allDay)
 const [timezone,setTimezone]=useState(event?.eventTimezone||zone)
 const sourceStart=event?.originalStart||event?.start
 const sourceEnd=event?.originalEnd||event?.end
 const [start,setStart]=useState(sourceStart?eventMoment(sourceStart):edit.date+'T09:00')
 const [end,setEnd]=useState(sourceEnd?eventMoment(sourceEnd):edit.date+'T10:00')
 const [startDate,setStartDate]=useState(sourceStart?.slice(0,10)||edit.date)
 // The form displays an inclusive all-day end; storage uses [start,end).
 const [lastDate,setLastDate]=useState(event?.allDay&&sourceEnd?addDays(sourceEnd.slice(0,10),-1):edit.date)
 const [location,setLocation]=useState(event?.location||'')
 const [description,setDescription]=useState(event?.description||'')
 const [taskDate,setTaskDate]=useState(task?.date||edit.date)
 const [time,setTime]=useState(task?.time||'')
 const [minutes,setMinutes]=useState(task?.minutes?String(task.minutes):'')
 const [done,setDone]=useState(!!task?.done)
 const [busy,setBusy]=useState(false),[error,setError]=useState('')
 const requestId=useRef(crypto.randomUUID()),lock=useRef(false)
 const offsetOf=(value?:string)=>value?.match(/(Z|[+-]\d{2}:\d{2})$/)?.[1]||''
 const [startOffset,setStartOffset]=useState(offsetOf(sourceStart)),[endOffset,setEndOffset]=useState(offsetOf(sourceEnd))
 useEffect(()=>{const dialog=ref.current;dialog?.showModal();return ()=>{if(dialog?.open)dialog.close()}},[])
 async function save(){
  if(!title.trim()||lock.current)return
  lock.current=true;setBusy(true);setError('')
  try{
   if(edit.kind==='event'&&!validZone(timezone))throw new Error('Укажите часовой пояс IANA, например Europe/Moscow.')
   function timed(wall:string,offset:string,original?:string){const opts=wallOffsets(wall,timezone.trim());if(!opts.length)throw Error('Местное время не существует в выбранном часовом поясе.');const chosen=opts.length===1?opts[0]:offset==='Z'?'+00:00':offset;if(!opts.includes(chosen))throw Error('Выберите UTC-смещение для повторяющегося часа.');return original&&original.slice(0,16)===wall&&original.endsWith(chosen)? original : wall+chosen}
   const fields=edit.kind==='event'?{title:title.trim(),start:allDay?startDate:timed(start,startOffset,sourceStart),end:allDay?addDays(lastDate,1):timed(end,endOffset,sourceEnd),timezone:timezone.trim(),allDay,location:location.trim(),description:description.trim()}:
       {title:title.trim(),date:taskDate,time,minutes:minutes?Number(minutes):null,done}
   if(edit.kind==='event'&&(allDay?lastDate<startDate:Date.parse(String((fields as {start:string}).start))>=Date.parse(String((fields as {end:string}).end))))throw new Error('Окончание должно быть после начала.')
   await calendarRpc(edit.kind+(item?'_update':'_create'),{...(item?{id:item.id,revision:item.revision}:{request_id:requestId.current}),fields})
   onSaved();onClose()
  }catch(e){setError(errorText(e))}
  finally{lock.current=false;setBusy(false)}
 }
 async function remove(){
  if(!item||lock.current||!window.confirm('Удалить «'+item.title+'»?'))return
  lock.current=true;setBusy(true);setError('')
  try{await calendarRpc(edit.kind+'_delete',{id:item.id,revision:item.revision});onSaved();onClose()}
  catch(e){setError(errorText(e))}
  finally{lock.current=false;setBusy(false)}
 }
 const setDay=(s:string)=>{setStartDate(s);if(lastDate<s)setLastDate(s)}
 const setTimedStart=(s:string)=>{setStart(s);setStartOffset('');if(s&&end<=s){const next=new Date(s+'Z');next.setUTCMinutes(next.getUTCMinutes()+60);setEnd(next.toISOString().slice(0,16));setEndOffset('')}}
 return <dialog ref={ref} className="astridCalDialog reader" aria-label={(item?'Редактировать ':'Новое ')+(edit.kind==='event'?'событие':'задача')} onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
 <div className="calDialogTop"><div><small>{edit.kind==='event'?'01 / СОБЫТИЕ':'02 / ЗАДАЧА'}</small><h2>{item?'Редактирование':edit.kind==='event'?'Новое событие':'Новая задача'}</h2></div><button type="button" className="calClose" onClick={onClose} disabled={busy} aria-label="Закрыть">×</button></div>
 <form onSubmit={e=>{e.preventDefault();void save()}}>
 <label>Название<input autoFocus required value={title} maxLength={edit.kind==='event'?200:250} onChange={e=>setTitle(e.target.value)}/></label>
 {edit.kind==='event'?<>
   <label className="calCheck"><input type="checkbox" checked={allDay} onChange={e=>{setAllDay(e.target.checked);if(e.target.checked){setStartDate(start.slice(0,10));setLastDate(end.slice(11,16)==='00:00'&&end.slice(0,10)>start.slice(0,10)?addDays(end.slice(0,10),-1):end.slice(0,10))}else{setStart(startDate+'T09:00');setEnd(lastDate+'T10:00');setStartOffset('');setEndOffset('')}}}/> Весь день</label>
   {allDay?<div className="calPair"><label>Начало<input required type="date" value={startDate} onChange={e=>setDay(e.target.value)}/></label><label>Последний день<input required min={startDate} type="date" value={lastDate} onChange={e=>setLastDate(e.target.value)}/></label></div>:
     <div className="calPair"><label>Начало<input required type="datetime-local" value={start} onChange={e=>setTimedStart(e.target.value)}/></label><label>Окончание<input required type="datetime-local" value={end} onChange={e=>{setEnd(e.target.value);setEndOffset('')}}/></label></div>}
   {!allDay&&<div className="calPair">{([{wall:start,offset:startOffset,change:setStartOffset,label:'Смещение начала'},{wall:end,offset:endOffset,change:setEndOffset,label:'Смещение конца'}]).map(o=>{const choices=wallOffsets(o.wall,timezone.trim());return choices.length>1?<label key={o.label}>{o.label} · повторяющийся час<select required value={o.offset} onChange={e=>o.change(e.target.value)}><option value="">Выбрать смещение</option>{choices.map(v=><option key={v} value={v}>UTC{v}</option>)}</select></label>:null})}</div>}
   <label>Часовой пояс<input required list="calZones" value={timezone} onChange={e=>{setTimezone(e.target.value);setStartOffset('');setEndOffset('')}}/><small>Пояс исходного события, независимо от вида календаря.</small></label>
   <label>Место<input value={location} maxLength={200} onChange={e=>setLocation(e.target.value)}/></label>
   <label>Описание<textarea rows={3} value={description} maxLength={3000} onChange={e=>setDescription(e.target.value)}/></label>
 </>:<>
   <div className="calPair"><label>Дата<input required type="date" value={taskDate} onChange={e=>setTaskDate(e.target.value)}/></label><label>Время (необязательно)<input type="time" value={time} onChange={e=>setTime(e.target.value)}/></label></div>
   <label>Длительность, мин<input type="number" min="1" max="1440" step="1" value={minutes} onChange={e=>setMinutes(e.target.value)}/></label>
   <label className="calCheck"><input type="checkbox" checked={done} onChange={e=>setDone(e.target.checked)}/> Выполнено</label>
 </>}
 {error&&<p role="alert" className="calError">{error}</p>}
 <div className="calDialogActions">{item&&<button type="button" className="calDelete" disabled={busy} onClick={()=>void remove()}>Удалить</button>}<span/><button type="button" disabled={busy} onClick={onClose}>Отмена</button><button type="submit" className="calPrimary" disabled={busy}>{busy?'Сохранение…':'Сохранить'}</button></div>
 </form></dialog>
}

export function CalendarWorkspace({date,profile,changeDate,onLesson,refreshLegacy,revision,legacyDisabled,onDiscussDay}:{date:string;profile:string;changeDate:(date:string)=>void;onLesson:(date:string,id:string)=>void;refreshLegacy:()=>void;revision:unknown;legacyDisabled:boolean;onDiscussDay?:(text:string)=>void}){
 const [mode,setMode]=useState<CalendarMode>(()=>{try{const m=localStorage.getItem('astrid-calendar-view') as CalendarMode;if(['day','week','month','year','list','school','timeline'].includes(m))return m}catch{};return 'month'})
 const [zone,setZone]=useState(()=>{let z;try{z=localStorage.getItem('astrid-calendar-zone')}catch{};return z&&validZone(z)?z:MOSCOW})
 const [zoneInput,setZoneInput]=useState(zone)
 const [data,setData]=useState<CalendarRange>()
 const [error,setError]=useState(''),[loading,setLoading]=useState(false)
 const [tick,refresh]=useState(0),[saving,setSaving]=useState(false)
 const [filter,setFilter]=useState<'all'|'events'|'tasks'>('all')
 const [edit,setEdit]=useState<Edit>()
 const [showDone,setShowDone]=useState(true),[query,setQuery]=useState('')
 const [migration,setMigration]=useState('')
 const range=useMemo(()=>rangeFor(date,mode),[date,mode])
 const requestKey=range.start+'|'+range.end+'|'+zone
 const [loadedKey,setLoadedKey]=useState('')
 const stamp=todayIn(zone)
 const movedKey='astrid-calendar-transferred-'+profile
 const [transferred,setTransferred]=useState<string[]>(()=>localArray<string>(movedKey))
 useEffect(()=>{setTransferred(localArray<string>(movedKey))},[movedKey])
 useEffect(()=>{try{localStorage.setItem('astrid-calendar-view',mode)}catch{}},[mode])
 const old=useMemo(()=>localArray<LegacyTask>('tasks-'+profile).filter(t=>t&&typeof t.id==='string'&&typeof t.title==='string'&&!transferred.includes(t.id)),[profile,transferred])
 useEffect(()=>{
   let active=true;setLoading(true);setError('')
   const fetchRange=(start:string,end:string)=>calendarRpc<CalendarRange>('range',{start,end,timezone:zone})
   async function load(){if(mode!=='year')return fetchRange(range.start,range.end);const result=freshRange(range,zone),es=new Map<string,CalendarEvent>(),ts=new Map<string,CalendarTask>();for(let i=0;i<range.days.length;i++){if(!active)return result;const r=await fetchRange(range.days[i],range.days[i+1]||range.end);for(const e of r.events)es.set(e.id+'|'+e.start,e);for(const t of r.tasks)ts.set(t.id,t)}return {...result,events:[...es.values()],tasks:[...ts.values()]}}
   void load().then(r=>{
    if(!Array.isArray(r.events)||!Array.isArray(r.tasks))throw new Error('Календарь вернул ответ неизвестного формата.')
    if(active){setData(r);setLoadedKey(requestKey)}
   }).catch(e=>{if(active)setError(errorText(e))}).finally(()=>{if(active)setLoading(false)})
   return ()=>{active=false}
 },[requestKey,tick,revision])
 useEffect(()=>{const reload=()=>refresh(n=>n+1);window.addEventListener('focus',reload);return ()=>window.removeEventListener('focus',reload)},[])
 const ready=loadedKey===requestKey&&!!data&&!loading&&!error
 const display=loadedKey===requestKey&&data?data:freshRange(range,zone)
 const matching=(...fields:(string|undefined)[])=>!query.trim()||fields.filter(Boolean).join(' ').toLocaleLowerCase('ru').includes(query.trim().toLocaleLowerCase('ru'))
 const events=(d:string)=>filter==='tasks'?[]:display.events.filter(e=>touchesDay(e,d)&&matching(e.title,e.location,e.description,e.group)).sort((a,b)=>Number(b.allDay)-Number(a.allDay)||(a.startUtc||a.start).localeCompare(b.startUtc||b.start))
 const tasks=(d:string)=>filter==='events'?[]:display.tasks.filter(t=>t.date===d&&(showDone||!t.done)&&matching(t.title)).sort((a,b)=>Number(a.done)-Number(b.done)||a.time.localeCompare(b.time))
 function nav(value:string){if(value&&!legacyDisabled&&value>='0003-01-01'&&value<='9997-12-31')changeDate(value)}
 function saveZone(){if(!validZone(zoneInput.trim())){setError('Неизвестный часовой пояс. Используйте IANA, например Europe/Moscow.');return}const z=zoneInput.trim();setError('');setZone(z);try{localStorage.setItem('astrid-calendar-zone',z)}catch{}}
 function openEvent(e:CalendarEvent){if(personal(e))setEdit({kind:'event',date,event:e});else {const msk=e.allDay||!e.startUtc?(e.originalStart||e.start).slice(0,10):new Intl.DateTimeFormat('sv-SE',{timeZone:MOSCOW,year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(e.startUtc));onLesson(msk,e.id)}}
 function updated(){refresh(n=>n+1);refreshLegacy()}
 const savingLock=useRef(false)
 async function toggle(t:CalendarTask){if(savingLock.current||!ready)return;savingLock.current=true;setSaving(true);setError('');try{await calendarRpc('task_update',{id:t.id,revision:t.revision,fields:{done:!t.done}});updated()}catch(e){setError(errorText(e))}finally{savingLock.current=false;setSaving(false)}}
 async function migrate(){
  if(!ready||savingLock.current||!old.length||!window.confirm('Перенести '+old.length+' задач из прежнего локального списка на '+date+'? Исходный список сохранится в резерве.'))return
  savingLock.current=true;setSaving(true);setMigration('')
  let saved=[...transferred]
  try{
    for(const t of old){
      await calendarRpc('task_create',{request_id:'legacy:'+profile+':'+t.id,fields:{title:t.title,date,time:'',minutes:null,done:!!t.done}})
      saved=[...saved,t.id];try{localStorage.setItem(movedKey,JSON.stringify(saved))}catch{setTransferred(saved);throw Error('Не удалось записать отметку переноса. Остановлено после сохранения '+saved.length+' задач; не повторяйте импорт автоматически.')}
      setTransferred(saved)
    }
    setMigration('Перенос завершён. Старый список сохранён.')
  }catch(e){setMigration(errorText(e))}
  finally{savingLock.current=false;setSaving(false);updated()}
 }
 function eventCard(e:CalendarEvent,d:string,short=false){return <button key={e.id} type="button" className={'calEvent '+(personal(e)?'personal':'lesson')+(e.allDay?' allday':'')} onClick={()=>openEvent(e)} disabled={legacyDisabled||!ready} title={[e.title,eventTime(e,d),e.location,e.eventTimezone&&e.eventTimezone!==zone?'Исходный пояс '+e.eventTimezone:null].filter(Boolean).join(' · ')}>
   <small>{eventTime(e,d)}</small><b>{e.title}</b>{!short&&e.location&&<span>{e.location}</span>}</button>}
 function taskCard(t:CalendarTask,short=false){return <div key={t.id} className={'calTask '+(t.done?'done':'')}><input type="checkbox" aria-label={(t.done?'Возобновить ':'Выполнить ')+t.title} checked={t.done} disabled={saving||!ready} onChange={()=>void toggle(t)}/><button type="button" disabled={!ready} title={t.title} onClick={()=>setEdit({kind:'task',date:t.date,task:t})}><b>{t.title}</b>{!short&&<span>{[t.time,t.minutes&&t.minutes+' мин'].filter(Boolean).join(' · ')||'Без времени'}</span>}</button></div>}
 const title=mode==='year'?date.slice(0,4):['list','timeline','month'].includes(mode)?readable(date,{month:'long',year:'numeric'}):mode==='week'?readable(range.start,{day:'numeric',month:'short'})+' — '+readable(range.days[6],{day:'numeric',month:'short',year:'numeric'}):readable(date,{...desc,year:'numeric'})
 const selectedEvents=events(date),selectedTasks=tasks(date)
 const busy=loading||saving
 return <section className="astridCalendar" aria-label="Календарь планирования">
 <div className="calTop">
  <div><h1>Календарь</h1><p>{title} · {zone}</p></div>
  <div className="calCreate"><button disabled={legacyDisabled} onClick={()=>nav(stamp)}>Сегодня</button><button className="calSecondary" disabled={!ready||saving} onClick={()=>setEdit({kind:'task',date})}>＋ Задача</button><button className="calPrimary" disabled={!ready||saving} onClick={()=>setEdit({kind:'event',date})}>＋ Событие</button></div>
 </div>
 <div className="calBoard">
  <div className="calMain">
   <div className="calToolbar">
    <strong className="calPeriod">{title}</strong><div className="calPaging"><button aria-label="Предыдущий период" disabled={legacyDisabled} onClick={()=>nav(shiftPeriod(date,mode,-1))}>‹</button><button aria-label="Следующий период" disabled={legacyDisabled} onClick={()=>nav(shiftPeriod(date,mode,1))}>›</button></div>
   </div>
   <div className="calControls">
    <nav className="calTabs" aria-label="Вид календаря">{(['month','week','day','year','list','school','timeline'] as CalendarMode[]).map((m,i)=><button key={m} aria-pressed={mode===m} onClick={()=>setMode(m)}>{['Месяц','Неделя','День','Год','Список','Расписание','Шкала'][i]}</button>)}</nav>
    <input type="date" aria-label="Дата календаря" min="0003-01-01" max="9997-12-31" disabled={legacyDisabled} value={date} onChange={e=>nav(e.target.value)}/>
    <details className="calOptions"><summary>Настроить</summary><form className="calZone" onSubmit={e=>{e.preventDefault();saveZone()}}><label>Часовой пояс<input aria-label="Часовой пояс календаря" list="calZones" value={zoneInput} onChange={e=>setZoneInput(e.target.value)}/></label><button type="submit">Применить</button></form></details>
    <datalist id="calZones">{zoneChoices.map(z=><option key={z} value={z}/>)}</datalist>
   </div>
   <div className="calFilters"><div>{([['all','Все'],['events','События'],['tasks','Задачи']] as const).map(([v,n])=><button key={v} onClick={()=>setFilter(v)} aria-pressed={filter===v}>{n}</button>)}</div><input type="search" value={query} onChange={e=>setQuery(e.target.value)} aria-label="Поиск по календарю" placeholder="Поиск"/><label><input type="checkbox" checked={showDone} onChange={e=>setShowDone(e.target.checked)}/> Выполненные</label><button onClick={()=>refresh(n=>n+1)} disabled={busy} title="Обновить из локальной базы" aria-label="Обновить из локальной базы">↻</button></div>
   {error&&<div className="calError" role="alert"><span>{error}</span><button onClick={()=>refresh(n=>n+1)}>Повторить</button></div>}
   {old.length>0&&<div className="calMigration"><div><b>Задачи прежней версии · {old.length}</b><p>Выберите день и перенесите локальный список в календарную базу.</p></div><button disabled={saving||!ready} onClick={()=>void migrate()}>Перенести на {readable(date,{day:'numeric',month:'short'})}</button></div>}
   {migration&&<p role="status">{migration}</p>}
   {loading&&<p className="calLoading" role="status">Обновляем календарь…</p>}
   {mode==='year'?<div className="calYear" aria-label="Год">{range.days.map((d,i)=>{const end=range.days[i+1]||range.end,events=display.events.filter(e=>e.start.slice(0,10)<end&&(e.end.slice(0,10)>d||e.end.slice(0,10)===d&&!e.allDay&&e.end.slice(11,16)>'00:00')&&matching(e.title,e.location,e.description)),tasks=display.tasks.filter(t=>t.date>=d&&t.date<end&&(showDone||!t.done)&&matching(t.title));return <button key={d} disabled={!ready} onClick={()=>{nav(d);setMode('month')}}><strong>{readable(d,{month:'long'})}</strong><span>{filter==='tasks'?0:events.length} событий · {filter==='events'?0:tasks.length} задач</span></button>})}</div>:['school','list','timeline'].includes(mode)?<div className={'calExpanded '+mode} aria-label={mode==='school'?'Учебное расписание':mode==='list'?'Список записей':'Шкала времени'}>{range.days.map(d=>{const es=events(d).filter(e=>mode!=='school'||e.source!=='manual'),ts=mode==='school'?[]:tasks(d);return <section key={d} hidden={!es.length&&!ts.length}><h3>{readable(d,desc)}</h3>{mode==='timeline'?[...es.map(e=>({time:e.allDay?'':e.start.slice(11,16),node:eventCard(e,d),key:'e:'+e.id})),...ts.map(t=>({time:t.time,node:taskCard(t),key:'t:'+t.id}))].sort((a,b)=>a.time.localeCompare(b.time)).map(i=><div className="calTimeRow" key={i.key}><time>{i.time||'—'}</time>{i.node}</div>):<>{es.map(e=>eventCard(e,d))}{ts.map(t=>taskCard(t))}</>}</section>})}{ready&&!range.days.some(d=>events(d).some(e=>mode!=='school'||e.source!=='manual')||(mode!=='school'&&tasks(d).length>0))&&<p className="calEmpty">{mode==='school'?'Нет занятий из расписания на этой неделе.':'За период записей нет.'}</p>}</div>:mode==='month'?<div className="calMonth" aria-label="Месяц" aria-busy={loading}>
    {['Пн','Вт','Ср','Чт','Пт','Сб','Вс'].map((s,i)=><div className={'calWeekday '+(i>=5?'rest':'')} key={s}>{s}</div>)}
    {range.days.map(d=>{const es=events(d),ts=tasks(d),count=es.length+ts.length,marks=[...es.map(e=>({id:e.id,title:e.title,time:e.allDay?'':eventTime(e,d).slice(0,5),done:false})),...ts.map(t=>({id:t.id,title:t.title,time:t.time,done:t.done}))];return <article key={d} className={'calCell '+(d===date?'selected ':'')+(d.slice(0,7)!==date.slice(0,7)?'outside':'')}>
     <button className="calDate" aria-current={d===stamp?'date':undefined} aria-pressed={date===d} aria-label={readable(d,desc)+', записей '+count} disabled={legacyDisabled} onClick={()=>nav(d)}><span>{civil(d).getUTCDate()}</span>{d===stamp&&<i>СЕГОДНЯ</i>}</button>
     <div className="calCellEntries" aria-hidden="true">{marks.slice(0,2).map((r,i)=><span key={r.id+':'+i} title={[r.time,r.title].filter(Boolean).join(" ")} className={r.done?"done":""}>{[r.time,r.title].filter(Boolean).join(" ")}</span>)}{count>2&&<small>ещё {count-2}</small>}</div>
    </article>})}
   </div>:mode==='week'?<div className="calWeekScroll"><div className="calWeek">{range.days.map(d=><section key={d} className={'calWeekDay '+(date===d?'selected':'')}><button className="calWeekHead" aria-pressed={date===d} aria-current={d===stamp?'date':undefined} onClick={()=>nav(d)} disabled={legacyDisabled}><span>{readable(d,{weekday:'short'})}</span><strong>{civil(d).getUTCDate()}</strong></button>
    <div className="calWeekAll"><small>Весь день</small>{events(d).filter(e=>e.allDay).map(e=>eventCard(e,d,true))}</div>
    {events(d).filter(e=>!e.allDay).map(e=>eventCard(e,d))}{tasks(d).map(t=>taskCard(t))}
    {ready&&!events(d).length&&!tasks(d).length&&<p className="calEmpty">Свободно</p>}
    <button className="calAddSmall" disabled={!ready||saving} onClick={()=>setEdit({kind:'event',date:d})}>＋ Добавить</button>
   </section>)}</div></div>:
   <div className="calDay"><div><div className="calDayHeading"><small>СОБЫТИЯ</small><span>{selectedEvents.length}</span></div>{selectedEvents.map(e=>eventCard(e,date))}{ready&&!selectedEvents.length&&<p className="calEmpty">Событий нет.</p>}</div><div><div className="calDayHeading"><small>ЗАДАЧИ</small><span>{selectedTasks.filter(t=>!t.done).length} / {selectedTasks.length}</span></div>{selectedTasks.map(t=>taskCard(t))}{ready&&!selectedTasks.length&&<p className="calEmpty">Задач нет.</p>}</div></div>}

  </div>
  <aside className="calInspector" aria-label="Выбранный день">
    <div className="calInspectorHead"><div className="calInspectDate"><strong>{String(civil(date).getUTCDate()).padStart(2,'0')}</strong><span>{readable(date,{weekday:'long'})}</span></div></div>
    <div className="calAgenda" aria-label="Записи дня">
    {mode!=='day'&&selectedEvents.map(e=><div key={e.id} className="calAgendaRow"><span>{e.allDay?'Весь день':eventTime(e,date).slice(0,5)}</span>{eventCard(e,date)}</div>)}
    {mode!=='day'&&selectedTasks.map(t=><div key={t.id} className="calAgendaRow"><span>{t.time||'—'}</span>{taskCard(t)}</div>)}
    {ready&&!selectedEvents.length&&!selectedTasks.length&&<p className="calEmpty">{query?'Нет совпадений.':'План свободен. Добавьте событие или задачу.'}</p>}
    {!ready&&!selectedEvents.length&&!selectedTasks.length&&<p className="calEmpty">Записи пока недоступны.</p>}
    </div>
    <button className="calOpDay" disabled={mode==='day'} onClick={()=>setMode('day')}>Открыть день</button>
    {onDiscussDay&&<div className="calDiscuss"><b>Обсудить этот день</b><p>Составить удобный план.</p><button className="calPrimary" onClick={()=>onDiscussDay('Помоги составить план на '+date+'. Используй фактические данные локального календаря.')}>Обсудить день</button></div>}
  </aside>
 </div>
 {edit&&<ItemDialog edit={edit} zone={zone} onSaved={updated} onClose={()=>setEdit(undefined)}/>}
 </section>
}

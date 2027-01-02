import React,{useEffect,useRef,useState} from 'react'
import {invoke} from '@tauri-apps/api/core'
import {Glyph} from './art'
import {EntryFile,fresh} from './desk'
import {subjects} from './subjects'
import {Studio} from './studio'
import {FieldWorkbench} from './field-workbench'
import './workspace.css'

export const sections=[
 ['Семестр','Дисциплины','16 предметов и требования'],
 ['Семестр','План дня','Нагрузка и свободные окна'],
 ['Семестр','Подготовка','Билеты, ошибки и ОСКЭ'],
 ['Семестр','Сравнение','Сравнение изображений и подписей'],
 ['Мастерская','Документы','Текст, слайды и печать'],
 ['Мастерская','Запись','Микрофон и расшифровка'],
 ['Мастерская','Доска','Рукописные пометки'],
 ['Рабочая среда','Астрид','Поручения и контекст'],
 ['Рабочая среда','Активность','Очередь и журнал'],
 ['Рабочая среда','Курсориум','Источники и задания'],
 ['Рабочая среда','Входящие','Telegram, VK и файлы'],
 ['Система','Подключения','Телефон, часы и сеть'],
 ['Система','Разрешения','Доступ и согласования'],
 ['Система','Модели','Исполнители, память и расходы'],
 ['Система','Настройки','Интерфейс и резервные копии'],
 ['Органайзер','Доска работы','Проекты, зависимости и цели'],
 ['Мастерская','Полевой журнал','Запись, фото и источники'],
 ['Мастерская','Файлы и веб','Общая библиотека и изолированный браузер'],
 ['Мастерская','Разработка','Код, история версий и изолированная сборка'],
 ['Мастерская','Плоттер','Осевые линии, проверка границ и предпросмотр G-code'],
 ['Память','Общая память','Поиск, происхождение, версии и связи']
]
export type Props={
 section:string,profile:string,agentPrompt?:string,today:string,lessons:string[][],files:EntryFile[],
 open:(name:string)=>void,save:(item:EntryFile)=>Promise<void>,program:(id:number)=>void,
 calendar:()=>void,study:()=>void,upload:()=>void,motion:boolean,animate:(v:boolean)=>void
}
type Job={id:string,title:string,source:string,state:string,details:string,updated:string}
export type PanelProps=Props&{enqueue:(title:string,details:string)=>void}
export function local<T>(key:string,initial:T):[T,(x:T)=>void]{
 const [value,set]=useState<T>(()=>{try{return JSON.parse(localStorage.getItem(key)??'null')??initial}catch{return initial}})
 return [value,(x:T)=>{localStorage.setItem(key,JSON.stringify(x));set(x)}]
}
export function download(name:string,data:string,type='text/plain'){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([data],{type:type+';charset=utf-8'}))
 a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
export function Switch({items,value,set}:{items:string[],value:string,set:(s:string)=>void}){
 return <div className="wsSwitch">{items.map(k=><button type="button" key={k} aria-pressed={value===k} onClick={()=>set(k)}>{k}</button>)}</div>
}
export function Workspace(props:Props){
 const {section,profile,open}=props
 const [jobs,store]=local<Job[]>('jobs-'+profile,[])
 const [logs,record]=local<string[]>('history-'+profile,[])
 const [notice,setNotice]=useState('')
 const group=sections.find(s=>s[1]===section)?.[0]
 const stamp=()=>new Date().toLocaleString('ru-RU')
 // A saved request is a draft. Only a connected executor may report a completed external action.
 function change(j:Job,state:string){
  const next={...j,state,updated:stamp()}
  store([next,...jobs.filter(x=>x.id!==j.id)])
  record([next.updated+' · '+state+' · '+j.title,...logs].slice(0,100))
 }
 function enqueue(name:string,details:string){
  change({id:crypto.randomUUID(),title:name,source:section,state:'',details,updated:''},'Черновик')
  setNotice('Черновик сохранён в разделе «Активность»')
 }
 const panel={...props,enqueue}
 const [filter,setFilter]=useState('Все')
 return <div className="workbench">
  <aside className="rail">
   <button className="railBack" onClick={()=>open('Программы')}>Все программы</button>
   {sections.filter(s=>s[0]===group).map(([g,name],i)=><React.Fragment key={name}>
    
    <button aria-current={section===name?'page':undefined} onClick={()=>open(name)}>{name}</button>
   </React.Fragment>)}
  </aside>
  <div className="canvas">
   <div className="wsHead"><div><h1>{section}</h1></div>
    <button className="wsQuiet" onClick={()=>open('Обзор')}>На обзор</button></div>
   {notice&&<div className="wsNotice" role="status">{notice}<button onClick={()=>setNotice('')}>×</button></div>}
   {section==='Доска работы'?<FieldWorkbench profile={profile} screen="Органайзер"/>:section==='Полевой журнал'?<FieldWorkbench profile={profile}/>:
   section==='Запись'?<FieldWorkbench profile={profile} screen="Запись"/>:
   section==='Астрид'?<><FieldWorkbench profile={profile} screen="Поручения" focus="omnichat" prompt={props.agentPrompt}/><details className="sheet"><summary>Локальные черновики поручений (без исполнения)</summary><Studio {...panel}/></details></>:
   section==='Документы'?<><FieldWorkbench profile={profile} screen="Мастерская" workMode="Создание Office"/><details className="sheet"><summary>Локальный редактор текста и HTML</summary><Studio {...panel}/></details></>:
   section==='Общая память'?<FieldWorkbench profile={profile} screen="Память"/>:
   section==='Файлы и веб'?<FieldWorkbench profile={profile} screen="Мастерская" workMode="Файлы и веб"/>:
   section==='Плоттер'?<><FieldWorkbench profile={profile} screen="Мастерская" workMode="Плоттер"/><details className="sheet"><summary>Прежний SVG-макет</summary><button onClick={()=>props.program(5)}>Открыть прежний SVG-макет</button></details></>:
   section==='Разработка'?<FieldWorkbench profile={profile} screen="Мастерская" workMode="Код"/>:
   section==='Курсориум'||section==='Входящие'?<><FieldWorkbench profile={profile} screen="Система" focus={section==='Курсориум'?'course':'telegram'}/><details className="sheet"><summary>Ручной захват текста</summary><Studio {...panel}/></details></>:
   section==='Дисциплины'?<><FieldWorkbench profile={profile} screen="Учёба"/><details className="sheet"><summary>Локальные требования по предметам</summary><button onClick={props.study}>Локальные карточки и словарь</button><Subjects {...panel}/></details></>:
   section==='Подготовка'?<><FieldWorkbench profile={profile} screen="Учёба"/><details className="sheet"><summary>Старый локальный банк вопросов</summary><Studio {...panel}/></details></>:
   section==='Доска'?<><FieldWorkbench profile={profile} screen="Мастерская" workMode="Схемы"/><details className="sheet"><summary>Локальные рукописные пометки</summary><Studio {...panel}/></details></>:
   section==='План дня'?<Plan {...panel}/>:
   section==='Активность'?<><FieldWorkbench profile={profile} screen="Поручения"/>
    <Switch items={['Все','Черновик','Отложено','Отменено','Журнал']} value={filter} set={setFilter}/>
    {filter==='Журнал'?logs.length?logs.map((l,i)=><p className="wsLine" key={i}>{l}</p>):<p className="blank">Действий пока нет</p>:<>
     {!jobs.some(j=>filter==='Все'||j.state===filter)&&<div className="sheet"><h2>Очередь пуста</h2><p>Здесь появятся сохранённые поручения.</p><button className="primary" onClick={()=>open('Астрид')}>Новое поручение</button></div>}
     {jobs.filter(j=>filter==='Все'||j.state===filter).map(j=><details className="sheet" key={j.id}>
      <summary><b>{j.title}</b><small>{j.state}</small></summary><p>{j.source} · {j.updated}</p><pre>{j.details}</pre>
      <div className="stationTools"><button onClick={()=>download('astrid.txt',j.title+'\n'+j.details)}>Выгрузить</button>
       <button onClick={()=>change(j,j.state==='Черновик'?'Отложено':'Черновик')}>{j.state==='Черновик'?'Отложить':'Вернуть'}</button>
       {j.state!=='Отменено'&&<button onClick={()=>change(j,'Отменено')}>Отменить</button>}</div>
     </details>)}
    </>}
   </>:['Настройки','Разрешения','Модели','Подключения'].includes(section)?<Settings {...panel}/>:<Studio {...panel}/>}
  </div>
 </div>
}
function Subjects({profile,save,open,program,study}:PanelProps){
 const [query,search]=useState('')
 const [code,choose]=local('subject-'+profile,subjects[0][0])
 const [notes,put]=local<Record<string,string>>('faculty-'+profile,{})
 const current=subjects.find(s=>s[0]===code)||subjects[0]
 const [msg,report]=useState('')
 const matches=subjects.filter(s=>s.slice(0,2).join(' ').toLowerCase().includes(query.toLowerCase()))
 return <div className="wsSplit">
  <div><input type="search" aria-label="Поиск дисциплины" value={query} onChange={e=>search(e.target.value)} placeholder="Найти дисциплину"/>
  <div className="subjectList">{matches.map(([id,name])=><button key={id} aria-pressed={code===id} onClick={()=>{choose(id);report('')}}><small>{id}</small>{name}</button>)}
  {!matches.length&&<p>Нет совпадений</p>}</div></div>
  <div className="sheet"><small>{code}</small><h2>{current[1]}</h2><p>{current[2]}</p>
   <div className="wsNotice">{current[3]}</div>
   <label>Требования преподавателя<textarea rows={4} value={notes[code]||''} onChange={e=>put({...notes,[code]:e.target.value})}/></label>
   <div className="stationTools"><button className="primary" onClick={async()=>{
    try{await save({...fresh('note'),name:code+' · План работы',text:[current[1],current[2],current[3],notes[code]].join('\n\n')});report('План добавлен в файлы')}catch{report('Не удалось сохранить план')}
   }}>Создать план</button><button onClick={study}>Повторить</button>
   <button onClick={()=>program(0)}>Материалы</button><button onClick={()=>open('Подготовка')}>К экзамену</button></div><p role="status">{msg}</p>
  </div>
 </div>
}
function Plan({profile,lessons,calendar,today}:PanelProps){
 const [work,set]=local('workload-'+profile,{from:'09:00',to:'18:00',duration:90,reserve:15})
 const mins=(s:string)=>Number(s.slice(0,2))*60+Number(s.slice(3,5))
 const clock=(n:number)=>String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0')
 const end=mins(work.to),start=mins(work.from)
 const gaps:number[][]=[]
 let cursor=start
 // Merge overlaps before subtracting classes from the available time.
 for(const [a,b] of lessons.filter(r=>r[1]).sort((a,b)=>a[0].localeCompare(b[0]))){
   if(mins(a)>cursor&&cursor<end)gaps.push([cursor,Math.min(end,mins(a))])
   cursor=Math.max(cursor,mins(b))
 }
 if(cursor<end)gaps.push([cursor,end])
 const free=Math.max(0,gaps.reduce((s,[a,b])=>s+b-a,0)-work.reserve)
 const demand=Math.max(0,work.duration)
 return <div className="wsCols">
  <div className="sheet"><small>{today}</small><h2>Рабочее окно</h2>
   <div className="wsFields">{(['from','to','duration','reserve'] as const).map((k,i)=><label key={k}>{['С','До','Нужно, мин','Резерв, мин'][i]}
    <input type={i<2?'time':'number'} min={i<2?undefined:0} max={i<2?undefined:1440} value={work[k]} onChange={e=>set({...work,[k]:i<2?e.target.value:Math.max(0,Number(e.target.value))})}/></label>)}</div>
   {end>start?<><strong className="wsNumber">{free} мин</strong>
    <progress max={Math.max(1,demand,free)} value={Math.min(free,demand)}/>
    <p>{free<demand?'Не хватает '+(demand-free)+' мин':'Останется '+(free-demand)+' мин'}</p></>:<p>Укажите окончание после начала.</p>}
   <button className="primary" onClick={calendar}>Открыть календарь</button>
  </div>
  <div className="sheet"><h2>Сегодня</h2>{lessons.map(([a,b,n],i)=><div className="wsLine" key={i}><time>{a}{b?' — '+b:''}</time><b>{n}</b></div>)}
   {!lessons.length&&<p>Занятий нет</p>}<small>Окна между занятиями</small>
   {gaps.map(([a,b])=><div className="wsLine" key={a}>{clock(a)} — {clock(b)}<small>{b-a} мин</small></div>)}
   <p>События на весь день и задачи без времени не вычитаются.</p>
  </div>
 </div>
}
function Settings({section,profile,motion,animate,files}:PanelProps){
 const [status,notify]=useState('')
 const focus=section==='Модели'?'models':section==='Разрешения'?'privacy':section==='Подключения'?'devices':'setup'
 return <>
  <FieldWorkbench profile={profile} screen="Система" focus={focus}/>
  {section==='Настройки'&&<details className="sheet"><summary>Интерфейс и прежние локальные заметки</summary><label className="wsLine">Анимация интерфейса<input type="checkbox" checked={motion} onChange={e=>animate(e.target.checked)}/></label>
   <p>Профиль {profile==='review'?'проверки':'локального приложения'}. Резервная копия SQLite не включает локальные файлы WebView: для них используйте экспорт журнала выше.</p>
   <button className="primary" onClick={async()=>{try{const r=await invoke<{backup:string,error?:string}>('calendar',{request:{action:'backup',date:''}});notify(r.error||'Копия · '+r.backup)}catch{notify('Не удалось создать копию')}}}>Создать копию ядра</button>
   <button onClick={()=>download('astrid-notes.json',JSON.stringify(files.map(({blob,...f})=>f),null,2),'application/json')}>Экспорт заметок и меток без медиа</button>
   <p role="status">{status}</p></details>}
 </>
}

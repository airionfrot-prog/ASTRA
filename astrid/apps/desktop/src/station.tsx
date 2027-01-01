import React,{useEffect,useRef,useState} from 'react'
import {invoke} from '@tauri-apps/api/core'
import {Orb,TileArt,Glyph} from './art'
import {MediaDesk,Plotter,shelf,fresh,type EntryFile} from './desk'
import {Focus,Practice,Graph} from './extras'
import {calendarRpc,addDays,MOSCOW,localArray,type CalendarRange,type CalendarTask} from './calendar-api'
import './station.css'
import {Switch,Workspace,sections} from './workspace'

const modules=[
 ['NOTES','База знаний','Заметки и конспекты','Собирайте материалы по занятиям.'],
 ['AUDIO','Лекции','Аудио и таймкоды','Отмечайте важные моменты записи.'],
 ['ATLAS','Гистология','Атлас препаратов','Скрывайте подписи для самопроверки.'],
 ['MEMORY','Карточки','Интервальное повторение','Повторяйте термины в своём темпе.'],
 ['AGENDA','Планер','Учебный календарь','Планируйте занятия и повторения.'],
 ['PLOTTER','Плоттер','Макет SVG','Разместите текст на листе и проверьте поля.'],
 ['LEXICON','Словарь','Термины и формы','Ищите понятия и контекст в занятиях.'],
 ['TASKS','Задачи','Личный список','Отмечайте выполненные дела.'],
 ['FOCUS','Фокус','Таймер занятий','Выделите время на один предмет.'],
 ['LINKS','Закладки','Веб-источники','Храните адреса учебных ресурсов.'],
 ['QUIZ','Самопроверка','Флеш-карточки',''],
 ['GRAPH','Связи','Граф заметок','Связывайте заметки через [[Название]].']
]
type Hit={item:string,name:string,note_title?:string,title:string,date:string,lesson:string}
type Props={profile:string,today:string,lessons:string[][],calendar:()=>void,study:()=>void,dictionary:()=>void,jump:(date:string,lesson:string)=>void}
const timeLabel=(date:string)=>new Date(date+'T12:00:00').toLocaleDateString('ru',{weekday:'long',day:'numeric',month:'long'})
const tabs=['Обзор','Файлы','Очередь','Браузер','Программы']
const kinds=['note','audio','image','link']
export function Station({profile,today,lessons,calendar,study,dictionary,jump}:Props){
 const [category,pick]=useState('Все'),[needle,findProgram]=useState('')
 const visible=families.filter(f=>needle.trim()||category==='Все'||category===f.title).map(f=>({...f,items:f.items.filter(id=>(id<12?modules[id]:sections[id-12]).join(' ').toLowerCase().includes(needle.trim().toLowerCase()))})).filter(f=>f.items.length)
 const [all,expand]=useState(false)
 const [area,changeArea]=useState('')
 function route(name:string){
   if(name==='Программы'){select(4);return}
   if(name==='Обзор'){select(0);return}
   changeArea(name);go(5);warn('');window.scrollTo(0,0)
 }
 const [page,go]=useState(0)
 const [filter,filterBy]=useState('')
 const [query,write]=useState('')
 const [hits,showHits]=useState<Hit[]>([])
 const [files,update]=useState<EntryFile[]>([])
 const [count,total]=useState(0)
 const [error,warn]=useState('')
 const [edit,editFile]=useState<EntryFile>()
 const [section,title]=useState('')
 const [motion,animate]=useState(localStorage.getItem('motion')!=='off')
 const [pins,pin]=useState<number[]>(()=>localArray<number>('pins-'+profile))
 const [scene,slide]=useState(0)
 const next=lessons.find(([,end])=>end&&end>new Date().toLocaleTimeString('ru-RU',{timeZone:'Europe/Moscow',hour:'2-digit',minute:'2-digit'}))||lessons.find(([from])=>from==='Весь день')
 const dialog=useRef<HTMLDialogElement>(null)
 const input=useRef<HTMLInputElement>(null)
 const picker=useRef<HTMLInputElement>(null)
 const refresh=()=>invoke<{counts:{total_today:number}}>('calendar',{request:{action:'review_queue'}}).then(r=>total(r.counts?.total_today||0)).catch(()=>warn('Очередь недоступна'))
 useEffect(()=>{void shelf(profile).then(update).catch(()=>warn('Локальные файлы недоступны'));void refresh()
   const closed=()=>{void refresh()}
   document.addEventListener('close',closed,true)
   return ()=>document.removeEventListener('close',closed,true)
 },[profile])
 // Lesson materials are queried by the core. Standalone notes stay in the local shelf.
 useEffect(()=>{
   let active=true
   const id=setTimeout(()=>invoke<{hits:Hit[]}>('calendar',{request:{action:'search',query:page===1?query:''}})
    .then(r=>{if(active)showHits(r.hits||[])}).catch(()=>{if(active)warn('Материалы занятий недоступны')}),160)
   return ()=>{active=false;clearTimeout(id)}
 },[page,query])
 function select(p:number,f='',q=''){if(p===4){findProgram('');pick('Все')}changeArea('');go(p);filterBy(f);write(q);warn('');window.scrollTo(0,0)}
 function popup(s:string,file?:EntryFile){title(s);editFile(file);if(!dialog.current?.open)dialog.current?.showModal()}
 function load(accept='audio/*,image/*,.md,.txt'){const el=picker.current!;el.accept=accept;el.value='';el.click()}
 function add(i:number){
  if(i===0)popup('Новая заметка',fresh('note'))
  if(i===1)load('audio/*')
  if(i===2)load('image/*')
  if(i===3)dictionary()
  if(i===4)calendar()
  if(i===5)popup('Плоттер')
  if(i===6)dictionary()
  if(i===7)calendar()
  if([8,10,11].includes(i))popup(modules[i][1])
  if(i===9)select(3)
 }
 function open(i:number){
   if(i<3)select(1,kinds[i])
   else if(i===3)study()
   else add(i)
 }
 const match=files.filter(f=>(f.name+' '+f.text).toLowerCase().includes(query.trim().toLowerCase()))
 // The dashboard uses a short preview. The full list remains available in Files.
 const list=match.filter(f=>page===3?f.kind==='link':(!filter||f.kind===filter))
 const records=(page===3||filter&&filter!=='note')?[]:hits
 const [plannedTasks,setPlannedTasks]=useState<CalendarTask[]>([])
 useEffect(()=>{let active=true;if(today){void calendarRpc<CalendarRange>('range',{start:today,end:addDays(today,1),timezone:MOSCOW}).then(r=>{if(active)setPlannedTasks(r.tasks||[])}).catch(()=>{if(active)setPlannedTasks([])})}return ()=>{active=false}},[today,profile])
 const transferred=localArray<string>('astrid-calendar-transferred-'+profile)
 const legacyTasks=localArray<{id:string,title:string,done:boolean}>('tasks-'+profile).filter(t=>t&&!transferred.includes(t.id))
 const tasks=[...plannedTasks,...legacyTasks]
 const values=[files.filter(f=>f.kind==='note').length+hits.length,files.filter(f=>f.kind==='audio').length,files.filter(f=>f.kind==='image').length,count,lessons.length]
 function renderFiles(limit:number){
   const rows=[...list.map(f=><button className="fileLine" key={f.id} onClick={()=>popup(f.name,f)}>
     <Glyph name={f.kind==='audio'?'audio':'file'}/><b>{f.name}</b><small>{new Date(f.updated).toLocaleDateString('ru')}</small><Glyph name="arrow"/></button>),
   ...records.map(h=><button className="fileLine" key={h.item} onClick={()=>jump(h.date,h.lesson)}>
     <Glyph name="file"/><b>{h.note_title||h.name}</b><small>{h.title} · {h.date.split('-').reverse().join('.')}</small><Glyph name="arrow"/></button>)]
   return rows.length?<div className="fileList">{rows.slice(0,limit)}</div>:<p className="blank">{query?'Ничего не найдено':'Здесь появятся ваши материалы'}</p>
 }
 const icons=(name:string,label:string,fn:()=>void,active=false)=><button type="button" className="sq" title={label} aria-label={label} onClick={fn}><Glyph name={name} solid={active}/></button>
 const todayText=today?timeLabel(today):'Сегодня'
 return <div className={'station'+(motion?' moving':'')}>
  <div className="mast"><button className="brandLink" onClick={()=>select(0)}><img src={new URL('./mark.svg',import.meta.url).href} alt="" width="30" height="30"/>ASTRID</button>
   <small className="edition">{profile==='review'?'Проверка':'Демо'}</small>
   <div className="stationTabs">{tabs.map((t,i)=><button key={i} aria-pressed={i===page||(page===5&&i===4)} onClick={()=>select(i)}>{t}{i===2&&<small>{count}</small>}</button>)}</div>
   <div className="mastTools">
    <button className="ask" onClick={()=>route('Астрид')}><Glyph name="star"/>Астрид</button>
    <button title="Импорт с телефона" onClick={()=>popup('С телефона')}><Glyph name="phone"/><span>С телефона</span></button>
    {icons('gear','Настройки',()=>route('Настройки'))}
   </div>
  </div>
  <div className="stationBody">
   {page===5&&<Workspace key={area} profile={profile} section={area} today={today} files={files} lessons={lessons}
     save={async item=>update(await shelf(profile,item))} open={route} calendar={calendar} study={study} upload={()=>load()}
     motion={motion} animate={v=>{animate(v);localStorage.setItem('motion',v?'on':'off')}}
     program={open}/>}
   {page===0&&<>
    <div className="hero">
     {scene===0&&<><button className="heroSide leftSide" onClick={calendar}><small>Сегодня / {lessons.length}</small>
       <b>{next?next[0]+' · '+next[2]:'Открыть планер'}</b><span>{next?.[3]||todayText}</span></button>
     <button className="heroSide rightSide" onClick={()=>select(2)}><small>В очереди ↗</small><b>{count} к повторению</b>
      <span>{tasks.find(t=>!t.done)?.title||'Задачи на сегодня'}</span></button></>}
     {scene===0?<button className="orbButton" aria-label="Перейти к поиску" onClick={()=>input.current?.focus()}><Orb/></button>:
      <div className="quick"><small>{scene===1?todayText:'На сегодня'}</small><h2>{scene===1?(next?next[0]+' · '+next[2]:'Больше занятий нет'):'К повторению · '+count}</h2>
      <button onClick={scene===1?calendar:study}>{scene===1?'Открыть планер':'К карточкам'} ↗</button></div>}
    </div>
    <div className="askRow">
     <form className="askBar" onSubmit={e=>{e.preventDefault();const q=query.trim().toLowerCase()
       const m=modules.findIndex(x=>x[1].toLowerCase()===q||x[0].toLowerCase()===q)
       const target=sections.find(s=>s[1].toLowerCase()===q)
       if(target)route(target[1]);else if(m>=0)open(m);else if(q==='календарь')calendar();else if(q==='словарь')dictionary();else select(1,'',query)}}>
       {icons('clip','Добавить файл',()=>load())}
       <input ref={input} aria-label="Поиск по материалам" value={query} onChange={e=>write(e.target.value)} placeholder="Поиск материалов и модулей…"/>
       {icons('search','Искать в файлах',()=>select(1,'',query))}
       <button className="go" aria-label="Открыть"><Glyph name="send"/></button>
     </form>
     <div className="slides">{['Сфера','Сегодня','Повторение'].map((s,i)=><button key={s} onClick={()=>slide(i)} title={s} aria-label={s} aria-pressed={scene===i}>0{i+1}</button>)}</div>
    </div>
   </>}
   {error&&<div role="alert">{error}</div>}
   {page===4&&<div className="launcher">
    <div className="pageLead"><h1>Программы</h1><input type="search" aria-label="Найти программу" placeholder="Найти программу…" value={needle} onChange={e=>findProgram(e.target.value)}/></div>
    <Switch items={['Все',...families.map(f=>f.title)]} value={category} set={v=>{pick(v);findProgram('')}}/>
    {visible.map(({title,items})=><section key={title}><small>{title}</small>
     <div className="launchGrid">{items.map(id=>{
      const i=id<12?id:id-12, [name,hint]=id<12?modules[i].slice(1):sections[i].slice(1)
      return <button key={id} onClick={()=>id<12?open(i):route(name)}>
       {id<12?<TileArt i={i}/>:<span className={'toolStamp family'+families.findIndex(f=>f.title===title)}><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round"><path d={symbols[i]}/></svg></span>}
       <span><b>{name}</b><span>{hint}</span></span><Glyph name="arrow"/>
      </button>
     })}</div></section>)}
    {!visible.length&&<p role="status">Ничего не найдено</p>}
   </div>}
   {page===0&&<>
    <div className="lineTitle"><small>Модули / {todayText}</small><button onClick={()=>add(0)}>＋ Новая заметка</button></div>
    <div className="tiles">{modules.map((m,i)=>({m,i})).sort((a,b)=>Number(pins.includes(b.i))-Number(pins.includes(a.i))).slice(0,all?modules.length:6).map(({m,i})=><div key={m[0]} className={'tile c'+i}>
      <div className="tileMeta"><small>{String(i+1).padStart(2,'0')} / {m[0]}</small><small>{i>=6?['RU / LAT / EN','Осталось · '+tasks.filter(t=>!t.done).length,'5–45 мин','Ссылки · '+files.filter(f=>f.kind==='link').length,'До 10','Заметки · '+files.filter(f=>f.kind==='note').length][i-6]:i===5?'A4 / A5':(['Материалы','Записи','Препараты','К повторению','Сегодня'][i]+' · '+values[i])}</small></div>
      <div className="tileLabel"><TileArt i={i}/><div><h2>{m[1]}</h2>{i!==10&&<p>{m[2]}</p>}</div></div>

      <div className="tileActions"><button aria-label={'Открыть · '+m[1]} onClick={()=>open(i)}>Открыть</button>
       {icons('mark',pins.includes(i)?'Открепить '+m[1]:'Закрепить '+m[1],()=>{
        const a=pins.includes(i)?pins.filter(x=>x!==i):[...pins,i];pin(a);localStorage.setItem('pins-'+profile,JSON.stringify(a))
       },pins.includes(i))}
       {[0,1,2,3,9,11].includes(i)&&icons(i===3?'arrow':'plus',i===9?'Новая ссылка':i===11?'Новая заметка':['Новая заметка','Добавить аудио','Добавить изображение','Словарь'][i],()=>i===9?popup('Новая ссылка',fresh('link')):add(i===11?0:i))}
      </div>
    </div>)}</div>
    {page===0&&<button className="allModules" aria-expanded={all} onClick={()=>expand(!all)}>{all?'Свернуть ↑':'Показать все 12 модулей ↓'}</button>}
   </>}
   {page===0&&<><div className="lineTitle recent"><small>Последние материалы</small><button onClick={()=>select(1)}>Все файлы ↗</button></div>{renderFiles(4)}</>}
   {page===1&&<div className="wsLinks">{['Документы','Запись','Доска','Сравнение','Входящие'].map(n=><button key={n} onClick={()=>route(n)}>{n} ↗</button>)}</div>}
   {page===3&&<div className="wsLinks"><button onClick={()=>route('Курсориум')}>Курсориум ↗</button><button onClick={()=>route('Входящие')}>Входящие ↗</button></div>}
   {(page===1||page===3)&&<>
    <div className="pageLead"><h1>{page===3?'Веб-закладки':'Файлы'}</h1>
     <button className="primary" onClick={()=>page===3?popup('Новая ссылка',fresh('link')):filter==='audio'?add(1):filter==='image'?add(2):load()}>{page===3?'+ Ссылка':'+ Файл'}</button>
    </div>
    <input className="fileSearch" type="search" value={query} onChange={e=>write(e.target.value)} placeholder="Поиск…" aria-label="Поиск"/>
    {page===1&&<div className="chips">{['Все','Конспекты','Лекции','Атлас'].map((name,i)=><button key={i} aria-pressed={filter===(kinds[i-1]||'')} onClick={()=>filterBy(kinds[i-1]||'')}>{name}</button>)}<button onClick={()=>add(0)}>＋ Заметка</button></div>}
    {renderFiles(150)}
   </>}
   {page===2&&<><div className="pageLead"><h1>Очередь на сегодня</h1></div>
    <div className="wsLinks">{['План дня','Активность','Подготовка'].map(n=><button key={n} onClick={()=>route(n)}>{n} ↗</button>)}</div>
    <button className="fileLine" onClick={study}><Glyph name="check"/><b>Повторение карточек</b><small>{count}</small><Glyph name="arrow"/></button>
    {tasks.some(t=>!t.done)&&<button className="fileLine" onClick={calendar}><Glyph name="file"/><b>Задачи</b><small>{tasks.filter(t=>!t.done).length}</small><Glyph name="arrow"/></button>}
    {lessons.map(([from,to,name,room],i)=><button className="fileLine" key={i} onClick={calendar}><time>{from}</time><b>{name}</b><small>{room}</small><Glyph name="arrow"/></button>)}</>}
  </div>
  <div className="stationFoot"><small>Локально · Москва</small><button onClick={()=>select(1)}><Glyph name="folder"/> Материалы</button></div>
  <input hidden ref={picker} type="file" onChange={async e=>{
   const f=e.target.files?.[0];if(!f)return
   const kind=f.type.startsWith('audio/')?'audio':f.type.startsWith('image/')?'image':/\.(md|txt)$/i.test(f.name)?'note':null
   if(!kind){warn('Выберите текст, аудио или изображение.');return}
   popup(f.name,{...fresh(kind),name:f.name,blob:f,text:kind==='note'?await f.text():''})
  }}/>
  <dialog ref={dialog} className="reader hubDialog" aria-label={section} onClose={()=>{editFile(undefined);title('')}}>
    <button className="close" aria-label="Закрыть" onClick={()=>dialog.current?.close()}>×</button><h2>{section}</h2>
    {edit?<MediaDesk key={edit.id} file={edit} close={()=>dialog.current?.close()} save={async f=>{update(await shelf(profile,f));write('')}}/>:
     section==='Задачи'?<><p>Задачи объединены с календарём.</p><button className="primary" onClick={()=>{dialog.current?.close();calendar()}}>Открыть задачи</button></>:
     section==='Фокус'?<Focus profile={profile}/>:
     section==='Самопроверка'?<Practice cards={()=>{dialog.current?.close();dictionary()}}/>:
     section==='Связи'?<Graph files={files} edit={f=>popup(f.name,f)}/>:
     section==='Плоттер'?<Plotter/>:section==='Настройки'?<label><input type="checkbox" checked={motion} onChange={e=>{animate(e.target.checked);localStorage.setItem('motion',e.target.checked?'on':'off')}}/> Движение сферы</label>:
     <><p>Выберите файл с подключённого телефона или из локальной папки.</p><button className="primary" onClick={()=>{dialog.current?.close();load()}}>Выбрать файл</button><button onClick={()=>{dialog.current?.close();route('Подключения')}}>Устройства ↗</button></>}
  </dialog>
 </div>
}

const families=[
 {title:'Учёба',items:[0,1,2,3,10,14,12,6,15]},
 {title:'Планирование',items:[4,7,13,8]},
 {title:'Создание',items:[16,17,18,5,11]},
 {title:'Источники',items:[9,21,22]},
 {title:'Система',items:[19,20,23,24,25,26]}
]
// Indices follow the sections array. Use the same destination from search and the launcher.
const symbols=[
 'M2 8l10-5 10 5-10 5zM6 10v6q6 5 12 0v-6M22 8v8',
 'M12 2a10 10 0 1 0 .1 0M12 6v6l4 2',
 'M5 3h14v18H5zM8 9l2 2 5-5M8 16h8',
 'M3 5h7v14H3zM14 5h7v14h-7z',
 'M5 2h9l5 5v15H5zM14 2v6h5M9 12h6M9 16h5',
 'M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0zM5 10a7 7 0 0 0 14 0M12 17v5',
 'M3 21l2-6L17 3l4 4L9 19zM14 6l4 4',
 'M11 3q0 9 9 9-9 0-9 9 0-9-9-9 9 0 9-9M19 2v6M16 5h6',
 'M2 12h5l3-8 4 16 3-8h5',
 'M12 3a9 9 0 1 0 .1 0M8 16l2-6 6-2-2 6z',
 'M2 14l4-10h12l4 10v6H2zM2 14h6l2 3h4l2-3h6',
 'M4 13a11 11 0 0 1 16 0M8 16a6 6 0 0 1 8 0M12 20h.1M2 8q10-8 20 0',
 'M12 2l8 3v7q0 6-8 10-8-4-8-10V5zM8 12l3 3 5-6',
 'M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10',
 'M3 7h6m4 0h8M3 17h11m4 0h3M9 5h4v4H9zM14 15h4v4h-4z'
]

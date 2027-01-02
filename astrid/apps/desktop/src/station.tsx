import React,{useEffect,useRef,useState} from 'react'
import {invoke} from '@tauri-apps/api/core'
import {Glyph} from './art'
import {CompanionBrief} from './companion-brief'
import {FridShell,FridHome,type FridRoute,type FridRecent} from './frid-shell'
import {MediaDesk,Plotter,shelf,fresh,type EntryFile} from './desk'
import {Focus,Practice,Graph} from './extras'
import {calendarRpc,addDays,MOSCOW,localArray,type CalendarRange,type CalendarTask} from './calendar-api'
import './station.css'
import {Switch,Workspace,sections} from './workspace'

const modules=[
 ['NOTES','База знаний','Заметки и конспекты','Собирайте материалы по занятиям.'],
 ['AUDIO','Лекции','Аудио и таймкоды','Отмечайте важные моменты записи.'],
 ['IMAGES','Изображения','Фото и подписи','Скрывайте подписи для самопроверки.'],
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
type Props={profile:string,today:string,lessons:string[][],calendar:()=>void,study:()=>void,dictionary:()=>void,jump:(date:string,lesson:string)=>void,initialRoute?:FridRoute,initialQuery?:string}
const kinds=['note','audio','image','link']
export function Station({profile,today,lessons,calendar,study,dictionary,jump,initialRoute,initialQuery}:Props){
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
 const [agentPrompt,setAgentPrompt]=useState('')
 const [hits,showHits]=useState<Hit[]>([])
 const [files,update]=useState<EntryFile[]>([])
 const [count,total]=useState(0)
 const [error,warn]=useState('')
 const [edit,editFile]=useState<EntryFile>()
 const [section,title]=useState('')
 const [motion,animate]=useState(()=>{try{return localStorage.getItem('motion')!=='off'}catch{return true}})
 const [pins,pin]=useState<number[]>(()=>localArray<number>('pins-'+profile))
 const dialog=useRef<HTMLDialogElement>(null)
 const picker=useRef<HTMLInputElement>(null)
 const refresh=()=>invoke<{counts:{total_today:number},error?:string,detail?:string}>('calendar',{request:{action:'review_queue'}}).then(r=>{if(r.error||!r.counts)throw Error(r.detail||r.error||'Очередь недоступна');total(r.counts.total_today||0)}).catch(()=>warn('Очередь недоступна'))
 useEffect(()=>{void shelf(profile).then(update).catch(()=>warn('Локальные файлы недоступны'));void refresh()
   const closed=()=>{void refresh()}
   document.addEventListener('close',closed,true)
   return ()=>document.removeEventListener('close',closed,true)
 },[profile])
 // Lesson materials are queried by the core. Standalone notes stay in the local shelf.
 useEffect(()=>{
   let active=true
   const id=setTimeout(()=>invoke<{hits:Hit[],error?:string,detail?:string}>('calendar',{request:{action:'search',query:page===1?query:''}})
    .then(r=>{if(r.error||!Array.isArray(r.hits))throw Error(r.detail||r.error||'Неверный ответ поиска');if(active)showHits(r.hits)}).catch(()=>{if(active)warn('Материалы занятий недоступны')}),160)
   return ()=>{active=false;clearTimeout(id)}
 },[page,query])
 function select(p:number,f='',q=''){if(p===4){findProgram('');pick('Все')}changeArea('');go(p);filterBy(f);write(q);warn('');window.scrollTo(0,0)}
 function popup(s:string,file?:EntryFile){title(s);editFile(file);if(!dialog.current?.open)dialog.current?.showModal()}
 function load(accept='audio/*,image/*,.md,.txt'){const el=picker.current;if(!el){warn('Средство выбора файлов пока недоступно');return}el.accept=accept;el.value='';el.click()}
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
     <b>{f.name}</b><small>{new Date(f.updated).toLocaleDateString('ru')}</small></button>),
   ...records.map(h=><button className="fileLine" key={h.item} onClick={()=>jump(h.date,h.lesson)}>
     <b>{h.note_title||h.name}</b><small>{h.title} · {h.date.split('-').reverse().join('.')}</small></button>)]
   return rows.length?<div className="fileList">{rows.slice(0,limit)}</div>:<p className="blank">{query?'Ничего не найдено':'Здесь появятся ваши материалы'}</p>
 }
 const icons=(name:string,label:string,fn:()=>void,active=false)=><button type="button" className="sq" title={label} aria-label={label} onClick={fn}><Glyph name={name} solid={active}/></button>
 const recent:FridRecent[]=[...files.slice().sort((a,b)=>new Date(b.updated).getTime()-new Date(a.updated).getTime()).map(f=>({id:f.id,title:f.name,description:new Date(f.updated).toLocaleDateString('ru-RU'),open:()=>popup(f.name,f)})),...hits.map(h=>({id:h.item,title:h.note_title||h.name,description:h.title,open:()=>jump(h.date,h.lesson)}))].slice(0,5)
 function navigate(target:FridRoute){
   switch(target){
    case 'assistant':route('Астрид');break;
    case 'calendar':calendar();break;
    case 'study':route('Дисциплины');break;
    case 'memory':route('Общая память');break;
    case 'projects':route('Доска работы');break;
    case 'files':select(1);break;
    case 'queue':select(2);break;
    case 'browser':select(3);break;
    case 'programs':select(4);break;
    case 'plotter':route('Плоттер');break;
    case 'settings':route('Настройки');break;
    default:select(0)
   }
 }
 useEffect(()=>{if(initialQuery?.trim())select(1,'',initialQuery.trim());else if(initialRoute&&initialRoute!=='home')navigate(initialRoute)},[])
 const active:FridRoute=(section==='Плоттер'||page===5&&area==='Плоттер')?'plotter':page===1?'files':page===2?'queue':page===3?'browser':page===4?'programs':page===5?(area==='Астрид'?'assistant':area==='Дисциплины'||area==='Подготовка'?'study':area==='Общая память'?'memory':area==='Доска работы'?'projects':['Настройки','Модели','Разрешения','Подключения'].includes(area)?'settings':'programs'):'home'
 const heading=page===5?area:page===1?'Материалы':page===2?'Очередь на сегодня':page===3?'Веб-закладки':page===4?'Программы':'Рабочий стол'
 function submitSearch(){const q=query.trim().toLowerCase();if(!q)return
   const m=modules.findIndex((x,i)=>i!==11&&(x[1].toLowerCase()===q||x[0].toLowerCase()===q))
   const target=sections.find(x=>x[1].toLowerCase()===q)
   if(target)route(target[1]);else if(m>=0)open(m);else if(q==='календарь')calendar();else if(q==='словарь')dictionary();else select(1,'',query.trim())
 }
 return <FridShell active={active} heading={heading} profile={profile} onNavigate={navigate} onSearch={q=>select(1,'',q)} recent={recent}
   actions={<button className="frid-utility" title="Импорт локального файла" onClick={()=>load()}><Glyph name="clip"/> <span>Импорт</span></button>}>
 <div className={'station frid-station'+(motion?' moving':'')}>
  <div className="stationBody">
   {page===5&&<Workspace key={area} profile={profile} section={area} agentPrompt={area==='Астрид'?agentPrompt:''} today={today} files={files} lessons={lessons}
     save={async item=>update(await shelf(profile,item))} open={route} calendar={calendar} study={study} upload={()=>load()}
     motion={motion} animate={v=>{animate(v);localStorage.setItem('motion',v?'on':'off')}}
     program={open}/>}
   {page===0&&<div className="field-quick"><button onClick={()=>route('Полевой журнал')}>Полевой журнал</button><button onClick={()=>route('Настройки')}>Проверка рабочего места</button></div>}
   {page===0&&<FridHome query={query} changeQuery={write} submit={submitSearch} attach={()=>load()} assistant={()=>{setAgentPrompt(query.trim().slice(0,12000));route('Астрид')}} recent={recent[0]}/>}
   {page===0&&<CompanionBrief route={route} calendar={calendar} profile={profile}/>}
   {error&&<div role="alert">{error}</div>}
   {page===4&&<div className="launcher">
    <div className="pageLead"><h1>Программы</h1><input type="search" aria-label="Найти программу" placeholder="Найти программу…" value={needle} onChange={e=>findProgram(e.target.value)}/></div>
    <Switch items={['Все',...families.map(f=>f.title)]} value={category} set={v=>{pick(v);findProgram('')}}/>
    {visible.map(({title,items})=><section key={title}><small>{title}</small>
     <div className="launchGrid">{items.map(id=>{
      const i=id<12?id:id-12, [name,hint]=id<12?modules[i].slice(1):sections[i].slice(1)
      return <button key={id} onClick={()=>id<12?open(i):route(name)}>
       
       <span><b>{name}</b><span>{hint}</span></span>
      </button>
     })}</div></section>)}
    {!visible.length&&<p role="status">Ничего не найдено</p>}
   </div>}
   {page===0&&<>
    <div className="lineTitle"><small>Модули</small></div>
    <div className="tiles">{modules.map((m,i)=>({m,i})).filter(({i})=>i!==11).sort((a,b)=>Number(pins.includes(b.i))-Number(pins.includes(a.i))).slice(0,all?modules.length:6).map(({m,i})=><div key={m[0]} className={'tile c'+i}>
      <div className="tileMeta"><small>{i>=6?['RU / LAT / EN','Осталось · '+tasks.filter(t=>!t.done).length,'5–45 мин','Ссылки · '+files.filter(f=>f.kind==='link').length,'До 10','Заметки · '+files.filter(f=>f.kind==='note').length][i-6]:i===5?'A4 / A5':(['Материалы','Записи','Изображения','К повторению','Сегодня'][i]+' · '+values[i])}</small></div>
      <div className="tileLabel"><div><h2>{m[1]}</h2>{i!==10&&<p>{m[2]}</p>}</div></div>

      <div className="tileActions"><button aria-label={'Открыть · '+m[1]} onClick={()=>open(i)}>Открыть</button>
       {icons('mark',pins.includes(i)?'Открепить '+m[1]:'Закрепить '+m[1],()=>{
        const a=pins.includes(i)?pins.filter(x=>x!==i):[...pins,i];pin(a);localStorage.setItem('pins-'+profile,JSON.stringify(a))
       },pins.includes(i))}
       {[0,1,2,3,9,11].includes(i)&&icons(i===3?'arrow':'plus',i===9?'Новая ссылка':i===11?'Новая заметка':['Новая заметка','Добавить аудио','Добавить изображение','Словарь'][i],()=>i===9?popup('Новая ссылка',fresh('link')):add(i===11?0:i))}
      </div>
    </div>)}</div>
    {page===0&&<button className="allModules" aria-expanded={all} onClick={()=>expand(!all)}>{all?'Свернуть':'Показать все модули'}</button>}
   </>}
   {page===0&&<><div className="lineTitle recent"><small>Последние материалы</small><button onClick={()=>select(1)}>Все файлы</button></div>{renderFiles(4)}</>}
   {page===1&&<div className="wsLinks">{['Общая память','Файлы и веб','Документы','Запись','Доска','Сравнение','Входящие'].map(n=><button key={n} onClick={()=>route(n)}>{n}</button>)}</div>}
   {page===3&&<div className="wsLinks"><button onClick={()=>route('Файлы и веб')}>Изолированный браузер и файлы</button><button onClick={()=>route('Курсориум')}>Курсориум</button><button onClick={()=>route('Входящие')}>Входящие</button></div>}
   {(page===1||page===3)&&<>
    <div className="pageLead"><h1>{page===3?'Веб-закладки':'Файлы'}</h1>
     <button className="primary" onClick={()=>page===3?popup('Новая ссылка',fresh('link')):filter==='audio'?add(1):filter==='image'?add(2):load()}>{page===3?'+ Ссылка':'+ Файл'}</button>
    </div>
    <input className="fileSearch" type="search" value={query} onChange={e=>write(e.target.value)} placeholder="Поиск…" aria-label="Поиск"/>
    {page===1&&<div className="chips">{['Все','Конспекты','Лекции','Изображения'].map((name,i)=><button key={i} aria-pressed={filter===(kinds[i-1]||'')} onClick={()=>filterBy(kinds[i-1]||'')}>{name}</button>)}<button onClick={()=>add(0)}>＋ Заметка</button><button onClick={()=>popup('Связи')}>Связи заметок</button></div>}
    {renderFiles(150)}
   </>}
   {page===2&&<><div className="pageLead"><h1>Очередь на сегодня</h1></div>
    <div className="wsLinks">{['План дня','Активность','Подготовка'].map(n=><button key={n} onClick={()=>route(n)}>{n}</button>)}</div>
    <button className="fileLine" onClick={study}><Glyph name="check"/><b>Повторение карточек</b><small>{count}</small></button>
    {tasks.some(t=>!t.done)&&<button className="fileLine" onClick={calendar}><Glyph name="file"/><b>Задачи</b><small>{tasks.filter(t=>!t.done).length}</small></button>}
    {lessons.map(([from,to,name,room],i)=><button className="fileLine" key={i} onClick={calendar}><time>{from}</time><b>{name}</b><small>{room}</small></button>)}</>}
  </div>
  <input hidden ref={picker} type="file" onChange={async e=>{
   const f=e.target.files?.[0];if(!f)return
   try{
   const kind=f.type.startsWith('audio/')?'audio':f.type.startsWith('image/')?'image':/\.(md|txt)$/i.test(f.name)?'note':null
   if(!kind){warn('Выберите текст, аудио или изображение.');return}
   popup(f.name,{...fresh(kind),name:f.name,blob:f,text:kind==='note'?await f.text():''})
   }catch(e){warn('Не удалось открыть файл: '+String(e))}
  }}/>
  <dialog ref={dialog} className="reader hubDialog" aria-label={section} onClose={()=>{if(!dialog.current?.open){editFile(undefined);title('')}}}>
    <button className="close" aria-label="Закрыть" onClick={()=>dialog.current?.close()}>×</button><h2>{section}</h2>
    {edit?<MediaDesk key={edit.id} file={edit} close={()=>dialog.current?.close()} save={async f=>{update(await shelf(profile,f));write('')}}/>:
     section==='Задачи'?<><p>Задачи объединены с календарём.</p><button className="primary" onClick={()=>{dialog.current?.close();calendar()}}>Открыть задачи</button></>:
     section==='Фокус'?<Focus profile={profile}/>:
     section==='Самопроверка'?<Practice cards={()=>{dialog.current?.close();dictionary()}}/>:
     section==='Связи'?<Graph files={files} edit={f=>popup(f.name,f)}/>:
     section==='Плоттер'?<Plotter/>:section==='Настройки'?<label><input type="checkbox" checked={motion} onChange={e=>{animate(e.target.checked);localStorage.setItem('motion',e.target.checked?'on':'off')}}/> Движение интерфейса</label>:
     <><p>Выберите файл с подключённого телефона или из локальной папки.</p><button className="primary" onClick={()=>{dialog.current?.close();load()}}>Выбрать файл</button><button onClick={()=>{dialog.current?.close();route('Подключения')}}>Устройства</button></>}
  </dialog>
 </div></FridShell>
}

const families=[
 {title:'Учёба',items:[0,1,2,3,10,14,12,6,15]},
 {title:'Планирование',items:[4,7,13,8,27]},
 {title:'Создание',items:[16,17,18,5,28,29,30]},
 {title:'Источники',items:[9,21,22,31]},
 {title:'Система',items:[19,20,23,24,25,26]}
]

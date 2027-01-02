import React,{useEffect,useRef,useState} from 'react'
import {EntryFile,fresh} from './desk'
import {PanelProps,Switch,download,local} from './workspace'
import {subjects} from './subjects'

export function Studio(p:PanelProps){
 switch(p.section){
  case 'Подготовка':return <Exam {...p}/>
  case 'Доска':return <Board {...p}/>
  case 'Сравнение':return <Compare {...p}/>
  case 'Запись':return <Recordings {...p}/>
  case 'Документы':return <Documents {...p}/>
  default:return <Intake {...p}/>
 }
}
function Intake({section,profile,files,save,open,enqueue,calendar,upload,program}:PanelProps){
 const inbox=section==='Входящие',web=section==='Курсориум'
 const modes=inbox?['Telegram','VK','Вручную']:web?['Курсориум','Расписание','Публичная страница']:['Конспект','Карточки','План','Свободная задача']
 const [mode,choose]=useState(modes[0])
 const [draft,set]=local<Record<string,string>>('draft-'+profile+section,{})
 const [message,tell]=useState('')
 const source=files.find(f=>f.id===draft.file)
 const text=draft[mode]||''
 const name=mode+' · '+(draft.title?.trim()||text.trim().split('\n')[0].slice(0,55))
 const body=[web?draft.url:'',text,source?'Материал: '+source.name:''].filter(Boolean).join('\n\n')
 const ready=!!text.trim()||!!source
 return <>
  <Switch items={modes} value={mode} set={x=>{choose(x);tell('')}}/>
  <div className="wsCols">
   <div className="sheet"><h2>{inbox?'Разобрать сообщение':web?'Сохранить источник':'Новое поручение'}</h2>
    <label>Название<input value={draft.title||''} onChange={e=>set({...draft,title:e.target.value})} placeholder="Необязательно"/></label>
    {web&&<label>Ссылка<input type="url" value={draft.url||''} placeholder="https://" onChange={e=>set({...draft,url:e.target.value})}/></label>}
    <label>{inbox?'Текст сообщения':web?'Текст страницы':'Что нужно сделать?'}<textarea rows={6} value={text} onChange={e=>set({...draft,[mode]:e.target.value})} placeholder={web?'Вставьте выделенный фрагмент':inbox?'Вставьте сообщение из выбранного чата':'Опишите ожидаемый результат'}/></label>
    <label>Прикрепить материал<select value={draft.file||''} onChange={e=>set({...draft,file:e.target.value})}><option value="">Без вложения</option>{files.map(f=><option key={f.id} value={f.id}>{f.name}</option>)}</select></label>
    <div className="stationTools"><button className="primary" disabled={!ready} onClick={()=>enqueue(name,body)}>В черновики</button>
     <button disabled={!text.trim()} onClick={async()=>{try{await save({...fresh('note'),name,text:body});tell('Заметка сохранена')}catch{tell('Не удалось сохранить')}}}>В заметки</button></div>
    <p role="status">{message}</p>
   </div>
   <div className="wsStack">
    <div className="sheet"><small>Ручной захват · без внешнего действия</small><h2>{inbox?mode:web?'BrowserOS neo':'Астрид'}</h2>
     <p>{inbox?'Этот локальный черновик не получает и не отправляет сообщения. Подключения Telegram находятся в рабочем разделе выше.':web?'Этот черновик не открывает портал. Используйте официальный доступ в рабочем разделе выше.':'Этот локальный черновик не запускает исполнителя. Для сеанса и поручения используйте основной раздел выше.'}</p>
     <button onClick={()=>open(inbox?'Подключения':web?'Разрешения':'Модели')}>Настроить</button>
    </div>
    <div className="sheet"><h2>Быстрые действия</h2>
    {web?<><button onClick={calendar}>Импорт расписания в планере</button><button onClick={upload}>Загрузить файл</button></>:<>
    <button onClick={()=>open('Активность')}>Мои поручения</button><button onClick={()=>program(7)}>Список задач</button></>}
    {source&&<p>{source.name} · {source.text.slice(0,200)}</p>}</div>
   </div>
  </div>
 </>
}
function Documents({profile,save,enqueue,files}:PanelProps){
 const [doc,put]=local('document-'+profile,{title:'',body:'',mode:'Текст',author:'',size:16})
 const [notice,set]=useState('')
 const [source,pick]=useState('')
 const stamp=doc.title.trim()||'Документ'
 const pages=doc.body.split(/\n---\n/)
 const original=files.find(f=>f.id===source)
 // Escape every user field before writing the standalone document.
 const esc=(t:string)=>t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
 function html(){
  const data='<!doctype html><meta charset="utf-8"><title>'+esc(stamp)+'</title><style>body{margin:5%;font:'+Math.min(32,Math.max(12,doc.size))+'px/1.6 sans-serif}section{white-space:pre-wrap;overflow-wrap:anywhere;break-after:page;margin:2em auto;max-width:900px}section:last-child{break-after:auto}</style>'+pages.map((t,i)=>'<section>'+(i?'':'<h1>'+esc(stamp)+'</h1><p>'+esc(doc.author)+'</p>')+esc(t)+'</section>').join('')
  download(stamp+'.html',data,'text/html')
 }
 return <>
  <Switch items={['Текст','Слайды','Печать','Сравнение']} value={doc.mode} set={mode=>put({...doc,mode})}/>
  <div className="wsCols">
   <div className="sheet">
    <label>Исходник<select value={source} onChange={e=>pick(e.target.value)}><option value="">Новый документ</option>{files.filter(f=>f.kind==='note').map(f=><option key={f.id} value={f.id}>{f.name}</option>)}</select></label>
    {original&&<button onClick={()=>put({...doc,title:original.name,body:original.text})}>Скопировать в редактор</button>}
    <input aria-label="Заголовок" placeholder="Заголовок" value={doc.title} onChange={e=>put({...doc,title:e.target.value})}/>
    <input aria-label="Автор" placeholder="Автор" value={doc.author} onChange={e=>put({...doc,author:e.target.value})}/>
    <textarea rows={10} aria-label="Содержание" value={doc.body} placeholder="Новая страница — три дефиса на отдельной строке" onChange={e=>put({...doc,body:e.target.value})}/>
    <div className="stationTools"><button onClick={()=>put({...doc,body:doc.body+'\n---\n'})}>＋ Страница</button>
     <button className="primary" disabled={!doc.body.trim()} onClick={async()=>{try{await save({...fresh('note'),name:stamp,text:doc.body});set('Копия сохранена в файлах')}catch{set('Ошибка сохранения')}}}>Сохранить копию</button>
    </div><p role="status">{notice}</p>
    <details><summary>Экспорт из локального редактора</summary><p>Этот редактор сохраняет HTML и текст. Настоящие DOCX, PPTX и XLSX создаются в основном редакторе выше.</p></details>
   </div>
   <div className="wsStack">
    <div className="stationTools"><button onClick={html}>Скачать HTML</button><button onClick={()=>window.print()}>Печать / PDF</button>
    <select aria-label="Размер текста" value={doc.size} onChange={e=>put({...doc,size:Number(e.target.value)})}>{[12,14,16,18,22,28].map(n=><option key={n} value={n}>{n} px</option>)}</select></div>
    {doc.mode==='Сравнение'&&<div className="sheet"><small>Оригинал</small><pre>{original?.text||'Выберите исходник'}</pre></div>}
    <div className="printArea">{pages.map((page,i)=><div key={i} className={'paperPage'+(doc.mode==='Слайды'?' landscape':'')}>
     <small>{i+1} / {pages.length}</small>{i===0&&<><h2>{stamp}</h2><p>{doc.author}</p></>}<pre style={{fontSize:doc.size}}>{page}</pre>
    </div>)}</div>
   </div>
  </div>
 </>
}
function Exam({profile,program,study}:PanelProps){
 const [mode,choose]=useState('Билеты')
 const [bank,put]=local<{id:string,q:string,a:string,bad:boolean}[]>('exam-'+profile,[])
 const [q,question]=useState(''),[a,answer]=useState(''),[id,pick]=useState(0),[shown,reveal]=useState(false)
 const [checks,mark]=useState<number[]>([])
 const list=mode==='Ошибки'?bank.filter(x=>x.bad):bank
 const item=list[id%list.length]
 function reset(){reveal(false);mark([])}
 function grade(bad:boolean){
   put(bank.map(x=>x.id===item.id?{...x,bad}:x))
   if(mode!=='Ошибки'||bad)pick(id+1)
   reset()
 }
 return <>
  <Switch items={['Билеты','Пропуски','Устно','ОСКЭ','Ошибки']} value={mode} set={s=>{choose(s);pick(0);reset()}}/>
  <div className="wsCols">
   <div className="sheet">
    <small>{mode} · {list.length}</small>
    {item?<><h2>{mode==='Пропуски'?item.q.replaceAll(item.a,'_____'):item.q}</h2>
     {mode==='Пропуски'&&!item.q.includes(item.a)&&<p>_____</p>}
     {mode==='ОСКЭ'?<>
      {item.a.split('\n').map((step,i)=><label className="wsLine" key={i}>{step}<input type="checkbox" checked={checks.includes(i)} onChange={()=>mark(checks.includes(i)?checks.filter(n=>n!==i):[...checks,i])}/></label>)}
      <p>Выполнено · {checks.length} / {item.a.split('\n').length}</p>
     </>:shown?<pre>{item.a}</pre>:<button className="primary" onClick={()=>reveal(true)}>Открыть ответ</button>}
     {(shown||mode==='ОСКЭ')&&<div className="stationTools"><button onClick={()=>grade(true)}>В ошибки</button><button className="primary" onClick={()=>grade(false)}>Знаю</button></div>}
    </>:<p>{mode==='Ошибки'?'Ошибок пока нет':'Добавьте первый вопрос для тренировки'}</p>}
    <button onClick={study}>Повторение карточек</button><button onClick={()=>program(2)}>Тренировка по фото</button>
   </div>
   <form className="sheet" onSubmit={e=>{e.preventDefault();put([...bank,{id:crypto.randomUUID(),q:q.trim(),a:a.trim(),bad:false}]);question('');answer('');pick(bank.length);reset();if(mode==='Ошибки')choose('Билеты')}}>
    <h2>Добавить билет</h2>
    <label>Вопрос<textarea rows={3} value={q} onChange={e=>question(e.target.value)}/></label>
    <label>{mode==='ОСКЭ'?'Пункты проверенного чек-листа по строкам':'Ответ'}<textarea rows={5} value={a} onChange={e=>answer(e.target.value)}/></label>
    <button className="primary" disabled={!q.trim()||!a.trim()}>Добавить</button>
   </form>
  </div>
 </>
}
function Frame({file}:{file:EntryFile}){
 const [url,set]=useState('')
 const [zoom,scale]=useState(1),[angle,turn]=useState(0),[visible,show]=useState(false)
 useEffect(()=>{if(!file.blob)return;const u=URL.createObjectURL(file.blob);set(u);return()=>URL.revokeObjectURL(u)},[file.blob])
 return <div className="sheet"><div className="stationTools">
   <button onClick={()=>scale(Math.max(1,zoom-.5))}>−</button>{zoom*100}%<button onClick={()=>scale(Math.min(5,zoom+.5))}>＋</button>
   <button onClick={()=>turn((angle+90)%360)}>↻</button>
   <button onClick={()=>show(!visible)}>{visible?'Скрыть':'Подписи'}</button>
  </div>
  <div className="microscope"><div className="slideImage" style={{width:zoom*100+'%',transform:'rotate('+angle+'deg)'}}>
   <img src={url} alt={file.name}/>{file.marks?.map((m,i)=><span key={i} style={{left:m.x*100+'%',top:m.y*100+'%',transform:'translate(-50%,-50%) rotate('+(-angle)+'deg)'}}>{visible?m.title:i+1}</span>)}
  </div></div></div>
}
function Compare({files,upload,program}:PanelProps){
 const available=files.filter(f=>f.kind==='image')
 const [ids,set]=useState(available.slice(0,2).map(f=>f.id))
 return <>
  <div className="stationTools"><button className="primary" onClick={upload}>Добавить изображение</button><button onClick={()=>program(2)}>Открыть атлас</button></div>
  <div className="wsCols">{[0,1].map(n=>{
    const f=available.find(i=>i.id===ids[n])
    return <div key={n} className="wsStack"><select aria-label={'Изображение '+(n+1)} value={ids[n]||''} onChange={e=>{const next=ids.slice();next[n]=e.target.value;set(next)}}>
     <option value="">Выберите изображение</option>{available.map(i=><option key={i.id} value={i.id}>{i.name}</option>)}</select>
     {f?<Frame key={f.id} file={f}/>:<div className="slideEmpty">0{n+1} / Изображение</div>}
    </div>
  })}</div>
 </>
}

function Board({save}:PanelProps){
 const canvas=useRef<HTMLCanvasElement>(null)
 const [color,ink]=useState('#154ef1'),[name,title]=useState('Схема'),[msg,tell]=useState('')
 const paths=useRef<{color:string,points:number[][]}[]>([])
 const active=useRef<number|undefined>(undefined)
 function draw(){
  const c=canvas.current!,ctx=c.getContext('2d')!
  ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height)
  ctx.lineCap='round';ctx.lineJoin='round'
  for(const path of paths.current){
   ctx.strokeStyle=path.color;ctx.beginPath()
   for(const [x,y,p] of path.points){ctx.lineWidth=2+5*p;ctx.lineTo(x,y)}
   ctx.stroke()
  }
 }
 useEffect(draw,[])
 function point(e:React.PointerEvent<HTMLCanvasElement>){
  if(e.pointerId!==active.current)return
  const c=e.currentTarget,box=c.getBoundingClientRect()
  paths.current[paths.current.length-1]?.points.push([(e.clientX-box.left)*c.width/box.width,(e.clientY-box.top)*c.height/box.height,e.pressure])
  draw()
 }
 return <div className="sheet"><div className="stationTools"><input aria-label="Название рисунка" value={name} onChange={e=>title(e.target.value)}/>
  <input type="color" aria-label="Цвет пера" value={color} onChange={e=>ink(e.target.value)}/>
  <button onClick={()=>{paths.current.pop();draw()}}>Отменить штрих</button>
  <button className="primary" onClick={()=>canvas.current?.toBlob(async blob=>{
    if(!blob)return
    try{await save({...fresh('image'),name:name+'.png',blob});tell('Рисунок сохранён в файлах')}catch{tell('Не удалось сохранить')}
  })}>Сохранить PNG</button></div>
  <canvas ref={canvas} width="1500" height="960" aria-label="Полотно для рукописных заметок"
    onPointerDown={e=>{if(active.current!==undefined)return;e.currentTarget.setPointerCapture(e.pointerId);active.current=e.pointerId;paths.current.push({color,points:[]});point(e)}}
    onPointerMove={point} onLostPointerCapture={()=>{active.current=undefined}}/>
  <p role="status">{msg}</p>
 </div>
}
function Recordings({profile,save,program,enqueue}:PanelProps){
 const [msg,tell]=useState('')
 const [recording,set]=useState(false)
 const [duration,tick]=useState(0)
 const [notes,put]=local('lecture-draft-'+profile,'')
 const [engine,choose]=useState('GigaAM')
 const recorder=useRef<MediaRecorder|null>(null)
 const stream=useRef<MediaStream|null>(null)
 const started=useRef(0)
 const alive=useRef(true)
 const [pending,wait]=useState(false)
 const transitioning=useRef(false)
 useEffect(()=>{alive.current=true;return()=>{alive.current=false
   if(recorder.current?.state==='recording')recorder.current.stop()
   stream.current?.getTracks().forEach(t=>t.stop())
 }},[])
 useEffect(()=>{if(!recording)return;const id=setInterval(()=>tick(Math.floor((Date.now()-started.current)/1000)),500);return()=>clearInterval(id)},[recording])
 async function start(){
  if(transitioning.current||recorder.current?.state==='recording')return
  transitioning.current=true;wait(true);tell('')
  try{
   const audio=await navigator.mediaDevices.getUserMedia({audio:true})
   if(!alive.current){audio.getTracks().forEach(t=>t.stop());return}
   stream.current=audio
   const rec=new MediaRecorder(audio)
   const chunks:Blob[]=[]
   const name='Лекция '+new Date().toLocaleString('ru-RU')
   recorder.current=rec
   rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
   rec.onstop=async()=>{
    audio.getTracks().forEach(t=>t.stop());stream.current=null;recorder.current=null
    if(!chunks.length){if(alive.current)tell('Запись пуста');transitioning.current=false;if(alive.current){set(false);wait(false)}return}
    const blob=new Blob(chunks,{type:rec.mimeType})
    try{await save({...fresh('audio'),blob,name,text:JSON.parse(localStorage.getItem('lecture-draft-'+profile)||'""')});if(alive.current)tell('Аудио сохранено в разделе «Лекции»')}
    catch{if(alive.current)tell('Не удалось сохранить запись')}
    finally{transitioning.current=false;if(alive.current){set(false);wait(false)}}
   }
   rec.onerror=()=>tell('Запись прервана')
   rec.start(3000);started.current=Date.now();tick(0);set(true)
  }catch{stream.current?.getTracks().forEach(t=>t.stop());tell('Микрофон недоступен. Проверьте разрешение или загрузите аудио.')}
  finally{transitioning.current=false;if(alive.current)wait(false)}
 }
 function stop(){
  const rec=recorder.current;if(transitioning.current||rec?.state!=='recording')return
  transitioning.current=true;wait(true);rec.stop()
 }
 const timer=[Math.floor(duration/60),duration%60].map(n=>String(n).padStart(2,'0')).join(':')
 return <div className="wsCols">
  <div className="sheet"><small>{recording?'Идёт запись':'Микрофон'}</small><strong className="wsNumber">{timer}</strong>
   <div className="stationTools"><button disabled={pending} className="primary" onClick={()=>recording?stop():void start()}>{recording?'Остановить и сохранить':'Начать запись'}</button>
    <button disabled={recording} onClick={()=>program(1)}>Мои лекции</button></div>
   <p role="status">{msg}</p>
   <p>До остановки аудио хранится в памяти. Перед выходом сохраните запись.</p>
   <h2>Расшифровка</h2><Switch value={engine} set={choose} items={['GigaAM','TinyASR']}/>
   <p>Распознавание не подключено.</p><button onClick={()=>enqueue('Расшифровка · '+engine,notes)}>Подготовить поручение</button>
  </div>
  <div className="sheet"><h2>Заметки лекции</h2>
   <textarea rows={14} aria-label="Заметки лекции" value={notes} onChange={e=>put(e.target.value)}/>
   <button onClick={()=>put(notes+'\n['+timer+'] ')}>＋ Отметка времени</button>
  </div>
 </div>
}

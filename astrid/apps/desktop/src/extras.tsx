import React,{useEffect,useState} from 'react'
import {invoke} from '@tauri-apps/api/core'
import type {EntryFile} from './desk'

type Task={id:string,title:string,done:boolean}
export function Tasks({profile,add}:{profile:string,add:boolean}){
 const key='tasks-'+profile
 const [tasks,set]=useState<Task[]>(()=>JSON.parse(localStorage.getItem(key)||'[]'))
 const [text,write]=useState('')
 function update(items:Task[]){localStorage.setItem(key,JSON.stringify(items));set(items)}
 return <div className="deskForm">
  <form className="stationTools" onSubmit={e=>{e.preventDefault();if(!text.trim())return
    update([{id:crypto.randomUUID(),title:text.trim(),done:false},...tasks]);write('')}}>
    <input required autoFocus={add} aria-label="Задача" maxLength={250} value={text} placeholder="Что нужно сделать?" onChange={e=>write(e.target.value)}/>
    <button className="primary">Добавить</button>
  </form>
  <small>Осталось · {tasks.filter(t=>!t.done).length}</small>
  {tasks.map(t=><div key={t.id} className="taskLine">
    <label><input type="checkbox" checked={t.done} onChange={()=>update(tasks.map(a=>a.id===t.id?{...a,done:!a.done}:a))}/>
    {t.done?<del>{t.title}</del>:t.title}</label>
    <button aria-label={'Удалить '+t.title} onClick={()=>update(tasks.filter(a=>a.id!==t.id))}>×</button>
  </div>)}
 </div>
}

export function Focus({profile}:{profile:string}){
 const key='focus-'+profile
 const [state,set]=useState<{end:number,left:number}>(()=>JSON.parse(localStorage.getItem(key)||'{"end":0,"left":1500}'))
 const [now,tick]=useState(Date.now)
 useEffect(()=>{const timer=setInterval(()=>tick(Date.now()),500);return ()=>clearInterval(timer)},[])
 // Absolute deadline survives closing the panel or suspending the window.
 const left=state.end?Math.max(0,Math.ceil((state.end-now)/1000)):state.left
 function save(end:number,left:number){set({end,left});localStorage.setItem(key,JSON.stringify({end,left}))}
 return <div className="focusClock">
  <div>{[5,15,25,45].map(n=><button key={n} disabled={!!state.end&&left>0} onClick={()=>save(0,n*60)}>{n} мин</button>)}</div>
  <strong>{String(Math.floor(left/60)).padStart(2,'0')}:{String(left%60).padStart(2,'0')}</strong>
  {left>0?<button className="primary" onClick={()=>save(state.end?0:Date.now()+left*1000,left)}>{state.end?'Пауза':'Начать'}</button>:<p role="status">Время вышло</p>}
  <button onClick={()=>save(0,1500)}>Сбросить</button>
 </div>
}

type Card={id:string,front:string,back:string}
// Practice does not write answers into the scheduled repetition history.
export function Practice({cards}:{cards:()=>void}){
 const [list,set]=useState<Card[]>()
 const [index,next]=useState(0),[correct,score]=useState(0),[show,reveal]=useState(false)
 const [error,warn]=useState(false)
 useEffect(()=>{void invoke<{cards:Card[]}>('calendar',{request:{action:'review_queue'}})
   .then(r=>set(r.cards.slice(0,10))).catch(()=>warn(true))},[])
 if(error)return <p>Не удалось открыть карточки</p>
 if(!list)return <p>Загрузка…</p>
 if(!list.length)return <><p>Нет карточек на сегодня.</p><button className="primary" onClick={cards}>К словарю</button></>
 if(index>=list.length)return <div className="quick"><h2>Верно · {correct} из {list.length}</h2>
   <button onClick={()=>{score(0);next(0)}}>Ещё раз</button></div>
 const card=list[index]
 return <div className="quick"><small>{index+1} / {list.length} · без изменения расписания</small>
  <h2>{card.front}</h2>
  {!show?<button onClick={()=>reveal(true)}>Показать ответ</button>:<>
   <p>{card.back}</p>
   <button onClick={()=>{next(index+1);reveal(false)}}>Не вспомнил</button>
   <button className="primary" onClick={()=>{score(correct+1);next(index+1);reveal(false)}}>Верно</button></>}
 </div>
}

export function Graph({files,edit}:{files:EntryFile[],edit:(f:EntryFile)=>void}){
 const notes=files.filter(f=>f.kind==='note')
 const [selected,select]=useState(notes[0]?.id)
 const center=notes.find(n=>n.id===selected)
 if(!center)return <p>Добавьте заметку и свяжите её с другой через [[Название]].</p>
 const links=(f:EntryFile)=>Array.from(f.text.matchAll(/\[\[([^\]]+)\]\]/g),m=>m[1].trim().toLowerCase())
 const neighbors=notes.filter(n=>n!==center&&(links(center).includes(n.name.toLowerCase())||links(n).includes(center.name.toLowerCase())))
 return <div className="deskForm">
  <select value={selected} aria-label="Центральная заметка" onChange={e=>select(e.target.value)}>{notes.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select>
  {neighbors.length?<svg viewBox="0 0 540 330" className="graphView">
    {neighbors.slice(0,8).map((n,i)=>{
     const a=2*Math.PI*i/Math.min(8,neighbors.length),x=270+180*Math.cos(a),y=160+125*Math.sin(a)
     return <g key={n.id} onClick={()=>select(n.id)}><path d={'M270 160L'+x+' '+y} stroke="#9facd4"/>
       <circle cx={x} cy={y} r="7" fill="#154ef1"/><text x={x} y={y+22}>{n.name.slice(0,19)}</text></g>
    })}
    <circle cx="270" cy="160" r="13" fill="#131315"/><text x="270" y="188">{center.name.slice(0,28)}</text>
  </svg>:<p>Связей пока нет. Вставьте в заметку [[Название другой заметки]].</p>}
  <button className="primary" onClick={()=>edit(center)}>Открыть заметку</button>
  {neighbors.map(n=><button key={n.id} onClick={()=>select(n.id)}>{n.name} ↗</button>)}
 </div>
}

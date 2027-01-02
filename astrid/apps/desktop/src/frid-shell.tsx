import {invoke} from '@tauri-apps/api/core'
import React,{useEffect,useRef,useState} from 'react'

export type FridRoute='home'|'assistant'|'overview'|'calendar'|'study'|'files'|'programs'|'plotter'|'settings'|'queue'|'browser'|'memory'|'projects'
type NavItem={key:FridRoute;label:string;icon:string}
const glyphs:Record<string,string>={
 chat:'M4 5h16v12H9l-5 4zm4 4h8m-8 4h6',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 calendar:'M4 5h16v16H4zM8 3v5m8-5v5M4 10h16M8 14h3m2 0h3m-8 4h3',
 book:'M12 5Q8 2 3 4v15q5-2 9 1Q16 17 21 19V4q-5-2-9 1v15',
 file:'M5 3h9l5 5v13H5zm9 0v5h5M8 12h8m-8 4h8',
 folder:'M3 19V5h7l3 3h8v11z',
 pen:'M4 20l5-1L21 7l-4-4L5 15zM14 6l4 4',
 settings:'M3 6h18M3 12h18M3 18h18M8 3v6m8 0v6m-6 0v6',
 plus:'M12 5v14M5 12h14', search:'M10 3a7 7 0 1 0 .1 0M15 15l6 6',
 arrow:'M4 12h16m-6-6 6 6-6 6', up:'M12 20V4m-6 7 6-7 6 7',
 attach:'M20 11 11 20a6 6 0 0 1-8-8l9-9a4 4 0 0 1 6 6L9 18a2 2 0 0 1-3-3l9-9',
 check:'M4 12l5 5L20 6', menu:'M4 6h16M4 12h16M4 18h16', globe:'M12 3a9 9 0 1 0 .1 0M3 12h18M12 3q-8 9 0 18M12 3q8 9 0 18',
}
export function FridIcon({name,size=19}:{name:string;size?:number}){return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d={glyphs[name]||glyphs.grid}/></svg>}
const nav:NavItem[]=[{key:'assistant',label:'Астрид',icon:'chat'},{key:'home',label:'Обзор',icon:'grid'},{key:'calendar',label:'Календарь',icon:'calendar'},{key:'study',label:'Учёба',icon:'book'},{key:'files',label:'Материалы',icon:'file'},{key:'programs',label:'Программы',icon:'folder'},{key:'plotter',label:'Плоттер',icon:'pen'}]
export type FridRecent={id:string;title:string;description?:string;open:()=>void}
export function FridShell({active,heading,profile,onNavigate,onSearch,recent=[],actions,children}:{active:FridRoute;heading:string;profile:string;onNavigate:(r:FridRoute)=>void;onSearch?:(q:string)=>void;recent?:FridRecent[];actions?:React.ReactNode;children:React.ReactNode}){
 const [search,write]=useState(''),[railOpen,setRailOpen]=useState(false)
 useEffect(()=>{const by:Record<FridRoute,string>={home:'companion',assistant:'companion',overview:'memory',calendar:'organizer',study:'study',files:'memory',programs:'workspace',plotter:'workspace',settings:'system',queue:'organizer',browser:'workspace',memory:'memory',projects:'organizer'};void invoke('calendar',{request:{op:'runtime',action:'context.set',view:{space:by[active],tab:active},requestId:crypto.randomUUID()}}).catch(()=>{/* local drafts still operate offline */})},[active])
 const toggle=useRef<HTMLButtonElement>(null)
 function closeDrawer(){setRailOpen(false);toggle.current?.focus()}
 useEffect(()=>{if(!railOpen)return;const escape=(e:KeyboardEvent)=>{if(e.key==='Escape'){e.preventDefault();closeDrawer()}};window.addEventListener('keydown',escape);return ()=>window.removeEventListener('keydown',escape)},[railOpen])
 const select=(r:FridRoute)=>{setRailOpen(false);onNavigate(r)}
 return <div className="frid-shell"><a className="frid-skip" href="#frid-content">К содержанию</a>
 <div role="navigation" aria-label="Разделы ASTRID" className="frid-rail"><button className="frid-logo" aria-label="На обзор ASTRID" title="Обзор" onClick={()=>select('home')}><img src={new URL('../../../packages/astrid-theme/brand-mark-dark.svg',import.meta.url).href} alt="" width="34" height="34"/></button><div className="frid-nav">{nav.map(x=><button key={x.key} aria-label={x.label} title={x.label} aria-current={x.key===active?'page':undefined} onClick={()=>select(x.key)}><FridIcon name={x.icon}/></button>)}</div><button className="frid-settings" aria-label="Настройки" title="Настройки" aria-current={active==='settings'?'page':undefined} onClick={()=>select('settings')}><FridIcon name="settings"/></button></div>
 {railOpen&&<button type="button" className="frid-drawer-backdrop" aria-label="Закрыть список разделов" onClick={closeDrawer}/>}
 <aside id="frid-list" className={'frid-list'+(railOpen?' visible':'')} aria-label="Рабочее пространство"><div className="frid-list-brand"><b>ASTRID</b></div>
 <button className="frid-list-primary" onClick={()=>select('assistant')}><span>Открыть Астрид</span></button>
 {onSearch?<form className="frid-side-search" onSubmit={e=>{e.preventDefault();if(search.trim()){setRailOpen(false);onSearch(search.trim())}}}><FridIcon name="search" size={15}/><input aria-label="Найти материалы" placeholder="Поиск материалов" value={search} onChange={e=>write(e.target.value)}/><button type="submit" aria-label="Искать" disabled={!search.trim()}><FridIcon name="arrow" size={14}/></button></form>:null}
 <div className="frid-list-section"><small>ПЛАНИРОВАНИЕ</small>{([['home','Рабочий стол'],['calendar','Календарь'],['queue','Очередь на сегодня'],['projects','Проекты и задачи'],['study','Учёба']] as const).map(([key,title])=><button key={key} aria-current={key===active?'page':undefined} onClick={()=>select(key)}><span>{title}</span></button>)}</div>
 <div className="frid-list-section"><small>МАТЕРИАЛЫ</small>{recent.length?recent.slice(0,5).map(x=><button key={x.id} title={x.title} onClick={()=>{setRailOpen(false);x.open()}}><span>{x.title}</span></button>):<p>Недавние материалы появятся после добавления файлов.</p>}<button aria-current={active==='files'?'page':undefined} onClick={()=>select('files')}><span>Все материалы</span></button><button aria-current={active==='memory'?'page':undefined} onClick={()=>select('memory')}><span>Общая память</span></button></div>
 <div className="frid-list-section"><small>ИНСТРУМЕНТЫ</small><button onClick={()=>select('programs')} aria-current={active==='programs'?'page':undefined}><span>Программы</span></button><button onClick={()=>select('browser')} aria-current={active==='browser'?'page':undefined}><span>Веб-закладки</span></button></div>
 {profile==='review'&&<div className="frid-profile" role="status">Режим проверки</div>}</aside>
 <div className="frid-panel"><div className="frid-top"><button ref={toggle} className="frid-toggle-list" aria-controls="frid-list" aria-expanded={railOpen} aria-label="Список разделов" onClick={()=>setRailOpen(v=>!v)}><FridIcon name="menu"/></button><div className="frid-breadcrumb"><b>{heading}</b></div><div className="frid-top-actions">{actions}</div></div><div id="frid-content" tabIndex={-1} className="frid-content">{children}</div></div>
 </div>
}
// The exact user-supplied Pixel Mini artwork is preserved, including all
// variants for future truthfully bound runtime states. Idle is the only
// warranted state for this standalone offline-search home.
export type PixelMiniState='idle'|'angry'|'curious'|'done'|'error'|'happy'|'listen'|'load'|'love'|'sad'|'search'|'shy'|'sleep'|'talk'|'think'|'tired'|'wink'|'wow'
const mascotAssets:Record<PixelMiniState,string>={
 'angry':new URL('./mascot/pixel-mini-angry.svg',import.meta.url).href,
 'curious':new URL('./mascot/pixel-mini-curious.svg',import.meta.url).href,
 'done':new URL('./mascot/pixel-mini-done.svg',import.meta.url).href,
 'error':new URL('./mascot/pixel-mini-error.svg',import.meta.url).href,
 'happy':new URL('./mascot/pixel-mini-happy.svg',import.meta.url).href,
 'idle':new URL('./mascot/pixel-mini-idle.svg',import.meta.url).href,
 'listen':new URL('./mascot/pixel-mini-listen.svg',import.meta.url).href,
 'load':new URL('./mascot/pixel-mini-load.svg',import.meta.url).href,
 'love':new URL('./mascot/pixel-mini-love.svg',import.meta.url).href,
 'sad':new URL('./mascot/pixel-mini-sad.svg',import.meta.url).href,
 'search':new URL('./mascot/pixel-mini-search.svg',import.meta.url).href,
 'shy':new URL('./mascot/pixel-mini-shy.svg',import.meta.url).href,
 'sleep':new URL('./mascot/pixel-mini-sleep.svg',import.meta.url).href,
 'talk':new URL('./mascot/pixel-mini-talk.svg',import.meta.url).href,
 'think':new URL('./mascot/pixel-mini-think.svg',import.meta.url).href,
 'tired':new URL('./mascot/pixel-mini-tired.svg',import.meta.url).href,
 'wink':new URL('./mascot/pixel-mini-wink.svg',import.meta.url).href,
 'wow':new URL('./mascot/pixel-mini-wow.svg',import.meta.url).href
}
export function PixelMini({state}:{state?:PixelMiniState}){
 const initial=()=>((globalThis as any).AstridField?.presence?.current()??{state:'idle',label:'Ожидание'});const [obs,setObs]=useState<{state:PixelMiniState,label:string}>(initial);
 useEffect(()=>{const fn=(event:Event)=>setObs((event as CustomEvent).detail);window.addEventListener('astrid:presence',fn);setObs(initial());return()=>window.removeEventListener('astrid:presence',fn)},[]);
 const shown=state||obs.state;return <button type="button" aria-label={'Pixel Mini · '+obs.label} onClick={()=>((globalThis as any).AstridField?.presence?.observe('greet'))} style={{padding:0,border:0,background:'transparent'}}><img className="frid-mascot" src={mascotAssets[shown]||mascotAssets.idle} data-mascot-state={shown} alt={'Маскот Pixel Mini ASTRID: '+obs.label} width="130" height="110"/></button>
}
export function FridHome({query,changeQuery,submit,attach,assistant,recent,children}:{query:string;changeQuery:(v:string)=>void;submit:()=>void;attach:()=>void;assistant:()=>void;recent?:FridRecent;children?:React.ReactNode}){
 return <section className="frid-home" aria-label="Рабочий стол">
 <div className="frid-home-main"><section className="frid-greeting"><PixelMini/><h1>Чем займёмся?</h1></section>
 <form className="frid-composer" onSubmit={e=>{e.preventDefault();if(query.trim())submit()}}><label htmlFor="frid-query" className="frid-sr-only">Поиск по материалам и модулям</label><textarea id="frid-query" placeholder="Найти конспект, предмет или инструмент…" value={query} onChange={e=>changeQuery(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();if(query.trim())submit()}}}/><div className="frid-composer-tools"><button type="button" aria-label="Добавить файл" title="Добавить файл" onClick={attach}><FridIcon name="attach"/></button><span className="frid-composer-spacer"/><button type="button" className="frid-open-agent" onClick={assistant}>Астрид</button><button type="submit" className="frid-send" aria-label="Искать" disabled={!query.trim()}><FridIcon name="up" size={20}/></button></div></form>
 
 </div>
 {recent&&<button className="frid-resume" onClick={recent.open}><div><small>Продолжить</small><b>{recent.title}</b>{recent.description&&<span>{recent.description}</span>}</div><span>Открыть →</span></button>}{children}
 </section>
}

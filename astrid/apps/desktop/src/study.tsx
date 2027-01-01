import React, {useEffect, useRef, useState} from 'react'
import {invoke} from '@tauri-apps/api/core'

async function rpc<T>(action:string, fields:Record<string,string>={}):Promise<T>{
  const response=await invoke<T & {error?:string,detail?:string}>('calendar',{request:{action,...fields}})
  if(!response) throw Error('Ядро не ответило')
  if(response.error) throw Error(response.detail||response.error)
  return response
}

function errorText(error:unknown){
  return error instanceof Error?error.message:String(error)
}

function makeId(prefix:string){
  try{
    if(typeof crypto!=='undefined'&&typeof crypto.randomUUID==='function') return prefix+'-'+crypto.randomUUID()
  }catch{/* older WebView2 */}
  return prefix+'-'+Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,10)
}

function formatDue(iso:string){
  const value=new Date(iso)
  if(Number.isNaN(value.getTime())) return iso
  return value.toLocaleString('ru-RU',{timeZone:'Europe/Moscow',day:'numeric',month:'long',hour:'2-digit',minute:'2-digit'})+' МСК'
}

function encodeFile(file:File):Promise<string>{
  if(file.size>262144) throw Error('Размер словаря превышает 256 КиБ.')
  return new Promise((resolve,reject)=>{
    const reader=new FileReader()
    reader.onerror=()=>reject(Error('Не удалось прочитать файл словаря.'))
    reader.onload=()=>resolve(String(reader.result).split(',')[1])
    reader.readAsDataURL(file)
  })
}

type Form={id:string,form:string,features_short:string,features_ru:string,gloss_ru:string,is_lemma:boolean,status:string}
type Lexeme={id:string,language:string,language_label:string,lemma:string,dictionary_form:string,part_of_speech?:string,gender?:string,pronunciation?:string,variants?:string[],source?:string,status:string,forms:Form[]}
type Context={id:string,snippet:string,source_label?:string,lesson_id?:string|null,lesson_date?:string|null,item_id?:string|null,block_id?:string|null}
type Entry={concept:{id:string,title:string,summary:string},sense:{id:string,gloss_ru:string,definition:string,status:string},lexemes:Lexeme[],contexts:Context[],matches:string[]}
type SearchResult={query:string,total:number,items:Entry[]}
type QueueCard={id:string,template_id:string,template_name:string,front:string,back:string,explanation:string,contexts:Context[],source_ref:string,direction:string,status:string,gloss_ru:string,concept_title:string,state:{due_at:string,last_review_at:string|null,reps:number,lapses:number,algorithm:string,algorithm_version:string,parameters_version:string,is_new:boolean}}
type QueueCounts={due:number,new_available:number,new_waiting:number,new_started_today:number,new_limit:number,total_today:number,debt:number}
type Queue={now:string,today:string,settings:{new_cards_per_day:number,updated_at:string|null,default:boolean},counts:QueueCounts,cards:QueueCard[]}
type StudyBlock={id:string,date:string,start:string,end:string,start_local:string,end_local:string,minutes:number,status:string}
type StudyPlan={date:string,blocks:StudyBlock[]}

const STATUS_LABEL:Record<string,string>={verified:'проверено',needs_review:'на проверку',unverified:'не подтверждено'}
const ERROR_OPTIONS=[['','Без отметки'],['meaning','Перевод'],['form','Форма'],['number','Число / падеж'],['context','Понимание в контексте']]

type Props={dictionaryRef?:React.Ref<()=>void>,reviewRef:React.Ref<()=>void>,disabled:boolean,jump:(date:string,lesson:string)=>void,onPlan:(date:string)=>void}

export function StudyCenter({disabled,jump,onPlan,reviewRef,dictionaryRef}:Props){
  const modal=useRef<HTMLDialogElement>(null)
  const importFile=useRef<HTMLInputElement>(null)
  const [tab,setTab]=useState<'dictionary'|'review'|'plan'>('dictionary')
  const [busy,setBusy]=useState(false)
  const inFlight=useRef(false)
  const [error,setError]=useState('')
  const [message,setMessage]=useState('')
  const [query,setQuery]=useState('')
  const [search,setSearch]=useState<SearchResult>()
  const [queue,setQueue]=useState<Queue>()
  const [limit,setLimit]=useState('10')
  const [revealed,setRevealed]=useState(false)
  const [reviewId,setReviewId]=useState('')
  const [shownAt,setShownAt]=useState(0)
  const [errorKind,setErrorKind]=useState('')
  const [lastReview,setLastReview]=useState('')
  const [planDate,setPlanDate]=useState('')
  const [planStart,setPlanStart]=useState('19:00')
  const [planMinutes,setPlanMinutes]=useState('15')
  const [plan,setPlan]=useState<StudyPlan>()

  const currentCard=queue?.cards[0]

  async function refreshQueue(){
    const next=await rpc<Queue>('review_queue')
    setQueue(next)
    setLimit(String(next.settings.new_cards_per_day))
    return next
  }

  async function refreshDictionary(q=query){
    const result=await rpc<SearchResult>('dictionary_search',{query:q})
    setSearch(result)
    return result
  }

  async function refreshPlan(d=planDate){
    if(!d)return
    const result=await rpc<StudyPlan>('study_plan',{date:d})
    setPlan(result)
  }

  async function run(fn:()=>Promise<void>){
    if(inFlight.current)return
    inFlight.current=true;setBusy(true);setError('')
    try{await fn()}
    catch(e){setError(errorText(e))}
    finally{inFlight.current=false;setBusy(false)}
  }

  useEffect(()=>{
    setRevealed(false);setErrorKind('');setShownAt(Date.now());setReviewId(makeId('rev'))
  },[currentCard?.id,tab])

  // Календарь открывает ту же очередь, что и вкладка повторения. Не создаём вторую сессию ответов.
  React.useImperativeHandle(reviewRef,()=>()=>{
    if(disabled||busy)return
    setTab('review')
    open()
  })

  React.useImperativeHandle(dictionaryRef,()=>()=>{setTab('dictionary');open()})
  function open(){
    if(disabled)return
    setError('');setMessage('')
    if(!modal.current?.open)modal.current?.showModal()
    void run(async()=>{
      const next=await refreshQueue()
      const d=planDate||next.today
      setPlanDate(d)
      await Promise.all([refreshDictionary(query),refreshPlan(d)])
    })
  }

  async function importDemo(){
    await run(async()=>{
      const result=await rpc<{counts:Record<string,number>,cards:{created:number,active:number,reactivated:number,marked:number},label:string}>('dictionary_import_demo')
      setMessage(`Демо-словарь загружен · карточек: ${result.cards.active}.`)
      await Promise.all([refreshDictionary(query),refreshQueue()])
    })
  }

  async function importJson(file?:File){
    if(!file)return
    await run(async()=>{
      const data=await encodeFile(file)
      const result=await rpc<{counts:Record<string,number>,cards:{created:number,active:number},label:string}>('dictionary_import',{data})
      setMessage(`Словарь «${result.label||file.name}» загружен · карточек: ${result.cards.active}.`)
      await Promise.all([refreshDictionary(query),refreshQueue()])
    })
  }

  async function submitSearch(event:React.FormEvent){
    event.preventDefault()
    await run(async()=>{await refreshDictionary(query)})
  }

  async function saveLimit(){
    await run(async()=>{
      const result=await rpc<{new_cards_per_day:number}>('study_settings',{new_per_day:limit})
      setMessage('Лимит новых карточек на день сохранён: '+result.new_cards_per_day+'.')
      await refreshQueue()
    })
  }

  // Не перехватываем ввод в полях и автоповтор клавиш: одно нажатие даёт одну оценку.
  function reviewKey(event:React.KeyboardEvent<HTMLDialogElement>){
    if(tab!=='review'||busy||!currentCard||event.repeat||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey)return
    if((event.target as HTMLElement).closest('input,textarea,select,[contenteditable=true]'))return
    if(!revealed&&event.key===' '&&!(event.target as HTMLElement).closest('button,summary')){
      event.preventDefault()
      setRevealed(true)
    }else if(revealed&&/^[1-4]$/.test(event.key)){
      event.preventDefault()
      void answer(Number(event.key))
    }
  }

  async function answer(rating:number){
    if(!currentCard||inFlight.current)return
    inFlight.current=true;setError('');setMessage('')
    setBusy(true)
    try{
      const result=await rpc<{duplicate:boolean,card:QueueCard}>('review_answer',{
        card:currentCard.id,review_id:reviewId,rating:String(rating),
        occurred_at:new Date().toISOString(),duration_ms:String(Math.max(0,Math.min(3600000,Date.now()-shownAt))),
        error_kind:errorKind,
      })
      setLastReview(reviewId)
      setMessage('Ответ сохранён. Следующее повторение: '+formatDue(result.card.state.due_at)+'.')
      await refreshQueue()
    }catch(e){setError(errorText(e))}
    finally{inFlight.current=false;setBusy(false)}
  }

  async function undoLast(){
    if(!lastReview||busy)return
    await run(async()=>{
      const result=await rpc<{duplicate:boolean,card:QueueCard}>('review_undo',{target:lastReview,undo_id:makeId('undo'),occurred_at:new Date().toISOString()})
      setLastReview('')
      setMessage(result.duplicate?'Ответ уже был отменён.':'Ответ отменён. Карточка вернулась в очередь, состояние пересчитано из журнала.')
      await refreshQueue()
    })
  }

  async function rebuild(){
    await run(async()=>{
      const result=await rpc<{cards:number,changed:number,effective_reviews:number,consistent:boolean}>('reviews_rebuild')
      setMessage(`Расписание пересчитано из журнала: карточек ${result.cards}, изменено состояний ${result.changed}, действующих ответов ${result.effective_reviews}.`)
      await refreshQueue()
    })
  }

  async function createBlock(event:React.FormEvent){
    event.preventDefault()
    await run(async()=>{
      const result=await rpc<StudyBlock>('study_block_create',{date:planDate,start:planStart,minutes:planMinutes})
      setMessage('Время зарезервировано.')
      await refreshPlan(planDate)
      onPlan(planDate)
    })
  }

  function openContext(context:Context){
    if(!context.lesson_id||!context.lesson_date)return
    modal.current?.close()
    jump(context.lesson_date,context.lesson_id)
  }

  function switchTab(next:'dictionary'|'review'|'plan'){
    if(busy)return
    setTab(next);setError('');setMessage('')
    if(next==='review')void run(async()=>{await refreshQueue()})
    if(next==='plan'&&planDate)void run(async()=>{await refreshPlan(planDate)})
    if(next==='dictionary')void run(async()=>{await refreshDictionary(query)})
  }

  return <>
    <button type="button" className="icon" title="Учебный центр: словарь и карточки" aria-label="Учебный центр: словарь и карточки" disabled={disabled} onClick={open}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M12 5c-3-2-6-2-9-1v15c3-1 6-1 9 1 3-2 6-2 9-1V4c-3-1-6-1-9 1v15"/></svg>
    </button>
    <dialog ref={modal} onKeyDown={reviewKey} className="reader wide study-dialog" aria-label="Учебный центр" aria-busy={busy} onCancel={e=>{if(busy)e.preventDefault()}}>
      <button type="button" className="close" aria-label="Закрыть" disabled={busy} onClick={()=>modal.current?.close()}>×</button>
      <small>Демо</small>
      <h2>Учебный центр</h2>
      <div className="study-tabs" role="group" aria-label="Разделы учебного центра">
        <button type="button" aria-pressed={tab==='dictionary'} onClick={()=>switchTab('dictionary')}>Словарь</button>
        <button type="button" aria-pressed={tab==='review'} onClick={()=>switchTab('review')}>Повторение{queue?' · '+queue.counts.total_today:''}</button>
        <button type="button" aria-pressed={tab==='plan'} onClick={()=>switchTab('plan')}>План</button>
      </div>
      {error&&<div role="alert">{error}</div>}
      {message&&<div role="status" aria-live="polite">{message}</div>}

      {tab==='dictionary'&&<section className="study-panel" aria-label="Словарь">
        <form className="study-search" onSubmit={e=>{void submitSearch(e)}}>
          <label htmlFor="dictionary-query">Термин, форма или значение
            <input id="dictionary-query" type="search" maxLength={100} value={query} disabled={busy}
              placeholder="dens, dentium, tooth, teeth, зуб" onChange={e=>setQuery(e.target.value)}/>
          </label>
          <button type="submit" className="primary" disabled={busy}>Найти</button>
          <details className="study-more">
            <summary aria-label="Ещё" title="Ещё">…</summary>
            <div className="study-more-panel">
              <button type="button" disabled={busy} onClick={()=>void importDemo()}>Загрузить демо-словарь</button>
              <input ref={importFile} type="file" hidden accept=".json,application/json" onChange={e=>{
                const file=e.target.files?.[0];e.target.value='';void importJson(file)
              }}/>
              <button type="button" disabled={busy} onClick={()=>importFile.current?.click()}>Импорт JSON</button>
              <p>Один смысл — все леммы и отдельные формы. Импорт: UTF-8 JSON до 256 КиБ.</p>
            </div>
          </details>
        </form>
        {search&&search.total>1&&<p role="status">Смыслов: {search.total}{search.total>50?' (первые 50)':''}</p>}
        {search?.items.map(entry=>{
          const sources=Array.from(new Set(entry.lexemes.map(lexeme=>lexeme.source||'').filter(Boolean)))
          return <article className="study-entry" key={entry.sense.id}>
          <div className="study-entry-head">
            <div><small>{entry.concept.title}</small><h3>{entry.sense.gloss_ru}</h3></div>
            <span className="study-status">{STATUS_LABEL[entry.sense.status]||entry.sense.status}</span>
          </div>
          {entry.matches.length>0&&<p className="study-match">Совпадение: {entry.matches.join(' · ')}</p>}
          {(entry.sense.definition||entry.concept.summary||sources.length>0)&&<details className="info study-details">
            <summary>Описание и источник</summary>
            {entry.sense.definition&&<p>{entry.sense.definition}</p>}
            {entry.concept.summary&&entry.concept.summary!==entry.sense.definition&&<p>{entry.concept.summary}</p>}
            {sources.length>0&&<small className="study-source">Источник: {sources.join(' · ')}</small>}
          </details>}
          <div className="lexeme-list">
            {entry.lexemes.map(lexeme=><section className="lexeme" key={lexeme.id}>
              <div className="lexeme-head">
                <span className="tag">{lexeme.language_label}</span>
                <b>{lexeme.dictionary_form}</b>
                <small>{[lexeme.part_of_speech,lexeme.gender?'род '+lexeme.gender:'',lexeme.pronunciation].filter(Boolean).join(' · ')}</small>
              </div>
              <ul className="form-list" aria-label={'Формы: '+lexeme.lemma}>
                {lexeme.forms.map(form=><li key={form.id} className={form.is_lemma?'form-lemma':undefined}>
                  <b>{form.form}</b>
                  <small>{form.features_short||form.features_ru}{form.gloss_ru?' · '+form.gloss_ru:''}{form.is_lemma?' · словарная форма':''}</small>
                </li>)}
              </ul>
            </section>)}
          </div>
          {entry.contexts.map(context=><div className="study-context" key={context.id}>
            <small>Контекст{context.source_label?' · '+context.source_label:''}</small>
            <blockquote>{context.snippet}</blockquote>
            {context.lesson_id&&context.lesson_date&&<button type="button" disabled={busy} onClick={()=>openContext(context)}>Открыть занятие</button>}
          </div>)}
        </article>})}
        {search&&search.total===0&&<div className="study-empty">
          <p>{query.trim()?'Совпадений нет.':'Словарь пока пуст.'}</p>
          {query.trim()?<button type="button" disabled={busy} onClick={()=>{setQuery('');void run(async()=>{await refreshDictionary('')})}}>Показать всё</button>
            :<button type="button" disabled={busy} onClick={()=>void importDemo()}>Загрузить демо-словарь</button>}
        </div>}
      </section>}

      {tab==='review'&&<section className="study-panel" aria-label="Повторение карточек">
        {queue?<>
          <div className="study-stats">
            <div><small>К повторению</small><b>{queue.counts.due}</b></div>
            <div><small>Новые сегодня</small><b>{queue.counts.new_started_today} / {queue.counts.new_limit}</b></div>
            <div><small>Долг</small><b>{queue.counts.debt}</b></div>
          </div>
          {lastReview&&<div className="study-last"><span>Последний ответ сохранён.</span>
            <button type="button" disabled={busy} onClick={()=>void undoLast()}>Отменить ответ</button></div>}
          <details className="info study-details">
            <summary>Настройки и журнал</summary>
            <div className="study-settings">
              <label htmlFor="study-limit">Новых в день · 0–500
                <input id="study-limit" type="number" min={0} max={500} step={1} value={limit} disabled={busy} onChange={e=>setLimit(e.target.value)}/>
              </label>
              <button type="button" disabled={busy} onClick={()=>void saveLimit()}>Сохранить</button>
              <button type="button" disabled={busy} onClick={()=>void rebuild()}>Пересчитать расписание</button>
            </div>
          </details>
          {currentCard?<article className="study-card">
            <div className="study-card-head">
              <small>{currentCard.template_name}</small>
              <span className="tag">{currentCard.state.is_new?'новая':'повторение'}</span>
            </div>
            <p className="study-front">{currentCard.front}</p>
            {!revealed?<div className="study-reveal">
              
              <button type="button" className="primary" disabled={busy} onClick={()=>setRevealed(true)}>Показать ответ</button>
            </div>:<div className="study-answer">
              <div className="study-back"><small>Эталон</small><p>{currentCard.back}</p></div>
              <div className="rating-row" role="group" aria-label="Оценка ответа">
                <button type="button" disabled={busy} aria-keyshortcuts="1" onClick={()=>void answer(1)} title="Не вспомнил — карточка вернётся скоро"><kbd>1</kbd> Снова</button>
                <button type="button" disabled={busy} aria-keyshortcuts="2" onClick={()=>void answer(2)} title="Вспомнил с трудом"><kbd>2</kbd> Трудно</button>
                <button type="button" className="primary" disabled={busy} aria-keyshortcuts="3" onClick={()=>void answer(3)} title="Вспомнил своевременно"><kbd>3</kbd> Хорошо</button>
                <button type="button" disabled={busy} aria-keyshortcuts="4" onClick={()=>void answer(4)} title="Вспомнил легко"><kbd>4</kbd> Легко</button>
              </div>
              <details className="info study-details">
                <summary>Разбор и основание</summary>
                {currentCard.explanation&&<p>{currentCard.explanation}</p>}
                {currentCard.contexts.map(context=><blockquote className="study-card-context" key={context.id}>{context.snippet}{context.source_label?' · '+context.source_label:''}</blockquote>)}
                {currentCard.source_ref&&<small className="study-source">Основание: {currentCard.source_ref}</small>}
                <label htmlFor="study-error-kind">Что было ошибкой · необязательно
                  <select id="study-error-kind" value={errorKind} disabled={busy} onChange={e=>setErrorKind(e.target.value)}>
                    {ERROR_OPTIONS.map(([value,label])=><option key={value} value={value}>{label}</option>)}
                  </select>
                </label>
                <small className="study-source">FSRS {currentCard.state.algorithm_version} · {currentCard.state.parameters_version} · повторов: {currentCard.state.reps} · срывов: {currentCard.state.lapses}</small>
              </details>
            </div>}
          </article>:<div className="study-empty">
            <p>Карточек на сейчас нет.</p>
            <p className="study-hint">Загрузите словарь или зарезервируйте время в плане.</p>
          </div>}
          {queue.counts.new_waiting>0&&<p className="study-hint">Сверх дневного лимита: {queue.counts.new_waiting}.</p>}
        </>:<p className="empty small-empty">Загрузка…</p>}
      </section>}

      {tab==='plan'&&<section className="study-panel" aria-label="План повторения">
        <p className="study-hint">Короткий блок появится в дневном календаре.</p>
        <form className="study-plan-form" onSubmit={e=>{void createBlock(e)}}>
          <label htmlFor="plan-date">Дата
            <input id="plan-date" type="date" min="0001-01-01" max="9999-12-31" value={planDate} disabled={busy}
              onChange={e=>{const value=e.target.value;setPlanDate(value);if(value)void run(async()=>{await refreshPlan(value)})}}/>
          </label>
          <label htmlFor="plan-start">Начало · Москва
            <input id="plan-start" type="time" value={planStart} disabled={busy} onChange={e=>setPlanStart(e.target.value)}/>
          </label>
          <label htmlFor="plan-minutes">Минут
            <select id="plan-minutes" value={planMinutes} disabled={busy} onChange={e=>setPlanMinutes(e.target.value)}>
              {[10,15,20,25,30,45,60].map(value=><option key={value} value={value}>{value}</option>)}
            </select>
          </label>
          <div className="study-plan-actions">
            <button type="submit" className="primary" disabled={busy||!planDate}>Зарезервировать время</button>
          </div>
        </form>
        {plan&&plan.date===planDate&&<div className="plan-list">
          <small>Блоки на {planDate.split('-').reverse().join('.')}</small>
          {plan.blocks.length===0?<p className="study-hint">На этот день блоки повторения не зарезервированы.</p>:
            plan.blocks.map(block=><div className="study-block-row" key={block.id}><time>{block.start}–{block.end}</time><b>Повторение</b><span>{block.minutes} мин</span></div>)}
        </div>}
      </section>}
    </dialog>
  </>
}

import React, {useEffect, useRef, useState} from 'react'
import {invoke} from '@tauri-apps/api/core'
import {NotePaper, emptyWrapper, starterFromText, type NoteWrapper} from './notes'
import {NoteEditor} from './editor'
import {noteDraftKey} from './note-draft'

async function request<T>(action:string, fields:Record<string,string>):Promise<T>{
  const response=await invoke<T & {error?:string}>('calendar',{request:{action,...fields}})
  if(response.error) throw Error(response.error)
  return response
}

function errorText(error:unknown){
  return error instanceof Error?error.message:String(error)
}

function encode(file:File):Promise<string>{
  if(file.size>262144) throw Error('Размер файла превышает 256 КиБ.')
  return new Promise((resolve,reject)=>{
    const reader=new FileReader()
    reader.onerror=()=>reject(Error('Не удалось прочитать файл.'))
    reader.onload=()=>resolve(String(reader.result).split(',')[1])
    reader.readAsDataURL(file)
  })
}

type Format='text'|'rich'|'html'
type Item={id:string,name:string,title?:string,revision:number,kind:'note'|'source',format:Format,hash:string,source:string|null,created:string,size:number}
type Listing={items:Item[],duplicate?:boolean,item?:string}
type Content=Item & {text:string, doc?:string, html?:string}
type ImportReport={
  summary:string[], removedScripts:number, removedStyles:number, droppedHandlers:number,
  droppedAttributes:number, embeddedContent:number, imagesNotLoaded:number,
  externalImages:{src:string,alt:string}[], unknownBlocks:{tag:string,text:string,embedded:boolean}[],
  linksToText:number, tablesToText:number, tablesDropped:number, horizontalRulesDropped:number,
  downgradedHeadings:number,
}
type HtmlPreview={report:ImportReport,doc:string,html:string,title:string}
type ImportState={name:string,data:string,base:string,result:HtmlPreview}

function formatLabel(item:{kind:string,format?:string}){
  if(item.kind==='source') return item.format==='html'?'Оригинал HTML':'Оригинал'
  return item.format==='rich'?'Конспект':'Заметка'
}

export function Materials({lesson,profile='demo'}:{lesson:string,profile?:string}){
  const [items,setItems]=useState<Item[]>([])
  const [message,setMessage]=useState('')
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [mode,setMode]=useState<'view'|'edit'>('view')
  const [opened,setOpened]=useState<Content>()
  const [editing,setEditing]=useState<NoteWrapper>()
  const [base,setBase]=useState('')
  const [draftOrigin,setDraftOrigin]=useState('new')
  const [initialSource,setInitialSource]=useState('')
  const [importState,setImportState]=useState<ImportState>()
  const [importError,setImportError]=useState('')
  const file=useRef<HTMLInputElement>(null)
  const modal=useRef<HTMLDialogElement>(null)
  const importModal=useRef<HTMLDialogElement>(null)
  const latest=items.find(i=>i.kind==='note')
  const sources=items.filter(i=>i.kind==='source').map(i=>({id:i.id,name:i.name,revision:i.revision,format:i.format}))

  async function run(fn:()=>Promise<void>){
    if(busy)return
    setBusy(true);setMessage('');setError('')
    try{await fn()}catch(e){setError(errorText(e))}
    finally{setBusy(false)}
  }

  useEffect(()=>{void run(async()=>setItems((await request<Listing>('materials',{lesson})).items))},[lesson])

  function closeReader(){
    setMode('view');setEditing(undefined);setError('')
  }

  async function previewHtml(name:string, data:string){
    await run(async()=>{
      const result=await request<HtmlPreview>('html_preview',{lesson,name,data})
      if(modal.current?.open)modal.current.close()
      setImportError('')
      setImportState({name,data,base:latest?.id||'',result})
      if(!importModal.current?.open)importModal.current?.showModal()
    })
  }

  async function attach(f?:File){
    if(!f)return
    const lower=f.name.toLowerCase()
    if(lower.endsWith('.html')||lower.endsWith('.htm')){
      await run(async()=>{
        const data=await encode(f)
        const result=await request<HtmlPreview>('html_preview',{lesson,name:f.name,data})
        if(modal.current?.open)modal.current.close()
        setImportError('')
        setImportState({name:f.name,data,base:latest?.id||'',result})
        if(!importModal.current?.open)importModal.current?.showModal()
      })
      return
    }
    if(!lower.endsWith('.txt')&&!lower.endsWith('.md')){
      setError('Выберите текстовый файл .txt, .md или .html.')
      return
    }
    await run(async()=>{
      const result=await request<Listing>('attach',{lesson,name:f.name,data:await encode(f)})
      setItems(result.items)
      setMessage(result.duplicate?'Этот файл уже прикреплён.':'Оригинал сохранён.')
    })
  }

  async function confirmImport(){
    if(!importState||busy)return
    setBusy(true);setImportError('');setMessage('');setError('')
    try{
      const result=await request<Listing & {report:ImportReport,source:string,sourceDuplicate:boolean,title:string}>(
        'html_import',{lesson,name:importState.name,data:importState.data,base:importState.base})
      setItems(result.items)
      importModal.current?.close()
      setImportState(undefined)
      setMessage(result.duplicate
        ?'Этот HTML уже импортирован. Редакции не изменились.'
        :'HTML импортирован. Оригинал сохранён без изменений, создана новая редакция конспекта.')
    }catch(e){setImportError(errorText(e))}
    finally{setBusy(false)}
  }

  function cancelImport(){
    if(busy)return
    importModal.current?.close()
    setImportState(undefined);setImportError('')
    setMessage('Импорт отменён. Файл не сохранён.')
  }

  function show(item:string){
    void run(async()=>{
      const data=await request<Content>('read_text',{lesson,item})
      setOpened({...data,id:item})
      setMode('view');setEditing(undefined)
      if(!modal.current?.open)modal.current?.showModal()
    })
  }

  function edit(content?:Content){
    let wrapper:NoteWrapper
    if(content?.format==='rich'&&content.doc){
      const parsed=JSON.parse(content.doc) as NoteWrapper
      wrapper={...emptyWrapper(parsed.title||'Конспект'),...parsed,
        evidence:parsed.evidence||[],locked_blocks:parsed.locked_blocks||[]}
    }else{
      wrapper=starterFromText(content?.text||'',
        content?.kind==='note'?(content.title||'Конспект'):'Конспект',content?.kind==='source')
    }
    setEditing(wrapper)
    setBase(latest?.id||'');setDraftOrigin(content?.id||'new')
    setInitialSource(content?.kind==='source'?content.id:content?.source||'')
    setMode('edit');setError('');setMessage('')
    if(!modal.current?.open)modal.current?.showModal()
    requestAnimationFrame(()=>document.getElementById('note-title')?.focus())
  }

  async function saveDoc(wrapper:NoteWrapper, source:string){
    let saved=false;await run(async()=>{
      const result=await request<Listing>('save_doc',{lesson,base,source,doc:JSON.stringify(wrapper)})
      setItems(result.items)
      setMessage(result.duplicate?'Изменений нет.':'Редакция конспекта сохранена.');saved=true
      setMode('view');setEditing(undefined)
      modal.current?.close()
    });return saved
  }

  function exportText(item:string){
    void run(async()=>{
      const result=await request<{path:string}>('export_text',{lesson,item})
      setMessage('Сохранено · '+result.path)
    })
  }

  function copyLessonContext() {
    void run(async()=>{
      const context=await request<{
        lesson:{subject:string;room:string;start:string;end:string}
        references:{name:string;revision:number}[]
        hasMore:boolean
      }>('lesson_context',{lesson})
      const {subject,room,start,end}=context.lesson
      const lines=[
        'Помоги подготовиться к занятию.',
        subject,
        [start.replace('T',' '),end.replace('T',' '),room].filter(Boolean).join(' · '),
        ...context.references.map(item=>`• ${item.name}, редакция ${item.revision}`),
      ]
      if(context.hasMore)lines.push('Показаны первые 50 записей.')
      lines.push('Попроси приложить нужные материалы, если они ещё не доступны в чате.')
      await navigator.clipboard.writeText(lines.join('\n'))
      setMessage('Контекст скопирован. Вставьте его в чат ASTRID.')
    })
  }

  return <div className="materials">
    <div className="tools"><strong>Материалы и конспект</strong><button type="button" disabled={busy} onClick={copyLessonContext}>Копировать контекст для чата</button>
    <button type="button" disabled={busy} onClick={()=>latest?show(latest.id):edit()}>{latest?'Открыть конспект':'Создать конспект'}</button></div>
    <input ref={file} type="file" hidden accept=".txt,.md,.html,.htm" onChange={e=>{void attach(e.target.files?.[0]);e.target.value=''}}/>
    <button type="button" className="drop" disabled={busy} onClick={()=>file.current?.click()}
      onDragOver={e=>e.preventDefault()} onDrop={e=>{
        e.preventDefault()
        if(e.dataTransfer.files.length!==1)setMessage('Добавьте по одному файлу.')
        else void attach(e.dataTransfer.files[0])
      }}>Перетащите файл сюда или выберите <small>TXT, MD, HTML · UTF-8 · до 256 КиБ</small></button>
    {items.map(i=><button type="button" key={i.id} disabled={busy} className="item" onClick={()=>show(i.id)}
      title={new Date(i.created).toLocaleString('ru-RU',{timeZone:'Europe/Moscow'})+' МСК'}>
      <b>{i.title||i.name}</b> <small>{formatLabel(i)} · ред. {i.revision} · {new Date(i.created).toLocaleDateString('ru-RU',{timeZone:'Europe/Moscow'})}</small>
    </button>)}
    {error&&<div role="alert" className="panel-error">{error}</div>}
    <div role="status">{message}</div>
    <details className="info materials-help"><summary>Версии и импорт</summary>
      <p>Оригиналы и прошлые редакции сохраняются. HTML переносится только после отчёта о потерях и подтверждения.</p>
    </details>
    <dialog className={mode==='edit'?'reader editor-dialog':'reader'} ref={modal} aria-label="Материал занятия" onCancel={e=>{if(busy)e.preventDefault()}}>
      <button type="button" className="close" aria-label="Закрыть" disabled={busy} onClick={()=>{closeReader();modal.current?.close()}}>×</button>
      {mode==='edit'&&editing?<>
        <small>Конспект / локальный редактор</small><h2>Редактор конспекта</h2>
        <NoteEditor key={editing.doc.content.map(b=>b.attrs?.blockId).join('|')+':'+base} initial={editing}
          base={base} draftKey={noteDraftKey(profile,lesson)} draftOrigin={draftOrigin} sources={sources} initialSource={initialSource} busy={busy}
          onSave={saveDoc}
          onCancel={()=>{if(busy)return;if(opened){setMode('view');setEditing(undefined);setError('')}else{modal.current?.close();closeReader()}}}/>
      </>:opened&&<>
        <small>{formatLabel(opened)} / Редакция {opened.revision}</small>
        <h2>{opened.kind==='note'&&opened.format==='rich'?(opened.title||opened.name):opened.name}</h2>
        {opened.format==='rich'&&opened.html
          ?<NotePaper html={opened.html}/>
          :<pre className={opened.format==='html'?'source-html':undefined}>{opened.text}</pre>}
        <details className="info"><summary>Контрольная сумма</summary><small>SHA-256 · {opened.hash}</small></details>
        <div className="tools">
          {opened.kind==='source'&&opened.format!=='html'&&
            <button type="button" className="primary" disabled={busy} onClick={()=>edit(opened)}>Собрать конспект</button>}
          {opened.kind==='note'&&
            <button type="button" className="primary" disabled={busy} onClick={()=>edit(opened)}>Редактировать копию</button>}
          {opened.kind==='source'&&opened.format==='html'&&
            <button type="button" className="primary" disabled={busy} onClick={()=>{closeReader();modal.current?.close();file.current?.click()}}>Импортировать HTML…</button>}
          {opened.source&&<button type="button" disabled={busy} onClick={()=>show(opened.source!)}>Открыть основание</button>}
          <button type="button" disabled={busy} onClick={()=>exportText(opened.id)}>Сохранить HTML</button>
        </div></>}
      {error&&<div role="alert">{error}</div>}
      <div role="status" aria-live="polite">{message}</div>
    </dialog>
    <dialog className="reader wide" ref={importModal} aria-label="Импорт HTML" onCancel={e=>{if(busy)e.preventDefault();else{setImportState(undefined);setImportError('')}}}>
      <button type="button" className="close" aria-label="Закрыть" disabled={busy} onClick={cancelImport}>×</button>
      {importState&&<>
        <small>Библиотека / Импорт HTML · Демо</small>
        <h2>{importState.result.title}</h2>
        <p className="import-note">Файл <b>{importState.name}</b>. Оригинал сохраняется без изменений. Будет создана новая редакция конспекта{latest?' поверх текущей — прежняя редакция останется в истории':''}. Скрипты не выполняются, внешние картинки не загружаются.</p>
        <section className="import-report" aria-label="Отчёт о потерях">
          <strong>Что изменилось при переносе</strong>
          <ul>{importState.result.report.summary.map(line=><li key={line}>{line}</li>)}</ul>
          {importState.result.report.externalImages.length>0&&<details open>
            <summary>Внешние изображения · {importState.result.report.externalImages.length}</summary>
            <ul>{importState.result.report.externalImages.map((img,index)=><li key={index}><code>{img.src}</code>{img.alt?' · '+img.alt:''}</li>)}</ul>
          </details>}
          {importState.result.report.unknownBlocks.length>0&&<details>
            <summary>Неизвестные и встроенные элементы · {importState.result.report.unknownBlocks.length}</summary>
            <ul>{importState.result.report.unknownBlocks.map((block,index)=><li key={index}><code>&lt;{block.tag}&gt;</code>{block.embedded?' · встроенный объект':''}{block.text?' · '+block.text:''}</li>)}</ul>
          </details>}
        </section>
        <div className="import-preview">
          <small>Так конспект будет выглядеть в приложении и автономном HTML</small>
          <NotePaper html={importState.result.html}/>
        </div>
        {importError&&<div role="alert">{importError}</div>}
        <div className="tools note-savebar">
          <button type="button" className="primary" disabled={busy} onClick={()=>void confirmImport()}>Импортировать как конспект</button>
          <button type="button" disabled={busy} onClick={cancelImport}>Отмена</button>
        </div>
      </>}
    </dialog>
  </div>
}

type Change={key:string,kind:'added'|'changed'|'moved'|'missing',before:string[]|null,after:string[]|null,warning?:string}
type Plan={changes:Change[],token:string,unchanged:number,total:number}
const labels={added:'Новая пара',changed:'Изменение',moved:'Перенос',missing:'Нет в файле · сохранится'}
function line([group,title,room,start,end]:string[]){
  return [title,group,start.slice(0,10).split('-').reverse().join('.'),start.slice(11,16)+'–'+end.slice(11,16),room].join(' · ')
}
export function CsvImport({disabled,onDone}:{disabled:boolean,onDone:(date:string,count:number)=>void}){
  const modal=useRef<HTMLDialogElement>(null)
  const [plan,setPlan]=useState<Plan>()
  const [fields,setFields]=useState<Record<string,string>>({})
  const [keys,setKeys]=useState<string[]>([])
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  async function preview(form:HTMLFormElement){
    setBusy(true);setError('')
    try{
      const data=new FormData(form)
      const input={feed:String(data.get('feed')),group:String(data.get('group')),encoding:String(data.get('encoding')),data:await encode(data.get('file') as File)}
      const result=await request<Plan>('csv_preview',input)
      setFields(input);setPlan(result)
      setKeys(result.changes.filter(c=>c.after&&!c.warning).map(c=>c.key))
    }catch(e){setError(String(e))}
    finally{setBusy(false)}
  }
  async function commit(){
    if(!plan)return
    setBusy(true);setError('')
    try{
      const result=await request<{date:string}>('csv_apply',{...fields,token:plan.token,keys:JSON.stringify(keys)})
      modal.current?.close()
      onDone(result.date,keys.length)
    }catch(e){setError(String(e))}
    finally{setBusy(false)}
  }
  return <>
    <button type="button" disabled={disabled} onClick={()=>{setPlan(undefined);setError('');modal.current?.showModal()}}>Импорт CSV</button>
    <dialog ref={modal} className="reader" aria-label="Импорт CSV" onCancel={e=>{if(busy)e.preventDefault()}}>
      <button type="button" disabled={busy} className="close" aria-label="Закрыть" onClick={()=>modal.current?.close()}>×</button>
      <small>Календарь / Демо</small><h2>Импорт CSV</h2>
      <form hidden={!!plan} onSubmit={e=>{e.preventDefault();void preview(e.currentTarget)}}>
        <label>Источник<input required name="feed" maxLength={80} defaultValue="Расписание"/></label>
        <p>Для обновлений сохраняйте одно название источника и те же идентификаторы занятий.</p>
        <label>Группа<input required name="group" maxLength={100} defaultValue="DEMO-06"/></label>
        <label>Кодировка<select name="encoding"><option value="utf-8-sig">UTF-8</option><option value="cp1251">Windows-1251</option></select></label>
        <label>Файл до 256 КиБ · не более 500 строк<input type="file" name="file" required accept=".csv"/></label>
        <details className="info"><summary>Формат CSV</summary><pre>source_id,group,subject_id,start_local,end_local,tz,room</pre></details>
        <button className="primary" disabled={busy}>Сверить расписание</button>
      </form>
      {plan&&<>
        <p>{fields.feed} / {fields.group} · В файле {plan.total} · Без изменений {plan.unchanged}</p>
        {!plan.total&&<p>Пустой снимок. Все занятия сохранены.</p>}
        {plan.changes.map(c=><label className="change" key={c.key}>
          {c.after&&<input type="checkbox" disabled={busy} checked={keys.includes(c.key)} onChange={e=>setKeys(e.target.checked?[...keys,c.key]:keys.filter(k=>k!==c.key))}/>}
          <b>{labels[c.kind]} · {c.key}</b>
          {c.before&&<div>{line(c.before)}</div>}
          {c.after&&<div>{line(c.after)}</div>}
          {c.warning&&<strong>{c.warning}</strong>}
        </label>)}
        <div className="tools"><button type="button" disabled={busy} onClick={()=>{setPlan(undefined);setError('')}}>Назад</button>
        <button type="button" disabled={busy||!keys.length} className="primary" onClick={commit}>Применить · {keys.length}</button></div>
      </>}
      <div role="alert">{error}</div>
    </dialog>
  </>
}

type Hit={lesson:string,date:string,title:string,note_title?:string,item:string,name:string,revision:number,snippet:string}
export function FindMaterials({disabled,jump}:{disabled:boolean,jump:(date:string,lesson:string)=>void}){
  const modal=useRef<HTMLDialogElement>(null)
  const [results,setResults]=useState<Hit[]>()
  const [listing,setListing]=useState(true)
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const input=useRef<HTMLInputElement>(null)
  async function find(value?:string){
    const query=value!==undefined?value:(input.current?.value||'')
    setBusy(true);setError('');setResults(undefined)
    try{
      const data=await request<{hits:Hit[]}>('search',{query})
      setListing(!query.trim());setResults(data.hits)
    }catch(e){setError(String(e))}
    finally{setBusy(false)}
  }
  function open(){
    if(modal.current?.open)return
    modal.current?.showModal()
    if(input.current)input.current.value=''
    void find('')
    requestAnimationFrame(()=>input.current?.focus())
  }
  return <>
    <button type="button" className="icon" title="Конспекты и поиск" aria-label="Конспекты и поиск" disabled={disabled} onClick={open}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><circle cx="10" cy="10" r="6.8"/><path d="M15 15l6 6"/></svg></button>
    <dialog ref={modal} className="reader" aria-label="Конспекты и материалы">
      <button type="button" className="close" aria-label="Закрыть" onClick={()=>modal.current?.close()}>×</button>
      <small>Библиотека / Демо</small><h2>Конспекты и материалы</h2>
      <form onSubmit={e=>{e.preventDefault();void find()}}>
        <label>Название или фрагмент
          <input ref={input} type="search" maxLength={200} disabled={busy} placeholder="Например, dentium" onChange={()=>setResults(undefined)}/>
        </label>
        <button className="primary" disabled={busy}>Найти</button>
      </form>
      <div role="alert">{error}</div>
      {results&&<p role="status">{results.length?(listing?'Материалов: ':'Найдено редакций · ')+results.length+(results.length===50?' (первые 50)':''):listing?'Материалов пока нет.':'Совпадений нет.'}</p>}
      {results?.map(h=><button className="item" key={h.item} onClick={()=>{modal.current?.close();jump(h.date,h.lesson)}}>
        <b>{h.note_title||h.name} · ред. {h.revision}</b>
        <small>{h.title} / {h.date.split('-').reverse().join('.')}</small>
        <span>{h.snippet}</span>
      </button>)}
    </dialog>
  </>
}

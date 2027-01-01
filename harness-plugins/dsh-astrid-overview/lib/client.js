window.__ModuleLoader__.load({id:'dsh-astrid-overview',factory(require){
 const React=require('react'),doc=document,id='overview',bot="<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"260\" height=\"220\" viewBox=\"0 0 260 220\"><defs><linearGradient id=\"body-happy\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\"><stop stop-color=\"#fff\"/><stop offset=\".62\" stop-color=\"#F2F2F4\"/><stop offset=\"1\" stop-color=\"#C8C8CD\"/></linearGradient><radialGradient id=\"shadow-happy\"><stop stop-color=\"#111113\" stop-opacity=\".22\"/><stop offset=\"1\" stop-opacity=\"0\"/></radialGradient><linearGradient id=\"screen-happy\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\"><stop stop-color=\"#29292D\"/><stop offset=\"1\" stop-color=\"#0B0B0D\"/></linearGradient></defs>\n<ellipse cx=\"130\" cy=\"185\" rx=\"86\" ry=\"15\" fill=\"url(#shadow-happy)\"/><rect x=\"57\" y=\"40\" width=\"151\" height=\"124\" rx=\"39\" fill=\"#ADB0B5\" stroke=\"#999BA1\"/><rect x=\"47\" y=\"36\" width=\"151\" height=\"124\" rx=\"39\" fill=\"url(#body-happy)\" stroke=\"#D4D4D8\"/><rect x=\"61\" y=\"49\" width=\"124\" height=\"91\" rx=\"27\" fill=\"url(#screen-happy)\" stroke=\"#57575D\"/><path d=\"M74 59q9-8 23-8h57\" stroke=\"#fff\" opacity=\".18\" fill=\"none\" stroke-width=\"2\"/><rect x=\"97\" y=\"79\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"91\" y=\"85\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"103\" y=\"85\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"154\" y=\"79\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"148\" y=\"85\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"160\" y=\"85\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><g fill=\"#8C8C92\"><circle cx=\"106\" cy=\"149\" r=\"1.6\"/><circle cx=\"113\" cy=\"149\" r=\"1.6\"/><circle cx=\"120\" cy=\"149\" r=\"1.6\"/><circle cx=\"127\" cy=\"149\" r=\"1.6\"/><circle cx=\"134\" cy=\"149\" r=\"1.6\"/><circle cx=\"141\" cy=\"149\" r=\"1.6\"/><circle cx=\"148\" cy=\"149\" r=\"1.6\"/></g><rect x=\"199\" y=\"79\" width=\"5\" height=\"20\" rx=\"2.5\" fill=\"#777981\"/><rect x=\"199\" y=\"105\" width=\"5\" height=\"9\" rx=\"2.5\" fill=\"#E93636\"/><circle cx=\"176\" cy=\"146\" r=\"2\" fill=\"#777981\"/></svg>"
 const icons=['M2 19V5h7l3 3h10v5M16 20a4 4 0 1 1 0-8 4 4 0 1 1 0 8m3-1 4 4','M2 12h20M12 2a10 10 0 1 0 .01 0M12 2q-9 10 0 20 9-10 0-20','M5 3h11l3 3v15H5zM8 10h8M8 14h6','M12 5Q5 0 5 8Q0 12 5 16Q6 23 12 19Q18 23 19 16Q24 12 19 8Q19 0 12 5V19']
 const modes=[["Учёба",[["Разобрать лекцию","Разбери приложенную лекцию. Дай краткий конспект, термины и 5 вопросов для самопроверки. Для каждого раздела укажи файл и страницу, если она доступна. Не выдумывай источники. Материал: "],["Подготовить билет","Составь ответ на экзаменационный билет по моим материалам. Сначала дай план, затем полный ответ, минутную версию и вопросы преподавателя. Отметь пробелы в источниках. Билет: "],["Сделать карточки","Составь 12 карточек для повторения по моим источникам. На каждой — один вопрос, короткий ответ и ссылка на фрагмент. Проверь дубли. Тема: "],["Собрать словарь","Сделай таблицу терминов на русском, латыни и английском. Для латинских существительных добавь род и родительный падеж, где это уместно. Пометь спорные варианты. Тема: "]]],["Проекты",[["Найти материалы","Найди в рабочей папке материалы по теме. Сгруппируй по содержанию и датам, отметь возможные дубли, ничего не удаляй. Тема: "],["Сверить источники","Сопоставь мои материалы с первичными источниками в браузере. Для каждого расхождения приведи ссылку, дату и краткое объяснение. Вопрос: "],["Подготовить документ","Собери черновик документа с заголовками, выводами и источниками. Сохрани отдельной копией, не изменяя исходники. Задание: "],["Нарисовать схему","Сделай статическую учебную схему с русскими подписями. Сохрани редактируемый проект и SVG без внешних ссылок. Проверь пересечения. Тема: "]]],["План",[["Разобрать заметки","Собери из выбранных заметок задачи, сроки и нерешённые вопросы. Не добавляй выдуманные даты. Покажи план перед записью. Заметки: "],["План повторения","Составь план повторения до экзамена с учётом времени на занятия, самопроверки и отдыха. Пока не добавляй события в календарь. Предмет и дата: "],["Проверить работу","Сверь мою работу с требованиями. Составь таблицу ошибок, предложи правки и покажи разницу до изменения исходника. Файл: "],["Итоги дня","Подведи итоги по указанным материалам за день. Отдели выполненное от незавершённого, выдели три приоритета на завтра. Источники: "]]]]
 const widgetUpdates=new Map()
 function createWidgets(home,ctx){
  const settingsKey='astrid.companion.widgets.v1'
  const definitions=[
   ['today','Сегодня','◷',null],
   ['workspace','Workspace','▱',/^Workspace$/],
   ['tasks','Задачи дня','☷',/^Органайзер$/],
   ['notes','Заметки','▤',/^Memory OS$/],['memory','Memory OS','◎',/^Memory OS$/],
   ['study','Учёба','◇',/^(Учёба|StudyHub)$/],
   ['automation','Автоматизация','↗',/^Задачи автоматизации$/],
  ]
  const defaults=definitions.map(([id],index)=>({id,visible:index<4}))
  let preferences=defaults
  try{
   const saved=JSON.parse(localStorage.getItem(settingsKey)||'null')
   if(Array.isArray(saved)){
    const map=new Map(defaults.map(item=>[item.id,item]))
    for(const entry of saved){
     if(!entry||!map.has(entry.id)||typeof entry.visible!=='boolean')continue
     map.delete(entry.id)
    }
    const ids=new Set()
    preferences=saved.filter(e=>e&&defaults.some(d=>d.id===e.id)&&typeof e.visible==='boolean'&&!ids.has(e.id)&&ids.add(e.id)).concat([...map.values()])
   }
  }catch{}
  const dashboard=doc.createElement('div')
  dashboard.className='as-dashboard'
  dashboard.innerHTML='<header class="as-dash-header"><div><h2>Обзор</h2></div><details class="as-widget-settings"><summary>Виджеты</summary><div class="as-widget-editor" aria-label="Настройка виджетов"></div></details></header><div class="as-widget-grid"></div>'
  const grid=dashboard.querySelector('.as-widget-grid')
  const editor=dashboard.querySelector('.as-widget-editor')
  const timeFormatter=new Intl.DateTimeFormat('ru',{hour:'2-digit',minute:'2-digit'})
  const dateFormatter=new Intl.DateTimeFormat('ru',{weekday:'long',day:'numeric',month:'long'})
  function save(){try{localStorage.setItem(settingsKey,JSON.stringify(preferences))}catch{}}
  function findPanel(pattern){
   if(!pattern)return null;const aliases={'astrid-workspace':'Workspace','astrid-organizer':'Органайзер','astrid-memory':'Memory OS','astrid-study':'Учёба',schedules:'Задачи автоматизации'};return ctx.slots.entriesOfSlot('main').map(v=>v.options.key).find(key=>aliases[key]&&pattern.test(aliases[key]))||null
  }
  const search=doc.createElement('form')
  search.style.cssText='display:flex;flex-wrap:wrap;gap:8px;margin:12px 0;align-items:center'
  search.innerHTML='<input aria-label="Поиск по ASTRID" type="search" placeholder="Поиск по документам, памяти, учёбе и задачам" maxlength="240" required style="background:#202024;color:inherit;border:1px solid #37373d;border-radius:12px;padding:12px;flex:1;min-width:120px;font:inherit"><button type="submit" style="border:0;background:#f1f1f4;color:#18181c;border-radius:12px;padding:12px 20px;cursor:pointer">Найти</button><small role="status" style="flex-basis:100%;color:#aaaab1"></small><div style="width:100%"></div>'
  grid.before(search)
  const input=search.firstChild,status=search.querySelector('small'),results=search.lastChild
  function report(){
   const state=doc.documentElement.dataset.astridStorage
   status.textContent=state==='synced'?'Общая база · синхронизировано':state==='conflict'?'Версии расходятся. Обе копии сохранены.':state==='local-only'||!window.astridFilesV10?'Локальный режим · поиск в базе недоступен':'Подключение к базе…'
  }
  report()
  let seq=0
  input.oninput=()=>{seq++;results.replaceChildren();report()}
  search.onsubmit=async e=>{
   e.preventDefault()
   const query=input.value.trim(),id=++seq
   if(!query||!window.astridFilesV10){report();return}
   results.textContent='Ищу…'
   try{
    const rows=await window.astridFilesV10.search(query)
    if(seq!==id)return
    results.textContent=rows.length?'':'Совпадений нет'
    for(const row of rows){
     const details=doc.createElement('details'),head=doc.createElement('summary'),text=doc.createElement('p')
     details.style.cssText='padding:10px 0;border-bottom:1px solid #343438;overflow-wrap:anywhere'
     head.style.cursor='pointer'
     head.textContent=({memory:'Memory OS',organizer:'Органайзер',study:'Учёба',workspace:'Workspace'})[row.space]+' · '+row.title.slice(0,90)+' · '+row.location
     text.style.cssText='white-space:pre-wrap;line-height:1.55;color:#cccdd2;margin:8px 0'
     text.textContent=row.excerpt;details.append(head,text);results.append(details)
     if(results.childElementCount===1)details.open=true
    }
   }catch{if(seq===id)results.textContent='Не удалось выполнить поиск. Проверьте подключение к базе.'}
  }
  home.astridReport=report


  function update(){
   const date=new Date()
   const values={today:[timeFormatter.format(date),dateFormatter.format(date)],workspace:[doc.documentElement.dataset.astridWorkspace||'ASTRID','Рабочая область']}
   try{const rows=k=>JSON.parse(localStorage.getItem('astrid.v1.'+k)||'[]').filter(x=>!x.pending&&!x.rejected&&!x.sample),day=[date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),String(date.getDate()).padStart(2,'0')].join('-'),m=rows('memory'),a=rows('organizer'),jobs=a.filter(v=>(v.kind||2)===2&&v.date===day);Object.assign(values,{tasks:[jobs.filter(v=>v.done).length+' / '+jobs.length,'Завершено сегодня'],notes:[String(m.filter(v=>!v.academic&&v.type==='Заметка').length),'Заметок в памяти'],study:[String(m.filter(v=>v.academic==='material').length+rows('study').length),'Учебных материалов'],memory:[String(m.length),'Сохранено в памяти'],workspace:[String(rows('workspace').length),'Файлов в мастерской']})}catch{}
   for(const [id,title,,pattern] of definitions){
    const value=values[id]
    const card=grid.querySelector('[data-widget="'+id+'"]')
    if(!card)continue
    for(const [selector,text] of [['strong',value?.[0]||title],['small',value?.[1]||(findPanel(pattern)?'Открыть раздел ↗':'Раздел недоступен')]]){
     const label=card.querySelector(selector)
     if(label.textContent!==text)label.textContent=text
    }
    if(pattern)card.disabled=!findPanel(pattern)
   }
  }
  function render(focus){
   grid.replaceChildren()
   editor.replaceChildren()
   preferences.forEach((item,index)=>{
    const [id,title,icon,pattern]=definitions.find(row=>row[0]===item.id)
    const row=doc.createElement('div')
    row.className='as-widget-option'
    const label=doc.createElement('label')
    const checkbox=doc.createElement('input')
    checkbox.type='checkbox';checkbox.checked=item.visible
    checkbox.onchange=()=>{item.visible=checkbox.checked;save();render([id,'check'])}
    checkbox.dataset.control=id+'-check';label.append(checkbox,title);row.append(label)
    for(const [delta,glyph,verb] of [[-1,'↑','Выше'],[1,'↓','Ниже']]){
     const button=doc.createElement('button')
     button.type='button';button.textContent=glyph;button.title=verb+' — '+title;button.setAttribute('aria-label',button.title)
     button.dataset.control=id+'-'+delta
     button.disabled=index+delta<0||index+delta>=preferences.length
     button.onclick=()=>{
      const next=index+delta
      ;[preferences[index],preferences[next]]=[preferences[next],preferences[index]]
      save();render([id,next+delta>=0&&next+delta<preferences.length?delta:-delta])
     }
     row.append(button)
    }
    editor.append(row)
    if(!item.visible)return
    const card=doc.createElement(pattern?'button':'article')
    card.dataset.widget=id;card.className='as-widget'
    if(pattern){card.type='button';card.onclick=()=>{const panel=findPanel(pattern);if(panel){if(id==='tasks'){window.astridCalendarOpen={mode:'day'};ctx.layout.selectPanel(panel);window.dispatchEvent(new Event('astrid:openCalendar'))}else ctx.layout.selectPanel(panel)}}}
    card.innerHTML='<span class="as-widget-title"></span><span class="as-widget-icon" aria-hidden="true"></span><strong></strong><small></small>'
    card.firstChild.textContent=title
    card.children[1].textContent=icon
    grid.append(card)
   })
   if(focus)editor.querySelector('[data-control="'+focus.join('-')+'"]')?.focus()
   update()
  }
  render()
  dashboard.addEventListener('keydown',event=>{
   const details=dashboard.querySelector('details')
   if(event.key==='Escape'&&details.open){details.open=false;details.querySelector('summary').focus()}
  })
  let last=localStorage.getItem(settingsKey)
  widgetUpdates.set(home,()=>{
   const value=localStorage.getItem(settingsKey)
   if(last!==value){
    last=value
    try{const a=JSON.parse(value);if(Array.isArray(a)&&a.every(x=>defaults.some(t=>t.id===x.id))){preferences=a.concat(defaults.filter(v=>!a.some(x=>x.id===v.id)));render()}}catch{}
   }
   update()
  })
  return dashboard
 }

 function createHome(stack,ctx){
  if(stack.querySelector('.as-home'))return
  const home=doc.createElement('section')
  home.className='as-home'
  home.innerHTML='<h2>Быстрые действия</h2><p class="frid-overview-status" role="status" hidden></p><div class="as-grid"></div>'
  const grid=home.lastChild,bar=doc.createElement('div')
  bar.className='as-modes';bar.setAttribute('role','group');bar.setAttribute('aria-label','Сценарии')
  home.insertBefore(bar,grid)
  function showMode(index){
   grid.replaceChildren()
   Array.from(bar.children).forEach((el,i)=>el.setAttribute('aria-pressed',String(i===index)))
   modes[index][1].forEach(([label,prompt],i)=>{
   const b=doc.createElement('button');b.type='button'
   b.textContent=''
   b.append(label);b.title=prompt;b.onclick=()=>quick(home,prompt,ctx);grid.append(b)
  })
  }
  modes.forEach(([name],i)=>{const b=doc.createElement('button');b.type='button';b.textContent=name;b.onclick=()=>showMode(i);bar.append(b)})
  showMode(0)
  stack.prepend(createWidgets(home,ctx),home)
 }
 async function quick(home,text,ctx){
  const status=home.querySelector('.frid-overview-status');const workspace=ctx.get('uiWorkspace')
  if(!workspace?.startSession){status.hidden=false;status.textContent='Создание чата пока недоступно.';return}
  try{await workspace.startSession(undefined,{prompt:text,whenDraftExists:'append'})}
  catch{status.hidden=false;status.textContent='Не удалось открыть новый чат. Черновик не отправлен.'}
 }
 function Page({ctx}){
  const ref=React.useRef(null)
  React.useEffect(()=>{
   const stack=ref.current
   createHome(stack,ctx)
   const home=stack.querySelector('.as-home')
   const reload=()=>{home.astridReport?.();widgetUpdates.get(home)?.()}
   window.addEventListener('astrid:data',reload)
   window.addEventListener('astrid:database',reload);const timer=setInterval(reload,15000)
   return ()=>{clearInterval(timer);window.removeEventListener('astrid:database',reload);window.removeEventListener('astrid:data',reload);widgetUpdates.delete(home);stack.replaceChildren()}
  },[])
  return React.createElement('section',{className:'astrid-overview','data-astrid-page':id},React.createElement('style',null,`
.astrid-overview{background:#121212;color:#eee;height:100%;overflow:auto;font:14px/1.5 system-ui,sans-serif}
.astrid-overview-content{max-width:1180px!important;margin:auto;padding:28px 30px;display:grid;gap:26px}
.astrid-overview :is(.as-home,.as-dashboard){background:transparent!important;box-shadow:none!important;border:0!important;padding:0!important;min-height:0!important;margin:0!important;text-align:left!important;width:100%!important;max-width:none!important}
.astrid-overview :is(h1,h2){font:650 25px/1.2 system-ui;margin:0 0 14px;letter-spacing:-.025em}
.astrid-overview .as-dash-header{margin-bottom:18px}.astrid-overview .as-widget-grid{gap:10px!important;display:grid!important;grid-template-columns:repeat(auto-fit,minmax(175px,1fr))!important}
.astrid-overview .as-widget{border:1px solid #393939!important;background:#181818!important;border-radius:12px!important;padding:16px!important;min-height:100px!important;display:flex!important;flex-direction:column!important;gap:6px;align-items:flex-start!important}
.astrid-overview .as-widget-icon{display:none!important}.astrid-overview .as-widget-title{font-size:13px!important;color:#aaa!important}.astrid-overview .as-widget strong{font:650 20px/1.3 system-ui!important;color:#eee}.astrid-overview .as-widget small{color:#aaa!important;font-size:12px!important}
.astrid-overview button:disabled{opacity:.42;cursor:not-allowed}.astrid-overview .as-grid{width:100%!important;display:grid!important;grid-template-columns:repeat(auto-fit,minmax(170px,1fr))!important;gap:8px!important;margin:8px 0!important}
.astrid-overview .as-grid button{min-height:43px!important;background:#1a1a1a!important;color:#eee!important;border:1px solid #393939!important;border-radius:10px!important;font:14px/1.4 system-ui!important;padding:12px!important;text-align:left!important;display:block!important}
.astrid-overview .as-modes{justify-content:flex-start!important;gap:6px!important;margin:0!important}.astrid-overview .as-modes button{border-radius:8px!important;background:#202020!important;color:#ddd!important}.astrid-overview .as-modes button[aria-pressed=true]{background:#eee!important;color:#151515!important}
.astrid-overview .frid-overview-status{margin:4px 0;color:#ddd}.astrid-overview button:focus-visible{outline:2px solid #eee;outline-offset:2px}
@media(max-width:700px){.astrid-overview-content{padding:18px 14px}}`),React.createElement('div',{ref,className:'astrid-overview-content'}))
 }
 function apply(ctx){
  ctx.effect(()=>ctx.slots.inject('main',()=>{
   const dispose=ctx.slots.register({name:'main',key:'astrid-'+id},()=>React.createElement(Page,{ctx}))
   const open=()=>ctx.get('layout')?.selectPanel('astrid-'+id)
   const section={id,label:'Обзор',order:5,icon:'M3 4h7v9H3zM14 4h7v5h-7zM3 17h7v3H3zM14 13h7v7h-7z',open}

   function announce(){window.dispatchEvent(new CustomEvent('astrid:register',{detail:section}))}
   window.addEventListener('astrid:discover',announce)
   announce()
   return ()=>{
    window.removeEventListener('astrid:discover',announce)
    window.dispatchEvent(new CustomEvent('astrid:unregister',{detail:section}))
    dispose?.()
   }
  }))
 }
 return {inject:['slots','layout'],apply}
}})

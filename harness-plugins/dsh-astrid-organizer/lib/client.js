window.__ModuleLoader__.load({id:"dsh-astrid-organizer",factory(require){
 const React=require('react'),h=React.createElement
 const [id,title,placeholder,action]=["organizer","Органайзер","Что нужно сделать?","Добавить задачу"]
 function apply(ctx){
  function Page(){
   const key='astrid.v1.'+id
   function read(){
    const items=JSON.parse(localStorage.getItem(key)||'[]')
    if(!Array.isArray(items))throw Error()
    return items
   }
   const [items,setItems]=React.useState(()=>{try{return read()}catch{return []}})
   const bot="<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"260\" height=\"220\" viewBox=\"0 0 260 220\"><defs><linearGradient id=\"body-happy\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\"><stop stop-color=\"#fff\"/><stop offset=\".62\" stop-color=\"#F2F2F4\"/><stop offset=\"1\" stop-color=\"#C8C8CD\"/></linearGradient><radialGradient id=\"shadow-happy\"><stop stop-color=\"#111113\" stop-opacity=\".22\"/><stop offset=\"1\" stop-opacity=\"0\"/></radialGradient><linearGradient id=\"screen-happy\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\"><stop stop-color=\"#29292D\"/><stop offset=\"1\" stop-color=\"#0B0B0D\"/></linearGradient></defs>\n<ellipse cx=\"130\" cy=\"185\" rx=\"86\" ry=\"15\" fill=\"url(#shadow-happy)\"/><rect x=\"57\" y=\"40\" width=\"151\" height=\"124\" rx=\"39\" fill=\"#ADB0B5\" stroke=\"#999BA1\"/><rect x=\"47\" y=\"36\" width=\"151\" height=\"124\" rx=\"39\" fill=\"url(#body-happy)\" stroke=\"#D4D4D8\"/><rect x=\"61\" y=\"49\" width=\"124\" height=\"91\" rx=\"27\" fill=\"url(#screen-happy)\" stroke=\"#57575D\"/><path d=\"M74 59q9-8 23-8h57\" stroke=\"#fff\" opacity=\".18\" fill=\"none\" stroke-width=\"2\"/><rect x=\"97\" y=\"79\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"91\" y=\"85\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"103\" y=\"85\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"154\" y=\"79\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"148\" y=\"85\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><rect x=\"160\" y=\"85\" width=\"5\" height=\"5\" rx=\".7\" fill=\"#F5F5F4\"/><g fill=\"#8C8C92\"><circle cx=\"106\" cy=\"149\" r=\"1.6\"/><circle cx=\"113\" cy=\"149\" r=\"1.6\"/><circle cx=\"120\" cy=\"149\" r=\"1.6\"/><circle cx=\"127\" cy=\"149\" r=\"1.6\"/><circle cx=\"134\" cy=\"149\" r=\"1.6\"/><circle cx=\"141\" cy=\"149\" r=\"1.6\"/><circle cx=\"148\" cy=\"149\" r=\"1.6\"/></g><rect x=\"199\" y=\"79\" width=\"5\" height=\"20\" rx=\"2.5\" fill=\"#777981\"/><rect x=\"199\" y=\"105\" width=\"5\" height=\"9\" rx=\"2.5\" fill=\"#E93636\"/><circle cx=\"176\" cy=\"146\" r=\"2\" fill=\"#777981\"/></svg>"
   const styles=".org7{background:#101012;color:#f8f8f9;width:100%;height:100%;overflow:auto;scrollbar-width:thin;container-type:inline-size;font:14px/1.35 \"Segoe UI\",sans-serif;color-scheme:dark;box-sizing:border-box}\n.org7 *{box-sizing:border-box;min-width:0}\n.org7 .stage,.org7 .stack,.org7 .right,.org7 .card,.org7 .suggest,.org7 .events,.org7 dialog form{display:flex;flex-direction:column;gap:12px}\n.org7 .stage{max-width:1580px;padding:18px 18px 8px;margin:auto}\n.org7 header,.org7 .between,.org7 .row,.org7 nav,.org7 .record,.org7 .ask,.org7 .ringrow,.org7 .intro{display:flex;align-items:center;gap:10px}\n.org7 header,.org7 .between{justify-content:space-between}\n.org7 .row,.org7 header{flex-wrap:wrap}\n.org7 h1,.org7 h2{margin:0;line-height:1.2;font-weight:600;letter-spacing:-.7px}\n.org7 h1{font-size:clamp(28px,3.15cqw,42px);letter-spacing:-1.6px;margin-top:8px}\n.org7 h2{font-size:clamp(17px,1.8cqw,23px)}\n.org7 label,.org7 small{display:block;color:#b1b1bd;font-size:11px}\n.org7 label{letter-spacing:2px;text-transform:uppercase;font-size:10px}\n.org7 button,.org7 input,.org7 select,.org7 textarea{background:#29292d;border:1px solid transparent;color:inherit;padding:9px 14px;border-radius:12px;font:inherit;max-width:100%}\n.org7 button{cursor:pointer;font-size:13px;border-radius:100px;transition:background .15s}\n.org7 button:hover{background:#424247}\n.org7 .white,.org7 .active{background:#f5f5f7;color:#101012}\n.org7 .white:hover,.org7 .active:hover{background:#dddde2}\n.org7 .outline,.org7 nav,.org7 .card,.org7 dialog{background:#1c1c1f}\n.org7 .outline{border-color:#3a3a40}\n.org7 header button{padding:11px 30px}\n.org7 nav{padding:6px;border-radius:30px;gap:2px}\n.org7 nav button{flex:1}\n.org7 nav button:not(.white):not(:hover),.org7 .plain,.org7 .name,.org7 .bars button{background:transparent}\n.org7 .metrics,.org7 .bottom,.org7 .time{display:grid;gap:12px}\n.org7 .metrics{grid-template-columns:1.2fr 1fr 1fr}\n.org7 .bottom{grid-template-columns:1fr 1.03fr}\n.org7 .card{padding:clamp(14px,1.55cqw,24px);border-radius:23px;gap:9px}\n.org7 .metrics>.card{height:clamp(200px,min(20cqw,28vh),290px)}\n.org7 .datecard{background:#f2f2f4;color:#101012;display:grid;grid-template-columns:1.42fr 1fr}\n.org7 .datebody,.org7 .clock,.org7 .center{display:flex;flex-direction:column;justify-content:center;gap:8px}\n.org7 .datebody{justify-content:space-between;padding-bottom:10px}\n.org7 .datebody b{font:200 clamp(68px,min(8cqw,11vh),112px)/1 \"Segoe UI Light\",\"Segoe UI\",sans-serif;letter-spacing:-4px}\n.org7 .datebody span{font-size:17px;text-transform:capitalize}\n.org7 .datebody :is(label,small),.org7 .active small{color:#51515b}\n.org7 .clock,.org7 .robot{align-items:center;background:radial-gradient(#bbbcc6 .8px,transparent 1.3px) center/7px 7px}\n.org7 .clock svg{width:93%;max-height:17vh;background:#f2f2f4;border-radius:50%}\n.org7 .clock code{background:#f2f2f4;letter-spacing:2px;font-size:14px}\n.org7 .rhythm{background:linear-gradient(140deg,#2b2b30,#19191c);border:1px solid #414147}\n.org7 .bars{display:flex;flex:1;gap:4%;min-height:44px}\n.org7 .bars button{flex:1;display:flex;flex-direction:column;gap:6px;align-items:center;padding:0}\n.org7 .track{flex:1;width:100%;border-radius:50px;background:#101012;display:flex;align-items:end;overflow:hidden}\n.org7 .track i{display:block;background:#63636d;width:100%;border-radius:50px}\n.org7 .current i,.org7 .bars button:hover i{background:white}\n.org7 .ringrow{flex:1;min-height:0;gap:6%}\n.org7 .ring{position:relative;width:55%;height:100%}\n.org7 .ring svg{width:100%;height:100%}\n.org7 .center{position:absolute;inset:0;align-items:center;gap:0}\n.org7 .center b,.org7 .numbers b{font:300 clamp(23px,2.4cqw,36px) monospace}\n.org7 .center small{font-size:9px}\n.org7 .numbers small+b{display:block;margin-top:12px}\n.org7 .plain{padding:0;text-align:left;color:#c5c5ce;font-size:11px}\n.org7 .plain:hover{text-decoration:underline}\n.org7 .time{grid-template-columns:70px 1fr;align-items:center;position:relative}\n.org7 .time code{color:#cacace;letter-spacing:1px;font-size:12px}\n.org7 .events{position:relative;margin-top:6px;gap:9px}\n.org7 .events:before{content:'';position:absolute;left:63px;top:3px;bottom:2px;border-left:2px solid #38383f}\n.org7 .time:before{content:'';position:absolute;left:59px;background:#71717a;width:10px;height:10px;border-radius:50%}\n.org7 .time:has(.active):before{background:white}\n.org7 .event,.org7 .record{border-radius:11px;text-align:left;overflow-wrap:anywhere}\n.org7 .event{padding:10px 14px;min-height:57px}\n.org7 .event>small{margin-top:5px}\n.org7 .record{background:#29292d;padding:8px 11px;min-height:40px}\n.org7 .name{flex:1;padding:0;text-align:left;border-radius:0}\n.org7 .complete{text-decoration:line-through;color:#b4b4bc}\n.org7 .check{width:17px;height:17px;padding:0;border:1px solid #b0b0bb;flex:none;line-height:13px}\n.org7 .proactive{border:1px solid #424247;flex:1;justify-content:space-between;padding:15px}\n.org7 .robot{width:20%;background-image:radial-gradient(#46464c .8px,transparent 1px)}\n.org7 .robot svg{width:100%;height:auto;transform:rotate(-18deg)}\n.org7 .suggest{gap:7px;flex:1}\n.org7 .suggest h2{font-size:17px}\n.org7 .suggest button{font-size:11px;padding:6px 21px}\n.org7 .ask{background:#29292d;border:1px solid #45454a;padding:7px;border-radius:16px}\n.org7 .ask input{flex:1;padding:6px;font-size:13px}\n.org7 .ask button{font-size:23px;padding:0;width:35px;height:35px;border-radius:12px}\n.org7 dialog{color:white;border:1px solid #494950;padding:22px;border-radius:20px;margin:auto;width:min(510px,90vw)}\n.org7 dialog::backdrop{background:#0009}\n.org7 textarea{min-height:100px}\n.org7 .empty{color:#aaaab1;padding:15px 0}\nbody:has(.org7) .as-sidebar:not(.as-history-open){width:66px!important;min-width:66px!important;max-width:66px!important;flex:0 0 66px!important;padding:8px!important;border-radius:22px!important;display:flex!important;flex-direction:column!important;gap:8px}\nbody:has(.org7) .as-sidebar:not(.as-history-open) :is(.wtg9ga_brand,.an-heading,.an-btn span,.wtg9ga_newSessionLabel,.an-tool-start,.an-tool-start~button){display:none!important}\nbody:has(.org7) .as-sidebar:not(.as-history-open) :is(.an-btn:not(.an-back),.wtg9ga_newSession){width:44px!important;height:44px!important;justify-content:center!important;margin:4px auto!important;padding:0!important;border-radius:13px!important;font-size:0!important}\nbody:has(.org7) .as-sidebar:not(.as-history-open) .an-btn svg{width:23px!important;height:23px!important}\nbody:has(.org7) .as-sidebar .an-btn[aria-current=page]{background:#fafafa!important;color:#111!important}\nbody:has(.org7) aside.as-sidebar:not(.as-history-open){left:10px;top:12px;height:calc(100vh - 24px)}\nbody:has(.org7) aside.as-sidebar:not(.as-history-open)~main{margin-left:80px}\nbody:has(.org7) aside.as-sidebar .wtg9ga_newSession{order:-2}\nbody:has(.org7) aside.as-sidebar .wtg9ga_newSession:after{content:'＋';font-size:25px}\nbody:has(.org7) aside.as-sidebar .wtg9ga_footArea{margin-top:auto}\n@container(max-width:900px){.org7 .metrics{grid-template-columns:1fr 1fr}.org7 .metrics .datecard{grid-column:span 2}.org7 .bottom{grid-template-columns:1fr}.org7 .clock svg{width:135px}.org7 nav{display:grid;grid-template-columns:repeat(3,1fr);border-radius:18px}}\n@container(max-width:520px){.org7 .metrics{display:flex;flex-direction:column}.org7 nav button{padding:8px 2px}.org7 .stage{padding:10px}.org7 .suggest button{padding:6px 10px}}\nbody:has(.org7) .as-sidebar:not(.as-history-open) .an-btn[aria-current=page] svg{stroke:#121214!important;color:#121214!important}\nbody:has(.org7) aside.as-sidebar:not(.as-history-open) .wtg9ga_newSession{display:grid!important;place-items:center!important;text-align:center!important}\n.org7 .datebody span{text-transform:none}\n.org7 .datebody span:first-letter{text-transform:uppercase}\n.org7 .metrics .numbers b,.org7 .center b{font-family:\"Segoe UI Light\",\"Segoe UI\",sans-serif;letter-spacing:2px}\n.org7 .progress .ring{width:56%}\n.org7 .progress .ringrow{gap:4%}\n.org7 .name{overflow-wrap:anywhere}\n.org7 .event strong{overflow-wrap:anywhere}\n.org7 .record small{max-width:38%;overflow-wrap:anywhere}\n@media(max-height:760px) and (min-width:1000px){.org7 .stage{padding-top:10px}.org7 .card{padding:13px;gap:6px}.org7 .event{padding:8px 11px;min-height:50px}.org7 .record{min-height:34px}.org7 .stage,.org7 .stack,.org7 .right{gap:9px}.org7 .suggest{gap:4px}.org7 .robot{max-width:83px}.org7 .metrics>.card{height:196px}}\n"
   const [query,setQuery]=React.useState(''),[notice,setNotice]=React.useState('')
   React.useEffect(()=>{
    const update=()=>{try{setItems(read())}catch{setNotice('Не удалось перечитать записи')}}
    window.addEventListener('astrid:data',update)
    return ()=>window.removeEventListener('astrid:data',update)
   },[])
   function save(transform){
    try{
     const next=transform(read())
     localStorage.setItem(key,JSON.stringify(next))
     setItems(next);setNotice('Сохранено на этом компьютере');window.dispatchEvent(new Event('astrid:data'))
     return true
    }catch{setNotice('Ошибка сохранения. Скопируйте текст перед закрытием.');return false}
   }
   const [now,tick]=React.useState(()=>new Date()),[tab,T]=React.useState(0),[form,E]=React.useState(null),[search,S]=React.useState(false),[ask,A]=React.useState(''),[later,L]=React.useState(false)
   React.useEffect(()=>{const t=setInterval(()=>tick(new Date()),15000);return()=>clearInterval(t)},[])
   const iso=d=>d.toLocaleDateString('sv-SE'),today=iso(now),offset=n=>{const d=new Date(now);d.setDate(d.getDate()+n);return iso(d)}
   const [day,Y]=React.useState(today),[demo,B]=React.useState(()=>{try{return localStorage.getItem(key+'.demo')==='on'}catch{return false}})
   const [samples,P]=React.useState(()=>[
    ['Анатомия','08:30',90,'Лекция'],['Гистология','10:15',90,'Практика'],['Подготовка презентации','15:00',60,'ASTRID'],['Планирование завтра','23:00',15,'Личное'],['Разобрать конспект','',25,'Учёба'],['Проверить интеграцию памяти','',20,'ASTRID']
   ].map(([text,time,minutes,project],i)=>({id:'s'+i,text,time,minutes,project,date:today,done:i<3||i===4,sample:true})).concat([240,165,285,125,185,60,30].flatMap((minutes,i)=>{
    const delta=i-(now.getDay()+6)%7
    return delta?[{id:'week'+i,text:['Подготовка к экзамену','Практикум','Работа над проектом','Семинар','Подготовка доклада','Повторение','Планирование недели'][i],time:'10:00',minutes,project:'Учёба',date:offset(delta),done:delta<0,sample:true}]:[]
   })))
   const list=demo?[...items,...samples]:items
   const tabs=['Сегодня','Календарь','Задачи','Заметки','Цели','Проекты'],kind=r=>r.kind||2
   const tasks=list.filter(r=>kind(r)===2),daily=tasks.filter(r=>r.date===today||!r.date&&!r.done)
   const done=daily.filter(r=>r.done).length,left=daily.filter(r=>!r.done),pct=daily.length?Math.round(done*100/daily.length):0
   const d=(c,...a)=>h('div',{className:c},...a),sm=s=>h('small',null,s),cap=s=>h('label',null,s),head=s=>h('h2',null,s)
   const btn=(s,f,c='',props={})=>h('button',{type:'button',onClick:f,className:c,...props},s)
   const pad=n=>String(n).padStart(2,'0')
   React.useEffect(()=>{const receive=()=>{const x=window.astridLibraryOpen;if(x?.section!=="organizer")return;delete window.astridLibraryOpen;const r=read().find(a=>a.id===x.id);if(r){switchTo(kind(r));E(r)}};receive();window.addEventListener("astrid:openItem",receive);return()=>window.removeEventListener("astrid:openItem",receive)},[])
   function switchTo(i){T(i);S(false);setQuery('');setNotice('')}
   function create(){E({text:'',kind:tab>=3?tab:2,date:tab===1?day:today,time:'',minutes:30,project:''})}
   function change(r){
    if(r.sample){P(samples.map(x=>x.id===r.id?r:x));return true}
    return save(a=>r.id?a.map(x=>x.id===r.id?r:x):[{...r,id:crypto.randomUUID()},...a])
   }
   function toggle(r){change({...r,done:!r.done})}
   const dialog=React.useRef(null)
   React.useEffect(()=>{if(form)dialog.current?.showModal();else dialog.current?.close()},[!!form])
   const input=(k,t='text',opts={})=>h('input',{type:t,value:form[k]??'',onChange:e=>E({...form,[k]:e.target.value}),...opts})
   function editor(){return h('dialog',{ref:dialog,onCancel:()=>E(null)},form&&h('form',{onSubmit:e=>{e.preventDefault();if(form.text.trim()&&change({...form,text:form.text.trim()})){E(null);switchTo(form.kind||2)}}},
    head(form.id?'Изменить':'Новая запись'),h('select',{value:kind(form),onChange:e=>E({...form,kind:+e.target.value})},tabs.slice(2).map((s,i)=>h('option',{key:s,value:i+2},s))),
    h('textarea',{placeholder:'Название или текст',value:form.text,required:true,autoFocus:true,onChange:e=>E({...form,text:e.target.value})}),
    d('row',h('span',null,'Дата ',input('date','date')),h('span',null,'Время ',input('time','time')),h('span',null,'Минут ',input('minutes','number',{min:1,max:1440}))),
    input('project','text',{placeholder:'Проект или категория'}),d('row',form.id&&!form.sample&&btn('Удалить',()=>{if(confirm('Удалить запись из Органайзера и библиотеки?')&&save(a=>a.filter(r=>r.id!==form.id)))E(null)}),btn('Отмена',()=>E(null)),h('button',{className:'white',type:'submit'},'Сохранить'))))}
   function record(r){return d('record',kind(r)!==3&&btn(r.done?'✓':'',()=>toggle(r),'check',{'aria-label':r.done?'Вернуть в работу':'Завершить'}),btn(r.text,()=>E(r),r.done?'name complete':'name'),sm([r.project,r.date&&r.date!==today?r.date:''].filter(Boolean).join(' · ')))}
   const empty=s=>d('empty',s)
   const array=(n,fn)=>Array.from({length:n},(_,i)=>fn(i))
   function dial(progress){
    const n=progress?52:60
    return h('svg',{viewBox:'-60 -60 120 120','aria-hidden':true},
     !progress&&h('circle',{r:59,fill:'none',stroke:'#d6d6db'}),
     array(n,i=>h('line',{key:i,y1:progress?-52:-50,y2:progress?-44:i%5?-48:-44,stroke:progress?i<Math.round(pct*n/100)?'white':'#3b3b40':'#131315',strokeWidth:progress?3.5:i%5?.7:1.5,strokeLinecap:'round',transform:'rotate('+i*360/n+')'})),
     !progress&&[now.getHours()*30+now.getMinutes()/2,now.getMinutes()*6].map((a,i)=>h('line',{key:'h'+i,y2:i?-41:-30,stroke:'#111',strokeWidth:3,strokeLinecap:'round',transform:'rotate('+a+')'})),
     !progress&&h('circle',{r:3.5}))}
   const weekday=(now.getDay()+6)%7
   const week=array(7,i=>offset(i-weekday))
   const load=week.map((date,i)=>tasks.filter(r=>r.date===date).reduce((sum,r)=>sum+Number(r.minutes||30),0))
   function calendar(date){Y(date);switchTo(1)}
   function metrics(){
    const fmt=options=>now.toLocaleDateString('ru',options)
    return d('metrics',d('datecard card',d('datebody',cap(now.toLocaleDateString('en',{weekday:'short'})+' / '+now.toLocaleDateString('en',{month:'long'})),h('b',null,pad(now.getDate())),h('span',null,fmt({month:'long'})+', '+fmt({weekday:'long'})),sm(Math.ceil(now.getDate()/7)+'-я неделя месяца')),d('clock',dial(false),h('code',null,pad(now.getHours())+':'+pad(now.getMinutes())))),
     d('rhythm card',cap('WEEKLY RHYTHM'),head('Ритм недели'),d('bars',...week.map((date,i)=>btn(h(React.Fragment,null,d('track',h('i',{style:{height:Math.max(3,load[i]*94/Math.max(1,...load))+'%'}})),sm(['ПН','ВТ','СР','ЧТ','ПТ','СБ','ВС'][i])),()=>calendar(date),i===weekday?'current':'',{title:date+' · '+load[i]+' мин'}))),sm('Запланированная нагрузка · часы')),
     d('card progress',cap('DAILY PROGRESS'),d('ringrow',d('ring',dial(true),d('center',h('b',null,pct+'%'),sm('ВЫПОЛНЕНО'))),d('numbers',h('b',null,pad(done)),sm('Завершено'),h('b',null,pad(left.length)),sm('Осталось'))),btn('Открыть задачи дня →',()=>calendar(today),'plain')))
   }
   function timeRow(r){return d('time',h('code',null,r.time||'—'),btn(h(React.Fragment,null,d('between',h('strong',null,r.text),sm(r.done?'Завершено':'Предстоит')),sm([r.project,r.minutes&&r.minutes+' мин'].filter(Boolean).join(' · '))),()=>E(r),'event'+(r.done?'':' active')))}
   function transfer(text){
    if(!text.trim())return
    const button=document.querySelector('.wtg9ga_newSession')
    if(!button){setNotice('Чат недоступен');return}
    button.click()
    let tries=0
    const t=setInterval(()=>{
     const el=[...document.querySelectorAll('.WOwLGG_root [contenteditable=plaintext-only],.WOwLGG_root [contenteditable=true], [data-composer-card] [contenteditable=true], .ProseMirror[contenteditable=true]')].find(x=>x.getClientRects().length)
     if(++tries>60){clearInterval(t);return}
     if(!el||tries<5)return
     clearInterval(t);el.focus();const s=window.getSelection();s.selectAllChildren(el);s.collapseToEnd()
     document.execCommand('insertText',false,(el.innerText.trim()?' ':'')+text)
    },100)
   }
   function dashboard(){
    const times=daily.filter(r=>r.time).sort((a,b)=>a.time.localeCompare(b.time))
    return d('stack',metrics(),d('bottom',
     d('card timeline',cap('TIME BLOCKS / 24H'),d('between',head('Временная шкала'),btn('День ↗',()=>calendar(today),'plain')),d('events',times.length?times.map(timeRow):empty('Укажите время в задаче, чтобы добавить её на шкалу.'))),
     d('right',d('card queue',cap('NEXT ACTIONS'),head('На очереди'),left.length?left.slice(0,3).map(record):empty(daily.length?'Все задачи выполнены':'Добавьте задачу на сегодня'),left.length>3&&btn('Ещё '+(left.length-3),()=>calendar(today),'plain')),
     d('card proactive',!later&&d('intro',h('div',{className:'robot',dangerouslySetInnerHTML:{__html:bot}}),d('suggest',cap('ASTRID / PROACTIVE'),head('Подготовимся к завтрашнему дню?'),sm('Я могу собрать материалы и распределить задачи.'),d('row',btn('Подготовить план',()=>transfer('Помоги составить план на завтра. '+tasks.filter(r=>!r.done&&!r.sample&&[today,offset(1),''].includes(r.date||'')).map(r=>r.text).join('; ')),'white'),btn('Позже',()=>L(true))))),
     h('form',{className:'ask',onSubmit:e=>{e.preventDefault();transfer(ask)}},h('input',{value:ask,onChange:e=>A(e.target.value),placeholder:'Поручи что-нибудь ASTRID…'}),h('button',{className:'white','aria-label':'Открыть в чате',disabled:!ask.trim()},'↑'))))))
   }
   function content(){
    if(!tab&&!search)return dashboard()
    const rows=list.filter(r=>search?[r.text,r.project].join(' ').toLowerCase().includes(query.toLowerCase()):tab===1?r.date===day||!r.date&&day===today&&kind(r)===2:kind(r)===tab)
    return d('card stack',!search&&tab===1&&d('row',h('input',{type:'date',value:day,onChange:e=>Y(e.target.value)}),btn('Сегодня',()=>Y(today)),btn('Завтра',()=>Y(offset(1)))),head(search?'Результаты поиска':tabs[tab]),rows.length?rows.map(record):empty(search?'Нет совпадений':'Здесь пока нет записей. Нажмите «Создать».'))
   }
   return h('section',{className:'org7','data-astrid-page':id},h('style',null,styles),
    d('stage',h('header',null,d('',cap('02 / PERSONAL ORGANIZER'),h('h1',null,tab?tabs[tab]:'Твой день.')),d('row',search&&h('input',{autoFocus:true,type:'search',placeholder:'Поиск',value:query,onChange:e=>setQuery(e.target.value)}),btn(search?'Закрыть':'⌕  Поиск',()=>S(!search),'outline'),btn('＋  Создать',create,'white'))),
    h('nav',null,...tabs.map((s,i)=>btn(s,()=>switchTo(i),tab===i?'white':''))),content(),
    d('between',sm(notice),btn(demo?'Демо · скрыть примеры':'Показать демоданные',()=>{B(!demo);localStorage.setItem(key+'.demo',demo?'off':'on')},'plain'))),editor())
  }
  ctx.effect(()=>ctx.slots.inject('main',()=>{
   const dispose=ctx.slots.register({name:'main',key:'astrid-'+id},Page)
   const open=()=>ctx.get('layout')?.selectPanel('astrid-'+id)
   const section={...{"id":"organizer","label":"Органайзер","icon":"M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7 3v4m10-4v4M3 10h18M8 15l2 2 5-4","order":11},open}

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

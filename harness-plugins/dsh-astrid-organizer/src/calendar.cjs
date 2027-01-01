/* ASTRID calendar: DSH renderer using the local core, never a second task store. */
function AstridCalendarFactory(React,requestOverride){
 const h=React.createElement, {useState,useEffect,useRef,useMemo}=React;
 const pad=x=>String(x).padStart(2,'0'), ymd=d=>d.toISOString().slice(0,10);
 const utc=s=>new Date(s.slice(0,10)+'T12:00:00Z');
 const add=(s,n)=>{let d=utc(s);d.setUTCDate(d.getUTCDate()+n);return ymd(d)};
 const monthStart=s=>s.slice(0,7)+'-01';
 const addMonth=(s,n)=>{let d=utc(s),date=d.getUTCDate();d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()+n);let e=new Date(d);e.setUTCMonth(e.getUTCMonth()+1,0);d.setUTCDate(Math.min(date,e.getUTCDate()));return ymd(d)};
 const weekStart=s=>add(s,-((utc(s).getUTCDay()+6)%7));
 const days=(s,n)=>Array.from({length:n},(_,i)=>add(s,i));
 const layoutRange=(s,mode)=>{const first=mode==='month'?weekStart(monthStart(s)):mode==='week'?weekStart(s):s,nextMonth=addMonth(monthStart(s),1),lastWeekEnd=add(weekStart(add(nextMonth,-1)),7),count=mode==='month'?Math.round((utc(lastWeekEnd)-utc(first))/86400000):mode==='week'?7:1;return {start:first,end:add(first,count),dates:days(first,count)}};
 const dateInZone=(d,tz)=>{const f=new Intl.DateTimeFormat('en-CA',{timeZone:tz,year:'numeric',month:'2-digit',day:'2-digit'});const p=Object.fromEntries(f.formatToParts(d).map(x=>[x.type,x.value]));return p.year+'-'+p.month+'-'+p.day};
 const timeInZone=(d,tz)=>new Intl.DateTimeFormat('ru-RU',{timeZone:tz,hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(d);
 const zoneOK=tz=>{try{new Intl.DateTimeFormat('ru',{timeZone:tz}).format();return true}catch{return false}};
 const fmt=(s,opts)=>utc(s).toLocaleDateString('ru-RU',{timeZone:'UTC',...opts});
 const capitalize=s=>s.charAt(0).toUpperCase()+s.slice(1);
 const clock=s=>String(s||'').slice(11,16);
 const dayPart=s=>String(s||'').slice(0,10);
 const minute=t=>{let [a,b]=String(t||'00:00').split(':').map(Number);return a*60+b};
 const isoAt=(date,min)=>min>=1440?add(date,Math.floor(min/1440))+'T'+pad(Math.floor(min%1440/60))+':'+pad(min%60):date+'T'+pad(Math.floor(min/60))+':'+pad(min%60);
 function wallOffsets(wall,zone){
  if(typeof wall!=='string'||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(wall)||!zoneOK(zone))return [];
  const target=Date.parse(wall+'Z');if(!Number.isFinite(target))return [];
  const f=new Intl.DateTimeFormat('en-CA',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  const render=t=>{let p=Object.fromEntries(f.formatToParts(new Date(t)).map(x=>[x.type,x.value]));return p.year+'-'+p.month+'-'+p.day+'T'+p.hour+':'+p.minute};
  const offsets=new Set();
  for(let delta=-36;delta<=36;delta+=3){let sample=target+delta*3600000,local=Date.parse(render(sample)+'Z');if(Number.isFinite(local))offsets.add(Math.round((local-sample)/60000))}
  return [...offsets].filter(o=>render(target-o*60000)===wall).sort((a,b)=>b-a).map(o=>(o<0?'-':'+')+pad(Math.floor(Math.abs(o)/60))+':'+pad(Math.abs(o)%60));
 }
 const uuid=()=>globalThis.crypto?.randomUUID?.()||'calendar-'+Date.now()+'-'+Math.random().toString(36).slice(2);
 const validDay=s=>{try{return /^\d{4}-\d{2}-\d{2}$/.test(s)&&ymd(utc(s))===s}catch{return false}};
 function defaultZone(){try{return localStorage.getItem('astrid.calendar.tz')&&zoneOK(localStorage.getItem('astrid.calendar.tz'))?localStorage.getItem('astrid.calendar.tz'):Intl.DateTimeFormat().resolvedOptions().timeZone||'Europe/Moscow'}catch{return 'Europe/Moscow'}}
 function stored(key,fallback){try{return localStorage.getItem('astrid.calendar.'+key)||fallback}catch{return fallback}}
 function remember(key,value){try{localStorage.setItem('astrid.calendar.'+key,value)}catch{}}
 function countLabel(n){return n+' '+(n%10===1&&n%100!==11?'запись':n%10>=2&&n%10<=4&&!(n%100>=12&&n%100<=14)?'записи':'записей')}
 function normalize(v){
  const events=(Array.isArray(v?.events)?v.events:[]).filter(x=>x&&x.id!==undefined&&x.title&&validDay(dayPart(x.start))&&validDay(dayPart(x.end))).map(x=>({...x,kind:'event'}));
  const tasks=(Array.isArray(v?.tasks)?v.tasks:[]).filter(x=>x&&x.id!==undefined&&x.title).map(x=>({...x,kind:'task'}));
  return [...events,...tasks]
 }
 function interval(x,date){
  if(x.kind==='task'){if(x.date!==date)return null;if(!x.time)return {allDay:true,start:0,end:1440};let a=minute(x.time);return {start:a,end:Math.min(1440,a+Math.max(1,Number(x.minutes)||10))}}
  if(x.allDay){return dayPart(x.start)<=date&&date<dayPart(x.end)?{allDay:true,start:0,end:1440}:null}
  if(date<dayPart(x.start)||date>dayPart(x.end))return null
  let a=date===dayPart(x.start)?minute(clock(x.start)):0,b=date===dayPart(x.end)?minute(clock(x.end)):1440;
  // Midnight end is exclusive and no false item is drawn on the following day.
  if(a<b)return {start:a,end:b};if(dayPart(x.start)===date&&dayPart(x.end)===date&&x.startUtc&&x.endUtc){let elapsed=(Date.parse(x.endUtc)-Date.parse(x.startUtc))/60000;if(elapsed>0)return {start:a,end:Math.min(1440,a+elapsed),fold:true}}return null
 }
 function dayRows(records,date){return records.map(x=>{const i=interval(x,date);return i?{record:x,...i}:null}).filter(Boolean).sort((a,b)=>Number(!!b.allDay)-Number(!!a.allDay)||a.start-b.start||a.end-b.end||String(a.record.title).localeCompare(String(b.record.title),'ru'))}
 function lanes(rows){
  const out=[],group=[];let end=-1
  function flush(){if(!group.length)return;const occupied=[];for(const x of group){let lane=occupied.findIndex(v=>v<=x.start);if(lane<0)lane=occupied.length;occupied[lane]=x.end;out.push({...x,lane})}let count=occupied.length;for(let i=out.length-group.length;i<out.length;i++)out[i].lanes=count;group.length=0}
  for(const x of [...rows].filter(x=>!x.allDay).sort((a,b)=>a.start-b.start||a.end-b.end)){if(group.length&&x.start>=end){flush();end=-1}group.push(x);end=Math.max(end,x.end)}flush();return out
 }
 function inLocalHost(){return (location.protocol==='dsh-app:'&&location.hostname==='app')||(/^https?:$/.test(location.protocol)&&['localhost','127.0.0.1','[::1]'].includes(location.hostname))}
 function errorText(error){
  const code=error?.code||error?.message
  if(code==='mutation_status_unknown'||code==='request_conflict')return 'Результат сохранения не подтверждён. Календарь обновляется; проверьте запись перед повтором.'
  if(code==='conflict'||code==='409')return 'Запись была изменена в другом окне или агентом. Обновите календарь и повторите.'
  if(code==='not_found')return 'Запись больше не существует. Обновите календарь.'
  if(code==='protected')return 'Это событие управляется источником расписания.'
  if(['storage','unavailable','503','local','origin','403'].includes(code))return 'Локальное ядро недоступно. Проверьте запуск ASTRID и обновите календарь.'
  if(code==='busy'||code==='429')return 'Ядро занято. Дождитесь завершения текущего действия.'
  if(code==='invalid')return 'Проверьте заполненные поля.'
  if(code==='calendar_invalid'&&error?.detail)return String(error.detail)
  if(error?.message&&/[а-яё]/i.test(error.message))return String(error.message)
  return 'Локальная база недоступна. Проверьте запуск ядра ASTRID.'
 }
 async function request(action,data={},signal){
  if(requestOverride)return requestOverride(action,data,signal)
  if(!inLocalHost())throw Error('Календарь доступен только в локальной оболочке ASTRID.')
  let r
  try{r=await fetch('/api/astrid-local/v1',{method:'POST',headers:{'Content-Type':'application/json','X-Astrid-Local':location.protocol==='dsh-app:'?'desktop-v1':'1'},body:JSON.stringify({op:'calendar',action,...data}),redirect:'error',cache:'no-store',signal:signal||AbortSignal.timeout?.(16000)})}
  catch(error){
   if(['event_create','event_update','event_delete','task_create','task_update','task_delete','series_commit'].includes(action)){
    const uncertain=new Error('mutation_status_unknown');uncertain.code='mutation_status_unknown';throw uncertain
   }throw error
  }
  let j;try{j=await r.json()}catch{throw Error('Локальное ядро не ответило в формате календаря.')}
  if(!r.ok||!j.ok){let e=new Error(j.detail||j.error||'Ошибка '+r.status);e.code=j.error||String(r.status);e.detail=j.detail;throw e}
  return j.value
 }
 const css=`
.calx{--c-surface:#101012;--c-panel:#1c1c1f;--c-ink:#f2f2f4;--c-muted:#a8a8b2;--c-border:#3b3b40;--c-hot:#e8e8e8;--c-norm:#303035;min-width:0;color:var(--c-ink);display:flex;flex-direction:column;gap:14px}
.calx *{box-sizing:border-box;min-width:0}.calx p{margin:0}.calx .cx-title{font-size:clamp(23px,3cqw,35px);font-weight:550;letter-spacing:-.7px;line-height:1.13}
.calx .cx-cap{font:11px/1.3 "IBM Plex Mono",Consolas,monospace;letter-spacing:.11em;text-transform:uppercase;color:var(--c-muted)}
.calx .cx-body{display:grid;grid-template-columns:minmax(0,1fr) clamp(224px,25%,310px);gap:12px;align-items:start}
.calx .cx-main,.calx .cx-aside{background:var(--c-panel);border:1px solid #2e2e33;border-radius:20px;overflow:hidden}
.calx .cx-aside{padding:18px;display:flex;flex-direction:column;gap:12px;position:sticky;top:8px;max-height:80vh;overflow:auto;scrollbar-width:thin}
.calx .cx-controls{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:16px 18px 4px}
.calx .cx-nav,.calx .cx-actions,.calx .cx-week-title{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.calx button{min-height:34px;border-radius:9px!important;border:1px solid var(--c-border);font-size:12px;font-weight:500;line-height:1.2}
.calx button:focus-visible,.calx input:focus-visible,.calx select:focus-visible,.calx textarea:focus-visible{outline:2px solid #e8e8e8;outline-offset:2px}
.calx button:disabled{opacity:.42;cursor:not-allowed}
.calx .cx-nav button{padding:8px 11px}.calx .cx-segment{display:flex;gap:3px;padding:3px;border:1px solid var(--c-border);border-radius:11px;background:#151518}
.calx .cx-segment button{padding:7px 10px;background:transparent;border-color:transparent}.calx .cx-segment button[aria-pressed=true]{background:#f2f2f4;color:#101012;border-color:#f2f2f4}
.calx .cx-zonebar{display:flex;align-items:end;justify-content:space-between;gap:12px;padding:10px 18px 14px;flex-wrap:wrap}
.calx .cx-zonebar .cx-cap{display:block;margin-bottom:4px}.calx select,.calx input,.calx textarea{border:1px solid var(--c-border);border-radius:8px;background:#26262a;padding:8px 9px;font:inherit;min-height:34px;color:inherit}
.calx .cx-zones{display:flex;align-items:end;gap:8px;flex-wrap:wrap}.calx .cx-zones>label{display:flex;flex-direction:column;gap:6px;max-width:185px;letter-spacing:0;text-transform:none;font-size:12px}
.calx .cx-month{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));border-top:1px solid var(--c-border);border-left:1px solid var(--c-border);margin:0 12px 12px;border-radius:12px;overflow:hidden}
.calx .cx-dow{text-align:center;padding:9px 1px;color:#b8b8c2;background:#202023;border-right:1px solid var(--c-border);border-bottom:1px solid var(--c-border);font:11px monospace;text-transform:uppercase;letter-spacing:.05em}
.calx .cx-mobile-count{display:none}.calx .cx-day{background:#1b1b1e;border-bottom:1px solid var(--c-border);border-right:1px solid var(--c-border);min-height:106px;display:flex;flex-direction:column;gap:3px;padding:6px 5px 8px;overflow:hidden}
.calx .cx-day.outside{background:#171719;color:#83838e}.calx .cx-day.selected{box-shadow:inset 0 0 0 1px #d7d7d7;background:#252525}
.calx .cx-day-head{display:flex;align-items:center;justify-content:space-between}
.calx .cx-day-number{height:28px;min-height:28px;width:28px;flex:none;border:0!important;border-radius:8px!important;font:15px/1 monospace;padding:0;background:transparent}
.calx .cx-day-number[aria-current=date]{background:#f2f2f4;color:#101012}.calx .cx-day-add{height:27px;min-height:27px;width:25px;padding:0;font:18px/1 monospace;background:transparent;border-color:transparent;color:#9e9ea6}
.calx .cx-day-add:hover{background:#3a3a40;color:#fff}
.calx .cx-chip{display:block;width:100%;text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-height:22px;padding:4px 5px;background:#2c2c32;border:1px solid #565656;border-radius:5px!important;font-size:11px}.calx .cx-chip.task{border-color:#e8e8e8;background:#2b2b2b}.calx .cx-chip.done{opacity:.6;text-decoration:line-through}
.calx .cx-chip .cx-chiptime{font:11px monospace;color:#d0d0da;margin-right:4px}.calx .cx-more{background:transparent;color:#c2c2cc;min-height:18px;text-align:left;border:0;padding:2px;font-size:11px}
.calx .cx-aside .daybig{font-size:48px;line-height:.98;font-weight:250;letter-spacing:-.05em}.calx .cx-aside .cx-daylabel{font-size:18px;line-height:1.2}.calx .cx-aside .cx-daydesc{border-bottom:1px solid var(--c-border);padding-bottom:12px}
.calx .cx-agenda-row{border:1px solid #39393e;border-radius:10px;background:#252529;display:grid;grid-template-columns:auto minmax(0,1fr);align-items:start;gap:7px;padding:9px}
.calx .cx-agenda-row button:first-child{padding:0;border:0;background:transparent;min-height:21px;text-align:left}.calx .cx-agenda-row .cx-check{width:24px;height:24px;border:1px solid #8e8e9b!important;text-align:center!important;border-radius:7px!important;color:#fff}
.calx .cx-agenda-record{display:flex;flex-direction:column;align-items:flex-start;gap:6px;background:transparent;border:0;padding:0;min-height:0;text-align:left;line-height:1.3;overflow-wrap:anywhere}.calx .cx-agenda-record b{font-size:13px;font-weight:600}.calx .cx-agenda-record.done b{text-decoration:line-through;color:#9f9fa9}
.calx .cx-muted{color:var(--c-muted);font-size:12px;line-height:1.45}.calx .cx-status{padding:9px 12px;min-height:35px;background:#242428;border:1px solid #38383d;border-radius:10px;font-size:12px;display:flex;align-items:center;justify-content:space-between;gap:8px}
.calx .cx-status.error{background:#292929;border-color:#a1a1a1;color:#f2f2f2}
.calx .cx-scroll{overflow:auto;scrollbar-width:thin;max-height:65vh;min-height:320px;border-top:1px solid var(--c-border);margin:0 12px 12px;border-radius:9px}
.calx .cx-timeline{--cx-cols:7;display:grid;grid-template-columns:48px repeat(var(--cx-cols),minmax(85px,1fr));min-width:calc(48px + var(--cx-cols) * 85px);grid-template-rows:auto auto 1344px}
.calx .cx-time-title,.calx .cx-day-title,.calx .cx-label-all,.calx .cx-all-day{background:#202024;border-right:1px solid var(--c-border);border-bottom:1px solid var(--c-border);padding:7px 5px}
.calx .cx-time-title,.calx .cx-day-title{position:sticky;top:0;z-index:4;height:48px;min-height:48px;text-align:center}
.calx .cx-day-title button{border:0;width:100%;padding:5px 2px;background:transparent;font:12px monospace}.calx .cx-day-title.selected{background:#303030}
.calx .cx-all-day{display:flex;flex-direction:column;gap:3px;min-height:34px;max-height:124px;overflow:auto}.calx .cx-all-day,.calx .cx-label-all{position:sticky;top:48px;z-index:3}
.calx .cx-label-all{font:11px monospace;color:#b8b8c2;text-align:center}
.calx .cx-times{position:relative;background:#18181c;grid-row:3;color:#b3b3be}.calx .cx-times span{position:absolute;right:5px;font:11px monospace;transform:translateY(-50%)}
.calx .cx-hourcol{position:relative;background:#1a1a1e;border-right:1px solid var(--c-border);background-image:linear-gradient(to bottom,#39393e 1px,transparent 1px);background-size:100% 56px}
.calx .cx-hourcol.selected{background-color:#272727}
.calx .cx-hour-add{position:absolute;left:0;right:0;width:100%;height:56px;opacity:0;border:0;background:transparent;border-radius:0!important}.calx .cx-hour-add:hover,.calx .cx-hour-add:focus-visible{opacity:1;background:#ffffff0b}
.calx .cx-event-block{position:absolute;white-space:normal;overflow:hidden;text-overflow:ellipsis;text-align:left;padding:4px 6px;display:flex;flex-direction:column;align-items:start;justify-content:flex-start;z-index:1;min-height:14px;border:1px solid #757575;border-radius:7px!important;background:#393941;font-size:11px;line-height:1.2;overflow-wrap:anywhere}
.calx .cx-event-block.task{background:#373737;border-color:#909090;border-color:#909090}.calx .cx-event-block.done{opacity:.6;text-decoration:line-through}
.calx .cx-event-block.short{display:block;white-space:nowrap;text-overflow:ellipsis;padding:3px 4px;line-height:1.2}.calx .cx-event-block.short small{display:inline;margin-right:3px}.calx .cx-event-block:focus-visible,.calx .cx-event-block:hover{z-index:5;min-height:45px}
.calx .cx-nowline{position:absolute;left:0;right:0;height:2px;background:#e8e8e8;z-index:2;pointer-events:none}
.calx .cx-modal{width:min(520px,calc(100vw - 32px));max-height:calc(100dvh - 32px);overflow:auto;background:#202024;border:1px solid #45454c;border-radius:19px;color:#f2f2f4;padding:22px;gap:13px}
.calx .cx-modal::backdrop{background:#000b}.calx .cx-modal form{display:flex;flex-direction:column;gap:13px}
.calx .cx-modal h2{margin:0;font-size:24px;font-weight:600}.calx .cx-field{display:flex;flex-direction:column;gap:5px;letter-spacing:0;text-transform:none;font:12px/1.3 "Segoe UI",sans-serif}
.calx .cx-field :is(input,textarea,select){width:100%;font-size:14px}.calx .cx-field textarea{min-height:75px;resize:vertical}
.calx .cx-field-row{display:grid;grid-template-columns:1fr 1fr;gap:10px}.calx .cx-checkbox{display:flex;align-items:center;gap:8px;font-size:13px;letter-spacing:0;text-transform:none;cursor:pointer}
.calx .cx-checkbox input{min-height:0;accent-color:#e8e8e8}.calx .cx-danger{color:#f2f2f2;border-color:#828282}.calx .cx-btn-primary{background:#f0f0f3;color:#101012;border-color:#f0f0f3;font-weight:650}.calx .cx-btn-primary:hover{background:#dedee4}
.calx .cx-doc-review{max-height:260px;overflow:auto;border:1px solid var(--c-border);border-radius:8px;padding:10px;display:flex;flex-direction:column;gap:6px}
@container(max-width:1100px){.calx .cx-body{grid-template-columns:minmax(0,1fr) 225px}.calx .cx-day{min-height:90px;padding:4px 3px}.calx .cx-aside{padding:14px}}
@container(max-width:850px){.calx .cx-body{grid-template-columns:1fr}.calx .cx-aside{max-height:none;position:static}.calx .cx-day{min-height:92px}}
@container(max-width:590px){.calx .cx-controls,.calx .cx-zonebar{padding:12px 10px}.calx .cx-month,.calx .cx-scroll{margin:0 6px 6px}.calx .cx-day{min-height:62px;padding:3px 2px;gap:1px}.calx .cx-chip{display:none}.calx .cx-mobile-count{display:block;text-align:center;font:11px/1 monospace;color:#d4d4de;margin:4px auto}.calx .cx-more{display:none}.calx .cx-chiptime{display:none}.calx .cx-day-add{display:none}.calx .cx-day-number{width:100%;height:34px;min-height:34px;font-size:13px}.calx .cx-more{font-size:11px}.calx .cx-field-row{grid-template-columns:1fr}.calx .cx-zonebar .cx-zones>label{max-width:140px}}
/* FRID: a single, padded calendar/agenda work surface; neutral day marks. */
.calx{--c-surface:#101010;--c-panel:#181818;--c-ink:#f2f2f2;--c-muted:#aaa;--c-border:#363636;--c-hot:#e8e8e8;--c-norm:#303030;gap:12px}
.calx .cx-body{grid-template-columns:minmax(0,1.9fr) minmax(230px,1fr);gap:0;align-items:stretch;border:1px solid #444;border-radius:20px;overflow:hidden;background:#181818}
.calx .cx-main,.calx .cx-aside{border:0;border-radius:0;background:#181818}
.calx .cx-main{padding:18px 22px 16px}
.calx .cx-aside{position:static;max-height:none;overflow:visible;border-left:1px solid #363636;padding:24px;gap:14px;align-self:stretch}
.calx .cx-controls{padding:0 0 11px;border-bottom:1px solid #363636;align-items:center}
.calx .cx-title{font-size:22px;font-weight:680;letter-spacing:-.02em}
.calx .cx-nav button{background:transparent!important;border-color:transparent!important;padding:5px 8px;min-height:30px}
.calx .cx-nav button:hover{background:#333!important}
.calx .cx-zonebar{padding:10px 0 12px;gap:8px;align-items:center}
.calx .cx-zones>label{font-size:11px;gap:3px}.calx .cx-zones input{width:128px;padding:6px 8px;font-size:11px;min-height:30px;background:#202020}
.calx .cx-actions{gap:4px}.calx .cx-actions>button{padding:6px 8px;font-size:11px;min-height:30px}
.calx .cx-segment{border-radius:9px;padding:3px;gap:2px}.calx .cx-segment button{padding:5px 8px;font-size:11px;min-height:27px}
.calx .cx-segment button[aria-pressed=true],.calx .cx-segment button[aria-pressed=true]:hover{background:#ededed;color:#171717;border-color:#ededed;transition:none}
.calx .cx-month{margin:0;border:0;border-radius:0;gap:4px}
.calx .cx-dow{background:transparent;border:0;padding:3px 1px 9px;color:#a6a6a6}
.calx .cx-day{position:relative;display:block;min-height:clamp(67px,9vh,105px);padding:0;border:1px solid #333;border-radius:7px;background:#1a1a1a}
.calx .cx-day.outside{background:#1a1a1a;color:#a1a1a1}.calx .cx-day.selected{box-shadow:none;background:#ebebeb;border-color:#ebebeb;color:#171717}
.calx .cx-day-head{position:absolute;inset:0}.calx .cx-day-number{position:absolute;inset:0;width:100%;height:100%;display:flex;align-items:flex-start;justify-content:flex-start;padding:7px 9px;border:0!important;border-radius:6px!important;color:inherit;background:transparent;font-size:13px;font-weight:450}
.calx .cx-day-number[aria-current=date]{background:transparent;color:inherit;text-decoration:underline;text-underline-offset:3px}
.calx .cx-day.selected .cx-day-number{font-weight:750;color:#161616}
.calx .cx-day:hover:not(.selected){border-color:#626262;background:#232323}
.calx .cx-day-number:hover{background:transparent!important}
.calx .cx-day-add{display:block;position:absolute;right:4px;top:3px;z-index:2;opacity:0;min-height:23px;width:24px;color:inherit;border:0;background:transparent}
.calx .cx-day:hover .cx-day-add,.calx .cx-day-add:focus-visible{opacity:1}.calx .cx-day-add:hover{background:#8884!important;color:inherit}




.calx .cx-daydesc{padding-bottom:10px;border:0}.calx .cx-inspect-date{display:flex;align-items:end;gap:9px;margin:7px 0 5px}
.calx .cx-aside .daybig{font-size:45px;font-weight:700;letter-spacing:-.04em;line-height:1}.calx .cx-daylabel{font-size:13px;color:#ccc;padding-bottom:3px}
.calx .cx-agenda-row{border:0;border-bottom:1px solid #343434;border-radius:0;background:transparent;grid-template-columns:58px minmax(0,1fr);padding:11px 0;gap:8px;align-items:start}
.calx .cx-agenda-clock{font:11px monospace;color:#d7d7d7;padding-top:4px}.calx .cx-agenda-row .cx-check{width:15px;height:15px;min-height:15px;border-radius:4px!important;display:grid;place-items:center;line-height:1;font-size:11px;padding:0;margin-top:3px}
.calx .cx-agenda-record{background:transparent!important;padding:0!important;min-height:0;border:0!important;gap:4px}
.calx .cx-agenda-record b{font-size:13px;font-weight:650}.calx .cx-agenda-record small{font-size:11px}
.calx .cx-agenda-record:hover b{text-decoration:underline}
.calx .cx-assistant{margin-top:auto;display:flex;flex-direction:column;gap:9px;padding-top:12px}



.calx .cx-status.error,.calx .cx-danger{background:#292929;border-color:#8c8c8c;color:#f2f2f2}
.calx .cx-scroll{margin:0;max-height:62vh;border:1px solid #343434;border-radius:9px}.calx .cx-day-title.selected{background:#303030}
.calx .cx-hourcol.selected{background-color:#272727}.calx .cx-chip.task{background:#303030;border-color:#999}.calx .cx-event-block.task{background:#373737;border-color:#909090}.calx .cx-nowline{background:#ededed}
.calx .cx-modal{background:#1b1b1b;border-color:#4a4a4a;border-radius:15px}.calx .cx-checkbox input{accent-color:#e8e8e8}.calx :is(button,input,select,textarea):focus-visible{outline-color:#fff}
@container(max-width:850px){.calx .cx-body{grid-template-columns:1fr}.calx .cx-main{padding:16px}.calx .cx-aside{border-left:0;border-top:1px solid #363636;padding:18px}.calx .cx-day{min-height:80px}}
@container(max-width:540px){.calx .cx-main{padding:10px}.calx .cx-aside{padding:14px}.calx .cx-day{min-height:53px;padding:0;border-radius:5px}.calx .cx-day-number{width:100%;height:100%;padding:5px;font-size:12px}.calx .cx-day-add{display:none}.calx .cx-month{gap:3px}.calx .cx-zonebar{padding:7px 0}.calx .cx-agenda-row{grid-template-columns:50px minmax(0,1fr)}}

/* No event rails, colored bars, dots or ornamental boxes. */
.calx .cx-cell-entries{position:absolute;left:8px;right:8px;top:31px;display:flex;flex-direction:column;gap:4px;pointer-events:none;color:#b9b9b9}
.calx .cx-cell-entries span,.calx .cx-cell-entries small{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font:11px/1.35 "Segoe UI",sans-serif}
.calx .cx-cell-entries .done{text-decoration:line-through;color:#a6a6a6}
.calx .cx-day.selected .cx-cell-entries,.calx .cx-day.selected .cx-cell-entries .done,.calx .cx-day.selected .cx-cell-entries small{color:#111}
.calx .cx-agenda-row{grid-template-columns:58px minmax(0,1fr);gap:10px;padding:11px 0;border-bottom:1px solid #303030}
.calx .cx-agenda-row.task{grid-template-columns:58px 15px minmax(0,1fr)}
.calx .cx-agenda-record{border:0!important;background:transparent!important}
.calx .cx-chip,.calx .cx-chip.task{border:0!important;border-radius:3px!important;background:transparent!important;padding:5px 3px;color:inherit}
.calx .cx-event-block,.calx .cx-event-block.task{border:0!important;border-radius:4px!important;background:#343434;border-left:0!important}
.calx .cx-event-block.task{background:#3e3e3e}
.calx .cx-scroll{border:0;border-radius:0}
.calx .cx-segment{border:0;background:transparent}
.calx .cx-assistant{border:0;padding-top:12px}
.calx .cx-assistant>button{background:#ededed;color:#171717}
.calx .cx-daydesc{border:0;padding-bottom:0}
@container(max-width:540px){.calx .cx-cell-entries{left:5px;right:5px;top:23px;gap:2px}.calx .cx-cell-entries span:nth-child(n+2),.calx .cx-cell-entries small{display:none}.calx .cx-agenda-row{grid-template-columns:50px minmax(0,1fr)}.calx .cx-agenda-row.task{grid-template-columns:50px 15px minmax(0,1fr)}}
/* Month is one calendar grid, not 35 decorative nested cards. */
.calx .cx-month{gap:0}
.calx .cx-day,.calx .cx-day.outside{border:0;border-right:1px solid #303030;border-bottom:1px solid #303030;border-radius:0;background:transparent}
.calx .cx-day:nth-child(7n){border-right:0}
.calx .cx-day.selected{background:#ebebeb;border-color:#303030;border-radius:0}
.calx .cx-day:hover:not(.selected){background:#242424;border-color:#303030}
.calx .cx-day-number{border-radius:0!important}

/* CURRENT desktop / ORBIT compact mobile; one quiet grid, no event rails. */
.calx{--c-panel:#1d1d1d;--c-border:#444;--c-surface:#151515;--c-muted:#bababa}
.calx .cx-title{font-size:clamp(34px,4vw,48px);font-weight:650;letter-spacing:-.05em}
.calx .cx-body{border-color:#565656;border-radius:25px;background:#1b1b1bd9;box-shadow:0 12px 45px #0002}
.calx .cx-main,.calx .cx-aside{background:#1b1b1b}
.calx .cx-aside{border-left-color:#4b4b4b}
.calx .cx-segment{border:1px solid #444;border-radius:24px;background:#131313;padding:4px;gap:2px}
.calx .cx-segment button{border-radius:18px!important;padding:6px 12px}
.calx :is(.cx-controls,.cx-zonebar,.cx-actions,.cx-assistant) button{border-radius:20px!important}
.calx :is(input:not([type=checkbox]),select){border-radius:18px}
.calx .cx-day,.calx .cx-day.outside{background:#242424;border-color:#414141}
.calx .cx-day.selected{background:#efefef;color:#171717;border-color:#fff}
.calx .cx-event-block,.calx .cx-event-block.task{border-left:0!important}
.calx .cx-modal{border-radius:24px;background:#202020}
.calx .cx-body:has(.cx-timeline){grid-template-columns:1fr}
.calx .cx-body:has(.cx-timeline) .cx-aside{border-left:0;border-top:1px solid #444}
@container(max-width:850px){.calx .cx-body{grid-template-columns:1fr}.calx .cx-aside{border-left:0;border-top:1px solid #414141}}
@container(max-width:540px){
 .calx{--c-panel:#1d1e22;--c-border:#44454a;--c-surface:#17181b}
 .calx .cx-title{font-size:31px}
 .calx .cx-body{background:#1d1e22;border-color:#45464a;border-radius:20px}
 .calx .cx-main,.calx .cx-aside{background:#1d1e22}
 .calx .cx-month{gap:0}
 .calx .cx-day:not(.selected){background:#232428}
 .calx .cx-day.selected{background:#f0f0f0;color:#171717}
 .calx .cx-day{min-height:62px}
 .calx .cx-segment{padding:3px;gap:2px}
 .calx .cx-segment button{padding:6px 7px;min-height:31px}
 .calx .cx-zonebar{gap:8px}
 .calx .cx-zones input{width:125px;max-width:100%}
}
@media(prefers-reduced-motion:reduce){.calx *{transition:none!important}}
`;
 function Calendar({selected,onSelected,createSignal=0,transfer,searchQuery='',requestedMode,requestSignal=0,bot}){
   const initialTz=defaultZone()
   const [tz,setTZ]=useState(initialTz),[zoneInput,setZoneInput]=useState(initialTz),[mode,setMode]=useState(()=>['month','week','day'].includes(requestedMode)?requestedMode:['month','week','day'].includes(stored('view','month'))?stored('view','month'):'month')
   const [date,setDate]=useState(()=>validDay(selected)?selected:validDay(stored('date',''))?stored('date',''):dateInZone(new Date(),initialTz)),[filter,setFilter]=useState('all')
   const [now,setNow]=useState(()=>new Date()),[rows,setRows]=useState([]),[status,setStatus]=useState({kind:'loading',text:'Загрузка локального календаря…'})
   const [refresh,refetch]=useState(0),[form,setForm]=useState(null),[busy,setBusy]=useState(false),[formError,setFormError]=useState(''),[mutationNotice,setMutationNotice]=useState('')
   const modal=useRef(null),scroll=useRef(null),loadGen=useRef(0),currentRange=useRef(null),lastCreate=useRef(createSignal),alive=useRef(true),mutationLock=useRef(false)
   const range=useMemo(()=>layoutRange(date,mode),[date,mode]);
   const today=dateInZone(now,tz),todayMinute=minute(timeInZone(now,tz));
   const rangeKey=tz+'|'+range.start+'|'+range.end;
   useEffect(()=>{alive.current=true;const t=setInterval(()=>setNow(new Date()),30000);return()=>{alive.current=false;clearInterval(t)}},[])
   useEffect(()=>{if(validDay(selected)&&selected!==date)setDate(selected)},[selected])
   useEffect(()=>{remember('view',mode);remember('tz',tz)},[mode,tz]);useEffect(()=>{if(['month','week','day'].includes(requestedMode))setMode(requestedMode)},[requestSignal,requestedMode])
   useEffect(()=>{const update=()=>refetch(v=>v+1);window.addEventListener('astrid:data',update);const timer=setInterval(()=>{if(document.visibilityState!=='hidden')update()},15000);return()=>{window.removeEventListener('astrid:data',update);clearInterval(timer)}},[])
   useEffect(()=>{
    let controller=new AbortController(),generation=++loadGen.current,previous=currentRange.current;
    if(previous!==rangeKey){setRows([]);setStatus({kind:'loading',text:'Загрузка локального календаря…'})}
    const timer=setTimeout(()=>controller.abort('timeout'),12000)
    request('range',{start:range.start,end:range.end,timezone:tz},controller.signal).then(result=>{
     if(generation!==loadGen.current)return;
     currentRange.current=rangeKey;setRows(normalize(result));setStatus({kind:'ready',text:'Календарь синхронизирован с локальной базой'})
    }).catch(error=>{
     if(generation!==loadGen.current||controller.signal.aborted&&controller.signal.reason!=='timeout')return
     setStatus({kind:'error',text:controller.signal.reason==='timeout'?'Локальная база не ответила. Повторите запрос.':errorText(error)})
    }).finally(()=>clearTimeout(timer))
    return()=>{loadGen.current++;clearTimeout(timer);controller.abort()}
   },[rangeKey,refresh]);
   useEffect(()=>{if(mode!=='month'&&scroll.current)scroll.current.scrollTop=Math.max(0,((date===today?todayMinute/60:8)-2)*56)},[mode,rangeKey]);
   useEffect(()=>{if(form){if(!modal.current?.open)modal.current?.showModal()}else if(modal.current?.open)modal.current.close()},[!!form])
   useEffect(()=>{if(createSignal!==lastCreate.current){lastCreate.current=createSignal;startCreate('event',date)}},[createSignal])
   const setDay=s=>{if(!validDay(s))return;setDate(s);remember('date',s);onSelected?.(s)}
   const jump=n=>setDay(mode==='month'?addMonth(date,n):add(date,n*(mode==='week'?7:1)))
   const updateField=(key,value)=>setForm(f=>({...f,[key]:value}))
   const term=searchQuery.trim().toLocaleLowerCase('ru');const current=rows.filter(r=>(filter==='all'||r.kind===filter)&&(!term||[r.title,r.location,r.description,r.project,r.group,r.source].filter(Boolean).join(' ').toLocaleLowerCase('ru').includes(term)))
   const selectedRows=dayRows(current,date),noDate=current.filter(x=>x.kind==='task'&&!x.date)
   const isReady=status.kind==='ready';
   const cx=(c,...a)=>h('div',{className:c},...a),muted=t=>h('p',{className:'cx-muted'},t),cap=t=>h('span',{className:'cx-cap'},t)
   const btn=(title,fn,c='',props={})=>h('button',{type:'button',onClick:fn,className:c,...props},title)
   const primary=(title,fn,props={})=>btn(title,fn,'cx-btn-primary',props)
   function startCreate(kind,d,min){
    setFormError('')
    if(!isReady){setMutationNotice('Дождитесь подключения к локальной базе.');return}
    const t=min===undefined?600:min
    setForm(kind==='event'?{kind,requestId:uuid(),title:'',date:d,start:isoAt(d,t),end:isoAt(d,t+60),timezone:tz,allDay:false,location:'',description:''}:{kind,requestId:uuid(),title:'',date:d,time:min===undefined?'':isoAt(d,t).slice(11,16),minutes:30,done:false})
   }
   function edit(record){
    setFormError('')
    if(record.kind==='task'){
     setForm({kind:'task',id:record.id,revision:record.revision,title:record.title,date:record.date||'',time:record.time||'',minutes:record.minutes??0,done:!!record.done})
    }else{
     setForm({kind:'event',id:record.id,revision:record.revision,title:record.title,allDay:!!record.allDay,timezone:record.eventTimezone||record.timezone||tz,
      start:record.allDay?dayPart(record.originalStart||record.start):String(record.originalStart||record.start).slice(0,16),end:record.allDay?dayPart(record.originalEnd||record.end):String(record.originalEnd||record.end).slice(0,16),
      originalStart:record.originalStart,originalEnd:record.originalEnd,originalTZ:record.eventTimezone||record.timezone||tz,originalAllDay:!!record.allDay,
      startOffset:String(record.originalStart||'').match(/[+-]\d{2}:\d{2}$/)?.[0]||'',endOffset:String(record.originalEnd||'').match(/[+-]\d{2}:\d{2}$/)?.[0]||'',location:record.location||'',description:record.description||'',readonly:record.editable===false,recurring:!!record.recurring,source:record.source,group:record.group,subgroup:record.subgroup})
    }
   }
   function cancel(){if(busy)return;setForm(null);setFormError('')}
   async function mutate(action,data){
    if(mutationLock.current||!isReady)return;
    mutationLock.current=true;setBusy(true);setFormError('');setMutationNotice('')
    try{await request(action,data);if(!alive.current)return;setForm(null);setMutationNotice('Изменения сохранены в локальной базе');refetch(n=>n+1);window.dispatchEvent(new Event('astrid:data'))}
    catch(error){if(!alive.current)return;setFormError(errorText(error));setMutationNotice(errorText(error));if(['conflict','409','not_found','mutation_status_unknown','request_conflict'].includes(error?.code||error?.message))refetch(n=>n+1)}
    finally{mutationLock.current=false;if(alive.current)setBusy(false)}
   }
   function submit(e){
    e.preventDefault();if(!form||form.readonly||busy||!isReady)return
    if(!form.title.trim()){setFormError('Введите название.');return}
    let fields;
    if(form.kind==='event'){
      if(!form.start||!form.end){setFormError('Укажите начало и конец события.');return}
      if(!zoneOK(form.timezone)){setFormError('Укажите действительный часовой пояс IANA.');return}
      fields={title:form.title.trim(),start:form.start,end:form.end,timezone:form.timezone,allDay:!!form.allDay,location:form.location.trim(),description:form.description.trim()};
      // Retain original offset through an ambiguous DST hour when only title, place or description changes.
      if(!form.allDay){
        for(const k of ['start','end']){
          const opts=wallOffsets(form[k],form.timezone);
          if(!opts.length){setFormError('Выбранное местное время не существует в этом часовом поясе.');return}
          const off=opts.length===1?opts[0]:form[k+'Offset'];
          if(!opts.includes(off)){setFormError('Укажите смещение для повторяющегося часа.');return}
          const original=form[k==='start'?'originalStart':'originalEnd'];
          if(form.originalAllDay===false&&form.originalTZ===form.timezone&&original&&String(original).slice(0,16)===form[k]&&String(original).endsWith(off))fields[k]=original;
          else fields[k]=form[k]+off;
        }
        if(!(Date.parse(fields.start)<Date.parse(fields.end))){setFormError('Конец должен быть позже начала.');return}
      }else if(fields.start>=fields.end){setFormError('Конечный день не включается и должен быть позже начального.');return}
    }else{
      fields={title:form.title.trim(),date:form.date,time:form.time,minutes:Number(form.minutes),done:!!form.done}
      if(!Number.isInteger(fields.minutes)||fields.minutes<0||fields.minutes>1440){setFormError('Продолжительность — от 0 до 1440 минут.');return}
      if(!fields.date){setFormError('Для календарной задачи укажите дату.');return}
    }
    const data=form.id===undefined?{fields,request_id:form.requestId}:{fields,id:form.id,revision:form.revision}
    mutate(form.kind+(form.id===undefined?'_create':'_update'),data)
   }
   function toggle(record){if(isReady&&!busy)mutate('task_update',{id:record.id,revision:record.revision,fields:{done:!record.done}})}
   function changeAllDay(checked){
    setForm(f=>{let first=dayPart(f.start),last=dayPart(f.end);if(!validDay(first))first=date;if(!validDay(last))last=first;let end=checked?add(last,clock(f.end)==='00:00'?0:1):add(last,-1)+'T11:00';if(checked&&end<=first)end=add(first,1);if(!checked&&end<=first+'T10:00')end=first+'T11:00';return {...f,allDay:checked,start:checked?first:first+'T10:00',end,startOffset:'',endOffset:''}})
   }
   function field(label,key,type='text',opts={}){return h('label',{className:'cx-field'},label,h(type==='textarea'?'textarea':'input',{name:key,type:type==='textarea'?undefined:type,value:form[key]??'',onChange:e=>{const val=e.target.value;setForm(f=>({...f,[key]:val,...(['start','end'].includes(key)?{[key+'Offset']:''}:key==='timezone'?{startOffset:'',endOffset:''}:{})}))},disabled:busy||form.readonly,...opts}))}
   function checkbox(label,key,onChange){return h('label',{className:'cx-checkbox'},h('input',{type:'checkbox',checked:!!form[key],onChange:e=>onChange?onChange(e.target.checked):updateField(key,e.target.checked),disabled:busy||form.readonly||key==='allDay'&&form.recurring}),label)}
   function offsetField(k){if(form.allDay||form.readonly)return null;const offsets=wallOffsets(form[k],form.timezone);if(offsets.length<2)return null;return h('label',{className:'cx-field'},(k==='start'?'Начало':'Конец')+' · повторяющийся час',h('select',{value:form[k+'Offset']||'',onChange:e=>updateField(k+'Offset',e.target.value),required:true,disabled:busy},h('option',{value:''},'Выберите смещение UTC'),...offsets.map(o=>h('option',{key:o,value:o},'UTC'+o))))}
   function openTools(kind){
     setFormError('');setForm({kind,feed:'',sources:[],source:'',plan:null,message:'',filename:'',payload:''});
     if(kind==='export'){request('calendar_sources').then(r=>{if(alive.current)setForm(f=>f?.kind==='export'?{...f,sources:r.sources||[],source:r.sources?.[0]?.key||''}:f)}).catch(e=>{if(alive.current)setFormError(errorText(e))})}
   }
   async function submitTool(e){
     e.preventDefault();if(busy||!isReady)return
     let values=new FormData(e.currentTarget);setBusy(true);setFormError('')
     try{
      if(form.kind==='export'){const r=await request('ics_export',{source:form.source});setForm(f=>({...f,message:'Событий и серий: '+r.count+'. Файл: '+r.path}));return}
      if(form.plan){const r=await request('series_commit',{payload:form.payload,token:form.plan.token});setForm(null);setMutationNotice(r.message||'Расписание сохранено');refetch(n=>n+1);window.dispatchEvent(new Event('astrid:data'));return}
      const file=values.get('file');if(!file||!file.size||file.size>262144)throw Error('Выберите файл .ics размером до 256 КиБ.')
      const text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());const payload=JSON.stringify({mode:'import',feed:form.feed.trim(),text});
      const plan=await request('series_preview',{payload});setForm(f=>({...f,plan,payload}))
     }catch(e){setFormError(errorText(e))}finally{setBusy(false)}
   }
   function toolForm(){
    return h('form',{onSubmit:submitTool},h('h2',null,form.kind==='import'?'Импорт iCalendar':'Экспорт iCalendar'),form.kind==='export'?
     h(React.Fragment,null,h('label',{className:'cx-field'},'Источник',h('select',{value:form.source,onChange:e=>updateField('source',e.target.value),disabled:busy,required:true},form.sources.map(s=>h('option',{key:s.key,value:s.key},s.label)))),muted(form.sources.length?'В файл попадут события и исключения выбранного источника.':'Нет доступных источников.'),form.message&&h('p',{role:'status',className:'cx-muted'},form.message))
     :form.plan?cx('cx-doc-review',h('b',null,form.plan.summary),...(form.plan.warnings||[]).map((w,i)=>h('p',{key:'w'+i,role:'note'},w)),...(form.plan.lines||[]).map((l,i)=>muted(l))):h(React.Fragment,null,field('Название источника','feed','text',{maxLength:70,required:true,placeholder:'Например, расписание факультета'}),h('label',{className:'cx-field'},'Файл .ics (UTF-8)',h('input',{type:'file',accept:'.ics,text/calendar',name:'file',required:true,disabled:busy})),muted('Будет показан предпросмотр, записи изменятся только после подтверждения.')),
     formError&&h('p',{role:'alert',className:'cx-status error'},formError),
     cx('cx-actions',btn('Закрыть',cancel,'',{disabled:busy}),form.plan&&btn('Назад',()=>setForm(f=>({...f,plan:null})),'',{disabled:busy}),h('button',{className:'cx-btn-primary',type:'submit',disabled:busy||(form.kind==='export'&&!form.source)||form.plan?.count===0},busy?'Обработка…':form.kind==='export'?'Сохранить ICS':form.plan?'Подтвердить':'Предпросмотр'))
    )
   }
   function editor(){
    return h('dialog',{className:'cx-modal',ref:modal,'aria-label':'Редактор календаря',onCancel:e=>{e.preventDefault();cancel()}},form&&(form.kind==='import'||form.kind==='export'?toolForm():h('form',{onSubmit:submit},
      cap(form.kind==='event'?'CALENDAR / EVENT':'CALENDAR / TASK'),
      h('h2',null,form.readonly?'Событие расписания':form.id!==undefined?'Редактировать':form.kind==='event'?'Новое событие':'Новая задача'),
      form.recurring&&!form.readonly&&muted('Меняется только выбранное событие серии; часовой пояс и тип даты сохраняются.'),form.readonly&&muted(['Источник: '+(form.source||'Расписание'),form.group,form.subgroup].filter(Boolean).join(' · ')+' · Только для просмотра.'),
      field('Название','title','text',{required:true,maxLength:180,autoFocus:!form.readonly}),
      form.kind==='event'?h(React.Fragment,null,checkbox('Весь день','allDay',changeAllDay),
       cx('cx-field-row',field('Начало','start',form.allDay?'date':'datetime-local',{required:true}),field(form.allDay?'Конец (не включая)':'Конец','end',form.allDay?'date':'datetime-local',{required:true})),
       field('Часовой пояс (IANA)','timezone','text',{required:true,placeholder:'Europe/Moscow',readOnly:form.recurring||false}),cx('cx-field-row',offsetField('start'),offsetField('end')),field('Место','location','text',{maxLength:160}),field('Описание','description','textarea',{maxLength:4000})):
       h(React.Fragment,null,cx('cx-field-row',field('Дата','date','date',{required:true}),field('Время','time','time')),field('Продолжительность, мин','minutes','number',{min:0,max:1440,required:true}),checkbox('Выполнена','done')),
      formError&&h('p',{role:'alert',className:'cx-status error'},formError),
      cx('cx-actions',form.id!==undefined&&!form.readonly&&btn('Удалить',()=>{if(confirm('Удалить '+(form.kind==='event'?'событие':'задачу')+' «'+form.title+'»?'+(form.recurring?' Остальные события серии сохранятся.':'')))mutate(form.kind+'_delete',{id:form.id,revision:form.revision})},'cx-danger',{disabled:busy||!isReady}),btn(form.readonly?'Закрыть':'Отмена',cancel,'',{disabled:busy}),!form.readonly&&h('button',{className:'cx-btn-primary',type:'submit',disabled:busy||!isReady},busy?'Сохранение…':'Сохранить'))
    )))
   }
   function chip(x,index){
     const r=x.record,t=r.kind==='task'&&!r.time?'':x.allDay?'':r.kind==='task'?r.time:clock(r.start);
     return btn(h(React.Fragment,null,t&&h('span',{className:'cx-chiptime'},t),r.title),()=>edit(r),'cx-chip '+r.kind+(r.done?' done':''),{key:r.kind+':'+r.id+':'+index,title:[r.title,x.allDay?'Весь день':t,r.location].filter(Boolean).join(' · '),'aria-label':r.title+' · '+(x.allDay?'Весь день':t)})
   }
   function month(){
    return cx('cx-month',...['Пн','Вт','Ср','Чт','Пт','Сб','Вс'].map((s,i)=>h('div',{className:'cx-dow',key:'dow'+i},s)),...range.dates.map(s=>{
     const entries=dayRows(current,s);
     return h('div',{key:s,className:'cx-day'+(s===date?' selected':'')+(s.slice(0,7)!==date.slice(0,7)?' outside':'')},
       cx('cx-day-head',btn(s.slice(-2).replace(/^0/,''),()=>setDay(s),'cx-day-number',{'aria-label':fmt(s,{day:'numeric',month:'long',year:'numeric'})+' · записей '+entries.length,'aria-current':today===s?'date':undefined,'aria-pressed':s===date}),btn('+',()=>{setDay(s);startCreate('event',s)},'cx-day-add',{disabled:!isReady,'aria-label':'Создать событие '+s})),
       cx('cx-cell-entries',...entries.slice(0,2).map((x,i)=>{const label=[x.allDay?'':pad(Math.floor(x.start/60))+':'+pad(x.start%60),x.record.title].filter(Boolean).join(' ');return h('span',{key:x.record.id+':'+i,title:label,className:x.record.done?'done':''},label)}),entries.length>2&&h('small',null,'ещё '+(entries.length-2)))
     )
    }))
   }
   function timeline(){
    const headers=range.dates.map(s=>h('div',{key:'h'+s,className:'cx-day-title'+(s===date?' selected':'')},btn(fmt(s,{weekday:'short',day:'numeric',month:'short'}),()=>setDay(s),'',{'aria-current':s===today?'date':undefined,'aria-pressed':s===date})))
    const allDays=range.dates.map(s=>h('div',{key:'ad'+s,className:'cx-all-day'},...dayRows(current,s).filter(x=>x.allDay).map(chip),primary('+',()=>{setDay(s);startCreate('task',s)},{disabled:!isReady,'aria-label':'Добавить задачу '+s,style:{alignSelf:'flex-start',width:24,minHeight:20,padding:0}})))
    const timeLabel=h('div',{className:'cx-times',key:'times'},...Array.from({length:24},(_,i)=>h('span',{key:i,style:{top:i*56+7}},pad(i)+':00')))
    const cols=range.dates.map(s=>h('div',{key:'c'+s,className:'cx-hourcol'+(s===date?' selected':'')},
     ...Array.from({length:24},(_,i)=>btn('+',()=>{setDay(s);startCreate('event',s,i*60)},'cx-hour-add',{key:'a'+i,style:{top:i*56},disabled:!isReady,'aria-label':'Создать событие '+s+' '+pad(i)+':00'})),
     ...lanes(dayRows(current,s)).map(x=>{const r=x.record;return btn(h(React.Fragment,null,h('small',{style:{fontSize:11}},pad(Math.floor(x.start/60))+':'+pad(x.start%60)),r.title),()=>edit(r),'cx-event-block '+r.kind+(r.done?' done':'')+(x.end-x.start<45?' short':''),{key:r.kind+':'+r.id,style:{top:x.start/60*56+'px',height:Math.max(14,(x.end-x.start)/60*56-2)+'px',left:'calc('+x.lane*100/x.lanes+'% + 1px)',width:'calc('+100/x.lanes+'% - 2px)'},title:r.title+' · '+(r.location||''),'aria-label':r.title})}),
     s===today&&h('div',{className:'cx-nowline',style:{top:todayMinute/60*56+'px'}})))
    return h('div',{className:'cx-scroll',ref:scroll},h('div',{className:'cx-timeline',style:{'--cx-cols':range.dates.length}},h('div',{className:'cx-time-title',key:'zone'},cap('ЧАС')),headers,h('div',{className:'cx-label-all',key:'all'},'Весь день'),allDays,timeLabel,cols))
   }
   function agendaRecord(x){
    const r=x.record
    return h('div',{className:'cx-agenda-row'+(r.kind==='task'?' task':''),key:r.kind+':'+r.id},
       h('span',{className:'cx-agenda-clock'},x.allDay?(r.kind==='event'?'Весь день':'—'):pad(Math.floor(x.start/60))+':'+pad(x.start%60)),r.kind==='task'?btn(r.done?'✓':'',()=>toggle(r),'cx-check',{'aria-label':(r.done?'Вернуть: ':'Завершить: ')+r.title,disabled:busy||!isReady}):null,
       btn(h(React.Fragment,null,h('b',null,r.title),h('small',{className:'cx-muted'},[r.kind==='task'&&r.minutes?r.minutes+' мин':null,r.location,r.editable===false?'Расписание':null,r.kind==='task'&&r.time&&!r.minutes?'Без длительности':null,x.fold?'Переход часового пояса':null].filter(Boolean).join(' · '))),()=>edit(r),'cx-agenda-record'+(r.done?' done':''))
    )
   }
   const rangeTitle=mode==='month'?capitalize(fmt(date,{month:'long',year:'numeric'})):mode==='week'?fmt(range.start,{day:'numeric',month:'long'})+' — '+fmt(add(range.end,-1),{day:'numeric',month:'long',year:'numeric'}):capitalize(fmt(date,{day:'numeric',month:'long',year:'numeric'}));
   return h('section',{className:'calx','aria-label':'Календарь ASTRID'},h('style',null,css),
     term&&cx('cx-status',h('span',{role:'status'},'Поиск в текущем диапазоне: '+searchQuery+' · '+countLabel(current.length))),
     status.kind!=='ready'&&cx('cx-status'+(status.kind==='error'?' error':''),h('span',{role:status.kind==='error'?'alert':'status'},status.text),status.kind==='error'&&btn('Повторить',()=>refetch(v=>v+1))),
     mutationNotice&&cx('cx-status',h('span',{role:'status'},mutationNotice),btn('×',()=>setMutationNotice(''),'',{'aria-label':'Закрыть уведомление'})),
     cx('cx-body',
      cx('cx-main',
        cx('cx-controls',h('h2',{className:'cx-title'},rangeTitle),
          cx('cx-actions',cx('cx-nav',btn('‹',()=>jump(-1),'',{'aria-label':'Предыдущий '+(mode==='month'?'месяц':mode==='week'?'период':'день')}),btn('Сегодня',()=>setDay(today)),btn('›',()=>jump(1),'',{'aria-label':'Следующий '+(mode==='month'?'месяц':mode==='week'?'период':'день')})),
          cx('cx-segment',...['month','week','day'].map((v,i)=>btn(['Месяц','Неделя','День'][i],()=>setMode(v),'',{key:v,'aria-pressed':mode===v}))))),
        cx('cx-zonebar',cx('cx-zones',h('label',null,'Дата',h('input',{type:'date',lang:'ru-RU',value:date,onChange:e=>setDay(e.target.value),'aria-label':'Перейти к дате'})),
         h('label',null,'Часовой пояс',h('input',{list:'cx-zone-list',value:zoneInput,onChange:e=>setZoneInput(e.target.value),onKeyDown:e=>{if(e.key==='Enter'){e.preventDefault();if(zoneOK(zoneInput.trim())){setTZ(zoneInput.trim());e.target.setCustomValidity('')}else{e.target.setCustomValidity('Введите действительный пояс IANA');e.target.reportValidity()}}},onBlur:e=>{if(zoneOK(zoneInput.trim())){setTZ(zoneInput.trim());setZoneInput(zoneInput.trim());e.target.setCustomValidity('')}else{setZoneInput(tz);e.target.setCustomValidity('')}},onFocus:e=>e.target.select(),'aria-label':'Часовой пояс (IANA)'}),h('datalist',{id:'cx-zone-list'},...Array.from(new Set([tz,'Europe/Moscow','Europe/Volgograd','Europe/Kaliningrad','Asia/Yekaterinburg','Europe/Berlin','UTC','America/New_York'])).map(s=>h('option',{key:s,value:s}))))),
         cx('cx-actions',cx('cx-segment',...['all','event','task'].map((v,i)=>btn(['Все','События','Задачи'][i],()=>setFilter(v),'',{key:v,'aria-pressed':filter===v}))),btn('Импорт ICS',()=>openTools('import'),'outline',{disabled:!isReady,title:'Импорт iCalendar','aria-label':'Импорт ICS'}),btn('Экспорт ICS',()=>openTools('export'),'outline',{disabled:!isReady,title:'Экспорт iCalendar','aria-label':'Экспорт ICS'}))),
        mode==='month'?month():timeline()),
      cx('cx-aside',cx('cx-daydesc',cx('cx-inspect-date',h('div',{className:'daybig'},date.slice(-2)),h('div',{className:'cx-daylabel'},capitalize(fmt(date,{weekday:'long'}))))),
       cx('cx-actions',primary('+ Событие',()=>startCreate('event',date),{disabled:!isReady||busy}),btn('+ Задача',()=>startCreate('task',date),'',{disabled:!isReady||busy})),
       selectedRows.length?selectedRows.map(agendaRecord):muted(!isReady?'Записи пока недоступны.':term?'В этот день нет записей по запросу.':filter!=='all'?'Нет записей выбранного типа.':'Свободный день. Можно запланировать встречу, учёбу или отдых.'),
       noDate.length?cx('',cap('БЕЗ ДАТЫ'),...noDate.map(r=>agendaRecord({record:r,allDay:true,start:0,end:1440}))):null,
       transfer&&cx('cx-assistant',btn('Обсудить день',()=>transfer('Помоги составить план на '+date+'. Используй фактические данные локального календаря через calendar_range.'))))),editor())
 }
 return {Calendar,helpers:{add,addMonth,weekStart,layoutRange,normalize,interval,dayRows,lanes,dateInZone,validDay,isoAt,zoneOK,wallOffsets},css}
}
if(typeof module==='object'&&module.exports)module.exports=AstridCalendarFactory;

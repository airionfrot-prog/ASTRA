import {invoke} from '@tauri-apps/api/core'

export type CalendarEvent = {
  id:string; revision:number; title:string; location:string; description:string;
  start:string; end:string; startUtc?:string; endUtc?:string;
  timezone:string; eventTimezone:string; originalStart:string; originalEnd:string;
  allDay:boolean; source:string; group?:string; subgroup?:string; recurring?:boolean; editable:boolean
}
export type CalendarTask = {id:string;revision:number;title:string;date:string;time:string;minutes:number|null;done:boolean}
export type CalendarRange = {events:CalendarEvent[];tasks:CalendarTask[];start:string;end:string;timezone:string}
export type CalendarMode = 'day'|'week'|'month'|'year'|'list'|'school'|'timeline'
export const MOSCOW='Europe/Moscow'
export async function calendarRpc<T>(action:string, fields:Record<string,unknown>={}):Promise<T>{
  const r=await invoke<T&{error?:string;detail?:string}>('calendar',{request:{op:'calendar',action,...fields}})
  if(!r||typeof r!=='object')throw new Error('Ядро не вернуло данные календаря')
  if(r.error){const messages:Record<string,string>={conflict:'Запись изменена в другом окне. Обновите календарь и повторите.',protected:'Запись управляется источником расписания.',not_found:'Запись уже удалена.',storage:'Локальная база временно недоступна.',unavailable:'Локальное ядро недоступно. Проверьте запуск ASTRID.',busy:'Ядро занято. Дождитесь завершения текущего действия.',mutation_status_unknown:'Результат сохранения не подтверждён. Обновите календарь и проверьте запись перед повтором.',request_conflict:'Эта операция уже использована. Обновите календарь и проверьте запись.'};throw new Error(messages[r.error]||r.detail||'Не удалось выполнить действие календаря.') }
  return r
}
export const civilDate=(d:Date)=>d.toISOString().slice(0,10)
export const civil=(s:string)=>new Date(s+'T12:00:00Z')
export const addDays=(s:string,n:number)=>{const d=civil(s);d.setUTCDate(d.getUTCDate()+n);return civilDate(d)}
export const monday=(s:string)=>addDays(s,-((civil(s).getUTCDay()+6)%7))
export const todayIn=(timezone:string)=>Intl.DateTimeFormat('sv-SE',{timeZone:timezone,year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date())
export const validZone=(tz:string)=>{try {new Intl.DateTimeFormat('ru',{timeZone:tz}); return true}catch{return false}}
export function rangeFor(date:string,mode:CalendarMode){
  if(mode==='day')return {start:date,end:addDays(date,1),days:[date]}
  if(mode==='year'){const year=Number(date.slice(0,4));const start=date.slice(0,4)+'-01-01',end=String(year+1).padStart(4,'0')+'-01-01';return {start,end,days:Array.from({length:12},(_,i)=>start.slice(0,5)+String(i+1).padStart(2,'0')+'-01')}}
  if(mode==='list'||mode==='school'||mode==='timeline'){const start=mode==='school'?monday(date):date.slice(0,7)+'-01';const end=mode==='school'?addDays(start,7):addDays(start,new Date(Date.UTC(+start.slice(0,4),+start.slice(5,7),0)).getUTCDate());return {start,end,days:Array.from({length:Math.round((civil(end).getTime()-civil(start).getTime())/86400000)},(_,i)=>addDays(start,i))}}
  const start=mode==='week'?monday(date):monday(date.slice(0,7)+'-01')
  let length=7
  if(mode==='month'){
    const next=civil(date.slice(0,7)+'-01');next.setUTCMonth(next.getUTCMonth()+1)
    const nextMonday=monday(civilDate(next))
    const end=nextMonday===civilDate(next)?nextMonday:addDays(nextMonday,7)
    length=Math.round((civil(end).getTime()-civil(start).getTime())/86400000)
  }
  return {start,end:addDays(start,length),days:Array.from({length},(_,i)=>addDays(start,i))}
}
export function shiftPeriod(date:string,mode:CalendarMode,delta:number){
  if(mode==='year')return shiftPeriod(date,'month',delta*12)
  if(mode==='day'||mode==='week'||mode==='school')return addDays(date,mode==='day'?delta:delta*7)
  const d=civil(date.slice(0,7)+'-01'),n=civil(date).getUTCDate();d.setUTCMonth(d.getUTCMonth()+delta);const last=new Date(d);last.setUTCMonth(last.getUTCMonth()+1,0);d.setUTCDate(Math.min(n,last.getUTCDate()));return civilDate(d)
}
export function touchesDay(e:CalendarEvent,day:string){
  const next=addDays(day,1)
  if(e.allDay)return e.start.slice(0,10)<next && e.end.slice(0,10)>day
  return e.start.slice(0,16)<next+'T00:00' && e.end.slice(0,16)>day+'T00:00'
}
export function eventTime(e:CalendarEvent,day:string){if(e.allDay)return 'Весь день'
  const start=e.start.slice(0,10)<day?'00:00':e.start.slice(11,16)
  const end=e.end.slice(0,10)>day?'24:00':e.end.slice(11,16)
  return start+'–'+end
}
export const readable=(d:string,opts:Intl.DateTimeFormatOptions)=>civil(d).toLocaleDateString('ru-RU',{...opts,timeZone:'UTC'})
export const eventMoment=(s:string)=>s.slice(0,16)
export function safeLocalJson<T>(key:string,fallback:T):T{try{const raw=localStorage.getItem(key);return raw===null?fallback: JSON.parse(raw) as T}catch{return fallback}}

export function localArray<T>(key:string):T[]{const value=safeLocalJson<unknown>(key,[]);return Array.isArray(value)?value as T[]:[]}

/** Candidate offsets for a real local wall time. DST gaps have none; folds have two. */
export function wallOffsets(wall:string,zone:string):string[]{
 if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(wall)||!validZone(zone))return []
 const target=Date.parse(wall+'Z');if(!Number.isFinite(target))return []
 const format=new Intl.DateTimeFormat('en-CA',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'})
 const render=(t:number)=>{const a=Object.fromEntries(format.formatToParts(new Date(t)).map(x=>[x.type,x.value]));return a.year+'-'+a.month+'-'+a.day+'T'+a.hour+':'+a.minute}
 const offsets=new Set<number>()
 for(let delta=-36;delta<=36;delta+=3){const sample=target+delta*3600000,local=Date.parse(render(sample)+'Z');if(Number.isFinite(local))offsets.add(Math.round((local-sample)/60000))}
 const pad=(v:number)=>String(v).padStart(2,'0')
 return [...offsets].filter(o=>render(target-o*60000)===wall).sort((a,b)=>b-a).map(o=>(o<0?'-':'+')+pad(Math.floor(Math.abs(o)/60))+':'+pad(Math.abs(o)%60))
}

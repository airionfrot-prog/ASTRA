import {invoke} from '@tauri-apps/api/core'

export type CalendarEvent = {
  id:string; revision:number; title:string; location:string; description:string;
  start:string; end:string; startUtc?:string; endUtc?:string;
  timezone:string; eventTimezone:string; originalStart:string; originalEnd:string;
  allDay:boolean; source:string; group?:string; subgroup?:string; recurring?:boolean; editable:boolean
}
export type CalendarTask = {id:string;revision:number;title:string;date:string;time:string;minutes:number|null;done:boolean}
export type CalendarRange = {events:CalendarEvent[];tasks:CalendarTask[];start:string;end:string;timezone:string}
export type CalendarMode = 'day'|'week'|'month'
export const MOSCOW='Europe/Moscow'
export async function calendarRpc<T>(action:string, fields:Record<string,unknown>={}):Promise<T>{
  const r=await invoke<T&{error?:string;detail?:string}>('calendar',{request:{op:'calendar',action,...fields}})
  if(!r||typeof r!=='object')throw new Error('Ядро не вернуло данные календаря')
  if(r.error)throw new Error(r.detail? r.error+' · '+r.detail:r.error)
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
  if(mode!=='month')return addDays(date,mode==='week'?delta*7:delta)
  const d=civil(date.slice(0,7)+'-01');d.setUTCMonth(d.getUTCMonth()+delta)
  return civilDate(d)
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

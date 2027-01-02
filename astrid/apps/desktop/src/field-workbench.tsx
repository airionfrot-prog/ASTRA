import React,{useEffect,useRef} from 'react'
import {invoke} from '@tauri-apps/api/core'
import '../../../packages/field-notebook/data.js'
import '../../../packages/field-notebook/theme.js'
import '../../../packages/field-notebook/ui.js'
import '../../../packages/field-notebook/objects.js'
import '../../../packages/field-notebook/tools.js'
import '../../../packages/field-notebook/sync.js'
import '../../../packages/field-notebook/operations.js'
import '../../../packages/field-notebook/transfers.js'
import '../../../packages/field-notebook/learn.js'
import '../../../packages/field-notebook/developer.js'
import '../../../packages/field-notebook/sessions.js'
import '../../../packages/field-notebook/policy.js'
import '../../../packages/field-notebook/live.js'
import '../../../packages/field-notebook/exports.js'
import '../../../packages/field-notebook/integrations.js'
import '../../../packages/field-notebook/exercises.js'
import '../../../packages/field-notebook/planner.js'
import '../../../packages/field-notebook/maintenance.js'
import '../../../packages/field-notebook/vendor/fflate-sync.js'
import '../../../packages/field-notebook/office.js'
import '../../../packages/field-notebook/word-notes.js'
import '../../../packages/field-notebook/presence.js'
import '../../../packages/field-notebook/planning-cycle.js'
import '../../../packages/field-notebook/grade-rules.js'
import '../../../packages/field-notebook/transcript-outline.js'
import '../../../packages/field-notebook/profile-controls.js'
import '../../../packages/field-notebook/script-sandbox.js'
import '../../../packages/field-notebook/owner-console.js'
import '../../../packages/field-notebook/telegram-personal.js'
import '../../../packages/field-notebook/voice-session.js'
import '../../../packages/field-notebook/keychain-rules.js'
import '../../../packages/field-notebook/rrule-panel.js'
import '../../../packages/field-notebook/orbit-deck.js'
import '../../../packages/field-notebook/office-author.js'
import '../../../packages/field-notebook/scoped-browser.js'
import '../../../packages/field-notebook/build-sandbox.js'
import '../../../packages/field-notebook/verified-assessment.js'
import '../../../packages/field-notebook/window-context.js'
import '../../../packages/field-notebook/setup-panel.js'
import '../../../packages/field-notebook/handoff.js'
import './pdf-field'
import {calendarRpc,todayIn,addDays,MOSCOW,type CalendarRange} from './calendar-api'
(globalThis as any).AstridField.ensureGuest=()=>import('../../../packages/field-notebook/vendor/isolated-engine.js');
export function FieldWorkbench({profile,screen='Запись',workMode,focus,prompt}:{profile:string,screen?:string,workMode?:string,focus?:string,prompt?:string}){
 const mount=useRef<HTMLDivElement>(null)
 useEffect(()=>{const root=mount.current;if(!root)return
 const field=document.createElement('astrid-field') as HTMLElement & {profile:string;binaryRpc:(action:string,fields:Record<string,unknown>)=>Promise<unknown>;rpc:(action:string,fields:Record<string,unknown>)=>Promise<unknown>;events:unknown[];paint:()=>Promise<void>};(field as any).calendarRpc=calendarRpc;field.profile=profile;field.setAttribute('screen',screen);if(workMode)(field as any).workMode=workMode;if(focus)field.setAttribute('entry-focus',focus);if(prompt)(field as any).initialPrompt=prompt
 field.binaryRpc=async(action,fields)=>{const x=await invoke<any>('calendar',{request:{op:'asset',action,...fields}});if(x?.error)throw Error(x.detail||x.error);return x};
 (field as any).ownerRpc=async(op:string,action:string,fields:Record<string,unknown>={})=>{const x=await invoke<any>('calendar',{request:{op,action,...fields}});if(!x||x.error||x.ok===false)throw Error(x?.detail||x?.error||'Локальный инструмент недоступен');return x.value??x};field.rpc=async(action,fields={})=>{const x=await invoke<any>('calendar',{request:{op:'runtime',action,...fields}});if(!x||x.error||x.ok===false)throw Error(x?.detail||x?.error||'Локальное ядро недоступно');return x.value??x};root.append(field)
 const today=todayIn(MOSCOW);let mounted=true;calendarRpc<CalendarRange>('range',{start:today,end:addDays(today,1),timezone:MOSCOW}).then(r=>{if(mounted){field.events=r.events;if(r.events.length&&(field as any).tab==='Запись'&&!field.shadowRoot?.activeElement)void field.paint()}}).catch(()=>{})
 return()=>{mounted=false;field.remove()}},[profile,screen,workMode,focus,prompt]);return <div ref={mount} className="astrid-field-wrapper"/>
}

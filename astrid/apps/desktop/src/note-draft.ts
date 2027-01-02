import type {NoteWrapper} from './notes'
export type Draft={version:1,writer:string,base:string,origin:string,initialSource:string,source:string,updated:number,wrapper:NoteWrapper}
export function noteDraftKey(profile:string,lesson:string){return 'astrid-note-draft-v1:'+profile+':'+lesson}
export function readNoteDraft(key:string):Draft|null{
 const raw=localStorage.getItem(key);if(!raw)return null;const d=JSON.parse(raw) as Draft
 if(!d||d.version!==1||typeof d.writer!=='string'||typeof d.base!=='string'||typeof d.origin!=='string'||typeof d.source!=='string'||typeof d.initialSource!=='string'||!Number.isFinite(d.updated)||typeof d.wrapper?.title!=='string'||d.wrapper?.doc?.type!=='doc'||!Array.isArray(d.wrapper.doc.content))throw Error('Непроверенный формат локального черновика. Он не был удалён.')
 return d
}
export function writeNoteDraft(key:string,d:Draft,previousWriter?:string){
 const prior=readNoteDraft(key);if(prior&&prior.writer!==d.writer&&prior.writer!==previousWriter)throw Error('Черновик изменяется в другом окне. Текущий текст можно скачать; другая копия не заменена.')
 const data=JSON.stringify(d);if(data.length>900000)throw Error('Черновик слишком большой для локального восстановления. Скачайте его или сохраните редакцию явно.')
 localStorage.setItem(key,data)
}
export function removeNoteDraft(key:string,writer:string){const prior=readNoteDraft(key);if(prior?.writer===writer)localStorage.removeItem(key)}
export function exportNoteDraft(d:Draft){const a=document.createElement('a');a.download='ASTRID-черновик.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(d,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)}

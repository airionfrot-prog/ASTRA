/* Standalone renderer host. This sandboxed frame has no same-origin access,
   no Tauri API and no external network. The parent gives only one selected
   file and an unforgeable MessagePort; no arbitrary commands or paths. */
(()=>{'use strict';
let port,nonce,seq=0,currentUrl,pending=new Map(),api,started=false,edits=0,saveWork=null;
// A sandboxed opaque origin cannot read browser storage. Only ephemeral UI
// preferences are provided; no local profile or persisted secrets.
const storage=()=>{const m=new Map();return {get length(){return m.size},getItem:k=>m.get(String(k))??null,setItem:(k,v)=>{k=String(k);v=String(v);if(m.size<200&&v.length<65536)m.set(k,v)},removeItem:k=>m.delete(String(k)),clear:()=>m.clear(),key:i=>[...m.keys()][i]??null}};
for(const name of ['localStorage','sessionStorage'])try{Object.defineProperty(window,name,{value:storage(),configurable:false,writable:false})}catch{}
const LIMIT=18*1024*1024,boot=document.getElementById('boot-state');
const send=(kind,fields={},transfer=[])=>port?.postMessage({kind,nonce,...fields},transfer);
function request(kind,fields,transfer=[]){const id=String(++seq);return new Promise((ok,no)=>{const timer=setTimeout(()=>{pending.delete(id);no(Error('ASTRID не подтвердил операцию'))},30000);pending.set(id,{ok,no,timer});send(kind,{id,...fields},transfer)})}
function readBytes(v){let bytes=v instanceof Uint8Array?v:new Uint8Array(v);if(bytes.byteLength<1||bytes.byteLength>LIMIT)throw Error('Документ превышает безопасный предел 18 МиБ');return bytes.slice()}
const notify=text=>send('notice',{text:String(text).slice(0,200)});
function file(name,buffer){if(currentUrl)URL.revokeObjectURL(currentUrl);currentUrl=URL.createObjectURL(new Blob([readBytes(buffer)],{type:'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}));return {path:'workspace.docx',name:String(name).replace(/[\\/]/g,'').slice(0,200),dataUrl:currentUrl}}
async function persist(bytes,auto){let b=readBytes(bytes),generation=edits;let r=await request('candidate',{buffer:b.buffer,auto:auto===true,generation},[b.buffer]);if(!r?.ok)throw Error(r?.error||'ASTRID не подтвердил черновик');if(generation===edits){api.dirty=false;api.pendingChange=false}return true}
async function flush(){if(!api?.loaded||typeof api.save!=='function')return false;if(saveWork)return saveWork;if(!api.dirty&&!api.pendingChange)return true;let generation=edits;saveWork=api.save(false,true).then(saved=>{if(saved&&generation===edits)api.pendingChange=false;return saved===true}).finally(()=>{saveWork=null});return saveWork}
function unsupported(what){notify('Команда «'+what+'» недоступна в изолированном локальном редакторе. Используйте файловые кнопки ASTRID.')}
window.addEventListener('message',e=>{
 if(started||e.source!==window.parent||e.data?.type!=='astrid-docs-init'||typeof e.data?.nonce!=='string'||!e.ports?.[0]||!(e.data.buffer instanceof ArrayBuffer))return;
 started=true;port=e.ports[0];nonce=e.data.nonce;
 api={file:file(e.data.name,e.data.buffer),put:persist,notice:notify,rows:async()=>{throw Error('Слияние таблиц требует отдельной проверенной службы')},download:(name,value)=>{let b=typeof value==='string'?new TextEncoder().encode(value):readBytes(value);return request('download',{name:String(name).slice(0,200),buffer:b.buffer},[b.buffer]).catch(e=>{notify(e.message);return false})},ai:()=>unsupported('AI'),pick:()=>unsupported('Открыть файл'),newDoc:()=>unsupported('Новый документ'),rename:()=>unsupported('Переименовать'),export:async()=>{await flush();send('export-current')},flush,auto:false,dirty:false,pendingChange:false};
 window.astrid=api;
 port.onmessage=async e=>{const m=e.data;if(m?.nonce!==nonce)return;
  if(m.kind==='reply'){let v=pending.get(m.id);if(!v)return;pending.delete(m.id);clearTimeout(v.timer);m.ok?v.ok(m):v.no(Error(m.error||'ASTRID отклонил операцию'));return}
  if(m.kind==='auto'){api.auto=m.enabled===true;return}
  if(m.kind==='flush'){try{let ok=await flush();send('flush-result',{id:m.id,ok})}catch(err){send('flush-result',{id:m.id,ok:false,error:String(err.message||err).slice(0,220)})}}
  if(m.kind==='recover'){try{if(!(m.buffer instanceof ArrayBuffer)||!api?.loaded||typeof api.open!=='function')throw Error('Редактор ещё не готов');let next=file(m.name,m.buffer);api.file=next;await api.open(next);api.pendingChange=true;send('recovered',{id:m.id,ok:true})}catch(err){send('recovered',{id:m.id,ok:false,error:String(err.message||err).slice(0,220)})}}
 };
 port.start();boot.remove();
 let script=document.createElement('script');script.src='renderer.js';script.onerror=()=>send('notice',{text:'Не удалось запустить настоящий GenOffice Docs renderer'});document.body.append(script);
 let ticks=0,init=setInterval(()=>{if(++ticks>240){clearInterval(init);notify('Редактор не подтвердил открытие DOCX');return}if(!api.loaded||!api.editor)return;clearInterval(init);let lastDirty=0,working=false;api.editor.on('update',()=>{lastDirty=Date.now();api.pendingChange=true;send('dirty',{generation:++edits})});send('ready');
  // Local candidate autosave only, not a document revision, with no silent
  // retry after a failed/stale save.
  setInterval(async()=>{if(!api.pendingChange||working||Date.now()-lastDirty<1500||!api.auto)return;working=true;try{if(!await flush())notify('Редактор не подтвердил сохранение. Повторите вручную.')}catch(e){notify(String(e.message||e));api.auto=false}finally{working=false}},1800);
 },75);
});
})();

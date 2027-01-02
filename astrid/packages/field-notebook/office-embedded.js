/* Genuine Apache GenOffice Docs browser renderer, with a least-privilege
 * cross-origin MessagePort. No DSH, agent, profile, network or filesystem
 * access is provided to the guest. Exact source and revision are verified. */
(()=>{'use strict';const A=globalThis.AstridField,P=customElements.get('astrid-field').prototype;
const H=(t,v={},...kids)=>{const e=document.createElement(t);for(let[k,x]of Object.entries(v))if(x!=null)e.setAttribute(k,x);for(let c of kids.flat(Infinity))if(c!=null)e.append(c instanceof Node?c:String(c));return e},
req=q=>new Promise((yes,no)=>{q.onsuccess=()=>yes(q.result);q.onerror=()=>no(q.error)}),done=t=>new Promise((yes,no)=>{t.oncomplete=yes;t.onabort=t.onerror=()=>no(t.error||Error('Транзакция отменена'))}),
MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document',LIMIT=18*1024*1024,kind='embedded-docs',active=new Set();
window.addEventListener('beforeunload',event=>{if(active.size){event.preventDefault();event.returnValue=''}});
async function checked(blob,title){
 const pkg=await A.openXML.open(blob,title);if(pkg.type!=='docx')throw Error('Этот локальный движок редактирует DOCX');
 for(const name of pkg.names){
  if(/(?:activex|embeddings|oleobject|afchunk|customUI|webextensions|vbaproject|\.svg(?:$|\/))/i.test(name))throw Error('Пакет содержит активную или неподдерживаемую часть. Используйте точную правку.');
  if(!/\.(?:xml|rels)$/.test(name))continue;
  const xml=new TextDecoder().decode(pkg.parts[name]);if(/<!DOCTYPE|<!ENTITY/i.test(xml))throw Error('Небезопасный XML');
  const parsed=new DOMParser().parseFromString(xml,'application/xml');if(parsed.getElementsByTagNameNS('*','parsererror').length)throw Error('Некорректный XML');
  for(const el of parsed.getElementsByTagNameNS('*','Relationship')){
   const target=el.getAttribute('Target')||'',mode=el.getAttribute('TargetMode');
   if(mode?.toLowerCase()==='external'||/^[\s]*(?:[a-z][a-z0-9+.-]*:|\/\/|\\)/i.test(target))throw Error('Внешняя связь документа; передача закрыта.');
   if(/[\\\u0000-\u001f]/.test(target))throw Error('Некорректная связь документа');
  }
  for(const el of parsed.getElementsByTagNameNS('*','altChunk'))throw Error('Встроенный активный документ');
  let fields=[...parsed.getElementsByTagNameNS('*','instrText')].map(e=>e.textContent).join(' ');
  for(const e of parsed.getElementsByTagNameNS('*','fldSimple'))fields+=' '+(e.getAttributeNS('http://schemas.openxmlformats.org/wordprocessingml/2006/main','instr')||'');
  if(/\b(?:DDEAUTO|DDE|INCLUDETEXT|INCLUDEPICTURE|LINK|DATABASE|IMPORT)\b/i.test(fields))throw Error('Активное поле документа');
 }
 return A.checkedAsset(blob)
}
A.embeddedDocsPanel=function(p,b,doc,epoch){
 if(p.profile==='dsh'||!/\.docx$/i.test(doc.title))return;
 const section=H('section',{class:'embedded-docs-panel','aria-label':'Полный Word внутри ASTRID'}),
 title=H('div',{class:'embedded-docs-title'},H('strong',{},'GenOffice Docs'),H('small',{},'Настоящий редактор Word · локально')),
 status=H('p',{role:'status',class:'muted'},'Исходный DOCX остаётся неизменным. Изменения движка могут переформатировать отдельные элементы OOXML. Без AI, облака и доступа к другим файлам.'),
 controls=H('div',{class:'actions'}),recovery=H('div'),host=H('div');section.append(title,status,controls,recovery,host);b.append(section);
 let expected=doc,baseDigest,port,nonce,frame,closed=false,ready=false,dirty=false,latest=null,editGeneration=0,failedBuffer=null,seq=0,key=doc.id+'|'+kind+'|'+A.uuid(),operation=Promise.resolve(),pending=new Map(),session=Symbol(),guard;
 const set=(s,err=false)=>{status.textContent=s;status.setAttribute('role',err?'alert':'status');status.dataset.error=String(err)};
 const send=(kind,fields={},transfer=[])=>port?.postMessage({kind,nonce,...fields},transfer);
 const verifySaved=async r=>{const file=await A.getAsset(p.db,r.data.hash);if(!file||file.size!==r.data.size)throw Error('Вложения черновика нет');const a=await checked(file,doc.title);if(a.hash!==r.data.hash)throw Error('SHA черновика не совпал');return a};
 const mark=value=>{dirty=value;if(value)active.add(session);else active.delete(session)};
 function ask(type,fields={},transfer=[]){if(!port||!ready)throw Error('Редактор не готов');const id=A.uuid();return new Promise((ok,no)=>{const timer=setTimeout(()=>{pending.delete(id);no(Error('Редактор не подтвердил операцию'))},30000);pending.set(id,{ok,no,timer});send(type,{id,...fields},transfer)})}
 async function remember(buffer,generation){const a=await checked(new Blob([buffer],{type:MIME}),doc.title);
   const row={key,docId:doc.id,kind,baseDigest,seq:++seq,updated:Date.now(),data:{hash:a.hash,size:a.file.size}};
   const tx=p.db.transaction(['items','assets','drafts'],'readwrite'),finished=done(tx);finished.catch(()=>{});
   try{if(!await req(tx.objectStore('items').getKey(doc.id)))throw Error('Документ удалён');let assets=tx.objectStore('assets'),drafts=tx.objectStore('drafts'),old=await req(drafts.get(key));if(!await req(assets.getKey(a.hash)))assets.add(a);drafts.put(row);if(old?.data?.hash&&old.data.hash!==a.hash){const h=old.data.hash,itemRows=await req(tx.objectStore('items').getAll()),draftRows=await req(drafts.getAll());if(!itemRows.some(x=>x.hash===h||x.versions?.some(v=>v.hash===h)||x.marks?.some(m=>m.hash===h))&&!draftRows.some(x=>x.kind===kind&&x.data?.hash===h))assets.delete(h)}await finished;latest={row,asset:a};failedBuffer=null;if(generation===editGeneration)mark(false);set('Локальный черновик Word сохранён · '+new Date(row.updated).toLocaleTimeString('ru-RU'));return latest}catch(e){try{tx.abort()}catch{}await finished.catch(()=>{});throw e}
 }
 async function commit(){if(!ready)throw Error('Редактор ещё не готов');await ask('flush');await operation;if(dirty)throw Error('Во время сохранения появились новые изменения. Повторите после окончания правки.');if(!latest){set('Нет новых изменений.');return}if(latest.asset.hash===expected.versions?.at(-1)?.hash){set('Сохранённые байты не изменились.');return}
  const {row,asset}=latest;try{const next=await A.commitDocument(p.db,expected,old=>({...old,versions:[...(old.versions||[]),{at:Date.now(),hash:asset.hash,reason:'GenOffice Docs · новая версия'}]}),{draft:row,asset});expected=next;baseDigest=await A.documentDigest(next);latest=null;set('Новая версия Word сохранена; исходник не изменён.');await refreshDrafts()}catch(e){set(e.message,true);await refreshDrafts();throw e}}
 async function copy(r){if(!confirm('Сохранить отдельный закрытый DOCX из выбранного черновика, не меняя оригинал?'))return;const a=await verifySaved(r),tx=p.db.transaction(['items','assets'],'readwrite'),finished=done(tx);finished.catch(()=>{});let item=A.create('File',doc.title.replace(/\.docx$/i,'')+' · копия Word.docx',{format:'openxml',hash:a.hash,private:true,versions:[{at:Date.now(),hash:a.hash,reason:'Восстановление сверенного черновика Word'}]});try{if(!await req(tx.objectStore('assets').getKey(a.hash)))tx.objectStore('assets').add(a);tx.objectStore('items').add(item);await finished;set('Отдельная приватная редакция сохранена.')}catch(e){try{tx.abort()}catch{}await finished.catch(()=>{});throw e}}
 async function refreshDrafts(){if(closed)return;let drafts=(await A.listDrafts(p.db,doc.id)).filter(x=>x.kind===kind);recovery.replaceChildren();if(failedBuffer)recovery.append(p.btn('Скачать непроверенные временные байты Word',()=>{if(confirm('Байты не прошли проверку и не сохранены. Скачать исключительно для ручного восстановления? Не открывайте как доверенный документ.'))A.saveAs(doc.title.replace(/\.docx$/i,'')+'-непроверенный.docx',new Blob([failedBuffer],{type:MIME}))}));if(!drafts.length)return;let details=H('details',{},H('summary',{},'Черновики полного Word · '+drafts.length));for(const r of drafts){let exact=r.baseDigest===baseDigest,row=H('section',{class:'row'},H('small',{},new Date(r.updated).toLocaleString('ru-RU')+' · '+(exact?'текущая основа':'старая основа, автоматическое восстановление запрещено')));
  if(exact&&ready)row.append(p.btn('Восстановить Word '+r.key.slice(-8),async()=>{if(dirty&&!confirm('Заменить текущие несохранённые правки выбранным черновиком?'))return;const a=await verifySaved(r);let buffer=await a.file.arrayBuffer();await ask('recover',{name:doc.title,buffer},[buffer]);latest={row:r,asset:a};key=r.key;seq=r.seq;mark(false);set('Выбранный черновик загружен, исходник сохранён.')}));
  row.append(p.btn('Скачать Word '+r.key.slice(-8),async()=>A.saveAs(doc.title.replace(/\.docx$/i,'')+'-черновик.docx',(await verifySaved(r)).file)),p.btn('Отдельная приватная копия Word '+r.key.slice(-8),()=>copy(r)));details.append(row)}recovery.append(details)}
 const close=()=>{closed=true;mark(false);document.removeEventListener('click',guard,true);p.root?.removeEventListener('click',guard,true);for(const v of pending.values()){clearTimeout(v.timer);v.no(Error('Редактор закрыт'))}pending.clear();port?.close();frame?.remove()};
 p.releases?.push(close);
 const open=p.btn('Открыть полный редактор Word',async()=>{
   if(!confirm('Открыть только выбранную локальную копию DOCX в GenOffice Docs? Движок не получит доступ к другим записям. Сложное оформление может быть переразмечено.'))return;
   expected=await A.get(p.db,doc.id);if(!expected||expected.private!==doc.private)throw Error('Документ изменён');
   baseDigest=await A.documentDigest(expected);let v=expected.versions?.at(-1),file=await A.getAsset(p.db,v?.hash);if(!file)throw Error('Исходные байты отсутствуют');
   let a=await checked(file,expected.title);if(a.hash!==v.hash)throw Error('SHA исходника не совпал');
   let buffer=await a.file.arrayBuffer(),channel=new MessageChannel();port=channel.port1;nonce=A.uuid();frame=H('iframe',{title:'GenOffice Docs · полный Word',sandbox:'allow-scripts',referrerpolicy:'no-referrer',src:new URL('astrid-office-docs/index.html',document.baseURI).href});
   controls.replaceChildren(p.btn('Сохранить версию Word',commit,true),p.btn('Скачать сохранённый Word',async()=>{await ask('flush');await operation;const a=latest?.asset||{file:await A.getAsset(p.db,expected.versions.at(-1).hash)};A.saveAs(doc.title,a.file)}),p.btn('Развернуть редактор Word',()=>{section.classList.toggle('office-full-window');section.scrollIntoView({block:'start'})}),p.btn('Закрыть полный Word',async()=>{if(ready){await ask('flush');await operation}if(dirty)throw Error('Сначала сохраните черновик');p.notice='Локальный Word закрыт.';await p.paint()}));
   set('Проверенная рабочая копия загружается…');
   let first=true;
   frame.addEventListener('load',()=>{if(!first)return;first=false;frame.contentWindow.postMessage({type:'astrid-docs-init',nonce,name:expected.title,buffer},'*',[buffer,channel.port2])});
   port.onmessage=event=>{const m=event.data;if(closed||m?.nonce!==nonce)return;
    if(m.kind==='ready'){ready=true;set('GenOffice Docs готов · локальная копия');void refreshDrafts();send('auto',{enabled:true});return}
    if(m.kind==='dirty'){editGeneration=Number.isSafeInteger(m.generation)?m.generation:editGeneration+1;mark(true);set('Изменения в Word · сохраняется локальный черновик…');return}
    if(m.kind==='notice'){set(String(m.text).slice(0,200),true);return}
    if(m.kind==='flush-result'||m.kind==='recovered'){let r=pending.get(m.id);if(r){pending.delete(m.id);clearTimeout(r.timer);m.ok?r.ok(m):r.no(Error(m.error||'Сохранение не подтверждено'))}return}
    if(m.kind==='candidate'&&m.buffer instanceof ArrayBuffer&&m.buffer.byteLength>0&&m.buffer.byteLength<=LIMIT){
      operation=operation.catch(()=>{}).then(async()=>{try{await remember(m.buffer,m.generation);send('reply',{id:m.id,ok:true});await refreshDrafts()}catch(e){failedBuffer=m.buffer;mark(true);set(e.message,true);await refreshDrafts();send('reply',{id:m.id,ok:false,error:String(e.message).slice(0,200)})}});return
    }
    // A renderer cannot drive unrelated host APIs, use paths, nor download
    // arbitrary generated HTML. Use the reviewed parent controls.
    if(m.kind==='download')send('reply',{id:m.id,ok:false,error:'Скачайте проверенный DOCX кнопкой ASTRID.'});
    if(m.kind==='export-current')set('Чтобы скачать DOCX, используйте кнопку ASTRID.');
   };port.start();host.append(frame);
   guard=e=>{if(!dirty||closed)return;const t=e.composedPath?.().find(x=>x instanceof HTMLButtonElement);if(!t||section.contains(t)||e.__docsReviewed)return;e.preventDefault();e.stopImmediatePropagation();if(confirm('Word ещё сохраняет черновик. Сначала дождитесь подтверждённого сохранения и повторите действие.'))void ask('flush').catch(e=>set(e.message,true))};
   document.addEventListener('click',guard,true);p.root?.addEventListener('click',guard,true);
 },true);controls.append(open);
 void A.documentDigest(doc).then(x=>{baseDigest=x;return refreshDrafts()}).catch(e=>set(e.message,true));
};
const old=A.visualOffice;A.visualOffice=async function(p,b,d,epoch){A.embeddedDocsPanel(p,b,d,epoch);return old.call(this,p,b,d,epoch)};
const workshop=P.workshop;P.workshop=async function(b,epoch,...x){if(this.workMode==='Офисный пакет'&&this.workId){const d=await A.get(this.db,this.workId);if(d?.format==='openxml'&&this.epoch===epoch)A.embeddedDocsPanel(this,b,d,epoch)}return workshop.call(this,b,epoch,...x)};
A.css+=`.embedded-docs-panel{border:1px solid var(--line);border-radius:16px;padding:12px;display:grid;gap:8px;margin:12px 0;min-width:0}.embedded-docs-title{display:flex;align-items:center;justify-content:space-between;gap:12px}.embedded-docs-panel p{margin:0}.embedded-docs-panel iframe{display:block;width:100%;height:min(78vh,900px);min-height:520px;border:1px solid var(--line);border-radius:12px;background:#1a1a1a}.embedded-docs-panel .actions{flex-wrap:wrap}.embedded-docs-panel small{overflow-wrap:anywhere}`;
})();

import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
test('actual installed DSH bridge claims, streams and persists only selected conversation under owner consent',async()=>{
 const root=resolve(import.meta.dirname,'../..'),dir=await mkdtemp(join(tmpdir(),'astrid-voice-')),old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=dir;process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3'
 const clean=[],sent=[];let handler,server
 const llm={
  async listProviders(){return [{id:'test'}]},async listModels(){return [{id:'fixture'}]},
  async prepareCall(){return {config:{},async *stream(o){sent.push(o.messages[0].content[0].text);const text=sent.at(-1).includes('ПРОЕКТ плана')?JSON.stringify({title:'Reviewed fixture plan',steps:[{tool:'calendar.create_event',args:{title:'Scoped plan event',start:'2027-01-05T10:00:00+03:00',end:'2027-01-05T11:00:00+03:00',timezone:'Europe/Moscow'}}]}):'Проверенный ответ fixture '+sent.length;yield {type:'text-delta',index:0,text};yield {type:'usage',usage:{inputTokens:40,outputTokens:20,totalTokens:60}}}}}
 }
 const ctx={llm,get(k){return k==='llm'?llm:null},webServer:{register(s){handler=s.handler}},tools:{register(){}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
 try{
 const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?voice-spec');lib.apply(ctx,{});lib.apply(ctx,{personal:true})
 server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
 async function post(data){const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
 async function rpc(action,extra={}){const r=await post({op:'runtime',action,requestId:crypto.randomUUID(),...extra});assert.equal(r.ok,true,JSON.stringify(r));return r.value}
 async function done(sessionId,text,extra={}){
  const turn=(await rpc('voice.turn.submit',{sessionId,clientTurnId:crypto.randomUUID(),text,...extra})).turn
  for(let n=0;n<75;n++){
   const t=(await rpc('voice.turn.get',{sessionId,turnId:turn.id})).turn
   if(t.status==='completed')return t
   if(t.status==='error')assert.fail(t.error)
   await new Promise(r=>setTimeout(r,200))
  }
  assert.fail('worker timeout')
 }
 await rpc('model.configure',{routes:{chat:[{id:'fixture',provider:'test',local:true,tools:false,timeoutSec:30}]}})
 assert.equal((await post({op:'runtime_worker',action:'voice.worker.claim'})).status,400)
 const A=(await rpc('voice.session.begin',{title:'Alpha',provider:'test',localOnly:true})).session
 const B=(await rpc('voice.session.begin',{title:'Beta',provider:'test',localOnly:true})).session
 assert.match((await done(B.id,'OTHER PRIVATE SESSION FIXTURE')).answer,/fixture 1/)
 assert.match((await done(A.id,'Первый запрос')).answer,/fixture 2/)
 assert.match((await done(A.id,'Следующий запрос')).answer,/fixture 3/)
 assert.match(sent[2],/Первый запрос/)
 assert.match(sent[2],/fixture 2/)
 assert.doesNotMatch(sent[2],/OTHER PRIVATE SESSION FIXTURE|fixture 1/)
 assert.equal((await rpc('voice.turn.list',{sessionId:A.id})).items.length,2)
 assert.equal((await rpc('model.usage.list')).items.length,3)
 const source=(await rpc('entity.save',{entity:{kind:'Note',title:'Reviewed current source',body:'Exact Alpha source evidence'}})).entity
 const hidden=(await rpc('entity.save',{entity:{kind:'Note',title:'Hidden other source',body:'OTHER HIDDEN WINDOW MATERIAL',private:true}})).entity
 const win=(await rpc('context.window.set',{windowId:crypto.randomUUID(),kind:'desktop',view:{space:'workspace',documentId:source.id,selection:'Exact Alpha source evidence'},activate:true})).window
 const preview=await rpc('context.window.get',{windowId:win.id})
 assert.equal(preview.context.selectionVerified,true)
 await rpc('voice.session.context',{sessionId:A.id,windowId:win.id,windowRevision:win.revision,contextDigest:preview.contextDigest,shareWithCompanion:false,confirm:'bind-current-window-context'})
 await rpc('context.window.set',{windowId:crypto.randomUUID(),kind:'panel',view:{space:'workspace',documentId:hidden.id,selection:'OTHER HIDDEN WINDOW MATERIAL'},activate:true})
 assert.match((await done(A.id,'Explain explicit source',{useContext:true})).answer,/fixture 4/)
 assert.match(sent[3],/Exact Alpha source evidence/);assert.doesNotMatch(sent[3],/OTHER HIDDEN WINDOW MATERIAL|OTHER PRIVATE SESSION FIXTURE/)
 await rpc('voice.session.planMode',{sessionId:A.id,enabled:true,confirm:'allow-reviewed-plan-drafts'})
 const planned=await done(A.id,'Prepare reviewed activity',{intent:'plan',useContext:true})
 assert.equal(planned.planDraft.state,'pending')
 assert.match(sent[4],/ПРОЕКТ плана/);assert.doesNotMatch(sent[4],/telegram.send|OTHER HIDDEN WINDOW MATERIAL/)
 assert.equal((await rpc('plan.list')).items.length,0)
 const d=planned.planDraft;const plan=(await rpc('voice.plan.accept',{sessionId:A.id,turnId:planned.id,digest:d.digest,confirm:'accept-voice-plan:'+d.digest})).planId
 assert.ok(plan);const response=await rpc('plan.get',{id:plan})
 assert.equal(response.plan.sourceView.documentId,source.id)
 assert.equal(response.plan.sourceView.selection,undefined)
 let pending
 for(let n=0;n<40;n++){pending=(await rpc('proposal.list')).items.find(x=>x.tool==='calendar.create_event');if(pending)break;await new Promise(r=>setTimeout(r,150))}
 assert.equal(pending.status,'pending')
 assert.equal((await rpc('model.usage.list')).items.length,5)
 }finally{
  for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r))
  for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})
 }
})

import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
test('installed owner HTTP endpoint -> actual SQLite and scheduled work beyond chat; routed provider opt-in',async ()=>{
 const root=resolve(import.meta.dirname,'../..'),dir=await mkdtemp(join(tmpdir(),'astrid-flow-')),old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=dir;process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3'
 const clean=[],calls=[],tools=new Map();let handle,server
 const llm={async listProviders(){return [{id:'test'}]},async listModels(){return [{id:'fixture'}]},async prepareCall(o){calls.push(o);return {config:{},async *stream(){yield {type:'text-delta',index:0,text:'Проверенный ответ из тестового провайдера'};yield {type:'usage',usage:{inputTokens:1000,outputTokens:500,cacheReadTokens:400,totalTokens:1900}}}}}}
 const ctx={llm,get(k){return k==='llm'?llm:null},webServer:{register(s){handle=s.handler}},tools:{register(s){tools.set(s.name,s)}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
 try{
 const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?spec')
 lib.apply(ctx,{});lib.apply(ctx,{personal:true})
 server=createServer((q,s)=>handle(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
 async function post(data){const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
 const invoke=(action,extra={})=>post({op:'runtime',action,requestId:crypto.randomUUID(),...extra})
 const create=await invoke('entity.save',{entity:{kind:'File',title:'Тестовый PDF'}});assert.equal(create.ok,true)
 await invoke('context.set',{view:{space:'workspace',tab:'pdf',documentId:create.value.entity.id,page:17,selection:'Фрагмент страницы'}})
 const share=await tools.get('astrid_runtime_context').execute({},{callId:'ctx',signal:AbortSignal.timeout(6000)})
 assert.equal(JSON.parse(share.result).view.page,17)
 const work=await tools.get('astrid_runtime_prepare').execute({tool:'pdf.open_page',args:{id:create.value.entity.id,page:17}},{callId:'queue',signal:AbortSignal.timeout(6000)})
 const id=JSON.parse(work.result).run.id
 let done;for(let i=0;i<36;i++){done=(await invoke('run.get',{id})).value.run;if(done.state==='completed')break;await new Promise(r=>setTimeout(r,150))}
 assert.equal(done.state,'completed');assert.equal(done.result.target.documentId,create.value.entity.id)
 assert.equal((await post({op:'runtime_worker',action:'scheduler.tick'})).status,400)
 const owner=await invoke('entity.save',{entity:{kind:'Note',title:'Owner note',body:'Current evidence'}})
 const req=await tools.get('astrid_runtime_prepare').execute({tool:'note.extract',args:{sourceId:owner.value.entity.id}},{callId:'note',signal:AbortSignal.timeout(6000)})
 const nid=JSON.parse(req.result).run.id
 for(let i=0;i<36;i++){if((await invoke('run.get',{id:nid})).value.run.state==='completed')break;await new Promise(r=>setTimeout(r,150))}
 const readRun=()=>tools.get('astrid_runtime_run').execute({id:nid},{callId:crypto.randomUUID(),signal:AbortSignal.timeout(6000)})
 assert.equal(JSON.parse((await readRun()).result).run.result.paragraphs[0],'Current evidence')
 await invoke('entity.save',{entity:{...owner.value.entity,private:true}})
 assert.equal(JSON.parse((await readRun()).result).run.result.contentUnavailable,true)
 assert.equal((await invoke('permissions.set',{scope:'class',name:'local',deny:true})).ok,true)
 await assert.rejects(()=>tools.get('astrid_office_create').execute({format:'docs',name:'Blocked',text:'not saved'},{callId:'denied',signal:AbortSignal.timeout(6000)}),/permission_denied/)
 await invoke('permissions.set',{scope:'class',name:'local',deny:false})
 const conf=await invoke('model.configure',{routes:{chat:[{id:'fixture',provider:'test',local:true,tools:false,timeoutSec:30}]}});assert.equal(conf.ok,true)
 assert.equal((await post({op:'runtime_model',capability:'chat',provider:'test',text:'Синтетический запрос'})).ok,false);assert.equal(calls.length,0)
 await invoke('model.prices.set',{items:[{provider:'test',model:'fixture',currency:'USD',inputPerMillion:2,outputPerMillion:4,cacheReadPerMillion:.2}]})
 const routed=await post({op:'runtime_model',capability:'chat',provider:'test',text:'Синтетический запрос',optIn:true})
 assert.equal(routed.ok,true,JSON.stringify(routed));assert.equal(routed.value.model,'fixture');assert.match(routed.value.text,/провайдера/);assert.equal(calls.length,1);assert.equal(routed.value.accounting.estimatedCost,.00408);assert.equal((await invoke('model.usage.list')).value.items[0].usage.totalTokens,1900)
 }finally{
  for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r))
  for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})
 }
})

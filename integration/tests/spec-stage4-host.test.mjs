import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash,randomUUID} from 'node:crypto'
test('installed owner HTTP Stage4 author + evidence + private context, no exposed worker or agent port',async()=>{
 const root=resolve(import.meta.dirname,'../..'),dir=await mkdtemp(join(tmpdir(),'astrid-stage4-')),old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=dir;process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3'
 const clean=[],tools=new Map();let handle,server
 const ctx={get(){return null},webServer:{register(s){handle=s.handler}},tools:{register(s){tools.set(s.name,s)}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
 try{
 const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?stage4')
 lib.apply(ctx,{});lib.apply(ctx,{personal:true})
 server=createServer((q,s)=>handle(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
 async function post(data){const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
 const invoke=(action,extra={})=>post({op:'runtime',action,requestId:randomUUID(),...extra})
 assert.equal((await post({op:'runtime_worker',action:'voice.worker.claim'})).status,400)
 assert.equal((await post({op:'runtime_agent',action:'source.extract'})).status,400)
 // Exact owner source -> citation -> separate, private author artifact.
 const source=(await invoke('entity.save',{entity:{kind:'Source',title:'QA учебный источник',body:'Формула силы: m*a, единица Н.'}})).value.entity
 const cite=(await invoke('source.extract',{sourceIds:[source.id],query:'Формула'})).value.items[0].citation
 assert.equal((await invoke('source.verify',{citations:[cite]})).value.allVerified,true)
 const assessment={mode:'formula',reference:'m*a',variables:['m','a'],unit:'Н',citation:cite}
 assert.equal((await post({op:'assessment',action:'validate',spec:assessment})).ok,true)
 const spec={format:'docx',title:'Синтетический учебный документ',sections:[{title:'Источник',blocks:[{type:'paragraph',text:cite.quote}]}]}
 const request={op:'author',action:'compose',requestId:randomUUID(),spec}
 assert.equal((await post(request)).ok,false)
 const catalog=await post({op:'author',action:'catalog'});assert.equal(catalog.value.formats.docx,true)
 const approved=await post({...request,confirm:'create-editable-local-office'})
 assert.equal(approved.ok,true,JSON.stringify(approved))
 const art=approved.value.artifact, chunks=[]
 for(let part=0;part<art.parts;part++){
 const r=await post({op:'asset',action:'get',ref:art.ref,part});assert.equal(r.ok,true);chunks.push(Buffer.from(r.value,'base64'))
 }
 const bytes=Buffer.concat(chunks)
 assert.equal(bytes.length,art.size);assert.equal(createHash('sha256').update(bytes).digest('hex'),art.digest);assert.equal(bytes.subarray(0,2).toString(),'PK')
 assert.deepEqual((await post({...request,confirm:'create-editable-local-office'})).value,approved.value)
 const job=await tools.get('astrid_runtime_prepare').execute({tool:'office.author',args:{spec,citations:[cite]}},{callId:randomUUID(),signal:AbortSignal.timeout(6000)})
 const rid=JSON.parse(job.result).run.id
 assert.equal((await invoke('run.get',{id:rid})).value.run.state,'waiting_approval')
 await invoke('entity.save',{entity:{...source,private:true}})
 assert.equal((await invoke('source.verify',{citations:[cite]})).value.allVerified,false)
 const proposal=(await invoke('proposal.list')).value.items.find(x=>x.runId===rid)
 assert.ok(proposal)
 const accept=await invoke('proposal.resolve',{id:proposal.id,decision:'accept'})
 assert.equal(accept.ok,false);assert.equal(accept.error,'source_context_changed')
 assert.equal((await invoke('run.get',{id:rid})).value.run.state,'waiting_approval')
 }finally{
  for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r))
  for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})
 }
})

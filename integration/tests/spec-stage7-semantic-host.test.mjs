import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {randomUUID} from 'node:crypto'
const modules=process.env.ASTRID_DSH_NODE_MODULES
const root=resolve(import.meta.dirname,'../..')
test('Stage7 real DSH HTTP bridge reserves exact citations before selected model; no silent repeat',{skip:!modules&&'official DSH SDK required'},async()=>{
 const require=createRequire(join(resolve(modules,'..'),'package.json'));const {Context}=await import(pathToFileURL(require.resolve('@deepseek-ai/cordis')).href);assert.ok(Context)
 const dir=await mkdtemp(join(tmpdir(),'astrid-semantic-'));const old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=join(dir,'owner');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3';process.env.HOME=dir;process.env.USERPROFILE=dir
 const clean=[],calls=[];let bad=false,server,handler
 try{
  const llm={async listProviders(){return [{id:'fixture'}]},async listModels(){return [{id:'reason-fixture',inputModalities:['text']}]},async prepareCall(o){assert.equal(o.provider,'fixture');return {config:{},async *stream(spec){calls.push(spec);const text=spec.messages[0].content[0].text;const sources=JSON.parse(text.slice(text.lastIndexOf('Источник:\n')+10));assert.equal(sources.length,1);assert.equal(sources[0].timeMs,2000);assert.ok(sources[0].quote.includes('доклад'));assert.equal(spec.messages[0].content.length,1);yield {type:'text-delta',index:0,text:JSON.stringify({items:[{kind:'Task',title:'Доклад',body:'Подготовить доклад',citations:[bad?'0'.repeat(64):sources[0].id]}]})};yield {type:'usage',usage:{inputTokens:20,outputTokens:10,totalTokens:30}}}}}}
  const ctx={llm,get(){return null},webServer:{register(s){handler=s.handler}},tools:{register(){}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
  const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?stage7');lib.apply(ctx,{})
  server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
  const post=async data=>{const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
  const rt=(action,body={})=>post({op:'runtime',action,requestId:randomUUID(),...body})
  assert.equal((await rt('model.configure',{routes:{reason:[{id:'reason-fixture',provider:'fixture',local:false,timeoutSec:30}]}})).ok,true)
  const orig=await rt('recording.begin',{title:'Synthetic fixture',audioRef:'fixture'});assert.equal(orig.ok,true,JSON.stringify(orig));const rid=orig.value.recording.id
  const src=await rt('recording.segment',{recordingId:rid,timeMs:2000,endMs:4500,provider:'fixture',text:'Домашнее задание: подготовить доклад.'});assert.equal(src.ok,true,JSON.stringify(src))
  await rt('recording.finish',{recordingId:rid,durationMs:4500})
  const p=await rt('recording.semantic.preview',{recordingId:rid});assert.equal(p.ok,true,JSON.stringify(p))
  const q={op:'lecture_semantic',action:'analyze',recordingId:rid,offset:0,packetDigest:p.value.packetDigest,provider:'fixture',requestId:randomUUID(),optIn:true,confirm:'analyze-reviewed-lecture-sources',localOnly:false}
  assert.equal((await post(q)).error,'semantic_consent_required');assert.equal(calls.length,0)
  assert.equal((await post({op:'runtime_worker',action:'recording.semantic.read',recordingId:rid,packetDigest:p.value.packetDigest})).status,400)
  const a=await post({...q,remoteConsent:true});assert.equal(a.ok,true,JSON.stringify(a));assert.equal(a.value.draft.items[0].citations[0].digest,p.value.citations[0].digest);assert.equal(a.value.interpretationVerified,false);assert.equal(calls.length,1)
  assert.equal((await post({...q,remoteConsent:true})).value.cached,true);assert.equal(calls.length,1)
  bad=true;const badReq={...q,requestId:randomUUID(),remoteConsent:true};assert.equal((await post(badReq)).error,'invalid_semantic_citations');assert.equal(calls.length,2);assert.equal((await post(badReq)).error,'semantic_attempt_requires_new_request');assert.equal(calls.length,2)
  const d=a.value.draft,x=d.items[0],accept={recordingId:rid,draftId:d.id,itemId:x.id,confirm:'save-reviewed-semantic-candidate'};assert.equal((await rt('recording.semantic.accept',accept)).ok,true)
  const modified=await rt('entity.save',{entity:{...src.value.entity,body:'Changed fixture source'}});assert.equal(modified.ok,true,JSON.stringify(modified))
  const stale=await rt('recording.semantic.list',{recordingId:rid});assert.ok(stale.value.items.every(d=>!d.current&&d.items.length===0))
  assert.equal((await post({...q,remoteConsent:true})).error,'lecture_packet_changed');assert.equal(calls.length,2)
 }finally{for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r));for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON','HOME','USERPROFILE']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})}
})

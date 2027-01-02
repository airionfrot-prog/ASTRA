import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm,mkdir,writeFile,stat} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {spawnSync} from 'node:child_process'
const root=resolve(import.meta.dirname,'../..')
async function isolatedHost(options,body){
 const temp=await mkdtemp(join(tmpdir(),'astrid-stage5-host-')),old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3'
 process.env.HOME=temp;process.env.USERPROFILE=temp
 if(options.bound)process.env.ASTRID_DATA_DIR=join(temp,'selected');else delete process.env.ASTRID_DATA_DIR
 if(options.tiny){
  const tr=join(temp,'tiny');await mkdir(join(tr,'target','release'),{recursive:true});await mkdir(join(tr,'models'),{recursive:true})
  // Deliberately invalid executable bytes, never allowed to launch. Presence alone is not trust.
  await writeFile(join(tr,'target','release',process.platform==='win32'?'astrid_transcribe.exe':'astrid_transcribe'),Buffer.from('QA must not launch this'),{mode:0o700})
  await writeFile(join(tr,'models','en-ru-uk.tzf'),Buffer.from('unverified-fixture'));await writeFile(join(tr,'models','silero_vad.onnx'),Buffer.from('unverified-fixture'));await writeFile(join(tr,'models','tinypar.tpar'),Buffer.from('unverified-fixture'))
  process.env.ASTRID_TINYASR_ROOT=tr
 }
 const clean=[],tools=new Map();let handle,server
 const ctx={get(){return null},webServer:{register(s){handle=s.handler}},tools:{register(s){tools.set(s.name,s)}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
 try{
  const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?stage5-'+Math.random());lib.apply(ctx,{});lib.apply(ctx,{personal:true})
  server=createServer((q,s)=>handle(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
  async function post(data){const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
  await body(post,temp)
 }finally{
  for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r))
  for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON','ASTRID_TINYASR_ROOT','HOME','USERPROFILE']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(temp,{recursive:true,force:true})
 }
}
test('unbound installed DSH refuses old default profile, but owner setup is truthful',async()=>{
 await isolatedHost({bound:false},async(post,temp)=>{
  const s=await post({op:'runtime',action:'system.setup'});assert.equal(s.ok,true,JSON.stringify(s));assert.equal(s.value.profileMode,'not-selected');assert.equal(s.value.items[0].status,'missing')
  const blocked=await post({op:'runtime',action:'entity.list',kind:'Source'});assert.equal(blocked.error,'profile_not_selected')
  await assert.rejects(()=>stat(join(temp,'.dsh','profiles','desktop','astrid-data')),/ENOENT/)
 })
})
test('bound installed DSH setup reads real SQLite; unverified TinyASR presence denied before native live/file launch',async()=>{
 await isolatedHost({bound:true,tiny:true},async(post,temp)=>{
  const s=await post({op:'runtime',action:'system.setup'});assert.equal(s.ok,true,JSON.stringify(s));assert.equal(s.value.profileMode,'explicit-local-profile');assert.equal(s.value.selfCheck.fts5,true);assert.equal(s.value.selfCheck.externalServicesTested,false);assert.equal(JSON.stringify(s.value).includes(temp),false)
  const a=await post({op:'runtime',action:'model.assets.get'});assert.equal(a.ok,true);assert.notEqual(a.value.items.find(x=>x.id==='tinyasr-live').status,'ready')
  assert.equal((await post({op:'runtime_worker',action:'model.assets.check',assetId:'tinyasr-live'})).status,400)
  const live=await post({op:'tiny_live',action:'start'});assert.equal(live.status,503);assert.equal(live.error,'model_asset_unverified');assert.ok(!live.token)
  const begin=await post({op:'voice_file',action:'begin',mode:'transcribe'});assert.ok(begin.key)
  await post({op:'voice_file',action:'write',key:begin.key,pos:0,data:Buffer.from('QA input deliberately not audio').toString('base64')})
  const run=await post({op:'voice_file',action:'run',key:begin.key});assert.ok(run.error);assert.ok(!run.finished)
  await post({op:'voice_file',action:'close',key:begin.key})
  const entity=await post({op:'runtime',action:'entity.save',requestId:'qa-stage5',entity:{kind:'Note',title:'synthetic note'}});assert.equal(entity.ok,true)
 })
})

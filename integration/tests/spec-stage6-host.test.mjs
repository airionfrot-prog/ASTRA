import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm,readFile} from 'node:fs/promises'
import {existsSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {createHash,randomUUID} from 'node:crypto'
import {spawnSync} from 'node:child_process'
const modules=process.env.ASTRID_DSH_NODE_MODULES
const root=resolve(import.meta.dirname,'../..')
const wait=ms=>new Promise(r=>setTimeout(r,ms))
test('Stage 6 HTTP uses official DSH raster attachment storage and selected controller ABI, cooperative worker restart', {skip:!modules&&'official DSH SDK required'},async()=>{
 const require=createRequire(join(resolve(modules,'..'),'package.json'));const dep=name=>import(pathToFileURL(require.resolve('@deepseek-ai/'+name)).href)
 const {Context}=await dep('cordis');const real=new Context(),dir=await mkdtemp(join(tmpdir(),'astrid-stage6-'));const old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=join(dir,'owner');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3'
 process.env.HOME=dir;process.env.USERPROFILE=dir
 const clean=[],calls=[],sessionReads=[],sessionCancels=[];let cursor=10,server,handler,attachmentFiber,plotterServer;const plotterCalls=[]
 try{
  if(existsSync(join(root,'astrid/core/application/plotter_preview.py'))){
   plotterServer=createServer(async(req,res)=>{let b='';for await(const part of req)b+=part;plotterCalls.push(req.url);assert.equal(req.url,'/api/gcode/preview');const code='G21\nG90\nG1 Z-2 F3000\nG0 X4 Y3\nG1 Z2 F3000\nG1 X5 Y4 F1500\nG1 Z-2 F3000\nG0 X0 Y0\n';res.setHeader('content-type','application/json');res.end(JSON.stringify({gcode:code,blocked:false,preview_id:'fixture-only',stats:{fixture:true}}))});await new Promise(r=>plotterServer.listen(0,'127.0.0.1',r));process.env.ASTRID_PLOTTER_PREVIEW_ENABLE='1';process.env.ASTRID_PLOTTER_PREVIEW_URL='http://127.0.0.1:'+plotterServer.address().port
  }
  const local=await dep('dsh-attachment-local');attachmentFiber=await real.plugin(local.default,{dshHome:join(dir,'harness-fixture')})
  const actualStore=real.attachments;assert.equal(typeof actualStore.saveImages,'function')
  const llm={async listProviders(){return [{id:'fixture'}]},async listModels(){return [{id:'vision-test',inputModalities:['text','image']}]},async prepareCall(o){return {config:{},async *stream(spec){calls.push(spec);const image=spec.messages[0].content.find(x=>x.type==='image');assert.ok(image?.attachment);const read=await actualStore.readImage(image.attachment);assert.equal(read.ref.width,8);assert.equal(read.ref.height,6);yield {type:'text-delta',index:0,text:'Synthetic fixture observation'};yield {type:'usage',usage:{inputTokens:12,outputTokens:4,totalTokens:16}}}}}}
  // Only the public SessionController state/cancel ABI is mocked. Any search,
  // history, prompt or queue-resume call would fail the fixture immediately.
  const selected='explicit-current-fixture';const controller={async state({sessionId}){assert.equal(sessionId,selected);sessionReads.push(sessionId);return {cursor,active:true,running:true,queue:[{content:[{text:'DO NOT EXPOSE'}]}],pendingInput:['approval']}},cancel({sessionId}){assert.equal(sessionId,selected);sessionCancels.push(sessionId);return {accepted:true}},list(){throw Error('forbidden')},prompt(){throw Error('forbidden')},resumeQueue(){throw Error('forbidden')}}
  const ctx={llm,attachments:actualStore,sessionController:controller,get(){return null},webServer:{register(s){handler=s.handler}},tools:{register(){}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
  const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?stage6');lib.apply(ctx,{})
  server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
  const post=async data=>{const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
  const rt=(action,body={})=>post({op:'runtime',action,requestId:randomUUID(),...body})
  assert.deepEqual((await post({op:'dsh_session',action:'status'})).value,{available:true,bound:false})
  assert.equal((await post({op:'dsh_session',action:'bind',sessionId:selected})).error,'confirmation_required');assert.equal(sessionReads.length,0)
  const bound=(await post({op:'dsh_session',action:'bind',sessionId:selected,confirm:'bind-selected-dsh-session'})).value;assert.equal(bound.queueCount,1);assert.ok(!JSON.stringify(bound).includes('DO NOT EXPOSE'));assert.equal(bound.cursor,10)
  cursor=11;assert.equal((await post({op:'dsh_session',action:'cancel',sessionId:selected,cursor:10,confirm:'cancel-selected-dsh-session'})).error,'session_changed_review_again');assert.equal(sessionCancels.length,0)
  assert.equal((await post({op:'dsh_session',action:'cancel',sessionId:selected,cursor:11,confirm:'cancel-selected-dsh-session'})).value.cancellationRequested,true)
  assert.equal((await post({op:'dsh_session',action:'prompt',text:'not admitted'})).error,'invalid');assert.equal(sessionCancels.length,1)
  await post({op:'dsh_session',action:'unbind'});assert.equal((await post({op:'dsh_session',action:'status'})).value.bound,false)
  assert.equal((await rt('model.configure',{routes:{vision:[{id:'vision-test',provider:'fixture',local:false,timeoutSec:30}]}})).ok,true)
  const generated=spawnSync(process.env.ASTRID_PYTHON,['-c',"from PIL import Image;import sys;Image.new('RGB',(8,6),'blue').save(sys.stdout.buffer,format='PNG')"]);assert.equal(generated.status,0,generated.stderr.toString());const bytes=generated.stdout;const digest=createHash('sha256').update(bytes).digest('hex'),ref='media:vision-fixture'
  assert.equal((await post({op:'asset',action:'put',ref,digest,size:bytes.length,mime:'image/png',part:0,data:bytes.toString('base64')})).ok,true)
  assert.equal((await post({op:'asset',action:'finish',ref,digest})).ok,true)
  const d=(await rt('entity.save',{entity:{kind:'Photo',title:'Fixture raster',meta:{photoRef:ref}}})).value.entity
  const p=(await rt('vision.image.preview',{sourceIds:[d.id]})).value;assert.equal(p.images[0].digest,digest);const images=p.images.map(({sourceId,revision,digest})=>({sourceId,revision,digest}))
  const q={op:'runtime_model',capability:'vision',text:'Inspect this test raster',provider:'fixture',localOnly:false,optIn:true,images,imageConfirm:'reviewed-image-to-harness-provider'}
  assert.equal((await post(q)).error,'vision_consent_required');assert.equal(calls.length,0)
  const success=await post({...q,remoteImageConsent:true});assert.equal(success.ok,true,JSON.stringify(success));assert.equal(success.value.images[0].digest,digest);assert.equal(success.value.interpretationVerified,false);assert.equal(calls.length,1);assert.equal(calls[0].messages[0].content.length,2)
  const hidden=(await rt('entity.save',{entity:{kind:'Photo',title:'private alias',private:true,meta:{photoRef:ref}}})).value.entity
  assert.equal((await post({...q,remoteImageConsent:true})).error,'vision_source_unavailable');assert.equal(calls.length,1)
  assert.equal((await post({op:'runtime_worker',action:'vision.image.read',images})).status,400)
  // The actual DSH bridge must route portable restore owner ops, not merely
  // the standalone native IPC. Stage exact SQLite bytes from this fixture.
  const exported=await rt('profile.export.begin',{includePrivate:true,confirm:'export-profile-with-private'});assert.equal(exported.ok,true,JSON.stringify(exported));const e=exported.value
  const target=join(dir,'new-reviewed-profile'),ticket=await post({op:'restore',action:'begin',target,size:e.size,sha256:e.sha256,confirm:'inspect-private-profile',requestId:randomUUID()});assert.equal(ticket.ok,true,JSON.stringify(ticket));const rid=ticket.value.restoreId
  for(let i=0;i<e.parts;i++){const part=await rt('profile.export.get',{exportId:e.exportId,part:i});assert.equal(part.ok,true);assert.equal((await post({op:'restore',action:'put',restoreId:rid,part:i,data:part.value.data})).ok,true)}
  const planned=await post({op:'restore',action:'plan',restoreId:rid});assert.equal(planned.ok,true,JSON.stringify(planned));assert.equal(planned.value.counts.verifiedAssets,1)
  const restored=await post({op:'restore',action:'commit',restoreId:rid,planId:planned.value.planId,confirm:'restore-to-new-profile'});assert.equal(restored.ok,true,JSON.stringify(restored));assert.equal(restored.value.requiresRestart,true)
  assert.equal((await post({op:'restore',action:'rollback',restoreId:rid,rollbackId:restored.value.rollbackId,confirm:'quarantine-unchanged-restore'})).ok,true)
  if(plotterServer){
   const cat=await post({op:'plotter',action:'catalog'});assert.equal(cat.ok,true,JSON.stringify(cat));assert.equal(cat.value.available,true)
   const prev=await post({op:'plotter',action:'preview',requestId:randomUUID(),confirm:'preview-only-no-motion',widthMm:210,heightMm:297,scene:{objects:[{id:'p',no_optimize:true,paths:[[[4,3],[5,4]]]}]},cfg:{origin:'top-left',pen_mode:'z',z_up:-2,z_down:2,feed_rate:1500,z_feed:3000}});assert.equal(prev.ok,true,JSON.stringify(prev));assert.equal(prev.value.receipt.physicalSent,false);assert.equal(prev.value.receipt.verified,true);assert.deepEqual(plotterCalls,['/api/gcode/preview'])
  }
  let first;for(let i=0;i<30;i++){try{first=JSON.parse(await readFile(join(process.env.ASTRID_DATA_DIR,'worker-health.json'),'utf8')).pid;break}catch{await wait(250)}}assert.ok(first)
  assert.equal((await post({op:'worker_restart'})).error,'confirmation_required');assert.equal((await post({op:'worker_restart',confirm:'restart-owned-worker-after-current-job'})).value.graceful,true)
  let next;for(let i=0;i<55;i++){try{next=JSON.parse(await readFile(join(process.env.ASTRID_DATA_DIR,'worker-health.json'),'utf8')).pid;if(next!==first)break}catch{}await wait(250)}assert.ok(next&&next!==first,'actual supervised child did not restart')
 }finally{for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r));if(plotterServer)await new Promise(r=>plotterServer.close(r));if(attachmentFiber)await attachmentFiber.dispose();for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON','HOME','USERPROFILE','ASTRID_PLOTTER_PREVIEW_ENABLE','ASTRID_PLOTTER_PREVIEW_URL']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})}
})

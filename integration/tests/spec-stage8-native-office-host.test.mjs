import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {createHash,randomUUID} from 'node:crypto'
import {spawnSync} from 'node:child_process'
const modules=process.env.ASTRID_DSH_NODE_MODULES,root=resolve(import.meta.dirname,'../..')
test('Stage8 real DSH owner HTTP isolated Office handoff: admitted exact bytes, explicit confirmation, no launch or model route',{skip:!modules&&'official DSH SDK required'},async()=>{
 const require=createRequire(join(resolve(modules,'..'),'package.json'));const {Context}=await import(pathToFileURL(require.resolve('@deepseek-ai/cordis')).href);assert.ok(Context)
 const dir=await mkdtemp(join(tmpdir(),'astrid-native-office-host-'));const old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=join(dir,'owner');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3';process.env.HOME=dir;process.env.USERPROFILE=dir
 for(const k of ['ASTRID_OFFICE_EDITOR','ASTRID_OFFICE_EXECUTABLE','ASTRID_OFFICE_EXECUTABLE_SHA256'])delete process.env[k]
 const clean=[];let server,handler
 try{
  const ctx={get(){return null},webServer:{register(s){handler=s.handler}},tools:{register(){}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
  const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?stage8native');lib.apply(ctx,{})
  server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
  const post=async data=>{const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
  const api=(action,body={})=>post({op:'office_handoff',action,...body})
  const cat=await api('catalog');assert.equal(cat.ok,true,JSON.stringify(cat));assert.equal(cat.value.status,'missing')
  const generated=spawnSync(process.env.ASTRID_PYTHON,['-c',"from docx import Document;import sys;d=Document();d.add_paragraph('Synthetic DSH native Office handoff fixture');d.save(sys.stdout.buffer)"]);assert.equal(generated.status,0,generated.stderr.toString())
  const bytes=generated.stdout,sha=createHash('sha256').update(bytes).digest('hex'),requestId=randomUUID(),docId=randomUUID(),q={requestId,docId,format:'docx',title:'native-fixture.docx',size:bytes.length,sha256:sha,baseDigest:sha}
  assert.equal((await api('begin',q)).error,'confirmation_required')
  const begun=await api('begin',{...q,confirm:'prepare-office-working-copy'});assert.equal(begun.ok,true,JSON.stringify(begun));assert.equal(begun.value.sessionId,requestId);assert.equal(begun.value.private,true)
  const put=await api('put',{sessionId:requestId,part:0,data:bytes.toString('base64')});assert.equal(put.ok,true,JSON.stringify(put));assert.equal(put.value.sha256,sha)
  const sealed=await api('seal',{sessionId:requestId});assert.equal(sealed.ok,true,JSON.stringify(sealed));assert.equal(sealed.value.sourceSha256,sha);assert.equal(sealed.value.stage,'prepared')
  let list=await api('list',{docId});assert.equal(list.value.items.length,1);assert.equal((await api('list',{docId:randomUUID()})).value.items.length,0)
  assert.equal((await api('launch',{sessionId:requestId,requestId:randomUUID()})).error,'confirmation_required')
  assert.equal((await api('launch',{sessionId:requestId,requestId:randomUUID(),confirm:'open-reviewed-native-office-copy',expectedExecutableSha256:sha})).error,'configure_an_owner_installed_editor')
  const inspected=await api('inspect',{sessionId:requestId,confirm:'inspect-native-office-saved-copy'});assert.equal(inspected.ok,true,JSON.stringify(inspected));assert.equal(inspected.value.changed,false);assert.equal(inspected.value.sha256,sha)
  assert.equal((await post({op:'runtime_agent',action:'office_handoff',sessionId:requestId})).status,400)
  const archive=await api('archive',{sessionId:requestId,confirm:'archive-closed-office-session-without-deleting'});assert.equal(archive.ok,true,JSON.stringify(archive));assert.equal(archive.value.deleted,false)
  assert.equal((await api('list',{docId})).value.items.length,0)
 }finally{for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r));for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON','HOME','USERPROFILE','ASTRID_OFFICE_EDITOR','ASTRID_OFFICE_EXECUTABLE','ASTRID_OFFICE_EXECUTABLE_SHA256']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})}
})

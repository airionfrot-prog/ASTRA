import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {randomUUID} from 'node:crypto'
const modules=process.env.ASTRID_DSH_NODE_MODULES,root=resolve(import.meta.dirname,'../..')
test('Stage8 real DSH owner bridge can inspect and configure disabled public metadata scope, not agent or arbitrary source',{skip:!modules&&'official DSH SDK required'},async()=>{
 const require=createRequire(join(resolve(modules,'..'),'package.json'));const {Context}=await import(pathToFileURL(require.resolve('@deepseek-ai/cordis')).href);assert.ok(Context)
 const dir=await mkdtemp(join(tmpdir(),'astrid-monitor-host-'));const old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=join(dir,'owner');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3';process.env.HOME=dir;process.env.USERPROFILE=dir
 const clean=[];let server,handler
 try{
  const ctx={get(){return null},webServer:{register(s){handler=s.handler}},tools:{register(){}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
  const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?stage8monitor');lib.apply(ctx,{})
  server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
  const post=async data=>{const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
  const rt=(action,body={})=>post({op:'runtime',action,requestId:randomUUID(),...body})
  let s=await rt('model.monitor.status');assert.equal(s.ok,true,JSON.stringify(s));assert.equal(s.value.config.enabled,false);assert.equal(s.value.cards.length,0);assert.equal(s.value.automaticInstall,false);assert.equal(s.value.sources.length,5)
  const q={revision:0,enabled:false,sourceIds:['qwen'],intervalHours:24};assert.equal((await rt('model.monitor.configure',q)).error,'confirmation_required')
  assert.equal((await rt('model.monitor.configure',{...q,sourceIds:['https://example.invalid'],confirm:'configure-public-release-monitor'})).error,'invalid_release_sources')
  const good=await rt('model.monitor.configure',{...q,confirm:'configure-public-release-monitor'});assert.equal(good.ok,true,JSON.stringify(good));assert.equal(good.value.config.enabled,false)
  assert.equal((await rt('model.monitor.check',{revision:1,confirm:'check-selected-public-release-sources'})).error,'monitor_config_changed');s=await rt('model.monitor.status');assert.equal(s.value.sources.find(x=>x.id==='qwen').lastAttemptAt,null);assert.equal(s.value.cards.length,0)
  assert.equal((await post({op:'runtime_worker',action:'scheduler.tick'})).status,400)
  assert.equal((await post({op:'runtime_agent',action:'model.monitor.status'})).status,400)
 }finally{for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r));for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON','HOME','USERPROFILE']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})}
})

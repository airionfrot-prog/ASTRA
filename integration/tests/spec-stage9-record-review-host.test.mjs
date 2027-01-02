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
test('Selected record consent is reachable by actual owner HTTP, never registered model tools', {skip:!modules&&'official DSH SDK required'},async()=>{
 const require=createRequire(join(resolve(modules,'..'),'package.json'));const {Context}=await import(pathToFileURL(require.resolve('@deepseek-ai/cordis')).href);assert.ok(Context)
 const dir=await mkdtemp(join(tmpdir(),'astrid-record-review-')),old={...process.env};process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=join(dir,'owner');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3';process.env.HOME=dir;process.env.USERPROFILE=dir
 const clean=[],tools=new Map();let server,handler
 try{
 const ctx={get(){return null},webServer:{register(s){handler=s.handler}},tools:{register(t){tools.set(t.name,t)}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
 const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?stage9-record-review');lib.apply(ctx,{});lib.apply(ctx,{personal:true});server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
 const post=async data=>{const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
 const rt=(action,body={})=>post({op:'runtime',action,requestId:randomUUID(),...body});const owner=async(action,body={})=>{const r=await rt(action,body);assert.equal(r.ok,true,JSON.stringify(r));return r.value}
 const n=(await owner('entity.save',{entity:{kind:'Note',title:'Selected record',body:'Exact synthetic source'}})).entity
 const items=(await owner('record.sync.preview',{items:[{kind:'native',id:n.id}]})).items;assert.equal(items[0].fields.body,'Exact synthetic source');const grant=await owner('record.sync.share',{items:items.map(x=>({kind:x.kind,id:x.id,revision:x.revision,digest:x.digest})),confirm:'share-selected-records-for-review'});assert.equal(grant.active,true)
 assert.ok(!(await post({op:'runtime_agent',action:'record.sync.preview',items:[{kind:'native',id:n.id}]})).ok)
 const cat=JSON.parse((await tools.get('astrid_runtime_catalog').execute({}, {callId:randomUUID(),signal:AbortSignal.timeout(20000)})).result);assert.ok(!cat.items.some(x=>x.name.startsWith('record.sync.')))
 const list=await owner('record.sync.list');assert.equal(list.grants[0].grantId,grant.grantId);assert.deepEqual(list.proposals,[]);await owner('record.sync.revoke',{grantId:grant.grantId,confirm:'revoke-selected-records'});assert.equal((await owner('record.sync.list')).grants[0].active,false)
 }finally{for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r));for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON','HOME','USERPROFILE']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})}
})

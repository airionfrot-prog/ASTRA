import test from 'node:test'
import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {createServer} from 'node:http'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
test('official Russian TinyASR -> real protected HTTP live frames -> stable transcript; no cloud', {skip:!process.env.ASTRID_TINYASR_ROOT||!process.env.ASTRID_QA_RUSSIAN_WAV||!process.env.ASTRID_QA_TINYASR_LIVE_HASHES},async()=>{
 const root=resolve(import.meta.dirname,'../..'),dir=await mkdtemp(join(tmpdir(),'asr-test-')),old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=dir
 const clean=[];let h,srv
 const ctx={get(){return null},webServer:{register(s){h=s.handler}},tools:{register(){}},systemPrompt:{section(){},context(){}},inject(_,f){f(this)},effect(f){const o=f();if(typeof o==='function')clean.push(o)}}
 try {
  const mod=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?real-tiny');mod.apply(ctx,{});mod.apply(ctx,{personal:true})
  srv=createServer((q,s)=>h(q,s));await new Promise(r=>srv.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+srv.address().port
  async function post(data){const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify({op:'tiny_live',...data})});const res=await r.json();assert.equal(r.status,200,JSON.stringify(res));return res}
  const v=await post({op:'runtime',action:'model.assets.verify',assetId:'tinyasr-live',requestId:'qa-install-verified',confirm:'verify-local-model-assets',expected:JSON.parse(process.env.ASTRID_QA_TINYASR_LIVE_HASHES)});assert.equal(v.value.verified,true)
  const pcm=spawnSync('ffmpeg',['-v','error','-i',process.env.ASTRID_QA_RUSSIAN_WAV,'-f','f32le','-ac','1','-ar','16000','pipe:1'],{maxBuffer:4e6});assert.equal(pcm.status,0)
  const {token}=await post({action:'start'});assert.ok(token)
  for(let i=0;i<pcm.stdout.length;i+=16000)await post({action:'frame',token,frame:pcm.stdout.subarray(i,i+16000).toString('base64')})
  const final=await post({action:'stop',token});assert.equal(final.ready,true);assert.match(final.text,/[А-Яа-я]/);console.log('TinyASR live final, synthetic:',final.text)
 }finally{
  for(const off of clean.reverse())await off();if(srv)await new Promise(r=>srv.close(r));await rm(dir,{recursive:true,force:true})
  for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}
 }
})

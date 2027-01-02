import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtemp,mkdir,writeFile,readFile,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {createServer} from 'node:http'
import {execFile} from 'node:child_process'
import {promisify} from 'node:util'
import vm from 'node:vm'

const root=resolve(import.meta.dirname,'../..')
const hostPath=join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')
const mirrorPath=join(root,'integration/database/host.mjs')
const paths=['harness-plugins/dsh-astrid-memory/lib/client.js','integration/database/client-sync.js','integration/database/plugin-client.js']

test('installed host and integration mirror stay byte-identical',async()=>{
 assert.deepEqual(await readFile(hostPath),await readFile(mirrorPath))
})
for(const path of paths){
 test(path+': nested initial sync conflicts are explicit; no duplicated marks',async()=>{
  const text=await readFile(join(root,path),'utf8')
  const start=text.indexOf('function canonical(value)'),end=text.indexOf('const keys=',start)
  assert.ok(start>=0&&end>start,'missing merge implementation')
  const combine=vm.runInNewContext(text.slice(start,end)+';initialUnion')
  const a={id:'a',history:[{name:'lecture',text:'Original'}]}
  const b={id:'a',history:[{name:'lecture',text:'Changed'}]}
  assert.throws(()=>combine([a],[b]),/conflict/)
  assert.equal(combine([{id:'a',history:[{name:'lecture',text:'Original'}]}],[{history:[{text:'Original',name:'lecture'}],id:'a'}]).length,1)
  const base={academic:'progress',course:'study-1'}
  assert.equal(combine([{...base,id:'a',grades:[5,4]}],[{...base,id:'a',grades:[5]}])[0].grades.length,2)
  assert.throws(()=>combine([{...base,id:'a',grades:[5,4]}],[{...base,id:'a',grades:[5,3]}]),/conflict/)
  assert.throws(()=>combine([{...base,id:'a',grades:[5],detail:{x:1}}],[{...base,id:'a',grades:[5],detail:{x:2}}]),/conflict/)
 })
}

test('actual installed host: loopback guard, bridge subprocess, seven calendar tools, safe pulse and abort',async t=>{
 const fixture=await mkdtemp(join(tmpdir(),'astrid-host-test-'))
 const oldEnv={...process.env}
 let server,handler
 const cleanups=[]
 const collected=new Map()
 const profile=join(fixture,'data')
 await mkdir(join(fixture,'core/api'),{recursive:true})
 await mkdir(profile)
 await writeFile(join(fixture,'core/api/bridge.py'),[
  'import json,sys,time',
  'for line in sys.stdin:',
  '  command=json.loads(line)',
  '  if command.get("action")=="office_read" and command.get("id")=="slow": time.sleep(5)',
  '  if command.get("action")=="office_read" and command.get("id")=="queue-blocker": time.sleep(.65)',
  '  if command.get("action")=="calendar_event_create" and command.get("fields",{}).get("title")=="slow-write":',
  '    from pathlib import Path',
  '    Path("mutation-started").write_text("started")',
  '    time.sleep(.45)',
  '    Path("mutation-committed").write_text("committed")',

  '  value={"op":command.get("op"),"action":command.get("action"),"echo":command.get("fields")}',
  '  print(json.dumps({"ok":True,"value":value}),flush=True)',
 ].join('\n'))
 process.env.ASTRID_ROOT=fixture
 process.env.ASTRID_DATA_DIR=profile
 process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3'
 const lookedUp=[]
 let streamMode='normal',stallStarted
 const llm={listProviders:async()=>[{id:'test'},{id:'other'}],listModels:async(id)=>{lookedUp.push(id);return [{id:'m'}]},prepareCall:async(_options,signal)=>{assert.ok(signal instanceof AbortSignal);return {config:{},async *stream(){
  const raw=JSON.stringify({sections:[{from:0,title:'Тема',notes:['Запись']}],facts:[]})
  if(streamMode==='stalled'){stallStarted?.();await new Promise(()=>{});return}
  if(streamMode==='out-of-order'){
   const mid=raw.indexOf('title');yield {type:'text-delta',index:1,text:raw.slice(mid)}
   yield {type:'text-delta',index:0,text:raw.slice(0,mid)}
  }else yield {type:'text-delta',index:0,text:raw}
 }}}}
 const ctx={
  llm,get(k){return k==='llm'?llm:null},
  tools:{register(spec){collected.set(spec.name,spec)}},
  inject(keys,fn){fn(this)},
  effect(fn){const value=fn();if(typeof value==='function')cleanups.push(value)},
  webServer:{register(route){assert.equal(route.path,'/api/astrid-local/v1');handler=route.handler;return ()=>{}}},
  systemPrompt:{section(){},context(){}}
 }
 t.after(async()=>{
  for(const fn of cleanups.reverse())fn()
  if(server)await new Promise(resolve=>server.close(resolve))
  for(const key of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON']){if(oldEnv[key]===undefined)delete process.env[key];else process.env[key]=oldEnv[key]}
  await rm(fixture,{recursive:true,force:true})
 })
 const mod=await import(hostPath+'?test-runtime-portability')
 mod.apply(ctx);mod.apply(ctx,{personal:true})
 assert.equal(typeof handler,'function')
 for(const action of ['range','event_create','event_update','event_delete','task_create','task_update','task_delete'])assert.ok(collected.has('astrid_calendar_'+action))
 server=createServer((req,res)=>handler(req,res))
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve))
 const url='http://127.0.0.1:'+server.address().port
 const post=async (body,origin=url)=>fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(body)})
 assert.equal((await post({op:'calendar',action:'range'},'https://example.test')).status,403)
 assert.equal((await fetch(url+'/api/astrid-local/v1')).status,403)
 const pulse=async()=> (await (await post({op:'pulse'})).json()).value
 const p0=await pulse()
 const range=await post({op:'calendar',action:'range',start:'2027-01-01',end:'2027-01-02',timezone:'Europe/Moscow'})
 assert.equal(range.status,200);assert.equal((await range.json()).value.op,'calendar')
 assert.equal(await pulse(),p0)
 const change=await post({op:'calendar',action:'event_create',fields:{title:'Regression'}})
 assert.equal(change.status,200);assert.equal((await change.json()).value.echo.title,'Regression')
 assert.equal(await pulse(),p0+1)
 const tool=collected.get('astrid_calendar_event_update')
 assert.deepEqual(tool.parameters.required,['id','revision','fields'])
 const raw=await tool.execute({id:'ev-1',revision:1,fields:{title:'Changed'}},{callId:'1',signal:AbortSignal.timeout(2000)})
 assert.equal(JSON.parse(raw.result).action,'calendar_event_update')
 assert.equal(await pulse(),p0+2)
 const invalid=await post({op:'voice_ai',action:'notes',optIn:false,body:'Учебный пример',provider:'test',model:'m'})
 assert.ok((await invalid.json()).error);assert.deepEqual(lookedUp,[])
 const note=await post({op:'voice_ai',action:'notes',optIn:true,body:'Учебный пример',provider:'test',model:'m'})
 assert.equal((await note.json()).sections[0].title,'Тема');assert.deepEqual(lookedUp,['test'])
 const slow=collected.get('astrid_office_read')
 await assert.rejects(slow.execute({id:'slow'},{callId:'2',signal:AbortSignal.timeout(80)}),/cancelled|aborted/i)
 const recovered=await collected.get('astrid_calendar_range').execute({start:'2027-01-01',end:'2027-01-02',timezone:'Europe/Moscow'},{callId:'3',signal:AbortSignal.timeout(2500)})
 assert.equal(JSON.parse(recovered.result).action,'calendar_range')
 // Queue cancellation must not wait for an unrelated active request.
 const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))
 const blocker=slow.execute({id:'queue-blocker'},{callId:'4',signal:AbortSignal.timeout(2000)})
 await wait(35)
 const queuedStart=performance.now()
 await assert.rejects(slow.execute({id:'never-dispatch'},{callId:'5',signal:AbortSignal.timeout(40)}),/cancelled|aborted/i)
 const queuedMs=performance.now()-queuedStart
 t.diagnostic('queued cancellation: '+Math.round(queuedMs)+' ms')
 assert.ok(queuedMs<350,'queued cancellation waited for active bridge request')
 await blocker
 // Once a mutation has crossed the pipe boundary, finish the local transaction.
 // The caller can stop waiting, but the result is not described as an undone write.
 const write=collected.get('astrid_calendar_event_create'),controller=new AbortController()
 const writing=write.execute({fields:{title:'slow-write'}},{callId:'6',signal:controller.signal})
 for(let i=0;i<60;i++){try{await readFile(join(fixture,'mutation-started'));break}catch{await wait(15)}}
 assert.equal(await readFile(join(fixture,'mutation-started'),'utf8'),'started')
 const written=assert.rejects(writing,/mutation_status_unknown/)
 controller.abort()
 await written
 const next=await collected.get('astrid_calendar_range').execute({start:'2027-01-01',end:'2027-01-02',timezone:'Europe/Moscow'},{callId:'7',signal:AbortSignal.timeout(2500)})
 assert.equal(JSON.parse(next.result).action,'calendar_range')
 assert.equal(await readFile(join(fixture,'mutation-committed'),'utf8'),'committed')
 const payload={op:'voice_ai',action:'notes',optIn:true,body:'Учебный пример',provider:'test',model:'m'}
 streamMode='out-of-order'
 const reordered=await post(payload)
 assert.equal((await reordered.json()).sections[0].title,'Тема')
 // Simulate a provider that never resolves a streaming next() even after
 // abort. Six sequential abandoned HTTP clients must not exhaust pending slots.
 for(let i=0;i<6;i++){
  streamMode='stalled'
  let mark;const started=new Promise(resolve=>{mark=resolve});stallStarted=mark
  const client=new AbortController()
  const hanging=fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(payload),signal:client.signal})
  const stopped=assert.rejects(hanging,/abort/i)
  await Promise.race([started,wait(1000).then(()=>{throw Error('provider was not entered')})])
  client.abort();await stopped
  await wait(35)
 }
 streamMode='normal';stallStarted=null
 const recoveredNote=await post(payload)
 assert.equal(recoveredNote.status,200);assert.equal((await recoveredNote.json()).sections[0].title,'Тема')
 const invalidJson=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:'{bad'})
 assert.equal(invalidJson.status,400);assert.equal((await invalidJson.json()).error,'invalid')


})


test('lecture media peaks works with a synthetic PCM WAV and no speech model', async t=>{
 const run=promisify(execFile),dir=await mkdtemp(join(tmpdir(),'astrid-ffmpeg-test-'))
 t.after(()=>rm(dir,{recursive:true,force:true}))
 const py=process.env.ASTRID_TEST_PYTHON||(process.platform==='win32'?'python.exe':'python3')
 const ffmpeg=process.env.ASTRID_FFMPEG||'ffmpeg'
 try{await run(ffmpeg,['-version'])}catch{t.skip('ffmpeg not installed');return}
 const rate=16000,pcm=Buffer.alloc(rate*2)
 for(let i=0;i<rate;i++)pcm.writeInt16LE(Math.round(6000*Math.sin(i*Math.PI*880/rate)),i*2)
 const header=Buffer.alloc(44)
 header.write('RIFF',0);header.writeUInt32LE(36+pcm.length,4);header.write('WAVEfmt ',8);header.writeUInt32LE(16,16);header.writeUInt16LE(1,20);header.writeUInt16LE(1,22);header.writeUInt32LE(rate,24);header.writeUInt32LE(rate*2,28);header.writeUInt16LE(2,32);header.writeUInt16LE(16,34);header.write('data',36);header.writeUInt32LE(pcm.length,40)
 await writeFile(join(dir,'input'),Buffer.concat([header,pcm]))
 const {stdout}=await run(py,['-X','utf8',join(root,'astrid/core/audio_win/lecture_media.py'),dir,'peaks'],{env:{...process.env,ASTRID_FFMPEG:ffmpeg}})
 const result=stdout.trim().split('\n').map(line=>JSON.parse(line)).at(-1)
 assert.equal(result.finished,true,JSON.stringify(result));assert.ok(Math.abs(result.duration-1)<.01);assert.ok(result.peaks.every(v=>v>=0&&v<=100))
})

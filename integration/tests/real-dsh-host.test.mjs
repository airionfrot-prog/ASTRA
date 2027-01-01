import test from 'node:test'
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join,resolve} from 'node:path'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'

const modules=process.env.ASTRID_DSH_NODE_MODULES
test('official DSH native tools -> installed ASTRID host -> Python -> SQLite', {skip:!modules&&'set ASTRID_DSH_NODE_MODULES to the official DSH installation'},async()=>{
 const root=resolve(import.meta.dirname,'../..')
 const require=createRequire(join(resolve(modules,'..'),'package.json'))
 const dep=name=>import(pathToFileURL(require.resolve('@deepseek-ai/'+name)).href)
 const {Context}=await dep('cordis')
 const ctx=new Context(),fibers=[]
 const dir=await mkdtemp(join(tmpdir(),'astrid-dsh-test-'))
 const environment={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid')
 process.env.ASTRID_DATA_DIR=dir
 process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||(process.platform==='win32'?'python.exe':'python3')
 try{
  for(const id of ['dsh-session-data-persisted','dsh-session-projection','dsh-system-prompt','dsh-tools','dsh-tool-registry-native']){
   const m=await dep(id);fibers.push(await ctx.plugin(m.default||m))
  }
  const m=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href)
  fibers.push(await ctx.plugin(m,{}))
  fibers.push(await ctx.plugin(m,{personal:true}))
  const assembly=await ctx.systemPrompt.assemble()
  assert.equal(assembly.tools.filter(t=>t.name.startsWith('astrid_calendar_')).length,7)
  const call=async (action,args)=>{
   const response=await ctx.tools.execute({calls:[{type:'tool-call',id:crypto.randomUUID(),name:'astrid_calendar_'+action,arguments:JSON.stringify(args)}],signal:AbortSignal.timeout(10000)})
   return response.results[0].result
  }
  const ok=async (action,args)=>{
   const r=await call(action,args)
   assert.equal(r.isError,false,JSON.stringify(r.content))
   return JSON.parse(r.value.result)
  }
  const date={start:'2027-01-01',end:'2027-01-02',timezone:'Europe/Moscow'}
  assert.equal((await ok('range',date)).events.length,0)
  const c=await ok('event_create',{fields:{title:'Integration test',start:'2027-01-01T10:00:00+03:00',end:'2027-01-01T11:00:00+03:00',timezone:'Europe/Moscow',allDay:false}})
  assert.equal(c.event.startUtc,'2027-01-01T07:00:00+00:00')
  const s=await ok('event_update',{id:c.id,revision:c.revision,fields:{title:'Updated'}})
  assert.ok(s.revision>c.revision)
  assert.equal((await call('event_update',{id:c.id,revision:c.revision,fields:{title:'Stale'}})).isError,true)
  const t=await ok('task_create',{fields:{title:'Task',date:'2027-01-01',time:'12:00',minutes:30,done:false}})
  const t2=await ok('task_update',{id:t.id,revision:t.revision,fields:{done:true}})
  const listed=await ok('range',date)
  assert.equal(listed.events.find(e=>e.id===c.id).title,'Updated')
  assert.equal(listed.tasks.find(e=>e.id===t.id).done,true)
  await ok('event_delete',{id:s.id,revision:s.revision})
  await ok('task_delete',{id:t2.id,revision:t2.revision})
  const deleted=await ok('range',date)
  assert.ok(deleted.events.every(e=>e.id!==c.id)&&deleted.tasks.every(e=>e.id!==t.id))
 }finally{
  for(const f of fibers.reverse())await f.dispose()
  for(const key of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON']){
   if(environment[key]===undefined)delete process.env[key]
   else process.env[key]=environment[key]
  }
  await rm(dir,{recursive:true,force:true})
 }
})

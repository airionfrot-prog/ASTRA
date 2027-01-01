import test from 'node:test'
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join,resolve} from 'node:path'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'

const modules=process.env.ASTRID_DSH_NODE_MODULES
test('FRID official native DSH registry -> actual Python bridge -> actual SQLite: memory, study, workspace, receipts',
 {skip:!modules&&'set ASTRID_DSH_NODE_MODULES to official DSH installation'},async()=>{
 const root=resolve(import.meta.dirname,'../..')
 const require=createRequire(join(resolve(modules,'..'),'package.json'))
 const dep=name=>import(pathToFileURL(require.resolve('@deepseek-ai/'+name)).href)
 const {Context}=await dep('cordis')
 const ctx=new Context(),fibers=[],dir=await mkdtemp(join(tmpdir(),'astrid-frid-real-agent-'))
 const environment={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid')
 process.env.ASTRID_DATA_DIR=dir
 process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||(process.platform==='win32'?'python.exe':'python3')
 try{
  for(const id of ['dsh-session-data-persisted','dsh-session-projection','dsh-system-prompt','dsh-tools','dsh-tool-registry-native']){
   const m=await dep(id);fibers.push(await ctx.plugin(m.default||m))
  }
  const m=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?frid-real-agent')
  fibers.push(await ctx.plugin(m,{}));fibers.push(await ctx.plugin(m,{personal:true}))
  const assembly=await ctx.systemPrompt.assemble()
  assert.equal(assembly.tools.filter(t=>t.name.startsWith('astrid_')).length,27)
  const call=async (action,args,id=crypto.randomUUID())=>{
   const response=await ctx.tools.execute({calls:[{type:'tool-call',id,name:'astrid_'+action,arguments:JSON.stringify(args)}],signal:AbortSignal.timeout(15000)})
   return response.results[0].result
  }
  const ok=async(action,args,id)=>{
   const r=await call(action,args,id);assert.equal(r.isError,false,JSON.stringify(r.content))
   return JSON.parse(r.value.result)
  }
  const same=crypto.randomUUID(),noteArgs={text:'Синтетическая заметка FRID receipt',collection:'Тест',source:'QA fixture'}
  const note=await ok('memory_save',noteArgs,same)
  const repeated=await ok('memory_save',noteArgs,same)
  assert.equal(note.id,repeated.id)
  const conflict=await call('memory_save',{...noteArgs,text:'Не должно записаться'},same)
  assert.equal(conflict.isError,true);assert.match(JSON.stringify(conflict.content),/request_conflict/)
  const found=await ok('search',{space:'memory',query:'FRID receipt'})
  assert.deepEqual(found.items.map(x=>x.id),[note.id])
  const folders=await ok('folders',{path:['FRID QA','Заметки']})
  assert.ok(folders)
  const doc=await ok('office_create',{format:'docs',name:'FRID test docs',text:'Исходный заголовок\nЗаметка'})
  const read=await ok('office_read',{id:doc.id})
  assert.match(read.record.text,/Исходный заголовок/)
  const replacement=await ok('document_replace',{id:doc.id,revision:read.revision,find:'Исходный заголовок',text:'Новый заголовок'})
  assert.equal(replacement.verified,true)
  const stale=await call('document_replace',{id:doc.id,revision:read.revision,find:'Заметка',text:'Старая редакция'})
  assert.equal(stale.isError,true)
  const updated=await ok('office_read',{id:doc.id})
  assert.equal(updated.record.text,'Новый заголовок\nЗаметка')
  const gradeId=crypto.randomUUID()
  const grade=await ok('grade_add',{course:'study-1',grade:5},gradeId)
  const gradeAgain=await ok('grade_add',{course:'study-1',grade:5},gradeId)
  assert.deepEqual(grade,gradeAgain)
  const progress=await ok('study_progress',{course:'study-1'})
  assert.equal(progress.grade_count,1);assert.equal(progress.average,5)
  const task=await ok('create',{space:'organizer',fields:{text:'Синтетическая задача FRID',kind:'task',date:'2027-01-03',time:'10:00',minutes:30}})
  const day=await ok('calendar_range',{start:'2027-01-03',end:'2027-01-04',timezone:'Europe/Moscow'})
  assert.ok(day.tasks.some(x=>x.id===task.id))
  const removed=await ok('delete',{space:'organizer',id:task.id,revision:task.revision})
  assert.equal(removed.status,'deleted')
  const restored=await ok('restore',{space:'organizer',id:task.id,revision:removed.revision})
  assert.equal(restored.status,'active')
  const readTask=await ok('read',{space:'organizer',id:task.id})
  assert.equal(readTask.record.text,'Синтетическая задача FRID')
 }finally{
  for(const f of fibers.reverse())await f.dispose()
  for(const key of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON']){
   if(environment[key]===undefined)delete process.env[key];else process.env[key]=environment[key]
  }
  await rm(dir,{recursive:true,force:true})
 }
})

import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtemp,mkdir,writeFile,readFile,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'

const modules=process.env.ASTRID_DSH_NODE_MODULES
test('official DSH model-facing registry -> FRID host -> isolated Python transport fixture',
 {skip:!modules&&'set ASTRID_DSH_NODE_MODULES to official DSH installation'},async()=>{
 const root=resolve(import.meta.dirname,'../..')
 const require=createRequire(join(resolve(modules,'..'),'package.json'))
 const dep=name=>import(pathToFileURL(require.resolve('@deepseek-ai/'+name)).href)
 const {Context}=await dep('cordis')
 const ctx=new Context(),fibers=[],dir=await mkdtemp(join(tmpdir(),'astrid-frid-native-'))
 const environment={...process.env}
 try{
  await mkdir(join(dir,'core/api'),{recursive:true})
  const data=join(dir,'profile');await mkdir(data)
  await writeFile(join(dir,'core/api/bridge.py'),[
   'import json,sys',
   'from pathlib import Path',
   'for line in sys.stdin:',
   '  command=json.loads(line)',
   '  with Path("received.jsonl").open("a",encoding="utf-8") as log: log.write(json.dumps(command)+"\\n")',
   '  if command.get("id")=="conflict": result={"ok":False,"error":"conflict"}',
   '  elif command.get("id")=="unknown": result={"ok":False,"error":"mutation_status_unknown"}',
   '  else: result={"ok":True,"value":{"action":command.get("action"),"request":command.get("request_id"),"fields":command.get("fields")}}',
   '  print(json.dumps(result),flush=True)',
  ].join('\n'))
  process.env.ASTRID_ROOT=dir;process.env.ASTRID_DATA_DIR=data
  process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||(process.platform==='win32'?'python.exe':'python3')
  for(const id of ['dsh-session-data-persisted','dsh-session-projection','dsh-system-prompt','dsh-tools','dsh-tool-registry-native']){
   const m=await dep(id);fibers.push(await ctx.plugin(m.default||m))
  }
  const m=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?frid-native-fixture')
  fibers.push(await ctx.plugin(m,{}));fibers.push(await ctx.plugin(m,{personal:true}))
  const assembly=await ctx.systemPrompt.assemble()
  const names=new Set(assembly.tools.map(t=>t.name))
  const preset=await readFile(join(root,'integration/database/astrid-mode.patch.yml'),'utf8')
  const allow=preset.match(/allow:\s*\[([^\]]+)\]/)[1].split(',').map(s=>s.trim()).filter(s=>s.startsWith('astrid_'))
  assert.ok(allow.length>=25);assert.deepEqual(allow.filter(n=>!names.has(n)),[])
  const execute=async (name,args,id=crypto.randomUUID())=>{
   const res=await ctx.tools.execute({calls:[{type:'tool-call',id,name:'astrid_'+name,arguments:JSON.stringify(args)}],signal:AbortSignal.timeout(6000)})
   return {id,result:res.results[0].result}
  }
  const result=async(...args)=>{
   const call=await execute(...args)
   assert.equal(call.result.isError,false,JSON.stringify(call.result.content))
   const data=JSON.parse(call.result.value.result)
   assert.equal(data.request,call.id,'native registry passed a stable tool-call ID')
   return data
  }
  assert.equal((await result('search',{query:'Гистология'})).action,'search')
  assert.equal((await result('office_read',{id:'demo-doc',query:'нейрон',limit:500})).action,'office_read')
  assert.equal((await result('folders',{})).action,'folders')
  const a=await Promise.all([
   result('calendar_event_create',{fields:{title:'Синтетическое событие',start:'2027-01-01',end:'2027-01-02',allDay:true}}),
   result('calendar_task_create',{fields:{title:'Синтетическая задача',date:'2027-01-01'}})
  ])
  assert.equal(a[0].fields.title,'Синтетическое событие');assert.equal(a[1].fields.title,'Синтетическая задача')
  const conflict=await execute('calendar_event_update',{id:'conflict',revision:7,fields:{title:'Changed'}})
  assert.equal(conflict.result.isError,true)
  const unknown=await execute('calendar_event_update',{id:'unknown',revision:7,fields:{title:'Unknown'}})
  assert.equal(unknown.result.isError,true);assert.match(JSON.stringify(unknown.result.content),/mutation_status_unknown/)
  const invalid=await execute('calendar_event_update',{id:'bad',revision:'not an integer',fields:{title:'Invalid'}})
  assert.equal(invalid.result.isError,true)
  const commands=(await readFile(join(dir,'received.jsonl'),'utf8')).trim().split('\n').map(l=>JSON.parse(l))
  assert.equal(commands.filter(c=>c.id==='bad').length,0,'invalid schema never reaches Python')
  assert.ok(commands.every(c=>c.op==='brief'||typeof c.request_id==='string'))
  assert.ok(commands.some(c=>c.action==='calendar_event_create'))
 }finally{
  for(const f of fibers.reverse())await f.dispose()
  for(const key of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON']){
   if(environment[key]===undefined)delete process.env[key];else process.env[key]=environment[key]
  }
  await rm(dir,{recursive:true,force:true})
 }
})

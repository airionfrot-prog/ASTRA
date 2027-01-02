import test from 'node:test'
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join,resolve} from 'node:path'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'

const modules=process.env.ASTRID_DSH_NODE_MODULES
test('official DSH native Office tools against real ASTRID Python/SQLite profile', {skip:!modules&&'set ASTRID_DSH_NODE_MODULES'},async()=>{
 const root=resolve(import.meta.dirname,'../../..')
 const require=createRequire(join(resolve(modules,'..'),'package.json'))
 const dep=name=>import(pathToFileURL(require.resolve('@deepseek-ai/'+name)).href)
 const {Context}=await dep('cordis')
 const ctx=new Context(),fibers=[],dir=await mkdtemp(join(tmpdir(),'astrid-office-test-'))
 const environment={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid')
 process.env.ASTRID_DATA_DIR=dir
 process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||(process.platform==='win32'?'python.exe':'python3')
 try{
  for(const id of ['dsh-session-data-persisted','dsh-session-projection','dsh-system-prompt','dsh-tools','dsh-tool-registry-native']){
   const m=await dep(id);fibers.push(await ctx.plugin(m.default||m))
  }
  const m=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href)
  fibers.push(await ctx.plugin(m,{}));fibers.push(await ctx.plugin(m,{personal:true}))
  const names=new Set((await ctx.systemPrompt.assemble()).tools.map(t=>t.name))
  for(const id of ['office_create','office_read','document_replace','slide_write','cell_write','list','delete','restore'])assert.ok(names.has('astrid_'+id),id)
  async function call(action,args){
   const b=await ctx.tools.execute({calls:[{type:'tool-call',id:crypto.randomUUID(),name:'astrid_'+action,arguments:JSON.stringify(args)}],signal:AbortSignal.timeout(10000)})
   return b.results[0].result
  }
  async function ok(action,args){const v=await call(action,args);assert.equal(v.isError,false,JSON.stringify(v.content));return JSON.parse(v.value.result)}
  const doc=await ok('office_create',{format:'docs',name:'QA документ',text:'Исходная фраза.\nВторой абзац.'})
  let read=await ok('office_read',{id:doc.id});assert.equal(read.format,'docs')
  const changed=await ok('document_replace',{id:doc.id,revision:read.revision,find:'Исходная фраза',text:'Проверенный текст'})
  assert.equal(changed.verified,true)
  assert.equal((await call('document_replace',{id:doc.id,revision:read.revision,find:'Второй',text:'Третий'})).isError,true)
  read=await ok('office_read',{id:doc.id});assert.equal(read.record.text,'Проверенный текст.\nВторой абзац.')
  const slides=await ok('office_create',{format:'slides',name:'QA презентация',text:'Первый\nАбзац\n---\nВторой\nТекст'})
  let slide=await ok('office_read',{id:slides.id});assert.equal(slide.format,'slides')
  await ok('slide_write',{id:slides.id,revision:slide.revision,slide:2,text:'Новое название\nТекст'})
  assert.equal((await ok('office_read',{id:slides.id})).record.text,'Первый\nАбзац\n---\nНовое название\nТекст')
  const table=await ok('office_create',{format:'sheets',name:'QA таблица',text:'Показатель;Значение\nВсего;42'})
  let sheet=await ok('office_read',{id:table.id});assert.equal(sheet.format,'sheets')
  await ok('cell_write',{id:table.id,revision:sheet.revision,cell:'B2',text:'43'})
  sheet=await ok('office_read',{id:table.id});assert.equal(sheet.record.text,'Показатель;Значение\nВсего;43')
  const list=await ok('list',{space:'workspace'});assert.equal(list.items.length,3)
  const deleted=await ok('delete',{space:'workspace',id:doc.id,revision:read.revision})
  assert.equal(deleted.status,'deleted')
  const restored=await ok('restore',{space:'workspace',id:doc.id,revision:deleted.revision})
  assert.equal(restored.status,'active')
  assert.equal((await ok('office_read',{id:doc.id})).record.text,'Проверенный текст.\nВторой абзац.')
 }finally{
  for(const f of fibers.reverse())await f.dispose()
  for(const key of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON']){
   if(environment[key]===undefined)delete process.env[key]
   else process.env[key]=environment[key]
  }
  await rm(dir,{recursive:true,force:true})
 }
})

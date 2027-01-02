import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm,writeFile} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {createHash,randomUUID} from 'node:crypto'
import {spawnSync} from 'node:child_process'
const modules=process.env.ASTRID_DSH_NODE_MODULES,root=resolve(import.meta.dirname,'../..'),sha=b=>createHash('sha256').update(b).digest('hex')
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
test('DSH registered agent tools -> real scheduler -> owner approved binary Office, no LLM', {skip:!modules&&'official DSH SDK required'},async()=>{
 const require=createRequire(join(resolve(modules,'..'),'package.json'));const {Context}=await import(pathToFileURL(require.resolve('@deepseek-ai/cordis')).href);assert.ok(Context)
 const dir=await mkdtemp(join(tmpdir(),'astrid-binary-office-agent-')),old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=join(dir,'owner');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3';process.env.HOME=dir;process.env.USERPROFILE=dir
 const clean=[],tools=new Map();let server,handler
 // Deliberately no model provider. These are deterministic calls to the
 // actual registered DSH tools; they are not a synthetic LLM answer.
 const ctx={get(){return null},webServer:{register(s){handler=s.handler}},tools:{register(t){tools.set(t.name,t)}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
 try{
  const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?binary-agent');lib.apply(ctx,{});lib.apply(ctx,{personal:true})
  server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
  const post=async data=>{const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
  async function owner(action,body={}){const p=await post({op:'runtime',action,requestId:randomUUID(),...body});assert.equal(p.ok,true,JSON.stringify(p));return p.value}
  async function agent(name,args={}){const t=tools.get('astrid_runtime_'+name);assert.ok(t);return JSON.parse((await t.execute(args,{callId:randomUUID(),signal:AbortSignal.timeout(20000)})).result)}
  const prepare=async(tool,args)=>(await agent('prepare',{tool,args,reason:'Synthetic QA explicit owner request'})).run
  async function wait(id,state='completed'){for(let i=0;i<100;i++){const r=(await owner('run.get',{id})).run;if(r.state===state)return r;if(['completed','error','cancelled'].includes(r.state))assert.fail(JSON.stringify(r));await sleep(150)}throw Error('Actual scheduler did not finish')}
  async function approve(r){assert.equal(r.state,'waiting_approval');const p=(await owner('proposal.list')).items.find(x=>x.runId===r.id);assert.ok(p);if(r.tool==='office.edit'){const preview=await owner('office.file.previewEdit',{proposalId:p.id});assert.equal(preview.reviewRequired,true);assert.ok(preview.candidateDigest)}await owner('proposal.resolve',{id:p.id,revision:p.revision,decision:'accept'})}
  async function getBytes(artifact){const chunks=[];for(let i=0;i<artifact.parts;i++){const r=await post({op:'asset',action:'get',ref:artifact.ref,part:i});assert.equal(r.ok,true,JSON.stringify(r));chunks.push(Buffer.from(r.value,'base64'))}const data=Buffer.concat(chunks);assert.equal(sha(data),artifact.digest);return data}
  const cat=(await agent('catalog')).items;assert.ok(cat.find(x=>x.name==='office.inspect'&&x.available));assert.ok(cat.find(x=>x.name==='office.edit'&&x.available))
  const specs=[
   {format:'docx',title:'Real DSH Word',sections:[{title:'Section',blocks:[{type:'paragraph',runs:[{text:'Original Word',bold:true}]},{type:'table',rows:[['Key','Value'],['A','8']]}]}]},
   {format:'xlsx',title:'Real DSH Excel',sheets:[{name:'Data',rows:[['Label','Value'],['A',4],['B',7],['Total',{formula:'=SUM(B2:B3)'}]],charts:[{title:'Chart',categoryColumn:1,valueColumns:[2],endRow:3}]}]},
   {format:'pptx',title:'Real DSH Slides',slides:[{title:'Original',objects:[{type:'text',text:'Original slide'},{type:'table',rows:[['Key','Value'],['A','8']]},{type:'chart',categories:['A','B'],series:[{name:'Value',values:[4,7]}]}]}]}
  ]
  for(const s of specs){
   const made=await prepare('office.author',{spec:s});assert.equal(made.state,'waiting_approval');await approve(made);const generated=(await wait(made.id)).result;const source=await getBytes(generated.artifact)
   const receipt=(await agent('run',{id:made.id})).run.result;assert.equal(receipt.ownerOnly,true);assert.equal(receipt.digest,generated.digest);assert.ok(!receipt.artifact)
   const base={id:receipt.artifactId,revision:receipt.revision,digest:receipt.digest}
   const denied=await prepare('office.inspect',base);await wait(denied.id,'error');assert.ok(!(await agent('run',{id:denied.id})).run.result?.items)
   assert.notEqual((await post({op:'runtime_agent',action:'office.file.share',...base,enabled:true,declaredNonprivate:true,confirm:'share-reviewed-nonprivate-office-version'})).ok,true)
   await owner('office.file.share',{...base,enabled:true,declaredNonprivate:true,confirm:'share-reviewed-nonprivate-office-version'})
   const inspect=await prepare('office.inspect',base);await wait(inspect.id);const report=(await agent('run',{id:inspect.id})).run.result;assert.equal(report.digest,base.digest);assert.ok(report.items.length)
   await owner('office.file.share',{...base,enabled:false,confirm:'revoke-exact-office-read'});assert.equal((await agent('run',{id:inspect.id})).run.result.contentUnavailable,true)
   let changes
   if(s.format==='docx'){const p=report.items.find(x=>x.text==='Original Word');changes=[{type:'docx.run.set',paragraph:p.index,run:0,expected:'Original Word',text:'DSH revised Word'},{type:'docx.table.cell.set',table:0,row:1,column:1,expected:'8',text:'10'}]}
   else if(s.format==='xlsx')changes=[{type:'xlsx.cell.set',sheet:'Data',cell:'B2',expected:4,value:8},{type:'xlsx.cell.set',sheet:'Data',cell:'B4',expected:'=SUM(B2:B3)',formula:'=AVERAGE(B2:B3)'},{type:'xlsx.chart.add',sheet:'Data',title:'New chart',kind:'line',categoryColumn:1,valueColumns:[2],endRow:3,anchor:'F16'}]
   else{const p=report.items.find(x=>x.text==='Original slide');changes=[{type:'pptx.run.set',slide:p.slide,shape:p.shape,paragraph:p.paragraph,run:0,expected:'Original slide',text:'DSH revised slide'},{type:'pptx.slide.add',title:'New slide',text:'New body',rows:[['Key','Value'],['A','9']]}]}
   const edit=await prepare('office.edit',{...base,changes});assert.equal(edit.state,'waiting_approval')
   const unchanged=(await owner('entity.get',{id:base.id})).entity;assert.equal(unchanged.meta.sha256,base.digest)
   await approve(edit);const revised=(await wait(edit.id)).result;assert.equal(revised.revision,base.revision+1);assert.equal(revised.appliedChanges,changes.length)
   const data=await getBytes(revised.artifact);assert.notDeepEqual(data,source);assert.deepEqual(await getBytes(generated.artifact),source)
   const file=join(dir,'adjusted.'+s.format);await writeFile(file,data)
   const checks={
    docx:"from docx import Document;import sys;p=Document(sys.argv[1]);r=next(x for x in p.paragraphs if x.text=='DSH revised Word');assert r.runs[0].bold and p.tables[0].cell(1,1).text=='10'",
    xlsx:"from openpyxl import load_workbook;import sys;s=load_workbook(sys.argv[1])['Data'];assert s['B2'].value==8 and s['B4'].value=='=AVERAGE(B2:B3)' and len(s._charts)==2",
    pptx:"from pptx import Presentation;import sys;p=Presentation(sys.argv[1]);assert len(p.slides)==2 and any(s.has_text_frame and s.text=='DSH revised slide' for s in p.slides[0].shapes) and any(s.has_chart for s in p.slides[0].shapes) and any(s.has_table for s in p.slides[1].shapes)"
   }
   const v=spawnSync(process.env.ASTRID_PYTHON,['-c',checks[s.format],file]);assert.equal(v.status,0,v.stderr.toString())
   assert.ok(!(await agent('run',{id:edit.id})).run.result.artifact)
   const stale=await prepare('office.edit',{...base,changes});const p=(await owner('proposal.list')).items.find(x=>x.runId===stale.id)
   const conflict=await post({op:'runtime',action:'proposal.resolve',requestId:randomUUID(),id:p.id,decision:'accept'});assert.equal(conflict.error,'office_revision_conflict')
   console.log('PASS real registered DSH agent tool '+s.format+', version '+revised.revision+' SHA '+revised.digest)
  }
 }finally{for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r));for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON','HOME','USERPROFILE']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})}
})

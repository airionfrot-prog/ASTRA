/* Explicit synthetic-only interactive DSH tool harness for an independent model.
 * No model provider or real owner profile. Fixture owner approvals are distinct
 * commands, restricted to artifacts created inside this isolated test instance.
 * Input/output: JSON lines on inherited pipes, never a public network API. */
import {createServer} from 'node:http'
import {mkdtemp,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {createHash,randomUUID} from 'node:crypto'
import {spawnSync} from 'node:child_process'
import {createInterface} from 'node:readline'
const base=resolve(import.meta.dirname,'../..'),modules=process.env.ASTRID_DSH_NODE_MODULES
if(process.env.ASTRID_SYNTHETIC_OFFICE_TEST!=='1'||!modules)throw Error('Explicit synthetic fixture scope and official DSH SDK required')
const require=createRequire(join(resolve(modules,'..'),'package.json'));const {Context}=await import(pathToFileURL(require.resolve('@deepseek-ai/cordis')).href);if(!Context)throw Error('Official DSH SDK missing')
const dir=await mkdtemp(join(tmpdir(),'astrid-luna-office-fixture-'));process.env.ASTRID_ROOT=join(base,'astrid');process.env.ASTRID_DATA_DIR=join(dir,'owner');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3';process.env.HOME=dir;process.env.USERPROFILE=dir
for(const k of Object.keys(process.env))if(/(?:API_KEY|AUTH_TOKEN|ACCESS_TOKEN|PASSWORD|COOKIE|CREDENTIAL|JWT_SECRET|DEEPSEEK_KEY|OPENAI_KEY)/i.test(k))delete process.env[k]
const clean=[],tools=new Map(),runIds=new Set(),artifacts=new Map(),originals=new Map();let server,handler,operations=0
const ctx={get(){return null},webServer:{register(s){handler=s.handler}},tools:{register(t){tools.set(t.name,t)}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
const sha=b=>createHash('sha256').update(b).digest('hex'),sleep=ms=>new Promise(r=>setTimeout(r,ms)),allowed=['office.author','office.inspect','office.edit']
const emit=x=>process.stdout.write(JSON.stringify(x)+'\n')
try{
 const lib=await import(pathToFileURL(join(base,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?luna-fixture');lib.apply(ctx,{});lib.apply(ctx,{personal:true})
 server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
 const post=async data=>{const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data),signal:AbortSignal.timeout(20000)});return r.json()}
 async function owner(action,body={}){const p=await post({op:'runtime',action,requestId:randomUUID(),...body});if(p.ok!==true)throw Error(p.error||'owner_fixture_error');return p.value}
 async function tool(name,args={}){const t=tools.get('astrid_runtime_'+name);if(!t)throw Error('registered_tool_missing');return JSON.parse((await t.execute(args,{callId:randomUUID(),signal:AbortSignal.timeout(20000)})).result)}
 async function getBytes(artifact){const chunks=[];for(let i=0;i<artifact.parts;i++){const r=await post({op:'asset',action:'get',ref:artifact.ref,part:i});if(!r.ok)throw Error('asset_unavailable');chunks.push(Buffer.from(r.value,'base64'))}const data=Buffer.concat(chunks);if(sha(data)!==artifact.digest)throw Error('asset_digest_mismatch');return data}
 const catalog=(await tool('catalog')).items.filter(x=>allowed.includes(x.name));emit({ready:true,scope:'fresh synthetic profile only; no LLM/provider configured; actual registered DSH tools; explicit fixture owner controls only',catalog})
 async function act(q){if(!q||typeof q!=='object'||Array.isArray(q)||++operations>100)throw Error('fixture_limit');switch(q.op){
  case 'catalog':return {items:catalog}
  case 'prepare':{
   if(!allowed.includes(q.tool)||!q.args||typeof q.args!=='object'||JSON.stringify(q.args).length>60000)throw Error('fixture_tool_scope')
   if(q.tool==='office.author'){if(artifacts.size>=6||Object.keys(q.args).some(k=>!['spec','citations'].includes(k))||('citations' in q.args&&(!Array.isArray(q.args.citations)||q.args.citations.length!==0))||!['docx','pptx','xlsx'].includes(q.args.spec?.format))throw Error('fixture_author_scope')}
   else if(!artifacts.has(q.args.id))throw Error('fixture_artifact_scope')
   const r=await tool('prepare',{tool:q.tool,args:q.args,reason:String(q.reason||'Synthetic independent model test').slice(0,200)});if(r.run?.id)runIds.add(r.run.id);return r}
  case 'proposal':{
   if(!runIds.has(q.runId))throw Error('fixture_run_scope');const p=(await owner('proposal.list')).items.find(x=>x.runId===q.runId&&x.status==='pending');return p?{proposal:{id:p.id,revision:p.revision,tool:p.tool,args:p.args,status:p.status}}:{proposal:null}}
  case 'fixtureReview':{
   if(!runIds.has(q.runId)||q.confirm!=='fixture-owner-review-synthetic-office')throw Error('fixture_review_required');const p=(await owner('proposal.list')).items.find(x=>x.runId===q.runId&&x.status==='pending');if(!p||p.id!==q.proposalId||p.revision!==q.revision||!['office.author','office.edit'].includes(p.tool))throw Error('fixture_review_stale');if(p.tool==='office.edit'){const result=await owner('office.file.previewEdit',{proposalId:p.id});if(!result.reviewRequired)throw Error('preview_failed')}
   return owner('proposal.resolve',{id:p.id,revision:p.revision,decision:'accept'})}
  case 'run':{
   if(!runIds.has(q.id))throw Error('fixture_run_scope');let r;for(let i=0;i<100;i++){r=(await owner('run.get',{id:q.id})).run;if(['completed','error','cancelled','waiting_approval'].includes(r.state))break;await sleep(150)}
   if(r.state==='completed'&&['office.author','office.edit'].includes(r.tool)){const a=r.result;if(a?.artifact){const b=await getBytes(a.artifact);const meta={id:a.artifactId,revision:a.revision,digest:a.digest,size:b.length,format:a.artifact.format,descriptor:a.artifact};if(!originals.has(meta.id))originals.set(meta.id,meta);artifacts.set(meta.id,meta)}}
   return tool('run',{id:q.id})}
  case 'fixtureGrant':{
   const a=artifacts.get(q.id);if(!a||q.revision!==a.revision||q.digest!==a.digest||q.confirm!=='fixture-owner-consents-synthetic-read')throw Error('fixture_exact_grant_required');return owner('office.file.share',{id:a.id,revision:a.revision,digest:a.digest,enabled:true,declaredNonprivate:true,confirm:'share-reviewed-nonprivate-office-version'})}
  case 'fixtureRevoke':{
   const a=artifacts.get(q.id);if(!a||q.revision!==a.revision||q.digest!==a.digest)throw Error('fixture_exact_revoke_required');return owner('office.file.share',{id:a.id,revision:a.revision,digest:a.digest,enabled:false,confirm:'revoke-exact-office-read'})}
  case 'verify':{
   const a=artifacts.get(q.id);if(!a)throw Error('fixture_artifact_scope');const b=await getBytes(a.descriptor),orig=originals.get(a.id),before=await getBytes(orig.descriptor)
   const script="import json,sys,io;from core.application.office_handoff import package;b=sys.stdin.buffer.read();k=sys.argv[1];p=package(b,k);print(json.dumps({'format':k,'validatedParts':len(p)}))"
   const p=spawnSync(process.env.ASTRID_PYTHON,['-c',script,a.format],{cwd:join(base,'astrid'),input:b});if(p.status!==0)throw Error('independent_package_validation_failed');return {...JSON.parse(p.stdout),revision:a.revision,sha256:sha(b),size:b.length,originalSha256:sha(before),originalPreserved:sha(before)===orig.digest,changed:sha(b)!==orig.digest}}
  default:throw Error('fixture_operation_denied')
 }}
 const input=createInterface({input:process.stdin,crlfDelay:Infinity,terminal:false});for await(const line of input){if(line.length>131072){emit({ok:false,error:'fixture_input_limit'});continue}if(!line.trim())continue;try{const q=JSON.parse(line);if(q.op==='exit'){emit({ok:true,closed:true,artifacts:artifacts.size,agentToolRuns:runIds.size});break}emit({ok:true,value:await act(q)})}catch(e){emit({ok:false,error:String(e?.message||'fixture_error').slice(0,256)})}}
}finally{for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r));await rm(dir,{recursive:true,force:true})}

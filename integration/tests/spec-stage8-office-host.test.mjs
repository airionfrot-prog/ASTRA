import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {mkdtemp,rm,readFile,writeFile} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {createHash,randomUUID} from 'node:crypto'
import {spawnSync} from 'node:child_process'
const modules=process.env.ASTRID_DSH_NODE_MODULES
const root=resolve(import.meta.dirname,'../..')
const sha=b=>createHash('sha256').update(b).digest('hex')
test('Stage8 real DSH HTTP owner bridge exact Office copy, no model tool and no unapproved launch',{skip:!modules&&'official DSH SDK required'},async()=>{
 const require=createRequire(join(resolve(modules,'..'),'package.json'));const {Context}=await import(pathToFileURL(require.resolve('@deepseek-ai/cordis')).href);assert.ok(Context)
 const dir=await mkdtemp(join(tmpdir(),'astrid-native-office-'));const old={...process.env}
 process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=join(dir,'owner');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3';process.env.HOME=dir;process.env.USERPROFILE=dir;delete process.env.ASTRID_OFFICE_EDITOR
 const clean=[],tools=[];let server,handler
 try{
  const ctx={get(){return null},webServer:{register(s){handler=s.handler}},tools:{register(t){tools.push(t.name)}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
  const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?stage8-office');lib.apply(ctx,{})
  server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
  const post=async data=>{const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
  const api=(action,body={})=>post({op:'office_handoff',action,...body})
  assert.equal((await fetch(url+'/api/astrid-local/v1',{method:'POST',body:'{"op":"office_handoff","action":"catalog"}'})).status,403)
  assert.ok(tools.every(n=>!n?.includes('office_handoff')))
  assert.equal((await api('catalog')).value.status,'missing')
  const generated=spawnSync(process.env.ASTRID_PYTHON,['-c',"from docx import Document;import sys;d=Document();d.add_paragraph('ORIGINAL TEXT');d.save(sys.stdout.buffer)"]);assert.equal(generated.status,0,generated.stderr.toString());const raw=generated.stdout
  const id=randomUUID(),docId=randomUUID(),begin={requestId:id,docId,title:'DSH QA.docx',format:'docx',sha256:sha(raw),size:raw.length,baseDigest:'a'.repeat(64)}
  assert.equal((await api('begin',begin)).error,'confirmation_required')
  const s=await api('begin',{...begin,confirm:'prepare-office-working-copy'});assert.equal(s.ok,true,JSON.stringify(s));assert.equal(s.value.private,true)
  const put=await api('put',{sessionId:id,part:0,data:raw.toString('base64')});assert.equal(put.value.sha256,sha(raw))
  const seal=await api('seal',{sessionId:id});assert.equal(seal.ok,true,JSON.stringify(seal));assert.equal(seal.value.sourceSha256,sha(raw));assert.deepEqual(await readFile(seal.value.workingPath),raw)
  assert.equal((await api('launch',{sessionId:id,requestId:randomUUID(),confirm:'open-reviewed-native-office-copy',expectedExecutableSha256:'0'.repeat(64)})).ok,false)
  assert.deepEqual((await api('list',{docId:randomUUID()})).value.items,[])
  assert.equal((await api('inspect',{sessionId:id,confirm:'inspect-native-office-saved-copy'})).value.changed,false)
  // Actual valid OOXML bytes changed by an independent native library in this
  // transport fixture; the optional official CLI is tested in the Python/E2E.
  const changed=spawnSync(process.env.ASTRID_PYTHON,['-c',"from docx import Document;import sys;d=Document(sys.argv[1]);d.paragraphs[0].runs[0].text='REVISED TEXT';d.save(sys.stdout.buffer)",seal.value.workingPath]);assert.equal(changed.status,0,changed.stderr.toString());await writeFile(seal.value.workingPath,changed.stdout)
  const c=await api('inspect',{sessionId:id,confirm:'inspect-native-office-saved-copy'});assert.equal(c.ok,true,JSON.stringify(c));assert.equal(c.value.sha256,sha(changed.stdout))
  const candidate=await api('candidate_get',{sessionId:id,sha256:c.value.sha256,part:0});assert.deepEqual(Buffer.from(candidate.value.data,'base64'),changed.stdout)
  assert.deepEqual(await readFile(join(process.env.ASTRID_DATA_DIR,'owner-office',id,'original.docx')),raw)
  const saved=await api('ack',{sessionId:id,sha256:c.value.sha256,savedDocId:docId,confirm:'record-local-office-version-committed'});assert.equal(saved.value.browserCommitReported,true)
 }finally{for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r));for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON','HOME','USERPROFILE','ASTRID_OFFICE_EDITOR']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})}
})

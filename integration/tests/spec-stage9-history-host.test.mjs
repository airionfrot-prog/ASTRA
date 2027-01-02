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
const wait=ms=>new Promise(r=>setTimeout(r,ms))
test('Selected official DSH controller ABI: exact reviewed visible excerpts, local worker no implicit reuse', {skip:!modules&&'official DSH SDK required'},async()=>{
 const require=createRequire(join(resolve(modules,'..'),'package.json'));await import(pathToFileURL(require.resolve('@deepseek-ai/dsh-api-session-controller')).href)
 const dir=await mkdtemp(join(tmpdir(),'astrid-stage9-history-')),old={...process.env};process.env.ASTRID_ROOT=join(root,'astrid');process.env.ASTRID_DATA_DIR=join(dir,'owner');process.env.ASTRID_PYTHON=process.env.ASTRID_TEST_PYTHON||'python3';process.env.HOME=dir;process.env.USERPROFILE=dir
 const selected='explicit-history-fixture',clean=[],calls=[],reads=[];let cursor=10,server,handler,altered=false
 const msg=(role,kind,content,source={})=>({id:randomUUID(),role,source:{kind,...source},content})
 const entry=(seq,type,data,surfaceOp)=>({type:'event',event:{seq,type,time:1730000000+seq,data,...(surfaceOp?{surfaceOp}:{})}}),text=t=>({type:'text',text:t})
 const controller={async state({sessionId}){assert.equal(sessionId,selected);return {cursor,active:true,running:false,queue:[],pendingInput:[]}},cancel(){throw Error('forbidden')},list(){throw Error('forbidden')},prompt(){throw Error('forbidden')},async events(request){reads.push(request);assert.deepEqual(request,{address:{kind:'session',sessionId:selected},throughSeq:cursor,maxMessages:16});return {cursor,hasMore:true,records:[entry(1,'system/message',{text:'SYSTEM_SECRET'}),entry(2,'user/message',msg('user','user',[text(altered?'altered selected text':'selected visible text')]),'append'),entry(3,'assistant/message',{message:msg('assistant','model',[text('UNSELECTED visible'),{type:'reasoning',text:'HIDDEN_REASONING'}])},'append'),entry(4,'user/message',msg('user','user',[text('OTHER_PRINCIPAL')],{principal:'non-owner'}),'append'),entry(5,'assistant/message',{interrupted:true,message:msg('assistant','model',[text('INTERRUPTED')])},'append'),entry(6,'tool/result',{text:'HIDDEN_TOOL'})]}}}
 const llm={async listProviders(){return [{id:'fixture'}]},async listModels(){return [{id:'fixture-local'}]},async prepareCall(o){assert.equal(o.provider,'fixture');return {config:{},async *stream(spec){calls.push(spec.messages[0].content[0].text);yield {type:'text-delta',index:0,text:'local fixture answer'};yield {type:'usage',usage:{inputTokens:3,outputTokens:3,totalTokens:6}}}}}}
 try{
 const ctx={llm,sessionController:controller,get(){return null},webServer:{register(s){handler=s.handler}},tools:{register(){}},systemPrompt:{section(){},context(){}},inject(_,fn){fn(this)},effect(fn){let off=fn();if(typeof off==='function')clean.push(off)}}
 const lib=await import(pathToFileURL(join(root,'harness-plugins/dsh-astrid-memory/lib/index.js')).href+'?stage9');lib.apply(ctx,{})
 server=createServer((q,s)=>handler(q,s));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port
 const post=async data=>{const r=await fetch(url+'/api/astrid-local/v1',{method:'POST',headers:{origin:url,'sec-fetch-site':'same-origin','x-astrid-local':'1','content-type':'application/json'},body:JSON.stringify(data)});return {status:r.status,...await r.json()}}
 const rt=(action,body={})=>post({op:'runtime',action,requestId:randomUUID(),...body}),dsh=(action,body={})=>post({op:'dsh_session',action,sessionId:selected,cursor,...body})
 assert.equal((await dsh('bind',{confirm:'bind-selected-dsh-session'})).ok,true)
 assert.equal((await dsh('history_preview')).error,'confirmation_required');assert.equal(reads.length,0)
 assert.equal((await dsh('history_preview',{sessionId:'other',confirm:'preview-selected-dsh-history'})).error,'session_changed_review_again')
 const p=(await dsh('history_preview',{confirm:'preview-selected-dsh-history'})).value;assert.deepEqual(p.items.map(x=>x.text),['selected visible text','UNSELECTED visible']);assert.ok(!/SECRET|HIDDEN|OTHER_PRINCIPAL|INTERRUPTED/.test(JSON.stringify(p)));assert.equal(p.ownerOnly,true)
 assert.equal((await rt('model.configure',{routes:{chat:[{id:'fixture-local',provider:'fixture',local:true,timeoutSec:30}]}})).ok,true)
 const s=(await rt('voice.session.begin',{title:'Local review',provider:'fixture',localOnly:true})).value.session
 const bq={omniSessionId:s.id,previewToken:p.previewToken,sourceDigest:p.sourceDigest,selectedSeqs:[2],confirm:'bind-reviewed-dsh-excerpts-to-local-omnichat',requestId:randomUUID()}
 altered=true;assert.equal((await dsh('history_bind',bq)).error,'session_changed_review_again');altered=false
 const b=await dsh('history_bind',bq);assert.equal(b.ok,true,JSON.stringify(b));const dg=b.value.binding.digest
 assert.equal((await rt('voice.session.share',{sessionId:s.id,shared:true})).ok,false)
 assert.equal((await post({op:'runtime_worker',action:'voice.worker.dshHistory.bind'})).status,400)
 const turn=async(use)=>{const tid=randomUUID(),r=await rt('voice.turn.submit',{sessionId:s.id,clientTurnId:tid,text:'local question',...(use?{useDshHistory:true,dshHistoryDigest:dg}:{})});assert.equal(r.ok,true,JSON.stringify(r));for(let n=0;n<40;n++){let t=(await rt('voice.turn.get',{sessionId:s.id,turnId:tid})).value.turn;if(t.status==='completed')return t;if(t.status==='error')assert.fail(t.error);await wait(250)}assert.fail('worker reply timed out')}
 assert.equal((await turn(true)).answer,'local fixture answer');assert.match(calls[0],/selected visible text/);assert.doesNotMatch(calls[0],/UNSELECTED|SECRET|HIDDEN|OTHER_PRINCIPAL|INTERRUPTED/)
 await turn(false);assert.doesNotMatch(calls[1],/selected visible text|local fixture answer/)
 assert.equal((await rt('voice.session.dshHistory.clear',{sessionId:s.id,digest:dg,confirm:'clear-reviewed-dsh-history-copy'})).ok,true)
 assert.equal((await rt('voice.session.dshHistory.get',{sessionId:s.id})).value.items.length,0)
 assert.equal((await rt('voice.session.share',{sessionId:s.id,shared:true})).ok,false)
 }finally{for(const off of clean.reverse())await off();if(server)await new Promise(r=>server.close(r));for(const k of ['ASTRID_ROOT','ASTRID_DATA_DIR','ASTRID_PYTHON','HOME','USERPROFILE']){if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k]}await rm(dir,{recursive:true,force:true})}
})

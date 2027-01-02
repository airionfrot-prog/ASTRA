const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const src=fs.readFileSync(path.resolve(__dirname,'../../../integration/database/client-sync.js'),'utf8');
const wait=async pred=>{for(let i=0;i<80;i++){if(pred())return;await new Promise(r=>setTimeout(r,5))}throw Error('timed out')};
function setup({storage=new Map([['astrid.v1.memory',JSON.stringify([{id:'record-1',text:'Local draft'}])]]),applied=true,lostTransport=false,remote=new Map()}={}){
 let mutations=0,reads=0,clean,events=new Map(),seq=0;const written=[];
 const ls={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,String(v)),removeItem:k=>storage.delete(k)};
 const document={documentElement:{dataset:{}},querySelector:()=>null};
 const window={addEventListener:(k,fn)=>events.set(k,fn),removeEventListener:k=>events.delete(k),dispatchEvent:e=>{if(e.type==='astrid:data')return;events.get(e.type)?.(e)}};
 class E{constructor(type,options={}){this.type=type;this.detail=options.detail}};
 const rpc=async(_url,options)=>{
   const cmd=JSON.parse(options.body),response=(status,body)=>({ok:status<300,status,json:async()=>body});
   if(cmd.op==='pulse')return response(200,{ok:true,value:seq});
   if(cmd.op==='read'){
     reads++;
     if(cmd.bootstrap)return response(200,{ok:true,value:{epoch:''}});
     return response(200,{ok:true,value:Object.fromEntries(cmd.names.map(k=>[k,remote.get(k)||{rev:0,data:[]}]))});
   }
   if(cmd.op==='sync'){
     mutations++;written.push(...Object.keys(cmd.changes));
     if(applied)for(const [k,v] of Object.entries(cmd.changes))remote.set(k,{rev:v.rev+1,data:v.data});
     if(lostTransport)throw Error('network disconnected after request');
     return response(409,{ok:false,error:'mutation_status_unknown'});
   }
   throw Error('unexpected '+JSON.stringify(cmd));
 };
 const globals={location:{protocol:'http:',hostname:'127.0.0.1'},document,window,Event:E,CustomEvent:E,localStorage:ls,fetch:rpc,crypto:globalThis.crypto,TextEncoder,TextDecoder,Uint8Array,setInterval:()=>1,clearInterval:()=>{},setTimeout,Date};
 clean=vm.runInNewContext(src+'\nconnectDatabase()',globals);
 return {get mutations(){return mutations},written,get reads(){return reads},document,storage,remote,flush:()=>events.get('astrid:flush')?.(),close:()=>clean?.()};
}
test('unknown outcome with matching remote: only reads are used to reconcile; no resubmission',async()=>{
 const app=setup();
 try{await wait(()=>app.document.documentElement.dataset.astridStorage==='uncertain');assert.equal(app.mutations,1);
 await new Promise(r=>setTimeout(r,25));app.flush();await wait(()=>app.document.documentElement.dataset.astridStorage==='synced');
 assert.equal(app.mutations,1);assert.deepEqual(JSON.parse(app.storage.get('astrid.db.uncertain.v1')),[])}finally{app.close()}
});
test('unknown outcome with divergent remote: preserve draft and block automatic retries across reload',async()=>{
 const app=setup({applied:false,lostTransport:true});
 await wait(()=>app.document.documentElement.dataset.astridStorage==='uncertain');
 assert.equal(app.mutations,1);const draft=app.storage.get('astrid.v1.memory');app.close();
 const reloaded=setup({storage:app.storage,remote:app.remote,applied:false});
 try{await wait(()=>reloaded.document.documentElement.dataset.astridStorage==='uncertain');assert.equal(reloaded.storage.get('astrid.v1.memory'),draft);assert.ok(JSON.parse(reloaded.storage.get('astrid.db.uncertain.v1')).includes('memory'));assert.ok(!reloaded.written.includes('memory'),'uncertain memory stream must not be rewritten')}finally{reloaded.close()}
});

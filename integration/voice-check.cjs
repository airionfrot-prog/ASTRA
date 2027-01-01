const fs=require('fs'),http=require('http'),assert=require('assert'),path=require('path')
const {chromium}=require('playwright-core')
;(async()=>{
let route
const fast=process.argv.includes('--fast'),mod=await import('./voice-dist/host.mjs')
const originalProfile=process.env.USERPROFILE;const defs={},sections=[];process.env.USERPROFILE=fs.mkdtempSync(path.resolve('work/agent-check-'))

const llm={listProviders:()=>[{id:'test'}],listModels:async()=>[{id:'Test model'}],prepareCall:async()=>({config:{},async *stream(options){
const value=JSON.parse(options.messages[0].content[0].text)
assert(value.fragment)
const text=JSON.stringify({title:'Строение нервной системы',notes:['Нервная ткань — предмет разбора на занятии по анатомии.','При повторении темы важно связать строение ткани с функциями нервной системы.'],facts:[{kind:'Дата',value:'2027',detail:'Выдумка'}]})
yield {type:'text-delta',index:0,text}
yield {type:'block-end',index:0,block:{type:'text',text}}
}})}
const ctx={get:k=>k==='llm'?llm:null,tools:{register:t=>defs[t.name]=t},inject:(_,fn)=>fn({llm,effect:f=>f(),systemPrompt:{section:s=>sections.push(s),context:s=>sections.push(s)},webServer:{register:r=>route=r}})};mod.apply(ctx);mod.apply(ctx,{personal:true})
const call=async (action,args={})=>JSON.parse((await defs['astrid_'+action].execute(args,{signal:AbortSignal.timeout(7000)})).result)
let html=fs.readFileSync('work/voice-dist/ASTRID.html','utf8')

const server=http.createServer((req,res)=>{
 if(req.url===route.path)return route.handler(req,res)
 res.setHeader('content-type','text/html');res.end(html)
})
await new Promise(r=>server.listen(0,'127.0.0.1',r))
const url='http://127.0.0.1:'+server.address().port
const b=await chromium.launch({channel:'msedge',env:{...process.env,USERPROFILE:originalProfile}})
try{
const p=await b.newPage({viewport:{width:1366,height:738}})
p.on('download',d=>d.saveAs('work/verified-lecture.docx'));p.setDefaultTimeout(18000);p.on('pageerror',e=>console.log('UI error',e.message.slice(0,120)));p.on('console',e=>{if(e.type()==='error')console.log(e.text().slice(0,120))})
await p.goto(url);await p.waitForFunction(()=>document.documentElement.dataset.astridStorage==='synced')
const nav=async s=>p.locator('.an-nav').getByRole('button',{name:s,exact:true}).click()
const status=()=>p.evaluate(()=>[document.documentElement.dataset.astridStorage,document.documentElement.dataset.astridFiles])
console.log('ready',await status())

const btn=name=>p.getByRole('button',{name,exact:true}).first().click({timeout:7500})
const snap=s=>p.screenshot({path:'work/'+s+'.png'})
const read=()=>p.evaluate(()=>JSON.parse(localStorage.getItem('astrid.v1.workspace')))
const record=async()=> (await read()).find(x=>x.tool===9)
try{
await nav('Workspace');await btn('Инструменты')
await p.locator('.tool').filter({hasText:'Audio'}).first().click({timeout:5500})
await p.locator('.au-studio').waitFor({timeout:4000})
await snap('new-voice-empty')
await p.locator('.vo input[type=file]').setInputFiles({name:'Нервная система.mp4',mimeType:'video/mp4',buffer:fs.readFileSync('work/lecture-run/input')})
await p.waitForFunction(()=>JSON.parse(localStorage.getItem('astrid.v1.workspace')).some(x=>x.tool===9&&x.transcript),null,{timeout:39000})
console.log('transcript',(await record()).transcript.slice(0,125))
await btn('✦  ИИ-конспект');await btn('Включить для этой лекции')
await p.waitForFunction(()=>JSON.parse(localStorage.getItem('astrid.v1.workspace')).some(x=>x.lessonSections?.length),null,{timeout:8800})
await p.getByPlaceholder('Мои заметки…').fill('Изучить схему строения нейрона')
await btn('Воспроизвести')
await p.waitForTimeout(600)
const range=p.getByLabel('Позиция записи')
await range.fill('14')
await p.waitForTimeout(400)
console.log('time',await p.locator('.au-time').innerText(),await p.locator('.vo-step[aria-current=true]').allInnerTexts())
await snap('new-voice')
await btn('↓ DOCX')
const rows=await read(),doc=rows.find(x=>x.tool===0)
console.log('doc',doc?.name,doc?.text?.slice(0,320),rows.length)
assert(doc?.text.includes('Изучить схему')&&doc?.text.includes('## '))
await p.evaluate(()=>{let a=JSON.parse(localStorage.getItem('astrid.v1.workspace'));a.find(x=>x.tool===0).text='Изменено вручную';localStorage.setItem('astrid.v1.workspace',JSON.stringify(a));window.dispatchEvent(new Event('astrid:data'))})
await p.getByPlaceholder('Мои заметки…').fill('Сохранить правки')
assert.equal((await read()).find(x=>x.tool===0).text,'Изменено вручную')
await btn('▤  Открыть Word')
await p.waitForTimeout(600);console.log('writer',await p.locator('.awWriterFrame').count())
}catch(e){console.log(e.message.slice(0,400));await snap('new-voice-error').catch(()=>{});console.log((await p.locator('body').innerText()).slice(-540));throw e}
}finally{await b.close();server.close()}
})().then(()=>process.exit(0)).catch(e=>{console.error(e.stack.slice(0,380));process.exit(1)})


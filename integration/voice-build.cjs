const fs=require('fs'),p=require('path'),u=process.env.USERPROFILE,base='outputs/database/',w='work/',core=u+'/Desktop/ASTRID/core/',tmp='work/voice-test/',bk='work/before-voice/',out='work/voice-dist/'
for(const dir of [bk,out])fs.mkdirSync(dir,{recursive:true})
const read=f=>fs.readFileSync(f,'utf8').replace(/^\uFEFF/,'').replaceAll('\r','')
const orig=(n,f)=>{if(!fs.existsSync(bk+n))fs.copyFileSync(f,bk+n);return read(bk+n)}
const code=n=>orig(n,base+n)
const pluginPaths=n=>['outputs/plugins/',u+'/.dsh/profiles/desktop/node_modules/',u+'/Documents/deepseek-harness/default-workspace/vendor/astrid/'].map(s=>s+'dsh-astrid-'+n+'/lib/')
const plugin=n=>orig(n+'.js',pluginPaths(n)[0]+'client.js')
let s
function edit(a,b){if(!s.includes(a))throw Error(a);s=s.replace(a,()=>b)}
function cut(a,b,v){let i=s.lastIndexOf(a),j=s.indexOf(b,i);if(i<0||j<i)throw Error(a);s=s.slice(0,i)+v+s.slice(j)}
const plan=new Map()
function add(target,old,next){
 const file=fs.existsSync(target)?fs.realpathSync(target):p.resolve(target)
 if(plan.has(file))return
 const before=fs.existsSync(file)?read(file):null
 const suffix=file.endsWith('index.js')?'host.mjs':p.basename(file),priors=[w+'installed-voice-5/'+suffix,w+'installed-voice-6/'+suffix,w+'installed-slides/'+suffix],matchesPrior=priors.some(prior=>fs.existsSync(prior)&&read(prior).trim()===before?.trim());if(before!==null&&!matchesPrior&&before.trim()!==old?.trim()&&before.trim()!==next.trim())throw Error('changed '+target)
 plan.set(file,next)
}
if(!fs.existsSync(tmp+'core'))fs.cpSync(core,tmp+'core/',{recursive:true,filter:f=>!f.includes('__pycache__')})
function py(name,dir,value){
 const before=fs.existsSync(base+name)?code(name):null
 fs.writeFileSync(tmp+'core/'+dir+'/'+name,value)
 fs.writeFileSync(out+name,value)
 for(const target of [base+name,core+dir+'/'+name])add(target,before,value)
}

s=code('host.mjs')
edit('let worker',read(w+'voice-host.js')+'\nlet worker')
edit(' let linked=false', " let lectureLLM=null\n ctx.inject(['llm'],child=>child.effect(()=>{lectureLLM=child.llm;return()=>{lectureLLM=null}}))\n let linked=false")
edit("   if(op==='tiny_live')",`   if(op==='voice_ai'||op==='voice_file'){
    pending++
    try{
     const req=JSON.parse(input.toString())
     const result=op==='voice_ai'?await lectureModel(lectureLLM||ctx.get?.('llm'),req):await mediaOperation(req)
     return send(200,result)
    }catch(e){return send(200,{error:['busy','invalid_answer','no_model'].includes(e.message)?e.message:op!=='voice_ai'?'failed':/401|403|unauthorized|authentication/i.test(e.message)?'auth':/402|balance|quota/i.test(e.message)?'quota':/timeout|aborted/i.test(e.message)?'timeout':'network'})}
    finally{pending--}
   }
   if(op==='tiny_live')`)
edit("const introduction=\"","const introduction=\"В чатах ссылка вида ▤ Word · «название» · №abcdefgh ссылается на объект Workspace. Найди его через astrid_search по первым 8 символам идентификатора после №, проверь совпадение, прочитай запись. Для лекций используй transcript, audioOutline и запросы с passages=true.\\n")
edit('let worker',read(w+'slides-service.mjs')+'\nlet worker')
edit(" let linked=false"," const slidesStudio=createSlidesService("+JSON.stringify(p.resolve(w+'genoffice'))+")\n ctx.effect(()=>()=>slidesStudio.dispose())\n let linked=false")
edit("   if(op==='tiny_live')","   if(op==='slides_studio'){\n    try{return send(200,await slidesStudio.request(JSON.parse(input.toString())))}\n    catch(e){return send(422,{error:e.message})}\n   }\n   if(op==='tiny_live')")
const host=s
for(const f of [base+'host.mjs',...pluginPaths('memory').map(x=>x+'index.js')])add(f,code('host.mjs'),host)
fs.writeFileSync(out+'host.mjs',host.replace("join(homedir(),'Desktop','ASTRID')",JSON.stringify(p.resolve(tmp))).replace("join(homedir(),'.dsh'","join(process.env.USERPROFILE,'.dsh'"))
s=code('agent.py')
edit("('text','name','source','project','collection','course','date','context','type')","('id','text','name','source','project','collection','course','date','context','type')")
py('agent.py','application',s)
const native=tmp+'core/audio_win/'
fs.mkdirSync(native,{recursive:true})
fs.copyFileSync(w+'lecture-native/ffmpeg.exe',native+'ffmpeg.exe')
fs.copyFileSync(w+'voice-media.py',native+'lecture_media.py')
s=plugin('workspace')
edit(' function Lecture({r,url,update,saveAudio,getFile,notify,chat}){',read(w+'voice-utils.js')+"\n const incoming=new Map()\n function Lecture({r,url,update,saveAudio,getFile,notify,chat,saveRows,openDoc,toggleChat,chatOpen}){")
cut('  const [speech,subtitle]=state','  const setOpt=o=>',read(w+'voice-hooks.js')+'\n')
cut('  const marks=[...r.audioMarks',' const tools=[',read(w+'voice-render.js')+'\n')
edit(" const key=", " const key=")
edit('  const doc=read(key).find','  const doc=read("astrid.v1.workspace").find')
edit('   const rows=read(key),idx=rows.findIndex','   const rows=read("astrid.v1.workspace"),idx=rows.findIndex')
edit('const visibleTranscript=live||busyFile?', 'const visibleTranscript=live||busyFile?')
edit("    session.current=r.id+'/'+Date.now()", "    session.current=r.id+'/'+Date.now();liveBars.current=[];lastBar.current=-1;editMode(false);resetNotebook();if(model.current)think('Жду речь…')")
edit('await saveAudio({id,tracks,duration:Math.round(result.duration),created:Date.now()})',"const raw=liveBars.current,step=Math.max(1,Math.ceil(raw.length/1200)),peaks=[];for(let i=0;i<raw.length;i+=step)peaks.push(Math.max(...raw.slice(i,i+step)))\n   await saveAudio({id,tracks,peaks,duration:result.duration,created:Date.now()})")
edit("const t=Math.floor(live?engine.current.clock():position)","const t=Math.floor(live?engine.current.clock():cursor)")
edit("id:live?session.current:audioList[0]?.id||''","id:live?session.current:activeClip?.id||''")
edit("update({audioMarks:list,text:r.text+(r.text?'\\n':'')+audioClock(t)+' · '+list.at(-1).label})","update({audioMarks:list})")
edit("h(Lecture,{r,key:r.id,update,getFile,saveAudio,", "h(Lecture,{r,key:r.id,update,getFile,saveAudio,saveRows:save,openDoc:open,chatOpen:!!(dock&&right&&!wide),toggleChat:()=>{if(!dock){N('Боковой чат доступен в приложении ASTRID');return}R(!right);W(false)},")
edit("function open(k){U(null);","function open(k){U(null);R((read(key).find(x=>x.id===k)?.tool)!==9);")
edit("if(s==='pdf'||f.type.startsWith('audio/')){","if(/^(audio|video)\\//i.test(f.type)||/^(mp3|wav|aiff|flac|m4a|aac|ogg|mp4|mov|webm|avi|mkv|wma|opus)$/.test(s)){const id=uid();incoming.set(id,f);create(9,{id,name:f.name,text:''});return}\n    if(s==='pdf'){")
edit(".json,.svg,audio/*'",".json,.svg,audio/*,video/*,.mkv,.mov,.webm,.m4a'")
edit("draft('Workspace · '+r.name+' [id='+r.id+']\\n')","draft(chatLink(r)+'\\n')")
edit("const text='\\n'+q+'\\nWorkspace · '+r.name+' [id='+r.id+']'+","const text='\\n'+chatLink(r)+(q?'\\n'+q:'')+")
edit("return d('awPairTools',error?", "return d('awPairTools',bFileLink(),btn('Свернуть чат',hide),error?")
edit("return d('awPairTools',bFileLink(),","return d('awPairTools',btn(chatLink(r).split('  ·  №')[0],()=>insert(''),'vo-file',{title:'Добавить ссылку в чат'}),")
edit("dock.paired?btn(selection?'В чат с выделением':'Файл в чат',()=>insert(''))", "dock.paired?(selection?btn('В чат с выделением',()=>insert('')):null)")
edit("'data-astrid-page':id},h('style',null,css+", "'data-astrid-page':id},h('style',null,css+")
edit("d('stage',\n    !wide&&view!==5&&h('header'", "h('style',null,"+JSON.stringify(read(w+'voice.css'))+"),d('stage',\n    !wide&&view!==5&&h('header'")
require('./voice-trial.cjs')(edit,fs,read);require('./slides-upgrade.cjs')(edit,cut,read);new Function(s)
for(const dir of pluginPaths('workspace'))add(dir+'client.js',plugin('workspace'),s)
const ignoredWorkspace=u+'/.dsh/profiles/desktop/node_modules/.ignored/dsh-astrid-workspace/lib/client.js',ignoredBaseline=w+'installed-ignored-workspace.js'
if(fs.existsSync(ignoredWorkspace)&&!fs.existsSync(ignoredBaseline))fs.copyFileSync(ignoredWorkspace,ignoredBaseline)
if(fs.existsSync(ignoredWorkspace))add(ignoredWorkspace,read(ignoredBaseline),s)
const html=orig('ASTRID.html','outputs/ASTRID.html')
if(!html.includes(plugin('workspace').trim()))throw Error('preview')
const next=html.replace(plugin('workspace').trim(),()=>s.trim())
add('outputs/ASTRID.html',html,next)
fs.writeFileSync(out+'ASTRID.html',next)
fs.writeFileSync(out+'workspace.js',s)
if(process.argv.includes('--install')){
 for(const n of ['ffmpeg.exe','lecture_media.py'])fs.copyFileSync(native+n,core+'audio_win/'+n)
 for(const [file,data] of plan){if(fs.existsSync(file)&&read(file)===data)continue;fs.writeFileSync(file+'.voice',data);fs.renameSync(file+'.voice',file)}
}
console.log('targets',plan.size)




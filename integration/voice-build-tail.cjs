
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



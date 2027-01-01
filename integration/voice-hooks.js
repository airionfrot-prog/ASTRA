
  const [speech,subtitle]=state({}),transcriptRef=ref(null),notesRef=ref(null),trackRef=ref(null)
  const [autoScroll,follow]=state(true),[playing,playState]=state(false),[duration,total]=state(0),[busyFile,fileStatus]=state(''),[rate,speed]=state(1),[editing,editMode]=state(false)
  const [modelDialog,modelOpen]=state(false),[routes,models]=state([]),[modelIndex,modelSet]=state(0),[thinking,think]=state(''),[enabled,enable]=state(false)
  const model=ref(null),cancelFile=ref(null),generation=ref(0),activeAI=ref(null),pendingJump=ref(null),autoLoad=ref(false)
  const activeClip=audioList.find(c=>c.tracks.some(t=>t.mediaKey===clip))||audioList[0]
  const laneOffset=activeClip?.tracks.find(t=>t.mediaKey===clip)?.offset||0
  const historical=!!(activeClip&&activeClip!==audioList[0])
  const content=historical?(activeClip.notes||{}):r
  const span=duration||activeClip?.duration||0
  const cursor=live?now:position+laneOffset
  const visibleTranscript=live||busyFile?speech.transcript??content.transcript??'':content.transcript||''
  const lines=React.useMemo(()=>voiceLines(visibleTranscript),[visibleTranscript])
  const sections=content.lessonSections||[]
  const facts=content.lessonFacts||[]
  const doc=read(key).find(v=>v.id===content.lectureNoteId)
  const [peaks,setPeaks]=state([])
  const liveBars=ref([]),lastBar=ref(-1)
  const dataBars=activeClip?.peaks?.length?activeClip.peaks:peaks
  const noteLines=sections.length?sections:voiceLines(content.audioOutline).map(x=>({start:x.start,title:'Заметки',notes:[x.text]}))
  const lineNumber=arr=>arr.findLastIndex(x=>x.start<=cursor+.08)
  const lineActive=lineNumber(lines),noteActive=lineNumber(noteLines)
  const jump=seconds=>{
   const el=player.current
   if(!el||recording)return
   const x=Math.min(Math.max(0,seconds-laneOffset),span||seconds)
   el.currentTime=x;seek(x);follow(true)
  }
  React.useEffect(()=>{
   if(!autoScroll||editing)return
   for(const node of [transcriptRef.current,notesRef.current]){
    const target=node?.querySelector('[aria-current=true]')
    if(!target)continue
    node.scrollTo({top:Math.max(0,target.offsetTop-node.clientHeight*.28),behavior:'smooth'})
   }
  },[lineActive,noteActive,autoScroll,editing,live,sections.length])
  React.useEffect(()=>{
   if(live){const tick=Math.floor(now*4);if(tick!==lastBar.current){lastBar.current=tick;liveBars.current.push(Math.floor(100*(metrics.wave?.at(-1)||0)))}}
  },[live,now])
  React.useEffect(()=>{
   playState(false);total(0);setPeaks([])
   if(!src||activeClip?.peaks?.length)return
   let alive=true
   ;(async()=>{try{
    const blob=await (await fetch(src)).blob()
    if(!alive||blob.size>14000000)return
    const context=new AudioContext({sampleRate:16000})
    try{
     const buffer=await context.decodeAudioData(await blob.arrayBuffer())
     if(!alive)return
     const samples=buffer.getChannelData(0),step=Math.max(1,Math.floor(samples.length/380)),bars=[]
     for(let i=0;i<samples.length;i+=step){let max=0;for(let j=i;j<Math.min(i+step,samples.length);j+=4)max=Math.max(max,Math.abs(samples[j]));bars.push(Math.round(100*Math.sqrt(max)))}
     total(buffer.duration);setPeaks(bars)
    }finally{context.close()}
   }catch{}})()
   return()=>{alive=false}
  },[src])
  React.useEffect(()=>()=>{cancelFile.current?.abort();activeAI.current?.abort();generation.current++},[])
  function commitVoice(fields,force=false){
   const rows=read(key),idx=rows.findIndex(x=>x.id===r.id)
   if(idx<0)return false
   const ok=saveRows(voiceCommit(rows,idx,fields,force))
   if(!ok)warn('Недостаточно места для конспекта. Сохраните локальную копию.')
   return ok
  }
  async function askModel(){
   modelOpen(true);think('Проверяю доступные модели…')
   try{const result=await voiceRPC('voice_ai',{action:'models'});models(result.routes);modelSet(0);think(result.routes.length?'':'В настройках ASTRID выберите модель.')}
   catch(e){think(e.message)}
  }
  const notebooks=ref({jobs:[],running:false})
  const [pendingNotes,showPending]=state(false)
  const [problem,setProblem]=state('')
  function resetNotebook(){
   generation.current++;activeAI.current?.abort()
   notebooks.current.jobs=[]
   setProblem('');showPending(false)
  }
  function stopNotes(){
   resetNotebook();model.current=null;enable(false);think('');modelOpen(false)
  }
  function planPages(parts){
   const pages=[]
   let page=[],size=0
   for(const p of parts){
    const text=String(p.text||'').replace(/\s+/g,' ').trim()
    if(!text)continue
    for(let i=0;i<text.length;i+=4400){
     const line={start:p.start,text:text.slice(i,i+4400)}
     if(page.length&&(size+line.text.length>4550||line.start-page[0].start>=200||page.length>=36)){
      pages.push(page);page=[];size=0
     }
     page.push(line);size+=line.text.length+1
    }
   }
   if(page.length)pages.push(page)
   return pages
  }
  async function runNotebook(){
   const q=notebooks.current
   if(q.running)return
   q.running=true;showPending(true)
   try{
    while(q.jobs.length){
     const job=q.jobs.shift(),{batch,route,token,final,previous,complete}=job
     if(token!==generation.current)continue
     const controller=activeAI.current=new AbortController()
     think(final?'Собираю чистовой конспект…':'Записываю главное…')
     try{
      const payload={action:'notes',optIn:true,provider:route.provider,model:route.model,body:batch.map(x=>x.text).join('\n'),previous,final}
      let result
      try{result=await voiceRPC('voice_ai',payload,controller.signal)}
      catch(e){
       if(!e.message.includes('неполный конспект')||controller.signal.aborted)throw e
       think('Проверяю ответ модели…');result=await voiceRPC('voice_ai',payload,controller.signal)
      }
      if(token!==generation.current||!mounted.current)continue
      const f=getFile();if(!f)continue
      const start=batch[0].start,end=batch.at(-1).start
      const outside=x=>!complete&&(x.start<start||x.start>end)
      const items=(f.lessonSections||[]).filter(outside)
      const combined=(f.lessonFacts||[]).filter(outside)
      for(const part of result.sections){
       const at=batch[part.from]?.start??start
       const title=part.title||'Основная мысль'
       const same=items.at(-1)
       if(same&&same.start>=start&&same.title===title) same.notes=[...new Set([...same.notes,...part.notes])]
       else items.push({start:at,end,title,notes:part.notes})
      }
      for(const fact of result.facts){
       const line=batch[fact.from]
       if(!line?.text.includes(fact.value)||combined.some(x=>x.detail===fact.detail))continue
       combined.push({...fact,start:line.start})
      }
      items.sort((a,b)=>a.start-b.start)
      if(!result.sections.length&&!result.facts.length&&(f.lessonSections||[]).some(x=>!outside(x))){
       setProblem('Новых тезисов нет. Сохранил прошлую версию.');think('');continue
      }
      if(!commitVoice({lessonSections:items,audioOutline:voiceSummary(items),lessonFacts:combined.sort((a,b)=>a.start-b.start),notebookThrough:end,notebookDone:final&&q.jobs.length===0}))throw Error('Не удалось сохранить конспект')
      if(complete)setProblem('')
      think(items.length||combined.length?final?'Конспект готов':'Черновик обновлён · '+audioClock(end):final?'В записи нет разборчивого учебного материала':'Жду продолжения мысли…')
     }catch(e){if(token===generation.current){think('');setProblem(e.message)}}
     finally{activeAI.current=null}
    }
   }finally{q.running=false;if(mounted.current)showPending(false)}
  }
  function scheduleNotebook(parts,final=false,all=false){
   if(!model.current||!mounted.current||!parts.length)return
   const pages=planPages(parts),q=notebooks.current
   if(!pages.length)return
   const token=generation.current
   const first=all?0:Math.max(0,pages.length-1)
   for(let i=first;i<pages.length;i++){
    const batch=pages[i],previous=i?pages[i-1].map(x=>x.text).join(' ').slice(-420):''
    const job={token,batch,previous,route:model.current,final,complete:pages.length===1}
    const index=q.jobs.findIndex(j=>j.token===token&&j.batch[0].start===batch[0].start&&j.batch[0].text===batch[0].text)
    if(index>=0)q.jobs[index]=job
    else q.jobs.push(job)
   }
   runNotebook()
  }
  function generateAll(parts){
   if(!parts.length)return
   resetNotebook()
   scheduleNotebook(parts,true,true)
  }

  function captureState(){
   const f=getFile()
   if(!f?.mediaKey)return
   const clips=f.audioClips?.length?[...f.audioClips]:[{id:'original',tracks:[{label:'Исходник',mediaKey:f.mediaKey,offset:0}]}]
   clips[0]={...clips[0],notes:{transcript:f.transcript,audioOutline:f.audioOutline,lessonSections:f.lessonSections,lessonFacts:f.lessonFacts,lectureNoteId:f.lectureNoteId}}
   return clips
  }
  const freshTake=ref(null)
  function startNotes(v){
   const slices=[]
   let cut=0,stamp=0,previous='',at=0,lastSave=0,queued=0,previousLength=0,closed=0
   freshTake.current=captureState()
   function publish(msg){
    const text=msg.final?msg.text:msg.stable
    const elapsed=v.clock()
    if(!text.startsWith(previous.slice(0,cut))){while(slices.length&&!text.startsWith(previous.slice(0,cut))){const old=slices.pop();stamp=old.start;cut=old.offset}}
    const remainder=text.slice(cut).trim()
    if(remainder&&previous!==text)at=elapsed
    previous=text
    if(remainder&&(msg.final||remainder.length>=230||elapsed-stamp>18||elapsed-at>2.3)){
     slices.push({start:Math.floor(stamp),text:remainder,offset:cut})
     cut=text.length;stamp=elapsed
    }
    const tail=text.slice(cut).trim()
    const result=tail?[...slices,{start:Math.floor(stamp),text:tail}]:slices
    const transcript=voiceString(result)
    if(mounted.current)subtitle({text:msg.text,transcript,tail:msg.text.slice(text.length),ready:msg.ready})
    if(text&&(msg.final||elapsed-lastSave>=3)){
     const prior=getFile()
     const through=lastSave?prior?.notebookThrough:null
     const confirmed=through==null?[]:(prior.lessonFacts||[]).filter(f=>f.start<=through)
     const changes={transcript,lessonFacts:[...confirmed,...voiceFacts(result.filter(v=>through==null||v.start>through))]}
     if(!lastSave)Object.assign(changes,{notebookThrough:null,notebookDone:false,...(freshTake.current?{audioClips:freshTake.current,lectureNoteId:null,lessonSections:[],audioOutline:'',manualWord:false}:{})})

     lastSave=elapsed||.1
     commitVoice(changes)
    }
    if(model.current&&result.length&&(msg.final||(elapsed-queued>=(queued?28:16)&&text.length-previousLength>=64))){
     const pages=planPages(result)
     for(;closed<pages.length-1;closed++)scheduleNotebook(pages.slice(0,closed+1).flat(),true)
     scheduleNotebook(result,msg.final)
     queued=elapsed;previousLength=text.length
    }

   }
   try{v.stopSpeech=streamNotes(v.ctx,v.voice,()=>v.running,publish,()=>{if(mounted.current)subtitle(v=>({...v,failed:true}));if(mounted.current)warn('TinyASR недоступна. Аудиозапись продолжается.')})}
   catch{warn('Распознавание недоступно в этом окне.')}
  }
  async function importVoice(file,existing=false){
   if(loading||busyFile||recording||busy.current)return
   if(existing&&content.transcript&&!confirm('Заменить расшифровку этой записи? Предыдущий конспект останется в Word.'))return
   const controller=cancelFile.current=new AbortController()
   fileStatus('Подготовка…');warn('');subtitle({});player.current?.pause();resetNotebook()
   let queued=0
   try{
    const input=existing?await (await fetch(src)).blob():file
    const result=await processVoice(input,existing?'transcribe':'import',controller.signal,(msg,rows)=>{
     fileStatus(msg);if(rows)subtitle({transcript:voiceString(rows)})
    })
    if(!mounted.current)return
    const f=getFile(),tracks=existing?activeClip?.tracks||[{mediaKey:f.mediaKey,label:'Исходник',offset:0}]:[{mediaKey:await window.astridFilesV10.putMedia(result.blob),label:'Звук',offset:0}]
    const item={id:existing&&activeClip?activeClip.id:r.id+'/'+Date.now(),tracks,created:Date.now(),duration:result.duration,peaks:result.peaks}
    const changes={name:existing?f.name:file.name,mediaKey:tracks[0].mediaKey,audioClips:[item,...(existing?audioList.slice(1):captureState()||[])],transcript:voiceString(result.parts),notebookThrough:null,lessonFacts:voiceFacts(result.parts),lectureNoteId:null,audioOutline:'',lessonSections:[],manualWord:false}
    if(!commitVoice(changes))return
    if(result.parts.length)generateAll(result.parts);else warn('Звуковая дорожка сохранена. Разборчивой речи не обнаружено.')
    setClip('');seek(0);follow(true)
   }catch(e){if(mounted.current)warn(controller.signal.aborted?'Импорт отменён':e.message)}
   finally{if(mounted.current){fileStatus('');subtitle({})}cancelFile.current=null}
  }
  React.useEffect(()=>{const file=incoming.get(r.id);if(file&&!autoLoad.current){incoming.delete(r.id);autoLoad.current=true;importVoice(file)}},[])


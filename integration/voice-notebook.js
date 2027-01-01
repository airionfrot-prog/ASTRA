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


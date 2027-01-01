
 const voiceWait=t=>new Promise(resolve=>setTimeout(resolve,t))
 async function voiceRPC(op,payload,signal){
  const res=await fetch('/api/astrid-local/v1',{method:'POST',headers:{'Content-Type':'application/json','X-Astrid-Local':location.protocol==='dsh-app:'?'desktop-v1':'1'},body:JSON.stringify({op,...payload}),redirect:'error',signal:signal||AbortSignal.timeout(72000)})
  if(!res.ok)throw Error('Сервис ASTRID недоступен. Проверьте подключение к приложению.')
  const data=await res.json()
  if(data.error)throw Error(({busy:'Другой файл ещё в работе.',no_audio:'В файле нет доступной звуковой дорожки.',transcription:'Не удалось распознать речь. Проверьте TinyASR.',limit:'Запись слишком длинная для одной дорожки.',quota:'Проверьте баланс модели. Расшифровка сохранена.',auth:'Проверьте подключение модели в настройках Harness.',timeout:'Модель долго не отвечает. Повторите попытку.',network:'Нет ответа от модели. Расшифровка доступна локально.',invalid_answer:'Модель вернула неполный конспект. Попробуйте ещё раз.',no_model:'Не найдена модель ASTRID. Проверьте выбор модели.'})[data.error]||'Не удалось выполнить обработку. Проверьте модель и формат файла.')
  return data
 }
 async function processVoice(file,mode,signal,progress){
  if(!file?.size||file.size>2147483648)throw Error('Выберите непустой файл размером до 2 ГБ.')
  const {key}=await voiceRPC('voice_file',{action:'begin',mode})
  const call=(action,args={})=>voiceRPC('voice_file',{action,key,...args},signal)
  try{
   for(let pos=0;pos<file.size;pos+=2097152){
    progress('Подготовка · '+Math.round(100*pos/file.size)+'%')
    const data=new Uint8Array(await file.slice(pos,pos+2097152).arrayBuffer())
    let body='';for(let i=0;i<data.length;i+=32768)body+=String.fromCharCode(...data.subarray(i,i+32768))
    await call('write',{pos,data:btoa(body)})
   }
   await call('run')
   const parts=[]
   for(;;){
    await voiceWait(450)
    const result=await call('status',{index:parts.length})
    parts.push(...result.parts)
    progress((mode==='peaks'?'Разбор звука':'Распознавание')+' · '+audioClock(result.time),parts)
    if(!result.finished)continue
    const chunks=[]
    for(let pos=0;pos<result.size;pos+=1048576){
     const x=await call('get',{pos})
     chunks.push(Uint8Array.from(atob(x.data),v=>v.charCodeAt(0)))
    }
    return {duration:result.duration,peaks:result.peaks,parts,blob:chunks.length?new Blob(chunks,{type:'audio/webm'}):null}
   }
  }finally{voiceRPC('voice_file',{action:'close',key}).catch(()=>{})}
 }
 function voiceLines(raw){
  const list=[]
  for(const line of String(raw||'').split('\n')){
   const m=line.match(/^(\d{1,3}):(\d\d):(\d\d)\s*(.*)$/)
   if(m)list.push({start:Number(m[1])*3600+Number(m[2])*60+Number(m[3]),text:m[4]})
   else if(line.trim()){if(!list.length)list.push({start:0,text:line});else list.at(-1).text+='\n'+line}
  }
  return list
 }
 const voiceString=rows=>rows.map(v=>audioClock(v.start)+'  '+v.text).join('\n')
 function voiceFacts(parts){
  const out=[]
  for(const {start,text} of parts)for(const sentence of text.split(/(?<=[.!?])\s+/)){
   const event=sentence.match(/(?:\d{1,2}[:.]\d\d(?:\.\d{2,4})?|\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)|(?:завтра|послезавтра|дедлайн|к понедельнику|до пятницы|на следующей неделе)|(?:в|до|к) (?:\d{1,2}|восемь|девять|десять|одиннадцать|двенадцать) (?:утра|вечера|час)|\d{4} год)/i)
   const task=sentence.match(/(?:к экзамену|на экзамене|домашнее задание|нужно сдать|подготовьте|сдать до|зач[её]т состоится|принести на|будет контрольная)/i)
   const number=sentence.match(/\d+(?:[,.]\d+)?\s*(?:%|мг|мл|см|мм|балл|минут|часов)/i)
   if((event||task||number)&&sentence.length>8&&!out.some(x=>x.detail===sentence.slice(0,240)))out.push({kind:task?'Задание':event?'Дата и время':'Величина',value:(event||task||number)[0],detail:sentence.slice(0,240),start})
  }
  return out
 }
 function voiceSummary(sections){
  return sections.map(s=>audioClock(s.start)+'  '+s.title+'\n'+s.notes.join('\n')).join('\n\n')
 }
 function voiceDoc(lesson){
  const a=['# '+lesson.name,[lesson.course,lesson.project!=='Без проекта'?lesson.project:'',lesson.date].filter(Boolean).join(' · ')]
  for(const x of lesson.lessonSections||[])a.push('## '+x.title,...x.notes)
  if(!lesson.lessonSections?.length&&lesson.audioOutline)a.push('## Конспект',lesson.audioOutline)
  if(lesson.text?.trim())a.push('## Мои заметки',lesson.text.trim())
  if(lesson.lessonFacts?.length)a.push('## Запомнить',...new Set(lesson.lessonFacts.map(f=>f.detail)))
  if(lesson.credit)a.push(lesson.credit)
  return a.filter(Boolean).join('\n\n')
 }
 function voiceCommit(rows,idx,attrs,force=false){
  const audio={...rows[idx],...attrs,updated:Date.now()}
  rows[idx]=audio
  if(!audio.lessonFacts?.length&&!audio.audioOutline&&!audio.text?.trim()&&!force)return rows
  const i=rows.findIndex(x=>x.tool===0&&x.id===audio.lectureNoteId&&x.source===audio.id)
  if(i<0&&audio.lectureNoteId&&!force)return rows
  const prev=i>=0?rows[i]:null
  if(prev&&(prev.docKey||prev.rich||prev.lectureSync!==voiceStamp(prev.text))){audio.manualWord=true;return rows}
  const text=voiceDoc(audio)
  if(prev?.text===text)return rows
  const doc={...(prev||{}),id:prev?.id||crypto.randomUUID(),source:audio.id,project:audio.project,course:audio.course,folderId:audio.folderId,date:audio.date,tool:0,name:prev?.name||'Конспект · '+audio.name,text,updated:Date.now(),lectureSync:voiceStamp(text)}
  delete doc.docKey;delete doc.rich;delete doc.richText
  if(i<0)rows.push(doc);else rows[i]=doc
  audio.lectureNoteId=doc.id
  return rows
 }
 function voiceStamp(text){
  let h=0
  for(let i=0;i<text.length;i++)h=(Math.imul(31,h)+text.charCodeAt(i))|0
  return text.length+'-'+h
 }
 function chatLink(r){
  const label=['Word','Презентация','Таблица','PDF'][r.tool]||(r.tool===9?'Лекция':'Файл')
  return '▤  '+label+'  ·  «'+String(r.name).replace(/[\n\r«»]/g,' ').slice(0,135)+'»  ·  №'+r.id.slice(0,8)
 }


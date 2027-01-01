
  const marks=(r.audioMarks||[]).filter(m=>!m.auto&&(!m.id||m.id===activeClip?.id||m.id===session.current&&live))
  const events=[...marks.map(m=>({start:m.t,kind:'Метка',detail:m.label})),...facts].sort((a,b)=>a.start-b.start)
  const fraction=span?Math.min(1,position/span):0
  const waves=recording?metrics.wave?.map(x=>x*100)||[]:dataBars
  const bars=Array.from({length:154},(_,i)=>{
   const a=Math.floor(i*waves.length/154),b=Math.floor((i+1)*waves.length/154)
   return Math.max(3,Math.max(0,...waves.slice(a,Math.max(a+1,b)))*.94)
  })
  const navigateCard=(v,i,group)=>h('button',{key:i,type:'button',className:group?'vo-step vo-paragraph':'vo-step','aria-current':(group?'n'+noteActive:'t'+lineActive)===(group?'n':'t')+i,onClick:()=>jump(v.start),disabled:recording||!src},
   h('time',null,audioClock(v.start)),h('div',null,group?h(React.Fragment,null,h('strong',null,v.title),...v.notes.filter(Boolean).map((text,j)=>h('p',{key:j},...text.split(/\*\*(.+?)\*\*/g).map((v,k)=>k%2?h('b',{key:k},v):v)))):h('p',null,v.text)))
  const modelPanel=modelDialog&&box('consent',box('row',h('strong',null,'Конспект с ASTRID'),b('×',()=>modelOpen(false),'x',{'aria-label':'Закрыть выбор модели'})),
   h('p',null,'Выбранная модель получит текст этой лекции, включая новые фрагменты во время записи. Аудио остаётся на компьютере. Возможна оплата по тарифу модели.'),
   routes.length>0&&select('Модель',String(modelIndex),routes.map((v,i)=>[String(i),v.label+' · '+v.provider]),i=>modelSet(+i)),
   routes.length>0&&b('Включить для этой лекции',()=>{model.current=routes[modelIndex];enable(true);modelOpen(false);setProblem('');think('Ожидаю речь');if(!live&&lines.length)generateAll(lines)},'bright'))
  const chooseFile=e=>{const f=e.target.files[0];e.target.value='';if(f)importVoice(f)}
  const audioTag=src&&h('audio',{ref:player,src,preload:'metadata',hidden:true,onLoadedMetadata:e=>{
    const a=e.currentTarget
    if(isFinite(a.duration))total(a.duration)
    a.playbackRate=rate
    if(pendingJump.current!=null){a.currentTime=pendingJump.current;pendingJump.current=null}
   },onDurationChange:e=>{if(Number.isFinite(e.currentTarget.duration))total(e.currentTarget.duration)},onPlay:()=>playState(true),onPause:()=>playState(false),onTimeUpdate:e=>seek(e.currentTarget.currentTime),onError:()=>warn('Не удалось воспроизвести файл. Попробуйте импортировать его повторно.')})
  const disabled=loading||!!busyFile
  const togglePlay=()=>{const a=player.current;if(!a)return;if(a.paused)a.play().catch(error);else a.pause()}
  const openWord=()=>{if(doc)openDoc(doc.id);else{commitVoice({},true);const f=getFile();if(f?.lectureNoteId)openDoc(f.lectureNoteId)}}
  const playingText=src?'Запись · '+audioClock(span):'Готово к записи'
  return h('div',{className:'au-studio vo'},setup,audioTag,
   h('input',{type:'file',ref:fileRef,style:{display:'none'},accept:'audio/*,video/*,.mkv,.mov,.webm,.m4a,.mp4,.ogg,.avi,.aac,.flac,.wav,.mp3',onChange:chooseFile}),
   box('head',box('title',cap('A S T R I D     /     VOICE MEMORY'),h('input',{value:r.name,'aria-label':'Имя записи',onChange:e=>update({name:e.target.value})}),
    box('tools',h('input',{value:r.project||'',placeholder:'Проект','aria-label':'Проект записи',onChange:e=>update({project:e.target.value})}),cap(r.date||''))),
    box('tools',b('↑  Аудио или видео',()=>fileRef.current.click(),'',{disabled:disabled||recording}),b('◉  '+(labels[prefs.main]||'Вход')+(prefs.extra.length?'  +'+prefs.extra.length:'')+'  ⌄',()=>{set(prefs);show('Источники');scan()},'chip',{'aria-label':'Источник записи'}))),
   box('transport',
    box('time',cap(loading?progress||'Обработка':test?'Тест':live?metrics.paused?'На паузе':'● В эфире':playingText),h('strong',null,audioClock(now)),cap(prefs.profile)),
    box('visual',h('div',{className:'vo-bars','aria-hidden':true},...bars.map((v,i)=>h('i',{key:i,style:{height:v+'%',background:recording||i/154<=fraction?'#f7f7f8':'#65656b'}}))),
     !recording&&src&&h('input',{type:'range','aria-label':'Позиция записи',min:0,max:span||1,disabled:!span,step:.05,value:Math.min(position,span||1),onChange:e=>jump(Number(e.target.value)+laneOffset)}),
     !recording&&src&&h('i',{className:'vo-thumb',style:{left:100*fraction+'%'}})),
    box('controls',!recording&&src&&b(playing?'Ⅱ':'▶',togglePlay,'play',{'aria-label':playing?'Пауза воспроизведения':'Воспроизвести'}),
     live&&b(metrics.paused?'▶':'Ⅱ',()=>engine.current?.pause(),'play',{'aria-label':metrics.paused?'Продолжить':'Пауза'}),
     b('⚐',()=>marker(),'play',{disabled:!live&&!src,'aria-label':'Метка',title:'Добавить метку'}),
     b(recording?'■  Завершить':'●  Запись',()=>recording?finish():start(),'bright',{disabled,'aria-label':recording?'Завершить':'Запись'}))),
   src&&!recording&&box('tools',
    audioList.length>0&&select('Дорожка',clip,[['','Последняя запись'],...audioList.flatMap((c,j)=>c.tracks.map((t,i)=>[t.mediaKey,'№ '+(audioList.length-j)+' · '+t.label+(t.offset>=1?' · с '+audioClock(t.offset):'')]))],v=>{seek(0);setClip(v);editMode(false)}),
    select('Скорость',String(rate),[.75,1,1.25,1.5,2].map(n=>[String(n),n+'×']),n=>{speed(+n);if(player.current)player.current.playbackRate=+n}),
    b('Скачать звук',download),!historical&&b(lines.length?'Распознать ещё раз':'Расшифровать',()=>importVoice(null,true),'',{disabled:disabled||!!clip&&clip!==r.mediaKey})),
   busyFile&&box('row',h('strong',{role:'status'},busyFile),b('Отменить',()=>cancelFile.current?.abort())),
   (warning||metrics.signal)&&box('warn',warning,metrics.signal,b('×',()=>warn(''),'x',{'aria-label':'Скрыть сообщение'})),
   ...recover.map(id=>box('warn','Незавершённая запись',b('Восстановить',async()=>{try{const a=await draftOp(id,'get');await saveResult({blob:new Blob(a,{type:a[0].type.split(';')[0]}),tracks:[],duration:0},id)}catch(e){error(e)}}))),
   ...drafts.map(v=>b('Скачать несохранённую запись',()=>audioDownload(v.blob,'ASTRID.webm'))),
   modelPanel,
   box('grid',
    box('panel',cap('01   /   VOICE MEMORY'),box('row',h('h3',null,'Хронология'),b(autoScroll?'↓ Следить':'Следить',()=>follow(!autoScroll),'minor',{'aria-pressed':autoScroll})),
     h('input',{type:'search',placeholder:'Поиск по расшифровке',value:search,onChange:e=>filter(e.target.value)}),
     editing?h('textarea',{'aria-label':'Текст расшифровки',value:visibleTranscript,onChange:e=>update({transcript:e.target.value})}):
     h('div',{className:'vo-tape',ref:transcriptRef,onWheel:()=>follow(false)},...lines.map((v,i)=>v.text.toLowerCase().includes(search.toLowerCase())&&navigateCard(v,i,false)),
     live&&speech.tail&&h('em',null,speech.tail),
     !lines.length&&box('hint',live?speech.failed?'Распознавание остановлено':speech.ready?'Слушаю…':'Запуск TinyASR…':'Начните запись или добавьте аудио или видео. Здесь появится текст с отметками времени.'),
     search&&!lines.some(v=>v.text.toLowerCase().includes(search.toLowerCase()))&&cap('Нет совпадений')),
     !recording&&!historical&&!busyFile&&b(editing?'Готово':'Править текст',()=>{if(editing){commitVoice({lessonFacts:voiceFacts(lines),notebookThrough:null});if(enabled&&lines.length)generateAll(lines)};editMode(!editing)},'minor',{disabled:pendingNotes})),
    box('panel',cap('02   /   STUDY NOTES'),box('row',h('h3',null,'Конспект'),!historical&&b(enabled?'Отключить ИИ':'✦  ИИ-конспект',()=>enabled?stopNotes():askModel(),'minor',{disabled:!!busyFile||editing})),
     (thinking||problem)&&h('small',{role:'status'},problem||thinking),
     h('div',{className:'vo-tape',ref:notesRef,onWheel:()=>follow(false)},...noteLines.map((v,i)=>navigateCard(v,i,true)),
      !noteLines.length&&box('hint',enabled?'ASTRID объединит фразы в темы, определения и пояснения.':'Включите ИИ-конспект, чтобы ASTRID составил заметки по смыслу. Локальная расшифровка работает отдельно.'),
      !historical&&enabled&&lines.length>0&&!live&&b(problem?'Повторить попытку':'Обновить конспект',()=>generateAll(lines),'minor',{disabled:pendingNotes||editing})),
     !historical&&h('textarea',{className:'vo-own',value:r.text||'',placeholder:'Мои заметки…',onChange:e=>commitVoice({text:e.target.value})}),
     !historical&&box('tools',b('▤  '+(doc?'Открыть Word':'Создать Word'),openWord,'word',{disabled:recording||disabled}),doc&&b('↓ DOCX',()=>exportOffice(doc),'minor')),
     r.manualWord&&cap('Ваша редакция Word сохранена. Автообновление остановлено.')),
    box('panel',cap('03   /   KEY POINTS'),h('h3',null,'Главные мысли'),
     box('events',...events.map((m,i)=>b([cap(audioClock(m.start)+'  /  '+m.kind),h('strong',null,m.detail)],()=>jump(m.start),'mark',{key:i,disabled:recording||!src})),!events.length&&box('hint','Здесь будут даты, сроки, числовые данные и ваши метки.')),
     h('form',{onSubmit:e=>{e.preventDefault();if(point.trim())marker(point.trim())}},h('input',{value:point,placeholder:'Добавить мысль…',onChange:e=>idea(e.target.value)}),b('＋',()=>marker(point.trim()),'',{'aria-label':'Добавить мысль'})))),
   box('ask',cap('✦  ASTRID'),h('input',{value:input,placeholder:'Спросить по лекции…',onChange:e=>write(e.target.value),onKeyDown:e=>{if(e.key==='Enter'&&input.trim()){chat(input);write('')}}}),b(chatOpen?'Свернуть чат':'Чат',toggleChat,'minor'),b('↑',()=>{chat(input);write('')},'bright',{'aria-label':'Подготовить вопрос в чате',disabled:!input.trim()})))
 }


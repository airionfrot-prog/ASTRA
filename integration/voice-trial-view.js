  const [proof,setProof]=state('')
  React.useEffect(()=>{
   if(!trial||!doc||!sections.length)return
   let active=true
   writerBytes(doc).then(data=>{
    const v=new Uint8Array(data)
    if(active)setProof(v[0]===80&&v[1]===75?'DOCX · '+v.length+' байт · Темы '+sections.length+' · '+(engine.current?audioClock(engine.current.clock()):'чистовая версия'):'Проверьте DOCX')
   }).catch(()=>{if(active)setProof('Ошибка DOCX')})
   return()=>{active=false}
  },[doc?.text,trial])
  if(trial){
   const pane=(title,value)=>h('section',{style:{background:'#19191d',border:'1px solid #333339',borderRadius:18,padding:18,minWidth:0}},cap(title),h('div',{style:{whiteSpace:'pre-line',overflowWrap:'anywhere',lineHeight:1.55,marginTop:10}},value))
   return h('div',{className:'au-studio vo'},
    box('row',cap('ASTRID AUDIO   /   ПРОБНАЯ ЛЕКЦИЯ'),b('К инструментам',exitTrial,'minor',{disabled:loading||live})),
    h('h2',{style:{fontSize:25,margin:0}},r.name),
    h('div',null,'Екатерина Рожок · 01:15–03:10 · Запись студии Артемия Лебедева · CC BY 3.0 · Без микрофона'),
    box('row',!enabled?b('Выбрать модель',askModel,'bright'):live?b('Остановить пробу',finish):!r.transcript&&b('Начать пробу',()=>start(false),'bright',{disabled:loading}),
     h('strong',null,live?'В эфире · '+audioClock(now):loading?'Подождите…':r.transcript?'Проба завершена':'Готово к пробе'),h('span',null,warning||problem||thinking),
     proof&&h('span',null,proof),doc&&b('↓ DOCX',()=>exportOffice(doc),'minor')),
    modelPanel, h('small',null,'Фрагмент звука из видео · https://commons.wikimedia.org/wiki/File:Екатерина_Рожок._Биофизика._Что_такое_жизнь-.webm · https://creativecommons.org/licenses/by/3.0/'),
    h('div',{style:{display:'grid',gap:12,gridTemplateColumns:'repeat(auto-fit,minmax(min(290px,100%),1fr))'}},
     pane('РАСШИФРОВКА',visibleTranscript||speech.text||'Здесь появится речь'),
     pane('КОНСПЕКТ WORD',sections.length||facts.length?doc?.text.split('Краткий конспект фрагмента')[0].replace(/^#.*\n+/,'').replace(/^Екатерина Рожок.*\n+/,'').split('\n\n').map((p,i)=>h(p.startsWith('## ')?'h3':'p',{key:i,style:{margin:'6px 0 10px'}},p.replace(/^## /,'').replaceAll('**',''))):'Жду первую тему…')))
  }

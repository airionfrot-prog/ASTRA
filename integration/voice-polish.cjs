module.exports=(patch,read)=>{
 patch('voice-render.js',(sub,cut)=>{
  sub("className:'vo-step'","className:group?'vo-step vo-paragraph':'vo-step'")
  sub("...v.notes.filter(Boolean).map((text,j)=>h('p',{key:j},text))","...v.notes.filter(Boolean).map((text,j)=>h('p',{key:j},...text.split(/\\*\\*(.+?)\\*\\*/g).map((v,k)=>k%2?h('b',{key:k},v):v)))")
  sub("think('Ожидаю речь');if(!live&&lines.length)generateAll(lines)","setProblem('');think('Ожидаю речь');if(!live&&lines.length)generateAll(lines)")
  sub("thinking&&h('small',{role:'status'},thinking)","(thinking||problem)&&h('small',{role:'status'},problem||thinking)")
  sub("disabled:thinking.includes('составляет')","disabled:pendingNotes||editing")
  sub("b('Обновить конспект'","b(problem?'Повторить попытку':'Обновить конспект'")
  sub("if(editing)commitVoice({lessonFacts:voiceFacts(lines)})","if(editing){commitVoice({lessonFacts:voiceFacts(lines),notebookThrough:null});if(enabled&&lines.length)generateAll(lines)}")
  sub("b(editing?'Готово':'Править текст',()=>","b(editing?'Готово':'Править текст',()=>")
  sub("editMode(!editing)},'minor')","editMode(!editing)},'minor',{disabled:pendingNotes})")
  sub("b(enabled?'Отключить ИИ':'✦  ИИ-конспект',()=>enabled?stopNotes():askModel(),'minor',{disabled:!!busyFile})","b(enabled?'Отключить ИИ':'✦  ИИ-конспект',()=>enabled?stopNotes():askModel(),'minor',{disabled:!!busyFile||editing})")
 })
 patch('voice.css',sub=>sub('.wsLab .vo .vo-step strong{',read('voice-notebook.css')+'\n.wsLab .vo .vo-step strong{'))
}

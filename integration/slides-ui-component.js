function NativeSlides({r,update}){
 const slides=r.text.split("\n---\n"),[index,I]=React.useState(r.index||0),[src,S]=React.useState(""),[error,E]=React.useState(""),show=React.useRef(),prev=React.useRef(slides)
 const [activeLine,L]=React.useState(0),[busy,setBusy]=React.useState(false),[formatBusy,setFormatBusy]=React.useState(false),[redoStack,setRedo]=React.useState([]),[font,setFont]=React.useState("Arial"),[fontSize,setFontSize]=React.useState(24),[speed,setSpeed]=React.useState("med")
 const k=Math.min(slides.length-1,index),value=slides[k]||""
 React.useEffect(()=>{slideIndex.set(r.id,k)},[k,r.id])
 React.useEffect(()=>{const changed=slides.findIndex((v,i)=>prev.current[i]!==v);if(changed>=0)I(changed);prev.current=slides},[r.text])
 React.useEffect(()=>{let active=true;const t=setTimeout(()=>OfficeIO.preview(r.sourceId,k,value,1440).then(s=>{if(active){S(s);E("")}}).catch(e=>{if(active)E(e.message)}),90);return()=>{active=false;clearTimeout(t)}},[r.sourceId,k,value])
 const snapshot=()=>({text:r.text,sourceId:r.sourceId,notes:r.notes,index:k,time:Date.now()})
 function remember(){return[snapshot(),...(r.history||[])].slice(0,40)}
 function go(n){I(Math.min(slides.length-1,Math.max(0,n)));L(0)}
 function undo(){
  const [target,...history]=r.history||[]
  if(!target)return
  setRedo(items=>[snapshot(),...items].slice(0,40))
  update({...target,history});I(Math.max(0,Math.min(slides.length-1,target.index||0)))
 }
 function redo(){
  if(!redoStack.length)return
  const [target,...items]=redoStack
  setRedo(items);update({...target,history:remember()});I(Math.max(0,Math.min(slides.length-1,target.index||0)))
 }
 async function arrange(what){
  if(busy)return
  const before=localStorage.getItem(key)
  setBusy(true)
  try{
   const data=await OfficeIO.arrange(r,k,what)
   if(localStorage.getItem(key)!==before)throw Error("Файл изменился. Повторите операцию.")
   prev.current=data.text.split("\n---\n")
   update({...data,history:remember()})
   I(Math.max(0,Math.min(prev.current.length-1,k+(typeof what==="number"?what:what==="new"||what==="copy"?1:0))))
   L(0)
  }catch(e){alert(e.message)}finally{setBusy(false)}
 }
 async function format(patch){
  if(formatBusy)return
  const before=localStorage.getItem(key)
  setFormatBusy(true)
  try{
   const options={...patch,speed}
   if(options.paragraph===undefined&&!options.slideOnly)options.paragraph=activeLine
   delete options.slideOnly
   const data=await OfficeIO.slideFormat(r,k,options)
   if(localStorage.getItem(key)!==before)throw Error("Файл изменился. Повторите операцию.")
   update({...data,history:remember()})
   setRedo([])
  }catch(e){alert(e.message)}finally{setFormatBusy(false)}
 }
 const change=(i,v)=>{
  const a=value.split("\n");a[i]=v
  update({text:slides.map((slide,n)=>n===k?a.join("\n"):slide).join("\n---\n"),history:remember()})
  L(i);setRedo([])
 }
 const operation=(label,action,disabled=false)=>btn(label,()=>arrange(action),"",{key:label,disabled:busy||disabled})
 const objectTools=h(Objects,{r,k,update})
 const palette=["#FFFFFF","#E8EAF2","#DCE7FF","#C8D6F4","#171922","#242A39"]
 const swatches=palette.map(color=>btn("●",()=>format({background:color,slideOnly:true}),"awColorWell",{key:color,title:"Фон "+color,"aria-label":"Установить фон слайда "+color,style:{"--aw-color":color}}))
 const fonts=["Arial","Calibri","Aptos","Georgia","Consolas"].map(name=>h("option",{key:name,value:name},name))
 const sizes=[12,14,16,18,20,22,24,28,32,36,44,52].map(size=>h("option",{key:size,value:size},size))
 const align=(name,label)=>btn(label,()=>format({align:name}),"",{title:"Выравнивание: "+label,"aria-label":"Выравнивание "+label})
 const apply=(name,label,on)=>btn(label,()=>format({[name]:on}),"",{title:label})
 const tabs={
  "Главная":[
   group("История",btn("↶ Отменить",undo,"",{disabled:!(r.history||[]).length,title:"Отменить последнее изменение"}),btn("↷ Повторить",redo,"",{disabled:!redoStack.length,title:"Повторить отменённое изменение"})),
   group("Слайды",operation("＋ Новый","new"),operation("Дублировать","copy"),operation("Удалить","delete",slides.length===1),operation("↑", -1,k===0),operation("↓",1,k===slides.length-1)),
   group("Шрифт",h("select",{value:font,onChange:e=>{setFont(e.target.value);format({font:e.target.value})},"aria-label":"Шрифт"},...fonts),h("select",{value:fontSize,onChange:e=>{setFontSize(+e.target.value);format({size:+e.target.value})},"aria-label":"Размер шрифта"},...sizes),apply("bold","Ж",true),apply("italic","К",true),apply("underline","Ч",true),apply("strike","Зачёркнуть",true),btn("Снять начертание",()=>format({bold:false,italic:false,underline:false,strike:false}),"",{title:"Снять начертание выбранного абзаца"})),
   group("Цвет текста",["#191921","#FFFFFF","#6C80FF","#5277D8","#3A6B58","#A88A50"].map(color=>btn("●",()=>format({color}),"awColorWell",{key:color,title:"Цвет текста "+color,"aria-label":"Цвет текста "+color,style:{"--aw-color":color}}))),
   group("Абзац",align("l","По левому краю"),align("ctr","По центру"),align("r","По правому краю"),align("just","По ширине"),btn("• Список",()=>format({bullet:true}),"",{title:"Маркированный список"}),btn("1. Список",()=>format({bullet:"number"}),""),btn("Список выкл.",()=>format({bullet:false}),"",{title:"Убрать маркер"})),
   group("Показ",btn("▷ Показ слайда",()=>present(show),"white"))
  ],
  "Вставка":[
   group("Слайды",operation("＋ Новый слайд","new"),operation("Дублировать","copy"),operation("Текстовое поле","text")),
   group("Объекты",objectTools,btn("Добавить текст",()=>arrange("text"))),
   group("Заметки",btn("К заметкам",()=>document.querySelector(".nativeDeck .awNotes textarea")?.focus()))
  ],
  "Рисование":[group("Фигуры и изображения",h(Objects,{r,k,update}),btn("Добавить текстовое поле",()=>arrange("text")),small("Фигуры можно перемещать и менять размер в окне объектов."))],
  "Конструктор":[group("Фон слайда",...swatches,btn("Применить белый",()=>format({background:"#FFFFFF",slideOnly:true})))],
  "Макет":[group("Выравнивание текста",align("l","Слева"),align("ctr","По центру"),align("r","Справа")),group("Элементы слайда",h(Objects,{r,k,update}),btn("Добавить текстовый блок",()=>arrange("text")))],
  "Переходы":[group("Эффект",btn("Без перехода",()=>format({slideOnly:true,transition:"none"})),btn("Плавное появление",()=>format({slideOnly:true,transition:"fade"})),btn("Сдвиг",()=>format({slideOnly:true,transition:"push"}))),group("Скорость",h("select",{value:speed,onChange:e=>setSpeed(e.target.value),"aria-label":"Скорость перехода"},h("option",{value:"fast"},"Быстро"),h("option",{value:"med"},"Средне"),h("option",{value:"slow"},"Медленно")))],
  "Показ слайдов":[group("Запуск",btn("▷ С текущего слайда",()=>present(show),"white"),btn("▷ С начала",()=>{go(0);present(show)})),group("Навигация",btn("← Предыдущий",()=>go(k-1),"",{disabled:k===0}),small((k+1)+" / "+slides.length),btn("Следующий →",()=>go(k+1),"",{disabled:k===slides.length-1}))],
  "Структура":[deckTools(r,slides,k,arrange,busy),group("Порядок",operation("В начало",-k,k===0),operation("В конец",slides.length-1-k,k===slides.length-1))],
  "Вид":[group("Масштаб",...["80%","100%","120%"].map(v=>btn(v,()=>{const el=document.querySelector(".wsLab .nativeDeck .nativePreview");if(el)el.style.zoom=v},"",{key:v}))),group("Область редактирования",btn("Выбрать текст",()=>document.querySelector(".nativeDeck .nativeFields textarea")?.focus()),small("Миниатюры и заметки доступны рядом со слайдом."))]
 }
 const content=error?d("notice",error):src?h("img",{src,alt:"Слайд "+(k+1)}):small("Подготовка слайда…")
 return d("goEdit nativeDeck",h("style",null,slideEditorCss),h(Ribbon,{tabs,reviewPrompt:"Проверь эту презентацию как редактор: оцени порядок слайдов, ясность заголовков, перегруженные абзацы, последовательность терминов и наличие вывода. Сначала перечисли замечания по номерам слайдов, затем предложи точечные правки. Не изменяй файл без моего отдельного указания."}),
  d("nativeBody",
   d("goFilm",...slides.map((slide,i)=>h(FilmFrame,{key:i,id:r.sourceId,value:slide,i,selected:k===i,go}))),
   d("awSlidePage",h(Ruler),d("nativePreview",content)),
   d("nativeInspector",d("nativeInspectorHead",h("strong",null,"Слайд "+(k+1)),small(slides.length+" всего")),d("nativeFields",small("ТЕКСТ СЛАЙДА · форматируется выбранный абзац"),...(value?value.split("\n"):[""]).map((text,i)=>h("textarea",{key:i,"aria-label":"Абзац "+(i+1),value:text,disabled:busy||formatBusy,rows:Math.min(7,Math.max(2,Math.ceil(text.length/28))),onFocus:()=>L(i),onChange:e=>change(i,e.target.value.replace(/[\r\n]/g," ").replace(/^---$/,"—"))}))),h(Notes,{r,k,update}))),
  h("dialog",{className:"goShow",ref:show,onKeyDown:e=>keys(e,k,slides.length,go,show)},content,row(small((k+1)+" / "+slides.length),btn("←",()=>go(k-1),"",{disabled:k===0}),btn("→",()=>go(k+1),"",{disabled:k===slides.length-1}),btn("Завершить показ",()=>show.current.close()))))
}

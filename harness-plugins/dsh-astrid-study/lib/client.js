window.__ModuleLoader__.load({id:"dsh-astrid-study",factory(require){
 const React=require('react'),h=React.createElement
 const [id,legacyTitle,placeholder,action]=["study","Учёба","Тема, вопрос или материал для повторения","Добавить тему"]
 const css=".studyOS{background:#101012;color:#f8f8fa;height:100%;width:100%;overflow:auto;container-type:inline-size;font:14px/1.45 \"Segoe UI\",sans-serif;scrollbar-width:thin;color-scheme:dark;box-sizing:border-box}\n.studyOS *{box-sizing:border-box;min-width:0;overflow-wrap:anywhere}\n.studyOS .stage,.studyOS .col,.studyOS .card,.studyOS .prompt{display:flex;flex-direction:column;gap:12px}\n.studyOS .stage{max-width:1580px;padding:17px 20px;margin:auto}\n.studyOS .row,.studyOS header,.studyOS .between,.studyOS nav,.studyOS .matrix{display:flex;align-items:center;gap:9px;flex-wrap:wrap}\n.studyOS header,.studyOS .between{justify-content:space-between}\n.studyOS h1,.studyOS h2,.studyOS p{margin:0;line-height:1.26}\n.studyOS h1{font-size:clamp(28px,3.05cqw,42px);letter-spacing:-1.6px;margin-top:6px}\n.studyOS h2{font-size:19px;font-weight:600;letter-spacing:-.55px}\n.studyOS small{display:block;color:#b5b5c2;font-size:12px}\n.studyOS header small,.studyOS .card>small:first-child,.studyOS .subject>small:first-child{font-size:10px;letter-spacing:1.6px;text-transform:uppercase}\n.studyOS nav,.studyOS .card,.studyOS dialog{background:#1d1d20;border-radius:22px;padding:18px}\n.studyOS button,.studyOS input,.studyOS select,.studyOS textarea,.studyOS .upload{font:inherit;font-size:13px;border:1px solid transparent;color:#f5f5f7;background:#2a2a2e;padding:10px 15px;border-radius:30px;max-width:100%}\n.studyOS button,.studyOS .upload{cursor:pointer}\n.studyOS button:hover:not(:disabled),.studyOS .upload:hover{background:#414147}\n.studyOS button:disabled{opacity:.45}\n.studyOS nav{padding:6px;gap:3px;border-radius:30px}\n.studyOS nav button{flex:1 1 98px;background:transparent}\n.studyOS .white,.studyOS nav .white{background:#f2f2f5;color:#111114}\n.studyOS .white small{color:#484850}\n.studyOS button.white:hover:not(:disabled){background:#dddde2}\n.studyOS select{max-width:min(275px,80vw)}\n.studyOS .three,.studyOS .split,.studyOS .subjects,.studyOS .duo,.studyOS .exam,.studyOS .desk{display:grid;grid-template-columns:1.27fr 1fr 1fr;gap:12px}\n.studyOS .split{grid-template-columns:2fr 1fr;align-items:start}\n.studyOS .subjects{grid-template-columns:repeat(3,1fr)}\n.studyOS .duo{grid-template-columns:1fr 1fr;align-items:center}\n.studyOS .exam{grid-template-columns:1fr 2.4fr}\n.studyOS .desk{grid-template-columns:1fr 2.5fr 1.15fr}\n.studyOS strong{font:400 36px/1.15 Consolas,monospace;letter-spacing:-1px}\n.studyOS .profile,.studyOS .subject{position:relative;overflow:hidden}\n.studyOS .profile strong{font-size:65px;margin-top:auto}\n.studyOS .profile svg,.studyOS .subject svg{position:absolute;width:41%;top:50%;right:4%;transform:translateY(-50%)}\n.studyOS .subject svg{width:29%;max-height:68px;opacity:.72}\n.studyOS .subject{text-align:left;border-radius:15px;min-height:133px;padding:13px 30% 13px 13px}\n.studyOS .subject h2{font-size:16px;margin:17px 0 7px}\n.studyOS .card img{width:78px}\n.studyOS .ring{position:relative;display:grid;place-items:center;max-width:170px;width:100%;margin:auto}\n.studyOS .ring svg{width:100%}\n.studyOS .ring strong{position:absolute;font-size:clamp(19px,2.1cqw,31px)}\n.studyOS .meter{height:5px;border-radius:4px;background:#48484e;margin-top:6px}\n.studyOS .meter i{height:100%;display:block;background:white}\n.studyOS .bars{display:flex;align-items:end;gap:6%;height:90px}\n.studyOS .bars i{background:#686870;flex:1;border-radius:30px}\n.studyOS .bars i:last-child{background:white}\n.studyOS .line{padding:11px 13px;background:#29292e;border-radius:11px;text-align:left}\n.studyOS .line.white{background:white}\n.studyOS .banner{display:grid;grid-template-columns:2fr 1fr 1fr;align-items:center}\n.studyOS .banner svg{width:130px;margin:auto}\n.studyOS .banner h2{font-size:clamp(22px,2.5cqw,40px)}\n.studyOS .matrix button{border-radius:8px;font:15px monospace;min-width:48px}\n.studyOS .miss{border-color:white}\n.studyOS em{font:italic 24px Georgia,serif}\n.studyOS .focus{min-height:55vh}\n.studyOS .prompt{text-align:center;align-items:center;justify-content:center;flex:1;gap:23px}\n.studyOS .prompt em{font-size:clamp(35px,5cqw,76px)}\n.studyOS .prompt .row{justify-content:center}\n.studyOS .prompt input{width:min(380px,100%);text-align:center}\n.studyOS dialog{color:white;border:1px solid #444;width:min(470px,90vw);margin:auto}\n.studyOS dialog::backdrop{background:#0009}\n.studyOS textarea{min-height:160px;border-radius:14px;resize:vertical}\n.studyOS .reader{min-height:53vh}\n.studyOS .reader svg{width:50%;margin:30px auto}\n.studyOS .reader p{white-space:pre-wrap;font:18px/1.6 Georgia,serif}\n.studyOS .reader iframe{height:65vh;width:100%;border:0}\n.studyOS .reader input{width:82px}\n.studyOS .upload{text-align:center}\n.studyOS .upload input{display:none}\n@container(max-width:930px){.studyOS .three,.studyOS .subjects{grid-template-columns:1fr 1fr}.studyOS .split,.studyOS .desk,.studyOS .exam{grid-template-columns:1fr}.studyOS nav{border-radius:16px}.studyOS .three>.card:last-child{grid-column:span 2}}\n@container(max-width:580px){.studyOS .three,.studyOS .subjects,.studyOS .duo,.studyOS .banner{display:flex;flex-direction:column;align-items:stretch}.studyOS .stage{padding:12px}}\n\n.studyOS header input{width:242px}.studyOS .focus .prompt{max-width:760px;margin:auto}.studyOS .subject>small:last-child{letter-spacing:0}.studyOS .profile{padding-right:44%}.studyOS .subject{min-height:120px}.studyOS .card img{animation:pixelFloat 4s ease-in-out infinite}@media(prefers-reduced-motion:reduce){.studyOS .card img{animation:none}}body:has(.studyOS) .as-sidebar:not(.as-history-open){width:66px!important;min-width:66px!important;max-width:66px!important;flex:0 0 66px!important;padding:8px!important;border-radius:22px!important;display:flex!important;flex-direction:column!important;gap:8px}\nbody:has(.studyOS) .as-sidebar:not(.as-history-open) :is(.wtg9ga_brand,.an-heading,.an-btn span,.wtg9ga_newSessionLabel,.an-tool-start,.an-tool-start~button){display:none!important}\nbody:has(.studyOS) .as-sidebar:not(.as-history-open) :is(.an-btn:not(.an-back),.wtg9ga_newSession){width:44px!important;height:44px!important;justify-content:center!important;margin:4px auto!important;padding:0!important;border-radius:13px!important;font-size:0!important}\nbody:has(.studyOS) .as-sidebar:not(.as-history-open) .an-btn svg{width:23px!important;height:23px!important}\nbody:has(.studyOS) .as-sidebar .an-btn[aria-current=page]{background:#fafafa!important;color:#111!important}\nbody:has(.studyOS) aside.as-sidebar:not(.as-history-open){left:10px;top:12px;height:calc(100vh - 24px)}\nbody:has(.studyOS) aside.as-sidebar:not(.as-history-open)~main{margin-left:80px}\nbody:has(.studyOS) aside.as-sidebar .wtg9ga_newSession{order:-2}\nbody:has(.studyOS) aside.as-sidebar .wtg9ga_newSession:after{content:'＋';font-size:25px}\nbody:has(.studyOS) aside.as-sidebar .wtg9ga_footArea{margin-top:auto}\nbody:has(.studyOS) .as-sidebar:not(.as-history-open) .an-btn[aria-current=page] svg{stroke:#121214!important;color:#121214!important}\nbody:has(.studyOS) aside.as-sidebar:not(.as-history-open) .wtg9ga_newSession{display:grid!important;place-items:center!important;text-align:center!important}",pixel='data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNjAiIGhlaWdodD0iMjIwIiB2aWV3Qm94PSIwIDAgMjYwIDIyMCI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJib2R5LWlkbGUiIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBzdG9wLWNvbG9yPSIjZmZmIi8+PHN0b3Agb2Zmc2V0PSIuNjIiIHN0b3AtY29sb3I9IiNGMkYyRjQiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiNDOEM4Q0QiLz48L2xpbmVhckdyYWRpZW50PjxyYWRpYWxHcmFkaWVudCBpZD0ic2hhZG93LWlkbGUiPjxzdG9wIHN0b3AtY29sb3I9IiMxMTExMTMiIHN0b3Atb3BhY2l0eT0iLjIyIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLW9wYWNpdHk9IjAiLz48L3JhZGlhbEdyYWRpZW50PjxsaW5lYXJHcmFkaWVudCBpZD0ic2NyZWVuLWlkbGUiIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBzdG9wLWNvbG9yPSIjMjkyOTJEIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjMEIwQjBEIi8+PC9saW5lYXJHcmFkaWVudD48L2RlZnM+CjxlbGxpcHNlIGN4PSIxMzAiIGN5PSIxODUiIHJ4PSI4NiIgcnk9IjE1IiBmaWxsPSJ1cmwoI3NoYWRvdy1pZGxlKSIvPjxyZWN0IHg9IjU3IiB5PSI0MCIgd2lkdGg9IjE1MSIgaGVpZ2h0PSIxMjQiIHJ4PSIzOSIgZmlsbD0iI0FEQjBCNSIgc3Ryb2tlPSIjOTk5QkExIi8+PHJlY3QgeD0iNDciIHk9IjM2IiB3aWR0aD0iMTUxIiBoZWlnaHQ9IjEyNCIgcng9IjM5IiBmaWxsPSJ1cmwoI2JvZHktaWRsZSkiIHN0cm9rZT0iI0Q0RDREOCIvPjxyZWN0IHg9IjYxIiB5PSI0OSIgd2lkdGg9IjEyNCIgaGVpZ2h0PSI5MSIgcng9IjI3IiBmaWxsPSJ1cmwoI3NjcmVlbi1pZGxlKSIgc3Ryb2tlPSIjNTc1NzVEIi8+PHBhdGggZD0iTTc0IDU5cTktOCAyMy04aDU3IiBzdHJva2U9IiNmZmYiIG9wYWNpdHk9Ii4xOCIgZmlsbD0ibm9uZSIgc3Ryb2tlLXdpZHRoPSIyIi8+PHJlY3QgeD0iOTEiIHk9Ijc5IiB3aWR0aD0iNSIgaGVpZ2h0PSI1IiByeD0iLjciIGZpbGw9IiNGNUY1RjQiLz48cmVjdCB4PSI5NyIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjEwMyIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjkxIiB5PSI4NSIgd2lkdGg9IjUiIGhlaWdodD0iNSIgcng9Ii43IiBmaWxsPSIjRjVGNUY0Ii8+PHJlY3QgeD0iOTciIHk9Ijg1IiB3aWR0aD0iNSIgaGVpZ2h0PSI1IiByeD0iLjciIGZpbGw9IiNGNUY1RjQiLz48cmVjdCB4PSIxMDMiIHk9Ijg1IiB3aWR0aD0iNSIgaGVpZ2h0PSI1IiByeD0iLjciIGZpbGw9IiNGNUY1RjQiLz48cmVjdCB4PSI5MSIgeT0iOTEiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9Ijk3IiB5PSI5MSIgd2lkdGg9IjUiIGhlaWdodD0iNSIgcng9Ii43IiBmaWxsPSIjRjVGNUY0Ii8+PHJlY3QgeD0iMTAzIiB5PSI5MSIgd2lkdGg9IjUiIGhlaWdodD0iNSIgcng9Ii43IiBmaWxsPSIjRjVGNUY0Ii8+PHJlY3QgeD0iOTEiIHk9Ijk3IiB3aWR0aD0iNSIgaGVpZ2h0PSI1IiByeD0iLjciIGZpbGw9IiNGNUY1RjQiLz48cmVjdCB4PSI5NyIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjEwMyIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE0OCIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE1NCIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE2MCIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE0OCIgeT0iODUiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE1NCIgeT0iODUiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE2MCIgeT0iODUiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE0OCIgeT0iOTEiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE1NCIgeT0iOTEiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE2MCIgeT0iOTEiIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE0OCIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE1NCIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxyZWN0IHg9IjE2MCIgeT0iOTciIHdpZHRoPSI1IiBoZWlnaHQ9IjUiIHJ4PSIuNyIgZmlsbD0iI0Y1RjVGNCIvPjxnIGZpbGw9IiM4QzhDOTIiPjxjaXJjbGUgY3g9IjEwNiIgY3k9IjE0OSIgcj0iMS42Ii8+PGNpcmNsZSBjeD0iMTEzIiBjeT0iMTQ5IiByPSIxLjYiLz48Y2lyY2xlIGN4PSIxMjAiIGN5PSIxNDkiIHI9IjEuNiIvPjxjaXJjbGUgY3g9IjEyNyIgY3k9IjE0OSIgcj0iMS42Ii8+PGNpcmNsZSBjeD0iMTM0IiBjeT0iMTQ5IiByPSIxLjYiLz48Y2lyY2xlIGN4PSIxNDEiIGN5PSIxNDkiIHI9IjEuNiIvPjxjaXJjbGUgY3g9IjE0OCIgY3k9IjE0OSIgcj0iMS42Ii8+PC9nPjxyZWN0IHg9IjE5OSIgeT0iNzkiIHdpZHRoPSI1IiBoZWlnaHQ9IjIwIiByeD0iMi41IiBmaWxsPSIjNzc3OTgxIi8+PHJlY3QgeD0iMTk5IiB5PSIxMDUiIHdpZHRoPSI1IiBoZWlnaHQ9IjkiIHJ4PSIyLjUiIGZpbGw9IiNFOTM2MzYiLz48Y2lyY2xlIGN4PSIxNzYiIGN5PSIxNDYiIHI9IjIiIGZpbGw9IiM3Nzc5ODEiLz48L3N2Zz4='
 const names=[
 'Анатомия человека - анатомия головы и шеи',
 'Гистология, эмбриология, цитология - гистология полости рта',
 'Сопротивление стоматологических материалов и биомеханика зубочелюстного сегмента',
 'Латинский язык','Иностранный язык','История медицины','Безопасность жизнедеятельности','История России',
 'Биологическая химия - биохимия полости рта',
 'Нормальная физиология - физиология челюстно-лицевой области','Философия','Пропедевтика стоматологических заболеваний','Физическая культура и спорт','Прикладная химия в стоматологии','Физическая подготовка (элективные модули)','Грамматика русского языка/Научный стиль речи']
 const short=['Анатомия','Гистология','Биомеханика','Латинский язык','Иностранный язык','История медицины','Безопасность жизнедеятельности','История России','Биохимия','Физиология','Философия','Пропедевтика','Физическая культура','Прикладная химия','Физическая подготовка','Научный стиль речи']
 const vocabulary=[
 'Mandibula|Нижняя челюсть|Mandible;Maxilla|Верхняя челюсть|Maxilla;Dens|Зуб|Tooth;Lingua|Язык|Tongue;Palatum|Нёбо|Palate',
 'Cellula|Клетка|Cell;Nucleus|Ядро|Nucleus;Epithelium|Эпителий|Epithelium',
 'Vis|Сила|Force;Massa|Масса|Mass',
 'Caput|Голова|Head;Collum|Шея|Neck;Os, ossis|Кость|Bone;Os, oris|Рот|Mouth;Corpus|Тело|Body',
 'Musculus|Мышца|Muscle;Nervus|Нерв|Nerve;Gingiva|Десна|Gum',
 'Medicus|Врач|Physician;Medicina|Медицина|Medicine',
 'Periculum|Опасность|Danger;Vita|Жизнь|Life',
 'Historia|История|History;Tempus|Время|Time',
 'Saliva|Слюна|Saliva;Aqua|Вода|Water;Calcium|Кальций|Calcium',
 'Masticatio|Жевание|Mastication;Deglutitio|Глотание|Swallowing',
 'Ratio|Разум|Reason;Veritas|Истина|Truth',
 'Caries|Кариес|Dental caries;Radix dentis|Корень зуба|Root of tooth',
 'Motus|Движение|Movement;Pulsus|Пульс|Pulse',
 'Argentum|Серебро|Silver;Aurum|Золото|Gold;Ferrum|Железо|Iron',
 'Respiratio|Дыхание|Breathing;Exercitatio|Упражнение|Exercise',
 'Abstractum|Абстрактное понятие|Abstract concept;Terminologia|Терминология|Terminology']
 const tabs=['Обзор','Дисциплины','Экзамены','Студия','Словарь','Тренировка','Успеваемость']
 const memory='astrid.v1.memory',planner='astrid.v1.organizer'
 const read=k=>{const a=JSON.parse(localStorage.getItem(k)||'[]');if(!Array.isArray(a))throw Error();return a}
 const date=()=>new Date().toLocaleDateString('sv-SE')
 const d=(className,...children)=>h('div',{className},...children),cap=t=>h('small',null,t),title=t=>h('h2',null,t),big=t=>h('strong',null,t)
 const b=(label,fn,cls='',props={})=>h('button',{type:'button',onClick:fn,className:cls,...props},label)
 const num=n=>String(n).padStart(2,'0'),arr=(n,f)=>Array.from({length:n},(_,i)=>f(i))
 const syllabus=[["Морфология","Атлас головы и шеи","Anatomia",["Кости черепа","Составь карту костей лицевого отдела. Подпиши ориентиры на двух проекциях и сравни их.","Как найти один и тот же ориентир на разных проекциях?"],["Нижняя челюсть","Нарисуй тело и ветвь челюсти. Вынеси отверстия и отростки на отдельный слой.","Какие признаки помогут определить сторону?"],["Жевательные мышцы","Собери таблицу мышц с местами начала, прикрепления и функцией.","Как направление волокон связано с движением?"],["Тройничный нерв","Проведи на схеме три ветви от узла до областей иннервации по атласу.","Какие ориентиры помогают различить ветви?"]],["Микроскопия","Атлас микропрепаратов","Histologia",["Клетка и органеллы","Сравни две микрофотографии. Подпиши масштаб, окраску и видимые структуры.","Что можно установить только при большем увеличении?"],["Эпителий полости рта","Сопоставь два препарата слизистой. Выдели слои и признаки ороговения.","По каким признакам различаются эти препараты?"],["Развитие зуба","Разложи изображения стадий развития по порядку и обозначь зачатки тканей.","Что изменяется от одной стадии к следующей?"],["Дентин и пульпа","Зарисуй границу тканей и отметь различимые структуры на препарате.","Где проходит граница и чем она выделяется?"]],["Механика","Лаборатория нагрузок","Mechanica",["Силы и моменты","Построй схему нагружения. Укажи точку опоры, плечо и направление силы.","Как изменится момент при удвоении плеча?"],["Напряжение и деформация","Разметь оси и характерные участки экспериментальной кривой.","Какие величины сравнивают при одинаковой нагрузке?"],["Изгиб и кручение","Сопоставь схемы двух испытаний и запиши условия закрепления образцов.","Почему схема закрепления важна для сравнения?"],["Зубочелюстной сегмент","Построй упрощённую модель передачи нагрузки. Подпиши допущения.","Что изменит смещение точки приложения силы?"]],["Язык медицины","Мастерская терминов","Lingua Latina",["Чтение и ударение","Выпиши десять терминов из атласа, раздели их на слоги и проверь ударение.","На что указывает долгота предпоследнего слога?"],["Словарная форма","Отметь у каждого существительного род и окончание родительного падежа.","Как определить основу существительного?"],["Согласование","Составь пары из существительных и прилагательных. Подчеркни окончания.","Какие признаки должны совпадать?"],["Анатомический термин","Разбери многословное название на главное слово и зависимые формы.","Что меняется при переходе во множественное число?"]],["Коммуникация","Языковая практика","Language",["Профессиональная лексика","Найди в учебном тексте пять терминов и запиши их вместе с контекстом.","Что теряется при дословном переводе?"],["Диалог","Подготовь короткий разговор студента с преподавателем о задании.","Как вежливо уточнить незнакомое слово?"],["Чтение статьи","Выдели в аннотации цель, метод и результат. Напиши краткий пересказ.","Какие слова обозначают вывод автора?"],["Устное выступление","Подготовь минутное объяснение схемы и две реплики для обсуждения.","Как переформулировать главную мысль проще?"]],["Гуманитарный цикл","Хронология медицины","Historia",["Медицина древности","Сравни описания одной практики в двух исторических источниках.","Как происхождение текста влияет на его ценность?"],["Медицинские школы","Отметь на карте центры обучения и маршруты распространения знаний.","Как передавались знания между школами?"],["Экспериментальная медицина","Составь хронологию одного открытия по первичным публикациям.","Что в источнике является наблюдением, а что выводом?"],["История стоматологии","Проследи изменение одного инструмента по музейным описаниям.","Как менялись материалы и назначение инструмента?"]],["Безопасность","Карта рисков","Securitas",["Факторы среды","Раздели факторы учебной среды на группы и укажи источники сведений.","Чем опасность отличается от риска?"],["Оценка риска","Разбери учебный пример и составь матрицу вероятности и последствий.","Какие исходные данные требуют проверки?"],["Организация рабочего места","Сопоставь план аудитории с требованиями учебного пособия.","Какие факторы учтены в планировке?"],["Документы и ответственность","Собери перечень локальных инструкций с датами и областью действия.","Как проверить актуальность документа?"]],["Гуманитарный цикл","Историческая карта","Russia",["Русь и княжества","Составь карту центров и сравни два летописных свидетельства.","Где расходятся описания одного события?"],["Формирование государства","Собери хронологию изменений управления и территории.","Какие причины реформ выделяют авторы?"],["Имперский период","Сравни две реформы по предпосылкам, участникам и последствиям.","Что изменилось для разных социальных групп?"],["Россия в XX–XXI веках","Сопоставь статистику, документ и личное свидетельство об одном периоде.","Какие выводы подтверждают все три источника?"]],["Биохимия","Карта обмена веществ","Biochemia",["Белки и ферменты","Составь схему реакции с субстратом, ферментом и продуктом.","Какие параметры влияют на скорость реакции?"],["Углеводный обмен","Разметь основные этапы пути на схеме из учебника.","Где изменяется энергетический баланс?"],["Состав слюны","Раздели компоненты по группам и свяжи каждую с функцией.","Чем отличаются функции белков и ионов?"],["Минеральный обмен","Построй схему равновесий с участием кальция и фосфатов по лекции.","Как изменение среды отражается на равновесии?"]],["Физиология","Функциональные системы","Physiologia",["Возбудимые ткани","Разметь этапы изменения мембранного потенциала на графике.","Что показывает каждая ось?"],["Рефлекторная регуляция","Изобрази звенья рефлекторной дуги на одном примере.","Где проходит чувствительное звено?"],["Жевание и глотание","Составь последовательность фаз и отметь участвующие структуры.","Как согласована работа мышц на разных этапах?"],["Слюноотделение","Сопоставь стимулы и наблюдаемые ответы по учебной таблице.","Какие переменные нужно учитывать при сравнении?"]],["Гуманитарный цикл","Карта аргументов","Philosophia",["Бытие и сознание","Сопоставь два определения сознания и выпиши исходные предпосылки.","В чём главное расхождение позиций?"],["Теория познания","Раздели тезисы автора на наблюдения, гипотезы и обоснования.","Как отличить знание от предположения?"],["Логика аргумента","Построй цепочку из тезиса, посылок и вывода. Предложи контрпример.","Следует ли вывод из посылок?"],["Этика и ответственность","Опиши учебную дилемму с позиций двух этических подходов.","Как меняется решение при смене критерия?"]],["Клинические основы","Учебный кабинет","Propedeutica",["Оснащение кабинета","Собери иллюстрированный перечень оборудования по пособию кафедры.","Как сгруппировать инструменты по назначению?"],["Зубная формула","На учебной схеме отметь квадранты и сопоставь обозначения зубов.","Как прочитать двузначный номер?"],["Морфология зубов","Сравни рисунки коронок и выдели характерные признаки каждой группы.","Какие признаки помогают отличить зубы?"],["Учебная документация","Разбери обезличенный образец карты. Отдели описание наблюдений от выводов.","Какие поля требуют ссылки на источник?"]],["Спорт","Дневник активности","Sport",["Основы движения","Разбери видеозапись одного движения на фазы и зарисуй их.","Какие ориентиры помогают сравнить две попытки?"],["Физические качества","Составь таблицу качеств и способов их оценки по программе курса.","Почему показатели разных тестов нельзя смешивать?"],["Правила соревнований","Подготовь краткий конспект правил одного вида спорта.","Как определяют результат при равенстве очков?"],["Самонаблюдение","Составь шаблон дневника с датой, длительностью и ощущениями.","Какие записи позволят сравнить занятия?"]],["Материаловедение","Химия материалов","Chemia",["Растворы","Сопоставь способы выражения концентрации и подпиши единицы величин.","Что необходимо для пересчёта между единицами?"],["Кислотность и буферы","Построй график по учебным данным и отметь буферную область.","Как прочитать изменение pH на графике?"],["Полимеры","Сравни структуры мономера и повторяющегося звена на схеме.","Какие признаки отличают линейную цепь от сетчатой?"],["Стоматологические материалы","Собери таблицу состава и свойств материалов из методички.","Какие свойства можно объяснить строением?"]],["Элективный модуль","Практикум движения","Training",["Выбор модуля","Сопоставь требования доступных модулей с расписанием семестра.","Какие результаты нужно представить для зачёта?"],["Техника","Сравни две записи выполнения одного элемента по критериям преподавателя.","Какой этап требует разбора с преподавателем?"],["Журнал занятий","Создай таблицу дат, заданий и комментариев к занятиям.","Какие записи отражают изменение техники?"],["Контрольные нормативы","Сопоставь результаты с критериями своего модуля и отметь условия теста.","Можно ли сравнить результаты при разных условиях?"]],["Академическое письмо","Редактор научной речи","Lingua",["Грамматика термина","Разбери падежи и согласование в пяти предложениях из учебника.","Где нарушена связь слов в предложении?"],["Научный стиль","Перепиши разговорный абзац с точными терминами и нейтральной лексикой.","Какие слова выражали субъективное мнение?"],["Аннотация","Сожми статью до цели, метода, результата и вывода.","Что обязательно сохранить при сокращении?"],["Цитирование","Сравни цитату и пересказ. Укажи автора, издание и страницу.","Где проходит граница между выводом автора и твоим?"]]]
 function art(i){
  const paths=["M31 83Q19 68 18 42Q12 8 41 16L50 20Q89 4 82 43Q78 69 66 84Q60 91 57 71Q51 38 43 70Q39 97 31 83ZM31 31Q43 38 50 31T69 31 M24 43Q49 50 76 43 M34 74Q23 38 38 42T60 42Q74 37 63 74","M17 46C9 15 44 14 55 21C79 10 92 42 79 53C91 83 48 90 40 77C12 82 13 54 17 46ZM30 50C26 24 72 24 68 53C64 78 28 70 30 50ZM41 46a9 8 0 1 0 18 0a9 8 0 1 0-18 0M22 35l5 3m46-6-4 3M41 24v4m10 46 2 4M20 60l5-3m50 3 4 2","M12 73H88M16 68L45 28L82 68ZM45 28V68M16 68L63 47M82 68L31 48M45 8V24M40 19L45 24L50 19M13 82H85M13 79V85M85 79V85","M13 24Q30 18 50 28Q69 18 87 24V73Q65 67 50 79Q31 67 13 73ZM50 28V79M20 63L31 36L42 63M24 54H38M59 37H79M59 44H76M59 51H79M59 58H71","M16 44A34 34 0 1 1 84 44A34 34 0 0 1 16 44ZM50 10C25 28 25 61 50 78C75 61 75 28 50 10ZM17 44H83M22 25Q50 36 78 25M22 63Q50 52 78 63M50 10V78M30 87H70","M49 13V87M43 14Q49 6 55 14L49 20ZM67 25C47 17 26 27 38 39C45 47 67 44 64 54C61 63 30 62 43 73L56 80M67 25Q74 26 70 31L62 30ZM29 84H71","M50 11L82 23V45Q81 72 50 88Q19 72 18 45V23ZM50 18L75 28V47Q72 68 50 80Q28 68 25 47V28ZM35 49L45 59L66 36","M12 76H88M18 76V39H34V76M66 76V39H82V76M15 39L26 17L37 39ZM63 39L74 17L85 39ZM34 59H66M41 76V68Q50 57 59 68V76M42 54V35H58V54M42 35Q38 27 50 18Q62 27 58 35M50 18V10M46 13H54M11 83H89","M16 40L42 25L68 38L68 68L42 83L16 68ZM68 38L87 29M42 25V8M68 68L87 81M42 83V93M22 43L42 32M62 42V64M22 65L41 76M16 40L9 35M16 68L8 73","M9 49H24L31 38L39 66L48 16L57 83L66 44L73 56L79 49H91M17 32Q28 12 43 24M57 24Q73 12 83 32M26 64L43 81M74 64L61 81","M14 52A25 25 0 1 1 64 52A25 25 0 0 1 14 52ZM36 52A25 25 0 1 1 86 52A25 25 0 0 1 36 52ZM50 14V89M22 52H78M43 40L57 54M38 47L59 68M40 60L50 70","M25 19A19 19 0 1 1 52 46A19 19 0 0 1 25 19ZM29 23A13 13 0 1 1 47 41A13 13 0 0 1 29 23ZM52 46L60 54M55 59L65 49L87 71L77 81ZM32 31L38 25M35 37L43 29M18 64V77H46M26 60V69H38","M57 17a7 7 0 1 0 14 0a7 7 0 1 0-14 0M30 31L49 26L64 41L82 33M54 31L40 53L64 60L73 82M40 53L29 69H10M21 37H36M13 46H28M30 84H83","M37 15H63M42 15V40L19 75Q16 84 25 84H75Q84 84 81 75L58 40V15M32 57Q41 52 50 57T69 57M43 69a4 4 0 1 0 8 0a4 4 0 1 0-8 0M58 62v4M39 76h-5M60 75h7M47 29h5M47 36h5","M20 57A30 30 0 1 1 80 57A30 30 0 0 1 20 57ZM26 57A24 24 0 1 1 74 57A24 24 0 0 1 26 57ZM50 57L64 42M50 27V16M43 13H57V18H43ZM70 34L77 27M73 23L81 31M50 36V40M50 74V78M29 57H33M67 57H71","M22 15H66L78 27V85H22ZM66 15V28H78M31 31H56M31 41H66M31 51H52M31 61H45M31 72H43M49 74L51 64L78 37L86 45L59 72ZM51 64L59 72M73 42L81 50"]
  return h('svg',{viewBox:'0 0 100 100',className:'science',fill:'none',stroke:'currentColor',strokeWidth:1.15,'aria-hidden':true},
   h('circle',{cx:50,cy:50,r:48,strokeDasharray:'1 4'}),h('circle',{cx:50,cy:50,r:43,opacity:.23}),
   h('path',{d:paths[i],strokeWidth:1.75,strokeLinejoin:'round',strokeLinecap:'round'}))
 }
 function apply(ctx){
  function Page(){
   const state=React.useState
   const [chapter,setChapter]=state({}),[termQuery,setTermQuery]=state(null),[lookupResult,setLookup]=state(null),requestId=React.useRef(0)
   const [tab,T]=state(0),[sub,S]=state(0),[q,Q]=state(''),[msg,M]=state(''),[form,E]=state(null),[rev,refresh]=state(0)
   const [index,I]=state(0),[answer,A]=state(''),[reveal,V]=state(false),[oral,O]=state(false),[mode,L]=state('LAT'),[complete,C]=state(false),[deck,B]=state(null)
   const [docId,D]=state(''),[note,N]=state(''),[file,F]=state(null),[page,P]=state(1),[term,H]=state(0),[scope,G]=state('Все')
   const dialog=React.useRef(null),root=React.useRef(null)
   React.useEffect(()=>{if(form)dialog.current?.showModal();else dialog.current?.close()},[!!form])
   React.useEffect(()=>()=>{if(file)URL.revokeObjectURL(file.url)},[file])
   React.useEffect(()=>{const reload=()=>refresh(n=>n+1);window.addEventListener('focus',reload);window.addEventListener('astrid:data',reload);window.addEventListener('astrid:database',reload);return()=>{window.removeEventListener('focus',reload);window.removeEventListener('astrid:data',reload);window.removeEventListener('astrid:database',reload)}},[])
   let rows=[],old=[],jobs=[],bad=false
   try{rows=read(memory).filter(x=>!x.pending&&!x.rejected);old=read('astrid.v1.study');jobs=read(planner)}catch{bad=true}
   function write(k,fn){
    try{if(bad)throw Error();localStorage.setItem(k,JSON.stringify(fn(read(k))));refresh(rev+1);window.dispatchEvent(new Event('astrid:data'));return true}catch{M('Не удалось сохранить. Проверьте локальное хранилище.');return false}
   }
   const course=i=>'study-'+(i+1),mine=(r,i=sub)=>r.course===course(i)
   const progress=i=>rows.find(r=>mine(r,i)&&r.academic==='progress')||{}
   const tests=i=>progress(i).tests||[]
   const cards=i=>rows.filter(r=>mine(r,i)&&['term','question'].includes(r.academic))
   const status=(i,k)=>tests(i).findLast(t=>t.card===k)
   const score=i=>Math.round(100*cards(i).filter(c=>status(i,c.id)?.ok).length/(cards(i).length||1))
   const items=cards(sub),words=items.filter(c=>c.academic!=='question'),all=names.flatMap((_,i)=>tests(i)),records=rows.filter(r=>!r.academic||r.academic==='material')
   const materials=records.concat(old).filter(r=>mine(r))
   const chosen=records.concat(old).find(r=>r.id===docId)||materials[0]
   const grades=i=>progress(i).grades||[]
   function track(i,patch){
    return write(memory,a=>{
     const prior=a.find(r=>mine(r,i)&&r.academic==='progress')
     const r={...prior,id:prior?.id||crypto.randomUUID(),academic:'progress',type:'Заметка',date:date(),course:course(i),collection:short[i],text:'Учебный журнал · '+names[i]+' #StudyOS',...patch(prior||{})}
     return [r,...a.filter(x=>x.id!==r.id)]
    })
   }
   React.useEffect(()=>{const receive=()=>{const x=window.astridLibraryOpen;if(x?.section!=="study")return;delete window.astridLibraryOpen;const i=Number(String(x.course).split('-')[1])-1;const a=x.academic;go(a==='term'?4:a==='progress'?6:a==='question'?2:3,i>=0&&i<names.length?i:0);D(x.id);F(null);P(1);if(a==='term')H(cards(i).filter(r=>r.academic==='term').findIndex(r=>r.id===x.id));if(a==='question'){const q=rows.find(r=>r.id===x.id);if(q){T(5);B([q])}}};receive();window.addEventListener("astrid:openItem",receive);return()=>window.removeEventListener("astrid:openItem",receive)},[])
   function go(t,i=sub){setTermQuery(null);setLookup(null);requestId.current++;
    if(i!==sub){D('');F(null);P(1);N('')}
    T(t);S(i);M('');Q('');G('Все');H(0);C(false);B(null);I(0);V(false);A('');root.current.scrollTop=0
   }
   function train(set=items,spoken=false){if(!set[0]){M('Добавьте термин или вопрос для тренировки.');return}go(5);B(set);O(spoken)}
   const open=kind=>E({kind,text:'',type:'Конспект',date:date(),source:'',la:'',ru:'',en:'',context:'',grade:'5'})
   function saveForm(e){
    e.preventDefault()
    const {kind,text,la,ru,en,context,source}=form
    const base={id:crypto.randomUUID(),course:course(sub),date:form.date,collection:short[sub],text:text.trim(),source}
    let ok
    if(kind==='Оценка')ok=track(sub,r=>({grades:[...r.grades||[],Number(form.grade)]}))
    else if(kind==='Задача')ok=write(planner,a=>[{...base,kind:2,project:short[sub],done:false},...a])
    else{
     const r=kind==='Вопрос'?{...base,type:'Заметка',academic:'question',text:[la,ru,context].join(' · '),la,ru,en:'Экзаменационный вопрос',context}:kind==='Термин'?{...base,type:'Заметка',academic:'term',text:[la,ru,en,context].join(' · '),la,ru,en,context}:{...base,academic:'material',type:form.type}
     ok=write(memory,a=>[r,...a]);if(ok&&kind==='Материал'){D(r.id);F(null);P(1)}
    }
    if(ok){E(null);go(kind==='Вопрос'?2:kind==='Термин'?4:kind==='Оценка'?6:kind==='Задача'?1:3);M(kind==='Задача'?'Добавлено в Органайзер':'Сохранено в Memory OS')}
   }
   function modal(){
    const field=(k,placeholder,type='text',required=true)=>h('input',{value:form[k],type,required,placeholder,'aria-label':placeholder,onChange:e=>E({...form,[k]:e.target.value})})
    const dropdown=(k,values)=>h('select',{value:form[k],onChange:e=>E({...form,[k]:e.target.value})},...values.map(v=>h('option',{key:v},v)))
    return h('dialog',{ref:dialog,onCancel:()=>E(null)},form&&h('form',{onSubmit:saveForm,className:'col'},cap(names[sub]),title(form.kind),
     form.kind==='Вопрос'?d('col',field('la','Вопрос'),field('ru','Эталонный ответ'),field('context','Пояснение'),field('source','Источник')):form.kind==='Термин'?d('col',field('la','Латинский термин'),field('ru','Русский эквивалент'),field('en','Английский эквивалент'),field('context','Пример употребления','text',false),field('source','Источник')):
     form.kind==='Оценка'?dropdown('grade',['5','4','3','2']):d('col',form.kind==='Материал'&&dropdown('type',['Конспект','Документ','Заметка','Ссылка']),h('textarea',{placeholder:'Текст',required:true,value:form.text,onChange:e=>E({...form,text:e.target.value})}),form.kind==='Материал'&&field('source','Источник','text',false),field('date','Дата','date')),
     d('row',b('Отмена',()=>E(null)),h('button',{type:'submit',className:'white'},'Сохранить'))))
   }
   const panel=(name,...a)=>d('card',cap(name),...a)
   const meter=i=>d('meter',h('i',{style:{width:score(i)+'%'}}))
   const ring=i=>d('ring',h('svg',{viewBox:'0 0 120 120'},arr(60,j=>h('path',{key:j,d:'M60 4v12',stroke:j<Math.round(score(i)*.6)?'currentColor':'#626269',strokeWidth:3.5,transform:'rotate('+j*6+' 60 60)'}))),big(score(i)+'%'))
   function menu(){return h('select',{'aria-label':'Дисциплина',value:sub,onChange:e=>go(tab,+e.target.value)},names.map((s,i)=>h('option',{key:s,value:i},num(i+1)+' · '+short[i])))}
   const lookup=(r)=>!q||r.toLowerCase().includes(q.toLowerCase())
   const workspaceKey='astrid.v1.workspace'
   let available=[],workspaceRows=[]
   try{workspaceRows=read(workspaceKey);available=workspaceRows.filter(x=>x.tool===3&&x.mediaKey&&!materials.some(y=>y.mediaKey===x.mediaKey))}catch{}
   React.useEffect(()=>{
    let active=true
    if(tab===3&&chosen?.mediaKey&&window.astridFilesV10){
     window.astridFilesV10.media(chosen.mediaKey).then(url=>{
      if(!active)return URL.revokeObjectURL(url)
      F({name:chosen.text.split('\n')[0],url})
     }).catch(()=>{if(active)M('Не удалось получить PDF из общей базы.')})
    }else F(null)
    return()=>{active=false}
   },[tab,chosen?.id,chosen?.mediaKey])
   async function importLesson(file,existing){
    try{
     if(!window.astridFilesV10)throw Error('Для вложений откройте приложение ASTRID')
     M('Сохраняю PDF…')
     const mediaKey=existing?.mediaKey||await window.astridFilesV10.putMedia(file)
     const now=date(),subject=course(sub),name=existing?.name||file.name
     const item=read(memory).find(v=>v.course===subject&&v.mediaKey===mediaKey&&!v.rejected&&!v.pending)
     if(item){D(item.id);P(1);M('Материал уже есть в дисциплине');return}
     const ws=read(workspaceKey),source=existing||ws.find(v=>v.tool===3&&v.mediaKey===mediaKey)
     const doc=source||{id:crypto.randomUUID(),date:now,name,mediaKey,text:'',project:short[sub],course:subject,tool:3,page:1,updated:Date.now()}
     const r={id:crypto.randomUUID(),date:now,mediaKey,text:name,course:subject,type:'Документ',academic:'material',collection:short[sub],source:doc.id}
     if(!source)localStorage.setItem(workspaceKey,JSON.stringify([doc,...ws]))
     if(write(memory,a=>[r,...a])){D(r.id);P(1);M('Материал доступен в Учёбе, Memory OS и Workspace')}
    }catch(e){M(e.message)}
   }

   const removeRecord=r=>{if(confirm('Удалить запись из Учёбы и библиотеки?')&&write(old.some(t=>t.id===r.id)?'astrid.v1.study':memory,a=>a.filter(t=>t.id!==r.id))){D('');H(0);F(null);M('Запись удалена')}}
   const link=r=>d('row',b(d('between',r.text.slice(0,70),cap(r.type||'Материал')),()=>{go(3);D(r.id);F(null);P(1)},'line'),b('Удалить',()=>removeRecord(r)))
   const entry=(n,i)=>b(h(React.Fragment,null,cap('№ '+num(i+1)),art(i),h('span',{className:'courseType'},syllabus[i][2]),title(short[i]),cap(tests(i).length+' ответов · '+score(i)+'%')),()=>go(1,i),'subject'+(i===sub?' white':''),{title:n,key:n})
   function home(){
    const week=arr(7,i=>{const dt=new Date();dt.setDate(dt.getDate()-6+i);const stamp=dt.toLocaleDateString('sv-SE');return all.filter(t=>t.date===stamp).length})
    return d('col',d('three',d('card white profile',cap('Учебный план'),title('Стоматология'),cap('Текущий учебный план'),big('16'),cap('Дисциплин'),art(0)),
     panel('Готовность к экзамену',title('Готовность · '+short[sub]),d('duo',ring(sub),d('col',...[sub,(sub+1)%16,(sub+2)%16].map(i=>d('',cap(short[i]),meter(i)))))),
     panel('Активность',big(week.reduce((a,v)=>a+v,0)),cap('Ответов за 7 дней'),d('bars',...week.map((v,i)=>h('i',{key:i,title:v+' ответов',style:{height:6+90*v/Math.max(1,...week)+'%'}}))))),
     d('split',panel('Дисциплины семестра',d('between',title('Твои дисциплины'),cap('16 дисциплин') ),d('subjects',...names.map((n,i)=>lookup(n+' '+short[i]+' '+syllabus[i].flat().join(' '))?entry(n,i):null))),
     d('col',panel('Продолжить',title(short[sub]),cap(names[sub]),meter(sub),b('Открыть дисциплину',()=>go(1),'white')),
     panel('Помощник',d('row',h('img',{src:pixel,alt:'Pixel Mini'}),title('Закрепим знания?')),cap(items.length+' карточек · '+short[sub]),b('Начать тренировку',()=>train(),'white')),
     old.length>0&&panel('Прежние учебные материалы',old.map(link)),q&&panel('Из памяти',records.filter(r=>lookup(r.text)).map(link)))))
   }

   function subject(){
    const a=jobs.filter(r=>mine(r)&&!r.done)
    const [area,edition,latin,...chapters]=syllabus[sub],idx=chapter[sub]||0,[topic,task,question]=chapters[idx]
    const openTask=(kind,text)=>E({kind,text,type:'Конспект',date:date(),source:'',la:'',ru:'',en:'',context:'',grade:'5'})
    const sourceFile=r=>{
     window.astridLibraryOpen={section:'workspace',id:r.id}
     const button=document.querySelector('.an-nav button[aria-label="Workspace"]')
     if(button)button.click();else ctx.get('layout')?.selectPanel('astrid-workspace')
     window.dispatchEvent(new Event('astrid:openItem'))
    }
    const current=lookupResult?.sub===sub&&lookupResult?.topic===topic?lookupResult:null
    async function findEvidence(){
     const query=(termQuery??topic).trim()
     if(!query)return
     const token=++requestId.current
     setLookup({sub,topic,busy:true})
     try{
      if(location.protocol!=='dsh-app:'&&!['localhost','127.0.0.1','[::1]'].includes(location.hostname))throw Error()
      const response=await fetch('/api/astrid-local/v1',{method:'POST',headers:{'Content-Type':'application/json','X-Astrid-Local':location.protocol==='dsh-app:'?'desktop-v1':'1'},body:JSON.stringify({op:'retrieve',course:course(sub),query}),redirect:'error',signal:AbortSignal.timeout(9000)})
      const data=await response.json()
      if(!response.ok||!data.ok||!Array.isArray(data.value))throw Error()
      if(token===requestId.current)setLookup({sub,topic,hits:data.value})
     }catch{if(token===requestId.current)setLookup({sub,topic,error:true})}
    }
    const linked=workspaceRows.filter(r=>mine(r))
    const units=materials.filter(v=>!v.mediaKey||!linked.some(x=>x.mediaKey===v.mediaKey))
    return d('col',
     d('card white courseHero',d('col',cap('STUDY  /  '+num(sub+1)+'   •   '+area),title(names[sub]),d('courseEdition',h('em',null,latin),edition)),art(sub),
      d('courseCount',...[[units.length+linked.length,'Материалы'],[words.length,'Термины'],[a.length,'Открытые задачи']].map(([n,k])=>d('between',cap(k),h('strong',null,num(n)))))),
     d('courseGrid',
      d('col',d('card curriculum',d('between',cap('01   /   ПЛАН ЗАНЯТИЙ'),cap('Тема '+num(idx+1)+' / 04')),
       d('courseTopics',...chapters.map(([name],i)=>b(h(React.Fragment,null,cap(num(i+1)),h('span',null,name)),()=>{setChapter({...chapter,[sub]:i});setLookup(null);setTermQuery(null);requestId.current++},i===idx?'white':'',{key:name,'aria-pressed':i===idx}))),
       d('courseBrief',title(topic),h('p',null,task),d('checkQuestion',cap('ДЛЯ САМОПРОВЕРКИ'),h('p',null,question))),
       d('row',b('＋ Конспект',()=>openTask('Материал',topic+'\n\n'),'white'),b('В Органайзер',()=>openTask('Задача',topic+' · '+task)),b('Создать карточку',()=>{openTask('Вопрос','');E(x=>({...x,la:question}))}))),
       d('card courseEvidence',cap('02   /   ПОИСК ПО ИСТОЧНИКАМ'),title('В материалах дисциплины'),
        h('form',{onSubmit:e=>{e.preventDefault();findEvidence()},className:'courseFind'},h('input',{'aria-label':'Поиск по дисциплине',type:'search',value:termQuery??topic,onChange:e=>{requestId.current++;setTermQuery(e.target.value);setLookup(null)}}),h('button',{className:'white',type:'submit',disabled:current?.busy||!(termQuery??topic).trim()},current?.busy?'Ищу…':'Найти')),
        h('div',{role:'status'},current?.error?'База недоступна. Повторите поиск после подключения.':current?.hits?.length===0?'В материалах этой дисциплины совпадений нет.':current?.hits?.length?'Фрагментов найдено · '+current.hits.length:''),
        ...(current?.hits||[]).map((hit,j)=>h('details',{key:j},h('summary',null,hit.title+' · '+hit.location),cap([hit.project,...hit.path||[]].filter(Boolean).join(' / ')),h('p',null,hit.excerpt),hit.space==='workspace'?b('Открыть в Workspace',()=>sourceFile(hit)):['study','memory'].includes(hit.space)&&records.concat(old).some(x=>x.id===hit.id)?b('Открыть в студии',()=>{go(3);D(hit.id);P(1);F(null)}):null)))),
      d('col',
       panel('03   /   МАТЕРИАЛЫ',d('between',title('Библиотека'),b('＋ Материал',()=>open('Материал'))),
        ...linked.map(r=>b(d('between',r.name,cap(r.project||'Workspace')),()=>sourceFile(r),'line',{key:r.id})),...units.map(link),
        !linked.length&&!units.length&&cap('Добавьте конспект или привяжите документ Workspace к дисциплине.'),b('Открыть студию',()=>go(3))),
       d('card coursePractice',cap('04   /   ПОДГОТОВКА'),d('between',d('col',title('Самопроверка'),cap(items.length+' карточек · '+tests(sub).length+' ответов')),ring(sub)),
        d('row',b('＋ Термин',()=>open('Термин')),b('Экзамены',()=>go(2))),items.length>0&&b('Начать тренировку',()=>train(),'white')),
       panel('05   /   ОРГАНАЙЗЕР',d('between',title('Задачи'),b('＋ Задача',()=>open('Задача'))),...a.map(r=>d('line',r.text,cap(r.date))),!a.length&&cap('Открытых задач нет.')))))
   }


   function exams(){
    const weak=items.filter(c=>status(sub,c.id)?.ok===false)
    return d('col',d('exam',d('card white',cap('Подготовка'),ring(sub),cap('Освоено по результатам самопроверки')),
     panel('Вопросы',d('between',title('Карта экзаменационных вопросов'),b('＋ Вопрос',()=>open('Вопрос'))),d('matrix',...items.map((c,i)=>b(num(i+1),()=>train([c]),status(sub,c.id)?.ok?'white':status(sub,c.id)?'miss':'',{title:c.la}))),cap('Добавляй вопросы из своей программы.'),cap('Белые — знаю · контур — повторить · тёмные — без ответа'),title(short[sub]),cap(tests(sub).length+' ответов · '+items.length+' учебных единиц'))),
     d('duo',panel('Ошибки',title('Требуют внимания'),weak.length?weak.map(c=>b(c.la+' ↗',()=>train([c]),'line')):cap('Ошибок пока нет. Пройди проверку.')),
     panel('Форматы',title('Выбери формат подготовки'),d('duo',b('Устный ответ',()=>train(items,true)),b('Случайный билет',()=>train([items[Math.floor(Math.random()*items.length)]])),b('Письменный ответ',()=>train()),b('Повторить ошибки',()=>train(weak),'',{disabled:!weak.length})))))
   }
   function studio(){
    const label=file?file.name+' · стр. '+page:chosen?.text.slice(0,55)||short[sub]
    function saveNote(){
     const r={id:crypto.randomUUID(),date:date(),type:'Конспект',text:note.trim(),course:course(sub),academic:'material',collection:short[sub],source:label,parent:chosen?.id||null}
     if(r.text&&write(memory,a=>[r,...a])){N('');M('Конспект сохранён в Memory OS')}
    }
    async function ask(){
     const prompt='Помоги разобраться в теме «'+names[sub]+'». Источник: '+label+'. '+(file?'Найди фрагменты PDF через astrid_search с passages=true и course='+course(sub)+'. Проверь источник и страницу.':chosen?.text||'')+'\nМой конспект: '+note+'\nЗадай три вопроса для самопроверки.'
     const workspace=ctx.get('uiWorkspace');if(!workspace?.startSession){M('Создание нового чата недоступно.');return}
     try{await workspace.startSession(undefined,{prompt,whenDraftExists:'append'})}catch{M('Не удалось открыть чат. Черновик не отправлен.')}
    }
    return d('desk',panel('Материалы',title('Материалы'),h('label',{className:'upload'},'Открыть PDF',h('input',{type:'file',accept:'application/pdf',onChange:e=>{const f=e.target.files[0];e.target.value='';if(f)void importLesson(f)}})),cap('PDF сохраняется в ASTRID · до 128 МБ'),...available.map(r=>b('＋ '+r.name,()=>importLesson(null,r),'line')),...[...new Set([...materials,...records,...old])].filter(r=>lookup(r.text)).map(link)),
     d('card white reader',cap('Чтение'),title(label),file?d('col',d('row',b('−',()=>P(Math.max(1,page-1))),h('input',{type:'number',min:1,value:page,'aria-label':'Страница',onChange:e=>P(Math.max(1,Math.floor(+e.target.value)||1))}),b('＋',()=>P(page+1))),h('iframe',{title:'Учебник',key:page,src:file.url+'#page='+page})):chosen?d('col',h('p',null,chosen.text),cap(chosen.source||chosen.date)):d('col',art(sub),title('Учебные материалы'),cap('Выберите материал или откройте PDF'))),
     d('col',panel('Конспект',title('Конспект'),h('textarea',{placeholder:'Ключевые мысли…',value:note,onChange:e=>N(e.target.value)}),b('Сохранить в память',saveNote,'white',{disabled:!note.trim()}),...materials.filter(r=>file?r.parent===chosen?.id||r.source===label:r.parent&&r.parent===chosen?.id).map(link)),panel('Помощник',cap('В чат перейдут текст и конспект. Для PDF агент может найти текст в общей базе.'),b('Подготовить вопрос в чате',ask))))
   }
   function lexicon(){
    const found=words.filter(c=>lookup([c.la,c.ru,c.en,c.context,c.source].join(' ')))
    const c=found.includes(words[term])?words[term]:found[0]
    return d('col',d('three',d('white card',cap('Личный словарь'),big(words.length),title('Терминов')),panel('Языки',big('Aa'),cap('LAT · RUS · ENG'),b('＋ Термин',()=>open('Термин'))),panel('Повторение',big(words.filter(t=>!status(sub,t.id)?.ok).length),cap('Для повторения'),b('Начать тренировку',()=>train(words.filter(c=>!status(sub,c.id)?.ok).length?words.filter(c=>!status(sub,c.id)?.ok):words)))),
     d('split',panel('Словарь',found.length?found.map(t=>b(d('between',h('em',null,t.la),t.ru),()=>H(words.indexOf(t)),c===t?'white line':'line')):cap('Нет совпадений')),c&&panel('Термин',h('em',null,c.la),title(c.ru),cap(c.en),h('p',null,c.context||names[sub]),cap(c.source),b('Проверить себя',()=>train([c])),b('Удалить термин',()=>removeRecord(c)))))
   }
   function recall(){
    const a=deck||items,c=a[index];if(!a.length)return panel('Самопроверка',title('Пока нет карточек'),b('＋ Термин',()=>open('Термин')),b('＋ Вопрос',()=>open('Вопрос')))
    if(complete||!c)return panel('Результат',title('Тренировка завершена'),ring(sub),cap('Общая готовность по дисциплине'),b('Повторить',()=>train(a,oral)),b('К результатам',()=>go(2),'white'))
    const question=c.academic==='question',expected=question||mode==='LAT'?c.ru:c.la
    const norm=s=>s.toLowerCase().trim().replaceAll('ё','е').replace(/[.!?]+$/,'')
    function mark(ok){
     if(track(sub,r=>({tests:[...r.tests||[],{card:c.id,date:date(),ok,oral,mode}]}))){
      if(index+1>=a.length)C(true);else I(index+1)
      A('');V(false)
     }
    }
    return d('card focus',d('between',cap('ASTRID / Самопроверка'),question?cap('ВОПРОС / ОТВЕТ'):b(mode==='LAT'?'LAT → RUS':'RUS → LAT',()=>{L(mode==='LAT'?'RUS':'LAT');V(false);A('')}),cap(num(index+1)+' / '+num(a.length))),
     d('prompt',cap(short[sub]),question?title(c.la):h('em',null,mode==='LAT'?c.la:c.ru),!reveal&&b(oral?'Ответ вслух':'Письменный ответ',()=>O(!oral)),
      !oral&&h('input',{placeholder:'Твой ответ',value:answer,disabled:reveal,onChange:e=>A(e.target.value),onKeyDown:e=>{if(e.key==='Enter')V(true)}}),
      !reveal?d('col',cap(oral?'Произнеси ответ и сверь его с карточкой. Микрофон не используется.':'Сначала попробуй вспомнить термин.'),b('Показать ответ',()=>V(true),'white')):
       d('col',title(expected),cap(c.en+' · '+c.source),c.context&&h('p',null,c.context),!oral&&answer&&title(norm(answer)===norm(expected)?'Точное совпадение':'Сравни формулировку с ответом'),cap('Оцени свой ответ. Результат попадёт в матрицу.'),d('row',b('Нужно повторить',()=>mark(false)),b(question?'Знаю ответ':'Знаю термин',()=>mark(true),'white')))))
   }
   function performance(){
    const g=names.flatMap((_,i)=>grades(i)),avg=a=>a.length?(a.reduce((s,n)=>s+n,0)/a.length).toFixed(2):'—'
    
    return d('col',d('three',d('card white',cap('Средний балл'),big(avg(g)),cap('Средний балл · ручной ввод')),panel('Учебная активность',big(all.length),cap('Ответов по всем предметам')),panel('COURSE / '+short[sub],ring(sub))),
     d('split',panel('Оценки',title('Академический журнал'),...names.map((n,i)=>b(d('between',short[i],cap(grades(i).slice(-5).join('   ')),avg(grades(i))),()=>S(i),i===sub?'line white':'line'))),
      panel('Источник оценок',title(short[sub]),cap('Портал не подключён. Оценки вводятся вручную.'),b('Добавить оценку',()=>open('Оценка'),'white'),...grades(sub).map((v,i)=>d('between','Оценка '+v,b('Удалить',()=>{if(confirm('Удалить оценку '+v+'?'))track(sub,r=>({grades:r.grades.filter((_,j)=>j!==i)}))}))),title('Последние проверки'),...tests(sub).slice(-6).reverse().map(t=>d('line',(items.find(c=>c.id===t.card)?.la||'Карточка')+' · '+(t.ok?'Знаю':'Повторить'),cap(t.date))))))
   }
   return h('section',{className:'studyOS','data-astrid-page':id,ref:root},h('style',null,css+"\n.studyOS .courseHero{display:grid;grid-template-columns:minmax(0,1.9fr) minmax(115px,.72fr) minmax(168px,.7fr);padding:clamp(18px,2.4cqw,38px);gap:20px;align-items:center}\n.studyOS .courseHero h2{font-size:clamp(24px,3cqw,40px);font-weight:680;line-height:1.04;letter-spacing:-.043em;max-width:29ch;text-wrap:balance;margin:0}\n.studyOS .courseHero svg{width:100%;max-width:158px;justify-self:center}\n.studyOS .courseEdition{display:flex;align-items:center;gap:14px;flex-wrap:wrap;font-size:13px}\n.studyOS .courseEdition em{font:italic 21px Georgia,serif;color:#49494c}\n.studyOS .courseCount .between{border-bottom:1px solid #1313152e;padding:9px 0}\n.studyOS .courseCount strong{font:500 22px/1.1 'IBM Plex Mono',Consolas,monospace}\n.studyOS .courseGrid{display:grid;grid-template-columns:minmax(0,1.65fr) minmax(305px,1fr);gap:12px;align-items:start}\n.studyOS .courseGrid .card{padding:20px;gap:14px}\n.studyOS .courseTopics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}\n.studyOS .courseTopics button{padding:13px;display:flex;gap:10px;align-items:center;border-radius:12px;text-align:left;line-height:1.25}\n.studyOS .courseTopics small{font:12px monospace}\n.studyOS .courseGrid p{line-height:1.55;font:15px/1.55 \"Segoe UI\",sans-serif;margin:7px 0 0;white-space:pre-wrap;overflow-wrap:anywhere}\n.studyOS .courseGrid .courseBrief h2{font-size:clamp(23px,2.4cqw,32px);letter-spacing:-.035em;margin:4px 0}\n.studyOS .checkQuestion{border-top:1px solid #ffffff24;margin-top:16px;padding-top:12px}\n.studyOS .courseGrid small,.studyOS .courseHero .col>small{font-size:11px;letter-spacing:.035em}\n.studyOS .courseGrid .row{flex-wrap:wrap}\n.studyOS .coursePractice .between>div:last-child{max-width:100px}\n.studyOS .courseFind{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px}\n.studyOS .courseFind input{width:100%}\n.studyOS .courseEvidence details{border-top:1px solid #ffffff25;padding:10px 0}\n.studyOS .courseEvidence summary{cursor:pointer;overflow-wrap:anywhere}\n.studyOS .courseEvidence p{margin-bottom:10px}\n.studyOS .courseEvidence [role=status]:empty{display:none}\n.studyOS .courseGrid .line{overflow-wrap:anywhere;white-space:normal}\n.studyOS .courseGrid .line .between{flex-wrap:wrap}\n.studyOS :is(button,input,summary,select):focus-visible{outline:2px solid currentColor;outline-offset:-4px}\n.studyOS button.subject{min-height:152px;padding:14px 14px 14px;display:flex;flex-direction:column;justify-content:space-between;align-items:flex-start;gap:10px}\n.studyOS button.subject svg{top:12px;right:11px;transform:none;width:62px;max-width:36%;opacity:1}\n.studyOS button.subject h2{font-size:17px;margin:12px 0 0;line-height:1.13;max-width:77%;text-wrap:balance}\n.studyOS button.subject small:first-child{max-width:65%;font-size:10px}\n.studyOS .subject .courseType{font:italic 16px Georgia,serif;opacity:.72}\n@container(max-width:930px){.studyOS .courseGrid{grid-template-columns:1fr}.studyOS .courseGrid>.col:last-child{display:grid;grid-template-columns:1fr 1fr}.studyOS .courseHero{grid-template-columns:1fr 105px}.studyOS .courseCount{grid-column:1/-1;display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}\n@container(max-width:600px){.studyOS .courseGrid>.col:last-child,.studyOS .courseTopics{grid-template-columns:1fr}.studyOS .courseHero{grid-template-columns:1fr 62px;gap:10px}.studyOS .courseHero h2{font-size:22px}.studyOS .courseGrid .card{padding:14px}.studyOS .courseCount .between{align-items:flex-start;flex-direction:column-reverse}.studyOS .courseCount{gap:6px}.studyOS header .row{flex-wrap:wrap}.studyOS header select,.studyOS header input{max-width:100%}.studyOS nav button{min-width:0;flex-basis:108px;padding-inline:5px}.studyOS .courseGrid .row>*{max-width:100%}.studyOS .courseHero svg{align-self:start}}\n\n\n@media(max-width:900px){\nhtml[data-astrid]:not(:has(.mP3x-q_frame[data-sidebar-drawer])) .wtg9ga_root.as-sidebar.as-history-open{--rail-width:68px!important;padding:0!important}\nhtml[data-astrid]:not(:has(.mP3x-q_frame[data-sidebar-drawer])) .wtg9ga_root.as-sidebar.as-history-open>:not(.an-rail){display:none!important}\n}\n@container(max-width:400px){.studyOS .courseHero{grid-template-columns:minmax(0,1fr)}.studyOS .courseHero svg{display:none}.studyOS header h1{font-size:26px}.studyOS .courseCount small{font-size:10px}.studyOS .courseEdition{gap:6px}.studyOS .courseGrid .between{flex-wrap:wrap}.studyOS .courseGrid .card{min-width:0}}\n\n@media(max-width:900px){html[data-astrid] body aside.as-sidebar.as-history-open~main{margin-left:68px!important}html[data-astrid] .mP3x-q_frame:not([data-sidebar-drawer]):has(.as-sidebar.as-history-open){--chat-track:68px!important}}\n\n@container(max-width:415px){.studyOS .courseFind{grid-template-columns:1fr}.studyOS .courseFind input{width:100%}.studyOS .courseGrid .coursePractice .between{gap:4px}}\n"),h('style',null,`
.studyOS{background:#121212;color:#eee}
.studyOS .stage{max-width:1380px;padding:24px 24px;margin:auto;gap:16px}
.studyOS h1{font-size:32px;letter-spacing:-.035em;font-weight:650;margin:0}
.studyOS h2{font-size:18px;font-weight:650;letter-spacing:-.025em}
.studyOS nav{border:0;background:transparent;padding:0;border-bottom:1px solid #383838;border-radius:0;gap:4px}
.studyOS nav button{border-radius:9px 9px 0 0;padding:10px 12px;min-height:40px;color:#b9b9b9}
.studyOS nav .white{background:#252525;color:#eee;border-bottom:2px solid #eee}
.studyOS :is(.card,dialog){background:#191919;border-radius:12px;border:1px solid #383838;padding:16px;box-shadow:none}
.studyOS .card.white{background:#e8e8e8;color:#171717;border-color:#e8e8e8}
.studyOS :is(button,input,select,textarea,.upload){border-radius:9px;background:#232323;border-color:#393939;color:#eee}
.studyOS button.white{background:#eee;color:#151515;border-color:#eee}
.studyOS small{color:#aeaeae;font-size:12px;letter-spacing:0;text-transform:none}
.studyOS :is(header small,.card>small:first-child,.subject>small:first-child){font-size:12px;letter-spacing:0;text-transform:none}
.studyOS .subject svg,.studyOS .profile svg,.studyOS .card img{display:none!important}
.studyOS .profile{padding-right:16px}.studyOS .profile strong{font-size:40px}
.studyOS button.subject{min-height:91px;padding:12px;gap:8px;border-radius:10px;background:#1c1c1c}
.studyOS button.subject h2{font-size:15px;max-width:100%;margin:0}.studyOS button.subject small:first-child{max-width:100%}.studyOS .courseType{font:12px system-ui!important}
.studyOS .ring{max-width:105px}.studyOS .bars{height:60px}
.studyOS .line{border-radius:8px;background:#232323}.studyOS .white small{color:#555}
.studyOS .subject.white{background:#e8e8e8;color:#171717}.studyOS .reader{min-height:42vh}
.studyOS :is(button,input,select,textarea,summary):focus-visible{outline:2px solid #ddd;outline-offset:1px}
@container(max-width:600px){.studyOS .stage{padding:12px}.studyOS h1{font-size:26px}}
`),d('stage',
    h('header',null,d('',h('h1',null,['Учёба','Дисциплины','Экзамены','Студия','Словарь','Тренировка','Успеваемость'][tab])),
     d('row',tab>0&&menu(),[0,3,4].includes(tab)&&h('input',{type:'search',placeholder:'Найти учебный материал…',value:q,onChange:e=>Q(e.target.value)}),b('＋ Добавить',()=>open(tab===4?'Термин':tab===6?'Оценка':'Материал'),'white'))),
    h('nav',null,...tabs.map((t,i)=>b(t,()=>go(i),tab===i?'white':''))),
    (bad||msg)&&h('p',{role:'status'},bad?'Ошибка чтения данных. Сохранение отключено.':msg),
    [home,subject,exams,studio,lexicon,recall,performance][tab](),modal()))
  }
  ctx.effect(()=>ctx.slots.inject('main',()=>{
   const dispose=ctx.slots.register({name:'main',key:'astrid-'+id},Page)
   const open=()=>ctx.get('layout')?.selectPanel('astrid-'+id)
   const section={...{"id":"study","label":"Учёба","icon":"M2 9l10-5 10 5-10 5zM6 11v6q6 5 12 0v-6m4-2v7","order":12},open}

   function announce(){window.dispatchEvent(new CustomEvent('astrid:register',{detail:section}))}
   window.addEventListener('astrid:discover',announce)
   announce()
   return ()=>{
    window.removeEventListener('astrid:discover',announce)
    window.dispatchEvent(new CustomEvent('astrid:unregister',{detail:section}))
    dispose?.()
   }
  }))
 }
 return {inject:['slots','layout'],apply}
}})

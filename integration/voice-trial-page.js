 function LessonTrial({exitTrial}){
  const trial=React.useRef(null)
  const [,refresh]=React.useState(0)
  if(!trial.current)trial.current=[{id:crypto.randomUUID(),tool:9,name:'Биофизика. Что такое жизнь?',text:'',project:'Екатерина Рожок · фрагмент 01:15–03:10',credit:'Краткий конспект фрагмента лекции. Видео студии Артемия Лебедева, CC BY 3.0 · https://creativecommons.org/licenses/by/3.0/ · https://commons.wikimedia.org/wiki/File:Екатерина_Рожок._Биофизика._Что_такое_жизнь-.webm'}]
  const saveRows=rows=>{trial.current=rows;refresh(x=>x+1);return true}
  const getFile=()=>trial.current[0]
  return h(Lecture,{r:getFile(),trial,getFile,saveRows,exitTrial,update:o=>saveRows([{...getFile(),...o},...trial.current.slice(1)])})
 }

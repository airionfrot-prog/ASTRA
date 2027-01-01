function SlidesReady({r,update}){
 const [failure,setFailure]=React.useState("")
 React.useEffect(()=>{
  if(r.sourceId)return
  let live=true
  const before=localStorage.getItem(key)
  ;(async()=>{
   try{
    const bytes=OfficeIO.write(r)
    const data=await OfficeIO.read(new File([bytes],"presentation.pptx",{type:"application/vnd.openxmlformats-officedocument.presentationml.presentation"}),1)
    if(!live)return
    if(localStorage.getItem(key)!==before)throw Error("Презентация изменилась во время открытия. Откройте её снова.")
    update({...data,index:r.index||0})
   }catch(e){if(live)setFailure(e.message||"Не удалось открыть презентацию")}
  })()
  return()=>{live=false}
 },[r.id,r.sourceId])
 if(failure)return d("notice",failure)
 if(!r.sourceId)return d("notice","Подготовка презентации…")
 return h(NativeSlides,{r,update})
}

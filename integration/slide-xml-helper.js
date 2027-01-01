async function slideFormat(t,index,patch){
 let bytes=t.sourceId?await Bu(t):S3(t)
 if(t.notes)bytes=await kb(bytes,t.notes)
 const file=await Oi(bytes),slide=file.deck.slides[index]
 if(!slide)throw Error("Слайд не найден")
 const doc=new DOMParser().parseFromString(slide.originalXml,"application/xml")
 if(doc.querySelector("parsererror"))throw Error("Не удалось изменить слайд")
 const A="http://schemas.openxmlformats.org/drawingml/2006/main",P="http://schemas.openxmlformats.org/presentationml/2006/main"
 const direct=(parent,ns,name)=>Array.from(parent?.children||[]).find(node=>node.namespaceURI===ns&&node.localName===name)
 const make=(ns,name)=>doc.createElementNS(ns,ns===A?"a:"+name:"p:"+name)
 const paras=Array.from(doc.getElementsByTagNameNS(A,"p")).filter(node=>node.getElementsByTagNameNS(A,"t").length)
 let paragraph=null
 if(patch.paragraph!==undefined){
  paragraph=paras[patch.paragraph]
  if(!paragraph)throw Error("Сначала выберите абзац текста")
 }
 if(paragraph){
  const pPr=direct(paragraph,A,"pPr")||make(A,"pPr")
  if(!direct(paragraph,A,"pPr"))paragraph.insertBefore(pPr,paragraph.firstChild)
  if(patch.align!==undefined)pPr.setAttribute("algn",patch.align)
  if(patch.bullet!==undefined){
   for(const name of ["buChar","buAutoNum","buNone"]){const old=direct(pPr,A,name);if(old)old.remove()}
   if(patch.bullet){
    const bullet=make(A,patch.bullet==="number"?"buAutoNum":"buChar")
    if(patch.bullet==="number")bullet.setAttribute("type","arabicPeriod")
    else bullet.setAttribute("char","•")
    pPr.appendChild(bullet)
   }else pPr.appendChild(make(A,"buNone"))
  }
  const runs=Array.from(paragraph.children).filter(node=>node.namespaceURI===A&&["r","fld","endParaRPr"].includes(node.localName))
  for(const run of runs){
   let rPr=run.localName==="endParaRPr"?run:direct(run,A,"rPr")
   if(!rPr&&run.localName!=="endParaRPr"){
    rPr=make(A,"rPr")
    run.insertBefore(rPr,run.firstChild)
   }
   if(!rPr)continue
   if(patch.bold!==undefined)rPr.setAttribute("b",patch.bold?"1":"0")
   if(patch.italic!==undefined)rPr.setAttribute("i",patch.italic?"1":"0")
   if(patch.underline!==undefined)rPr.setAttribute("u",patch.underline?"sng":"none")
   if(patch.strike!==undefined)rPr.setAttribute("strike",patch.strike?"sngStrike":"noStrike")
   if(patch.size!==undefined&&Number.isFinite(+patch.size))rPr.setAttribute("sz",String(Math.max(8,Math.min(96,+patch.size))*100))
   if(patch.color){
    const fill=direct(rPr,A,"solidFill")||make(A,"solidFill")
    if(!direct(rPr,A,"solidFill")){
     const before=Array.from(rPr.children).find(node=>node.namespaceURI===A&&["latin","ea","cs"].includes(node.localName))
     rPr.insertBefore(fill,before||null)
    }
    while(fill.firstChild)fill.firstChild.remove()
    const rgb=make(A,"srgbClr")
    rgb.setAttribute("val",String(patch.color).replace("#","").toUpperCase())
    fill.appendChild(rgb)
   }
   if(patch.font){
    const latin=direct(rPr,A,"latin")||make(A,"latin")
    latin.setAttribute("typeface",String(patch.font).slice(0,80))
    if(!direct(rPr,A,"latin"))rPr.appendChild(latin)
   }
  }
 }
 if(patch.background){
  const color=String(patch.background).replace("#","")
  if(!/^[0-9a-f]{6}$/i.test(color))throw Error("Неверный цвет фона")
  const cSld=direct(doc.documentElement,P,"cSld")
  if(!cSld)throw Error("Не найден макет слайда")
  const old=direct(cSld,P,"bg")
  if(old)old.remove()
  const bg=make(P,"bg"),props=make(P,"bgPr"),fill=make(A,"solidFill"),rgb=make(A,"srgbClr")
  rgb.setAttribute("val",color.toUpperCase());fill.appendChild(rgb);props.appendChild(fill);bg.appendChild(props)
  cSld.insertBefore(bg,cSld.firstChild)
 }
 if(patch.transition!==undefined){
  for(const old of Array.from(doc.documentElement.children).filter(node=>node.namespaceURI===P&&node.localName==="transition"))old.remove()
  if(patch.transition!=="none"){
   const transition=make(P,"transition")
   transition.setAttribute("spd",["fast","med","slow"].includes(patch.speed)?patch.speed:"med")
   transition.setAttribute("advClick","1")
   const effect=make(P,patch.transition==="push"?"push":"fade")
   if(patch.transition==="push")effect.setAttribute("dir","l")
   transition.appendChild(effect)
   const before=Array.from(doc.documentElement.children).find(node=>node.namespaceURI===P&&["timing","extLst"].includes(node.localName))
   doc.documentElement.insertBefore(transition,before||null)
  }
 }
 const archive=Da(bytes)
 archive[slide.path]=hi(new XMLSerializer().serializeToString(doc))
 bytes=nc(archive)
 if(t.notes)bytes=await kb(bytes,t.notes)
 return Du(bytes)
}

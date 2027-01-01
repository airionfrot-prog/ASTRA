module.exports=function(edit,cut,read){
 edit("async function Bu(t){",read("work/slide-xml-helper.js")+"\nasync function Bu(t){")
 edit("var R9={};k3(R9,{RibbonGroup:","var R9={};k3(R9,{slideFormat:()=>slideFormat,RibbonGroup:")
 edit("function Ribbon({tabs,book}){","function Ribbon({tabs,book,reviewPrompt}){")
 edit("const all={...file,...tabs,'Вид':","const all={...file,...tabs,...(reviewPrompt?{'Рецензирование':[group('Проверка',btn('Проверить презентацию',()=>agent(reviewPrompt)))]}:{}),'Вид':")
 edit(" 'ASTRID':[group('Текущий файл'"," ...(tabs['Вид']?{'Вид':tabs['Вид']}:{ }), 'ASTRID':[group('Текущий файл'")
 cut("function NativeSlides({r,update}){"," const slideIndex=new Map()","const slideEditorCss="+JSON.stringify(read("work/slide-editor.css"))+";\n"+read("work/slides-ui-component.js"))
 edit("h(r.sourceId?NativeSlides:[WordStudio,Slides,Sheets][t],","h(t===1?SlidesStudio:r.sourceId?NativeSlides:[WordStudio,Slides,Sheets][t],")
 edit("const slideEditorCss=",read("work/slides-ready.js")+"\nconst slideEditorCss=")
 edit("function SlidesReady(",read("work/slides-studio.js")+"\nfunction SlidesReady(")
}

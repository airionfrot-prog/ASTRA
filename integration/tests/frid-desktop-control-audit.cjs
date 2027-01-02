/* Source-wiring inventory. npm ci in astrid/apps/desktop supplies TypeScript.
   This is a conservative static check, not an assertion that every handler works.
   Dynamic components, spreads, imported SDK widgets and keyboard behavior require UI tests. */
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const root=path.resolve(__dirname,'../..'),desktop=path.join(root,'astrid/apps/desktop')
const ts=require(path.join(desktop,'node_modules/typescript'))
const components=path.join(desktop,'src');let total=0,buttons=0,forms=0,spread=0;const orphan=[]
function props(n,src){return Object.fromEntries(n.attributes.properties.filter(ts.isJsxAttribute).map(a=>[a.name.getText(src),a.initializer?.getText(src)??'true']))}
for(const f of fs.readdirSync(components).filter(f=>f.endsWith('.tsx'))){
 const file=path.join(components,f),src=ts.createSourceFile(file,fs.readFileSync(file,'utf8'),ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX)
 const visit=n=>{
  if(ts.isJsxOpeningElement(n)||ts.isJsxSelfClosingElement(n)){
   const tag=n.tagName.getText(src),p=props(n,src)
   if(['button','a','input','select','textarea'].includes(tag))total++
   if(tag==='button'){
    buttons++
    const event=Object.keys(p).some(k=>/^on(Click|Change|Input|Submit|KeyDown|PointerDown|MouseDown|DoubleClick|Blur|File|Focus)/.test(k))
    const hasSpread=n.attributes.properties.some(ts.isJsxSpreadAttribute)
    if(hasSpread)spread++
    if(!event&&!hasSpread&&p.disabled!=='true'){
     let par=n.parent,form=null
     while(par){if(ts.isJsxElement(par)&&par.openingElement.tagName.getText(src)==='form'){form=props(par.openingElement,src);break}par=par.parent}
     if(form?.onSubmit&&(!p.type||/['"]submit['"]/.test(p.type)))forms++
     else orphan.push({file:f,line:src.getLineAndCharacterOfPosition(n.getStart(src)).line+1,source:n.parent.getText(src).slice(0,200)})
    }
   }
  }
  ts.forEachChild(n,visit)
 };visit(src)
}
console.log(JSON.stringify({jsxControls:total,jsxButtons:buttons,formSubmitButtons:forms,spreadButtons:spread,potentialOrphans:orphan},null,2))
assert.deepEqual(orphan,[],'Desktop buttons need a visible intended handler or form submit')

'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const L=require('../lib/layout.cjs'),plugin=require('../index.cjs'),example=require('../examples/note.json');
// Deliberately geometric, synthetic unit-test shapes; not a deployable handwriting profile.
const p={chars:{'Я':'ya','А':'a','Б':'b','Й':'y','+':'plus',' ': 'space'},alts:{'А':['a2']},glyphs:{
  ya:{w:290,p:[[[-600,1400],[520,-700]]]},a:{w:400,p:[[[0,0],[180,700],[520,0]]]},
  a2:{w:550,p:[[[0,5],[275,450],[550,7]]]},b:{w:450,p:[[[20,0],[50,700],[300,500]]]},
  y:{w:470,p:[[[0,0],[450,580]],[[190,820],[250,850]]]},plus:{w:500,p:[[[0,300],[400,300]],[[200,100],[200,600]]]},space:{w:260,p:[]}}};
const par=text=>({type:'paragraph',text});
const make=(...blocks)=>({blocks});
const allItems=plan=>plan.pages.flatMap(pg=>pg.items);
const alltext=plan=>allItems(plan).filter(x=>x.text!==undefined).map(x=>x.text).join('');
const code=c=>err=>err instanceof L.PenLayoutError&&err.code===c;
test('portable Russian draft round-trip, estimated without a font',()=>{
 const clone=structuredClone(example),q=L.plan(clone);
 assert.deepEqual(clone,example);assert.deepEqual(L.plan(JSON.parse(JSON.stringify(q.draft))),q);
 assert.equal(q.diagnostics.mode,'estimated');assert.equal(q.diagnostics.hasProfile,false);
 assert.equal(q.pages.length,2);assert.ok(allItems(q).some(x=>x.type==='space'));assert.deepEqual(q.diagnostics.missingGlyphs,[]);
 assert.throws(()=>L.render(example,null),code('NEED_PROFILE'));
});
test('NFC Cyrillic and no fake paths or silent replacements',()=>{
 const d=make(par('И\u0306 А Я 魚 魚'));
 const report=L.coverage(d,p);assert.equal(report.totalGlyphs,5);assert.equal(report.supportedGlyphs,3);
 assert.deepEqual(report.missingGlyphs,[{char:'魚',count:2}]);assert.equal(L.plan(d,p).diagnostics.mode,'mixed');
 assert.throws(()=>L.render(d,p),e=>code('MISSING_GLYPHS')(e)&&e.details.missingGlyphs[0].count===2);
 assert.deepEqual(L.coverage(make(par('ААА')),p).missingGlyphs,[]);
});
test('explicit line and page breaks; only list starts get a geometric dash',()=>{
 const d=make({type:'heading',text:'А'}, {type:'list',items:['Я Б\nЯ','А']}, {type:'space',heightMm:5,newPage:true},par('Б'));
 const q=L.plan(d,p);assert.equal(q.pages.length,2);
 assert.equal(q.pages[0].items.filter(i=>i.bullet).length,2);
 assert.equal(q.pages[1].items[0].type,'space');
 assert.deepEqual(L.render(d,p,2).paths.length,1);assert.throws(()=>L.render(d,p,3),code('BAD_NUMBER'));
 const n=L.coverage(make({type:'list',ordered:true,items:['А','Б']}),p);
 assert.deepEqual(n.missingGlyphs,[{char:'1',count:1},{char:'.',count:2},{char:'2',count:1}]);
});
test('wraps long words without consuming characters; estimated and measured may have different pages',()=>{
 const text='Я'.repeat(130);const d={blocks:[par(text)],page:{widthMm:40,heightMm:40,marginMm:5},style:{emMm:6}};
 const q=L.plan(d,p),estimated=L.plan(d);
 assert.ok(q.pages.length>estimated.pages.length);
 assert.equal(alltext(q),text);assert.ok(q.diagnostics.hardWordBreaks>0);
});
test('geometry: thick pen, inverted Y, both swashes, margins and separated neighboring ink',()=>{
 const d={blocks:[par('ЯЯЯ')],page:{widthMm:70,heightMm:50,marginMm:5},style:{emMm:5,inkMm:1,trackingMm:0}};
 const q=L.plan(d,p),r=L.render(d,p),item=q.pages[0].items[0];assert.equal(q.diagnostics.exact,true);
 for(const path of r.paths)for(const [x,y] of path){assert.ok(x>=5.5&&x<=64.5);assert.ok(y>=5.5&&y<=44.5);
   assert.ok(x>=item.box.x+.5-1e-6&&x<=item.box.x+item.box.width-.5+1e-6);
   assert.ok(y>=item.box.y+.5-1e-6&&y<=item.box.y+item.box.height-.5+1e-6);}
 assert.ok(r.paths[0][0][1] < item.baselineMm && r.paths[0][1][1] > item.baselineMm);
 assert.ok(r.paths[1][0][0]-r.paths[0][1][0] >= 1-1e-6);
});
test('flow page proof under varied sizes/overhangs; no reserved rectangles collide',()=>{
 for(let z=1;z<=24;z++){
   const d={page:{widthMm:53+z,heightMm:71+z,marginMm:3+z%8},style:{seed:z,emMm:3+z%5,inkMm:.4},
    blocks:[{type:'heading',text:'А Б Я'},par(('ЯА Б ').repeat(21)),{type:'space',heightMm:4},par('АЯ '.repeat(27))]};
   const q=L.plan(d,p);for(const pg of q.pages){let y=d.page.marginMm;
     for(const i of pg.items){assert.ok(i.box.y>=y-1e-6);y=i.box.y+i.box.height;
       assert.ok(i.box.x>=d.page.marginMm-1e-6&&i.box.x+i.box.width<=d.page.widthMm-d.page.marginMm+1e-6);}
     assert.ok(y<=d.page.heightMm-d.page.marginMm+1e-6);
     for(const path of L.render(d,p,pg.number).paths)for(const [a,b] of path)assert.ok(a>=d.page.marginMm&&b>=d.page.marginMm&&a<=d.page.widthMm-d.page.marginMm&&b<=d.page.heightMm-d.page.marginMm);
   }
 }
});
test('formula is atomic; impossible glyph, oversized space and diagram get actionable errors',()=>{
 const d=b=>({blocks:[b],page:{widthMm:40,heightMm:45,marginMm:12}});
 assert.throws(()=>L.plan(d({type:'formula',text:'А + Б + Я + А'}),p),code('FORMULA_WIDTH'));
 assert.throws(()=>L.plan(d({type:'paragraph',text:'Я',emMm:45}),p),code('GLYPH_WIDTH'));
 assert.throws(()=>L.plan(d({type:'space',heightMm:24})),code('BLOCK_HEIGHT'));
 assert.throws(()=>L.plan(d({type:'diagram',widthMm:16,heightMm:1,paths:[[[0,0],[16,1]]]})),code('DIAGRAM_WIDTH'));
});
test('diagram local Y down, aligned in page mm; empty space is never ink',()=>{
 const d=make({type:'space',heightMm:12},{type:'diagram',widthMm:12,heightMm:9,align:'right',paths:[[[0,0],[12,9]]]});
 const q=L.plan(d,p);const r=L.render(d,p);const box=q.pages[0].items[1].box,pad=r.inkMm/2;
 assert.deepEqual(r.paths,[[[Number((box.x+pad).toFixed(6)),Number((box.y+pad).toFixed(6))],[Number((box.x+12+pad).toFixed(6)),Number((box.y+9+pad).toFixed(6))]]]);
 assert.ok(q.pages[0].items[0].box.y+12<box.y);
});
test('seed repeatability uses recorded alternates, not generated handwriting',()=>{
 const d=make(par('АААААААААААААААА'));
 assert.deepEqual(L.render(d,p),L.render(d,structuredClone(p)));
 const changed=structuredClone(d);changed.style={seed:126};assert.notDeepEqual(L.render(changed,p).paths,L.render(d,p).paths);
});
test('Ductus source advances + native slant match presheared centerlines, without double shear',()=>{
 const path=[[0,0],[0,600],[200,0]],slant=28;
 const native={unitsPerEm:1000,defaultSlant:slant,chars:{'А':'a'},glyphs:{a:{advance:390,strokes:[{p:path}]}}};
 const flat={defaultSlant:slant,chars:native.chars,glyphs:{a:{w:390,p:[path.map(([x,y])=>[x+Math.tan(slant*Math.PI/180)*y,y])]}}};
 assert.deepEqual(L.render(make(par('А')),native),L.render(make(par('А')),flat));
});
test('malformed drafts, dimensions, dangling glyphs and limits reject explicitly',()=>{
 assert.throws(()=>L.normalizeDraft({blocks:[],page:null}),code('BAD_OBJECT'));
 assert.throws(()=>L.plan(make({type:'foo'})),code('BLOCK_TYPE'));
 assert.throws(()=>L.plan(make({...par('А'),x:-23})),code('UNKNOWN_FIELD'));
 assert.throws(()=>L.plan(make({type:'space',heightMm:Infinity})),code('BAD_NUMBER'));
 assert.throws(()=>L.plan(make(par('А'.repeat(33000)))),code('TEXT_LIMIT'));
 assert.throws(()=>L.plan(make({type:'diagram',widthMm:3,heightMm:2,paths:[[[0,0],[4,2]]]})),code('BAD_NUMBER'));
 assert.throws(()=>L.plan(make(par('А')),{...p,chars:{'А':'unknown'},alts:{}}),code('DANGLING_GLYPH'));
 assert.throws(()=>L.plan(make(par('А')),{...p,unitsPerEm:2048}),code('PROFILE_UNITS'));
 assert.throws(()=>L.render(make(par('А')),{...p,glyphs:{...p.glyphs,a:{w:80,p:[[[NaN,0]]]}}}),code('BAD_NUMBER'));
});
test('browser global parity with CJS, including Unicode, pages and precise pen geometry',()=>{
 const cx=vm.createContext({});vm.runInContext(fs.readFileSync(require.resolve('../lib/layout.cjs'),'utf8'),cx);
 assert.deepEqual(JSON.parse(JSON.stringify(cx.PenLayout.plan(example))),L.plan(example));
 const d=make(par('Я Б А'));assert.deepEqual(JSON.parse(JSON.stringify(cx.PenLayout.render(d,p))),L.render(d,p));
});
test('adapter argument validation, compact render text and aborts',async()=>{
 const entries=new Map();plugin.apply({tools:{register:t=>entries.set(t.name,t)}});
 const tool=entries.get('penlab_render_page'),draft=make(par('А')),value=await tool.execute({draft,profile:p,pageNumber:1});
 assert.ok(value.paths.length);assert.equal(typeof JSON.parse(tool.output.render({},value)[0].text).paths,'number');
 await assert.rejects(()=>tool.execute({draft,pageNumber:1,profile:p,estimateOnly:true}),/BAD_ARGS/);
 await assert.rejects(()=>tool.execute({draft,pageNumber:1,profile:p,path:'no'}),/BAD_ARGS/);
 await assert.rejects(()=>tool.execute({draft,profile:p}),/BAD_ARGS/);
 await assert.rejects(()=>tool.execute({draft,pageNumber:1,profile:p},{signal:AbortSignal.abort()}),/abort/i);
});


function joinedProfile(){
 const line=[[0,100],[200,100],[400,100]],mark=[[100,420],[120,480]];
 return {chars:{'а':'a','a':'a','.':'dot'},glyphs:{a:{w:400,p:[line,mark],entry:0,exit:0,marks:[1]},
   dot:{w:120,p:[[[50,20],[60,20]]]}}};
}
test('page joins remove pen lifts; mark paths are separate and follow each word body',()=>{
 const q={blocks:[par('аа аа\nаа')],style:{emMm:6,inkMm:.15,trackingMm:.05}},p=joinedProfile();
 const r=L.render(q,p);
 assert.equal(r.diagnostics.joinWriting,true);assert.equal(r.diagnostics.joinedPairs,3);
 assert.equal(r.paths.length,9);assert.ok(r.paths[0].length>6);
 assert.ok(r.paths[1].length===2&&r.paths[2].length===2);
 assert.ok(r.paths[0].every(pt=>Math.abs(pt[1]-r.paths[0][0][1])<1e-6));
 assert.ok(r.paths.slice(1,3).every(path=>path.every(pt=>pt[1]<r.paths[0][0][1])));
 const plain=L.render({...q,style:{...q.style,joinWriting:false}},p);
 assert.equal(plain.diagnostics.joinedPairs,0);assert.equal(plain.paths.length,12);
 const legacy=structuredClone(p);delete legacy.glyphs.a.entry;delete legacy.glyphs.a.exit;delete legacy.glyphs.a.marks;
 assert.deepEqual(L.render(q,legacy).paths,plain.paths);
});
test('ports never cross a script boundary, punctuation, explicit break or physical wrap',()=>{
 const p=joinedProfile(),d={blocks:[par('аaа.аа\nаа')],style:{emMm:6,inkMm:.15}};
 assert.equal(L.render(d,p).diagnostics.joinedPairs,2);
 const narrow={page:{widthMm:40,heightMm:40,marginMm:13},blocks:[par('а'.repeat(12))],style:{emMm:14,inkMm:.15}};
 const q=L.plan(narrow,p);const lines=allItems(q).filter(x=>x.text!==undefined);
 assert.ok(lines.length>1);
 assert.equal(q.pages.reduce((n,pg)=>n+L.render(narrow,p,pg.number).diagnostics.joinedPairs,0),12-lines.length);
});
test('reject connector across a detached mark and excess travel; preserve both source bodies',()=>{
 const p=joinedProfile();p.glyphs.a.p=[[[0,100],[110,100],[220,100]],[[300,50],[300,150]]];
 const d={blocks:[par('аа')],style:{emMm:6,inkMm:.15}};
 assert.equal(L.render(d,p).diagnostics.joinedPairs,0);
 assert.equal(L.render(d,p).paths.length,4);
 p.glyphs.a.p[1]=[[100,420],[100,480]];p.glyphs.a.w=1200;
 assert.equal(L.render(d,p).diagnostics.joinedPairs,0);
 assert.throws(()=>L.render(d,{...p,glyphs:{...p.glyphs,a:{...p.glyphs.a,exit:1}}}),code('PORT_MARK'));
});
test('native preferred plan, explicitly allowed endpoints and marks, with no silent fallback to a forbidden port',()=>{
 const compact=joinedProfile(),d={blocks:[par('аа')],style:{emMm:6,inkMm:.15}};
 const line=compact.glyphs.a.p[0],mark=compact.glyphs.a.p[1];
 const glyph={advance:400,strokes:[{p:mark,role:'mark'},{p:[...line].reverse(),role:'body'}],marks:[0],
  ports:{i:{role:'in',stroke:1,xy:line[0],allow:true},o:{role:'out',stroke:1,xy:line.at(-1),allow:true}},
  preferredPlan:'good',plans:[{id:'good',entry:'i',exit:'o',runs:[line]}]};
 const native={unitsPerEm:1000,chars:{'а':'a'},glyphs:{a:glyph}};
 assert.deepEqual(L.render(d,native),L.render(d,compact));
 glyph.ports.o.allow=false;
 assert.equal(L.render(d,native).diagnostics.joinedPairs,0);
 glyph.ports.o.allow=true;glyph.ports.o.xy=[410,120];
 assert.equal(L.render(d,native).diagnostics.joinedPairs,0);
});
test('smooth joins stay in their row and are identical in browser and server',()=>{
 const d={blocks:[par('ааа')],style:{emMm:8,inkMm:.15}},p=joinedProfile(),q=L.plan(d,p),r=L.render(d,p);
 assert.equal(r.diagnostics.joinedPairs,2);
 const {box}=q.pages[0].items[0],pad=r.inkMm/2;
 for(const path of r.paths)for(const [x,y] of path){
   assert.ok(x>=box.x+pad-1e-6&&x<=box.x+box.width-pad+1e-6);
   assert.ok(y>=box.y+pad-1e-6&&y<=box.y+box.height-pad+1e-6);
 }
 const cx=vm.createContext({});vm.runInContext(fs.readFileSync(require.resolve('../lib/layout.cjs'),'utf8'),cx);
 assert.deepEqual(JSON.parse(JSON.stringify(cx.PenLayout.render(d,p))),r);
});

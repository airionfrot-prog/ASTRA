'use strict';
/* Cordis Host entry. Pure layout functions are shared with the web client. */
const Layout = require('./lib/layout.cjs');
const name='dsh-penlab', inject=['tools'];
const n={type:'number'}, s={type:'string'}, b={type:'boolean'}, int={type:'integer'};
const obj=(props,required=[],description)=>({type:'object',properties:props,required,additionalProperties:false,...description?{description}:{}});
const arr=(items)=>({type:'array',items});
const pointList=arr(arr(arr(n)));
const page=obj({widthMm:n,heightMm:n,marginMm:n},[],'Page size and equal margins in mm. Defaults: 210 × 297, margin 15.');
const style=obj({emMm:n,lineGapMm:n,blockGapMm:n,trackingMm:n,inkMm:n,seed:int,joinWriting:b},[],'Defaults: 5.5 mm/em, 1.45 mm line gap, 2.4 mm block gap, 0.05 mm tracking, 0.35 mm pen. Seed selects recorded alternates. joinWriting defaults true: only declared and safely compatible letter ports may connect.');
const common={align:{type:'string',enum:['left','center','right']},indentMm:n,newPage:b};
const block=(type,props,required)=>obj({type:{type:'string',const:type},...common,...props},['type',...required]);
const text={text:{type:'string',description:'Verbatim Unicode text; newline forces a new line.'},emMm:n};
const draftSchema=obj({format:{type:'string',const:'penlab.note/1'},title:s,page,style,
  blocks:arr({oneOf:[...['heading','paragraph','formula'].map(t=>block(t,text,['text'])),
    block('list',{items:arr(s),ordered:b,emMm:n},['items']),
    block('diagram',{widthMm:n,heightMm:n,paths:{...pointList,description:'Local mm coordinates, top-left origin, Y down. Each polyline contains at least two [x,y] pairs inside the declared rectangle.'}},['widthMm','heightMm','paths']),
    block('space',{heightMm:n},['heightMm'])]})},['blocks'],'Editable document. Formulas use literal symbols, not TeX. Do not invent content or handwriting.');
const profileSchema={type:'object',description:'Explicit owner-supplied 1000/em Y-up profile only. Prefer omitting: optional owner-installed assets/profile.json stays local; otherwise plan in estimated mode.'};
const rawObj={type:'object'}, reportSchema={type:'object',properties:{exact:b,hasProfile:b,mode:s},required:['exact','hasProfile','mode']};
function compactReport(d){return {...d,missingGlyphs:d.missingGlyphs.slice(0,64),missingKinds:d.missingGlyphs.length};}
const defs=[
  {id:'penlab_plan_note',description:'Paginate an editable structured handwritten note. Returns a portable draft, page boxes and coverage. Without a local profile this is an estimate; use the browser’s local profile to finalize. No device or file output.',
    fields:{},schema:obj({draft:draftSchema,pages:arr(rawObj),diagnostics:reportSchema},['draft','pages','diagnostics']),
    run:(a,p)=>Layout.plan(a.draft,p),
    show:v=>{
      const all=v.pages.map(q=>({page:q.number,rows:q.items.length}));const base={pageCount:all.length,pages:all,diagnostics:compactReport(v.diagnostics)};
      return JSON.stringify({...base,...(JSON.stringify(v.draft).length<=18000?{draft:v.draft}:{notice:'Large draft: import the original draft argument in PenLab. Full normalized draft and boxes are available in the canonical result.'})});
    }},
  {id:'penlab_check_glyphs',description:'Check exactly which non-space characters in a note have no owner-supplied strokes. No substitution or rendering. If no profile is installed, reports estimated/hasProfile=false.',
    fields:{},schema:reportSchema,run:(a,p)=>Layout.coverage(a.draft,p),show:v=>JSON.stringify(compactReport(v))},
  {id:'penlab_render_page',description:'Render one page to physical mm centerlines, Y down; rejects missing glyphs, geometry overflow, invalid page numbers, and absent profiles. Never moves a physical pen. Native reply reports counts; local programmatic result contains paths.',
    fields:{pageNumber:{type:'integer',description:'Page number, starting at 1.'}},required:['pageNumber'],
    schema:obj({pageNumber:int,pageCount:int,widthMm:n,heightMm:n,inkMm:n,paths:pointList,diagnostics:reportSchema},
      ['pageNumber','pageCount','widthMm','heightMm','inkMm','paths','diagnostics']),
    run:(a,p)=>Layout.render(a.draft,p,a.pageNumber),
    show:v=>JSON.stringify({pageNumber:v.pageNumber,pageCount:v.pageCount,widthMm:v.widthMm,heightMm:v.heightMm,inkMm:v.inkMm,
      paths:v.paths.length,points:v.paths.reduce((a,p)=>a+p.length,0),diagnostics:compactReport(v.diagnostics),
      notice:'Centerline coordinates are in the local canonical result. For a visible preview, import the draft into PenLab with the same profile.'})},
];
function apply(ctx) {
  // Fixed owner-controlled path, loaded once; no model-supplied paths or tool-time I/O.
  let localProfile;
  try {localProfile=require('./assets/profile.json');}
  catch (e) {if(e.code!=='MODULE_NOT_FOUND')throw e;}
  for(const d of defs){
    const fields={draft:draftSchema,profile:profileSchema,estimateOnly:{type:'boolean',description:'Ignore any installed profile for an estimated layout/coverage. Not valid for rendering.'},...d.fields};
    ctx.tools.register({name:d.id,description:d.description,host:'independent',isConcurrencySafe:()=>true,
      parameters:obj(fields,['draft',...(d.required||[])]),output:{schema:d.schema,render:(_args,v)=>[{type:'text',text:d.show(v)}]},
      async execute(args,exec) {
        exec?.signal?.throwIfAborted();
        if(!args||typeof args!=='object'||Array.isArray(args)||!Object.hasOwn(args,'draft'))throw new Error('BAD_ARGS: нужен объект {draft, ...}');
        for(const k of Object.keys(args))if(!Object.hasOwn(fields,k))throw new Error('BAD_ARGS: неизвестный аргумент '+k);
        if(Object.hasOwn(args,'estimateOnly')&&typeof args.estimateOnly!=='boolean')throw new Error('BAD_ARGS: estimateOnly должен быть логическим');
        if(Object.hasOwn(args,'profile')&&(!args.profile||typeof args.profile!=='object'||Array.isArray(args.profile)))throw new Error('BAD_ARGS: profile должен быть объектом');
        if(args.estimateOnly&&(Object.hasOwn(args,'profile')||d.id==='penlab_render_page'))throw new Error('BAD_ARGS: estimateOnly или профиль, но не вместе; для рендера нужен профиль');
        for(const key of d.required||[])if(!Object.hasOwn(args,key))throw new Error('BAD_ARGS: нужен '+key);
        try{return d.run(args,args.estimateOnly?undefined:(args.profile||localProfile));}
        catch(e){if(e instanceof Layout.PenLayoutError)throw new Error(e.code+': '+e.message);throw e;}
      }});
  }
}
module.exports={name,inject,apply};


'use strict';
/* Keyless integration test. Point to a directory containing a stock 0.4.0-rc.2
   DSH installation's node_modules. This test never starts a model or a web server. */
const {test}=require('node:test'),assert=require('node:assert/strict');
const path=require('node:path'),{pathToFileURL}=require('node:url');
const env=process.env.PENLAB_DSH_NODE_MODULES;
test('real Cordis Host: schemas reach model system assembly, native dispatch, integrity, unloading',
 {skip:env?false:'set PENLAB_DSH_NODE_MODULES to the official DSH installation'},async()=>{
  const dep=async name=>import(pathToFileURL(require.resolve('@deepseek-ai/'+name,{paths:[path.resolve(env,'..')]})).href);
  const {Context}=await dep('cordis'),ctx=new Context(),fibers=[];
  try {
    for(const id of ['dsh-session-data-persisted','dsh-session-projection','dsh-system-prompt','dsh-tools','dsh-tool-registry-native']){
      const m=await dep(id);fibers.push(await ctx.plugin(m.default||m));
    }
    const plug=require('../index.cjs'),pf=await ctx.plugin(plug);fibers.push(pf);
    const assembly=await ctx.systemPrompt.assemble(),names=assembly.tools.map(t=>t.name);
    assert.deepEqual(names.sort(),['penlab_check_glyphs','penlab_plan_note','penlab_render_page']);
    assert.ok(assembly.tools.every(t=>t.parameters?.properties?.draft&&!t.execute&&!t.output));
    let n=0;
    async function call(name,args){
      const batch=await ctx.tools.execute({calls:[{type:'tool-call',id:'penlab-test-'+(++n),name,arguments:JSON.stringify(args)}],
       signal:AbortSignal.timeout(10000)});
      return batch.results[0].result;
    }
    const input={draft:{blocks:[{type:'heading',text:'А'}]},profile:{chars:{'А':'a'},glyphs:{a:{w:520,p:[[[10,0],[280,710],[540,0]]]}}}};
    const plan=await call('penlab_plan_note',input);
    assert.equal(plan.isError,false,JSON.stringify(plan.content));assert.equal(plan.value.pages.length,1);assert.equal(plan.value.diagnostics.exact,true);
    assert.equal(JSON.parse(plan.content[0].text).draft.blocks[0].text,'А');
    const cov=await call('penlab_check_glyphs',{...input,draft:{blocks:[{type:'paragraph',text:'АЬ'}]}});
    assert.equal(cov.isError,false);assert.deepEqual(cov.value.missingGlyphs,[{char:'Ь',count:1}]);
    const render=await call('penlab_render_page',{...input,pageNumber:1});
    assert.equal(render.isError,false,JSON.stringify(render.content));assert.equal(render.value.paths.length,1);
    assert.equal(JSON.parse(render.content[0].text).points,3);
    const joinedInput={draft:{blocks:[{type:'paragraph',text:'аа'}],style:{joinWriting:true,inkMm:.15}},
      profile:{chars:{'а':'a'},glyphs:{a:{w:400,p:[[[0,100],[200,100],[400,100]]],entry:0,exit:0}}},pageNumber:1};
    const connected=await call('penlab_render_page',joinedInput);
    assert.equal(connected.isError,false,JSON.stringify(connected.content));
    assert.equal(connected.value.paths.length,1);assert.equal(connected.value.diagnostics.joinedPairs,1);
    joinedInput.draft.style.joinWriting=false;
    const separate=await call('penlab_render_page',joinedInput);
    assert.equal(separate.isError,false);assert.equal(separate.value.paths.length,2);
    const bad=await call('penlab_render_page',{...input,pageNumber:2});assert.equal(bad.isError,true);
    const absent=await call('penlab_plan_note',{draft:input.draft,estimateOnly:true});
    assert.equal(absent.value.diagnostics.mode,'estimated');
    await pf.dispose();fibers.pop();
    assert.equal(ctx.tools.getAll().length,0);
  } finally {for(const f of fibers.reverse())await f.dispose();}
});


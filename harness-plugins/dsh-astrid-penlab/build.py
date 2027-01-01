"""Rebuild browser modules; Python standard library only."""
import json
from pathlib import Path
w=Path(__file__).resolve().parent
def read(n):return (w/n).read_text('utf-8')
def wrap(n):return '(function(){const module={exports:{}};'+read(n)+'\nreturn module.exports})()'
base='const Scan='+wrap('lib/scan.js')+';const Profile='+wrap('lib/profile.js')+';const Layout='+wrap('lib/layout.cjs')+';const Ductus='+wrap('lib/ductus.cjs')+';const theme='+json.dumps(read('lib/theme.css'),ensure_ascii=False)+';\n'+read('lib/app.js')+'\n'
host="""const React=require('react');const e=React.createElement;
function Launch(){const ref=React.useRef(null);React.useEffect(()=>()=>{if(ref.current)ref.current.close()},[]);
return e('button',{type:'button',title:'Открыть лабораторию почерка ASTRID', 'aria-label':'Открыть Pen Lab',style:{padding:'6px 12px',border:'1px solid #67676b',borderRadius:8,cursor:'pointer',fontSize:12},onClick:()=>{if(ref.current?.open)return;
const d=document.createElement('dialog'),bar=document.createElement('div'),close=document.createElement('button'),area=document.createElement('div');
d.setAttribute('aria-label','Лаборатория почерка ASTRID');d.style.cssText='position:fixed;inset:0;margin:0;padding:0;width:100vw;max-width:100vw;height:100dvh;max-height:100dvh;border:0;background:#111111;color:#eeeeee;overflow:auto;color-scheme:dark;';close.textContent='← В Harness';close.type='button';bar.style.cssText='display:flex;justify-content:flex-end;align-items:center;padding:7px 16px;background:#181818;border-bottom:1px solid #333;position:sticky;top:0;z-index:3';close.style.cssText='padding:8px 12px;border:1px solid #555;border-radius:8px;background:#232323;color:#eeeeee;cursor:pointer';close.onclick=()=>d.close();
bar.append(close);d.append(bar,area);document.body.appendChild(d);d.showModal();ref.current=d;const dispose=mountPenLab(area,Scan,Profile,Layout,Ductus,theme);d.addEventListener('close',()=>{dispose();d.remove();ref.current=null},{once:true});}},'✎ Pen Lab')}
function Page(){const ref=React.useRef(null);React.useEffect(()=>mountPenLab(ref.current,Scan,Profile,Layout,Ductus,theme),[]);return e('section',{'data-astrid-page':'penlab',style:{minWidth:0,width:'100%',height:'100%',overflow:'auto'}},e('div',{ref}))}
return {inject:['slots','layout'],apply(ctx){
 ctx.effect(()=>ctx.slots.inject('main',()=>{const dispose=ctx.slots.register({name:'main',key:'astrid-penlab'},Page);const section={id:'penlab',label:'Почерк',order:55,icon:'M3 19l4-1 13-13-3-3L4 15zM12 5l4 4',open:()=>ctx.get('layout')?.selectPanel('astrid-penlab')};const announce=()=>window.dispatchEvent(new CustomEvent('astrid:register',{detail:section}));window.addEventListener('astrid:discover',announce);announce();return ()=>{window.removeEventListener('astrid:discover',announce);window.dispatchEvent(new CustomEvent('astrid:unregister',{detail:section}));dispose?.()}}));
 ctx.effect(()=>ctx.slots.inject('sidebar.footer.action',()=>ctx.slots.register({name:'sidebar.footer.action',id:'astrid-penlab-launch',order:30},Launch)))
}}"""
(w/'lib/client.js').write_text("window.__ModuleLoader__.load({id:'dsh-astrid-penlab',factory:require=>{"+base+host+"},meta:()=>({})});",'utf-8')
standalone='<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ASTRID · Pen Lab</title><style>body{margin:0;background:#111111}#app{display:block}</style><main id="app"></main><script>'+base.replace('</script','<\\/script')+"mountPenLab(document.getElementById('app'),Scan,Profile,Layout,Ductus,theme);</script></html>"
(w/'studio.html').write_text(standalone,'utf-8')

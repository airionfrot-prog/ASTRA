import React from 'react';import {createRoot} from 'react-dom/client';
// Mount the actual DSH module through its declared slot registration.
window.__ModuleLoader__={load(bundle){const mod=bundle.factory(name=>{if(name==='react')return React;throw Error('Unexpected module '+name)});const ctx={effect:cb=>cb(),slots:{inject:(slot,cb)=>cb(),register:(info,Page)=>{if(info.key!=='astrid-organizer')throw Error('Unexpected slot');createRoot(document.getElementById('root')).render(React.createElement(Page));return ()=>{}}},get:()=>null};mod.apply(ctx);}};

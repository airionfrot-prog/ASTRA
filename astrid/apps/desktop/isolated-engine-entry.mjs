/* Rebuild into vendor/isolated-engine.js; all dependencies pinned in Desktop package-lock. */
import {newQuickJSWASMModuleFromVariant} from 'quickjs-emscripten-core';
import variant from '@jitl/quickjs-singlefile-browser-release-sync';
import {sha256} from '@noble/hashes/sha256';
globalThis.AstridField.streamingHash=()=>sha256.create();
globalThis.AstridField.guestRun=async function(code,inputs){
 if(typeof code!=='string'||code.length>100000)throw Error('Лимит исходного JS 100 тыс. символов');
 let raw=JSON.stringify(inputs);if(raw.length>1600000)throw Error('Лимит локальных ресурсов');
 let wasm=await newQuickJSWASMModuleFromVariant(variant).catch(()=>{throw Error('WebAssembly недоступен в этом безопасном WebView. Статический просмотр остаётся доступен.')});
 let rt=wasm.newRuntime();rt.setMemoryLimit(12*1024*1024);rt.setMaxStackSize(320*1024);
 const until=performance.now()+200;rt.setInterruptHandler(()=>performance.now()>until);
 const vm=rt.newContext();
 try{
  // Quoted JSON text prevents a supplied key, quote or line break becoming code.
  const setup=vm.evalCode('globalThis.resources = Object.freeze(JSON.parse('+JSON.stringify(raw)+')); undefined','setup.js');
  if(setup.error){setup.error.dispose();throw Error('Не удалось инициализировать ресурсы')}setup.value.dispose();
  const result=vm.evalCode(code,'user.js',{type:'global'});if(result.error){result.error.dispose();throw Error('Ошибка программы, недопустимый импорт или превышен лимит CPU/памяти')}
  try{const ty=vm.typeof(result.value);if(ty==='undefined')return 'Скрипт завершился без результата.';if(!['string','number','boolean','bigint'].includes(ty))throw Error('Возвращайте строку, число или Boolean; JSON — через JSON.stringify');let out=vm.getString(result.value);if(out.length>100000)throw Error('Лимит результата 100 тыс. символов');return out}finally{result.value.dispose()}
 }finally{vm.dispose();rt.dispose()}
};

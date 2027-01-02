const fs=require('node:fs'),path=require('node:path');
const dep=process.env.ASTRID_UI_NODE_MODULES;
const esbuild=dep?require(path.join(dep,'esbuild')):require('esbuild');
const target=process.argv[2];if(!target)throw Error('Output directory required');
const entry=fs.readFileSync(path.join(__dirname,'browser-entry.js'),'utf8')+'\n'+fs.readFileSync(path.join(__dirname,'../lib/client.js'),'utf8');
esbuild.buildSync({stdin:{contents:entry,resolveDir:__dirname},nodePaths:dep?[dep]:[],bundle:true,outfile:path.join(target,'fixture.js'),loader:{'.js':'js'},define:{'process.env.NODE_ENV':'"development"'}});
fs.writeFileSync(path.join(target,'index.html'),'<!doctype html><meta charset="UTF-8"><style>html,body,#root{margin:0;width:100%;height:100%;background:#101012}</style><div id="root"></div><script src="fixture.js"></script>')

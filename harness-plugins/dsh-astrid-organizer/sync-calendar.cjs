/* Refresh the embedded DSH bundle after edits to src/calendar.cjs. */
const fs=require('node:fs'),path=require('node:path');
const f=path.join(__dirname,'lib/client.js'),source=fs.readFileSync(path.join(__dirname,'src/calendar.cjs'),'utf8'),client=fs.readFileSync(f,'utf8');
const start=' // ASTRID-CALENDAR-BEGIN\n',end=' // ASTRID-CALENDAR-END\n';
if(client.split(start).length!==2||client.split(end).length!==2)throw Error('Missing calendar module markers');
const code=source.slice(0,source.indexOf("if(typeof module==='object'"));
const result=client.split(start)[0]+start+code+end+client.split(end)[1];
if(process.argv.includes('--check')){if(result!==client){console.error('Embedded calendar out of date');process.exitCode=1}}else fs.writeFileSync(f,result);

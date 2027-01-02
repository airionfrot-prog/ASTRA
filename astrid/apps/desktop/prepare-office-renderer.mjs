/* Reuse the already audited Apache GenOffice Docs browser build in the
 * project's DSH workspace. No download, no proprietary/Enterprise code or
 * new embedded third-party installer. Verify precisely before exposing it.
 */
import {readFile,writeFile,mkdir,copyFile} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {gunzipSync} from 'node:zlib'
import {fileURLToPath} from 'node:url'
import {dirname,resolve,join} from 'node:path'
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../../..'),workspace=join(root,'harness-plugins/dsh-astrid-workspace'),out=join(here,'public/astrid-office-docs')
const source=await readFile(join(workspace,'lib/client.js'),'utf8'),start=source.indexOf('async function unpackStudio()')
if(start<0)throw Error('Verified GenOffice Docs renderer missing')
const m=source.slice(start).match(/atob\('([A-Za-z0-9+/=]+)'\)/),d=JSON.parse(gunzipSync(Buffer.from(m?.[1]||'','base64')))
const expected={js:'0ee40d60a2c610d3ade06f3ddc62499b1666419fc2b3487fea3cdc32a40044cf',css:'257965f6c83cd29e031eb5917096e6ea5d854aa6e208abb2dc70ca14d55fc2c0'}
await mkdir(out,{recursive:true})
for(const [k,digest] of Object.entries(expected)){
 if(typeof d[k]!=='string'||createHash('sha256').update(d[k]).digest('hex')!==digest)throw Error('Embedded Docs payload changed; review its exact source and licenses before pinning')
 await writeFile(join(out,'renderer.'+k),d[k])
}
await copyFile(join(workspace,'lib/frid-docs-chrome.css'),join(out,'frid.css'))
await copyFile(join(workspace,'THIRD-PARTY-NOTICES.txt'),join(out,'THIRD-PARTY-NOTICES.txt'))
await copyFile(join(root,'genoffice/LICENSE'),join(out,'GENOFFICE-LICENSE.txt'))
console.log('Verified existing Apache GenOffice Docs browser payload; no downloads.')

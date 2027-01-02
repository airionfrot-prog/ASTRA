/* Bundle exact local PDF.js passive standard fonts and character maps.
 * No CDN, font service, or arbitrary network retrieval. */
import {cp,mkdir,copyFile,readFile} from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
import {dirname,join} from 'node:path'
const here=dirname(fileURLToPath(import.meta.url)),source=join(here,'node_modules/pdfjs-dist'),dest=join(here,'public/astrid-pdf-assets')
const pkg=JSON.parse(await readFile(join(source,'package.json'),'utf8'))
if(pkg.version!=='4.10.38')throw Error('Review new PDF.js asset version before packaging')
await mkdir(dest,{recursive:true})
await cp(join(source,'standard_fonts'),join(dest,'fonts'),{recursive:true})
await cp(join(source,'cmaps'),join(dest,'cmaps'),{recursive:true})
await copyFile(join(source,'LICENSE'),join(dest,'LICENSE.txt'))

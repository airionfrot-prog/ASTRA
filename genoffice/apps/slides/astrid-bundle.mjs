import { build } from 'esbuild'
import { readFile, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = dirname(fileURLToPath(import.meta.url))
const preload = join(root, 'src/preload/index.ts')
const source = (await readFile(preload, 'utf8'))
  .replace("from 'electron'", "from './astrid-browser'")
  .replace("import { installDropOpenBridge } from '@genoffice/electron-utils/drop-open'", '')
  .replace(/^installDropOpenBridge\(\).*$/m, '')
const renderer = join(root, 'out/renderer')
await build({
  stdin: { contents: source, resolveDir: dirname(preload), loader: 'ts', sourcefile: 'astrid-preload.ts' },
  bundle: true,
  platform: 'browser',
  target: 'chrome130',
  outfile: join(renderer, 'astrid-preload.js'),
})
const entry = join(renderer, 'index.html')
let html = await readFile(entry, 'utf8')
if (!html.includes('./astrid-preload.js')) html = html.replace('<script type="module"', '<script src="./astrid-preload.js"></script>\n    <script type="module"')
if (!html.includes('./astrid-theme.css')) html = html.replace('</head>', '  <link rel="stylesheet" href="./astrid-theme.css">\n  </head>')
await writeFile(entry, html)
await writeFile(join(renderer,'astrid-theme.css'),await readFile(join(root,'astrid-theme.css')))

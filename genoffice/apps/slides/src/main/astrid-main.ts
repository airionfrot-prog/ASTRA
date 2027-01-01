import { app, BrowserWindow, ipcMain } from 'electron'
import { randomBytes } from 'node:crypto'
import { createServer } from 'node:http'
import { createReadStream } from 'node:fs'
import { mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { extname, join, resolve, sep } from 'node:path'
import { createInterface } from 'node:readline'
import { createConnection } from 'node:net'
import { setUiLang } from '@genoffice/i18n'
import { openAndBuild, registerSlidesIpc } from './slides-main'

const renderer = resolve(__dirname, '../renderer')
const handlers = new Map<string, Function>()
const sessions = new Map<string, {
  win: BrowserWindow
  dir: string
  path: string
  opened: boolean
  messages: unknown[][]
  queue: Promise<unknown>
}>()
const mime: Record<string, string> = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.wasm': 'application/wasm', '.png': 'image/png',
  '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.woff': 'font/woff', '.woff2': 'font/woff2',
  '.ttf': 'font/ttf', '.ogg': 'audio/ogg', '.mp3': 'audio/mpeg',
}
const denied = new Set([
  'slides:open', 'slides:open-path', 'slides:save-as', 'slides:recent',
  'slides:export-pdf', 'slides:export-images', 'slides:export-video',
  'slides:open-recent', 'slides:save-as-template', 'slides:save-picture',
])
const sendFromRenderer = new Set(['slides:autosave-pref', 'slides:command-state', 'slides:close-save-result'])

function decode(_key: string, value: any) {
  return value && typeof value.$bytes === 'string' ? Uint8Array.from(Buffer.from(value.$bytes, 'base64')) : value
}
function encode(_key: string, value: any) {
  if (value instanceof Uint8Array || value instanceof ArrayBuffer) {
    return { $bytes: Buffer.from(value instanceof Uint8Array ? value : new Uint8Array(value)).toString('base64') }
  }
  if (value?.type === 'Buffer' && Array.isArray(value.data)) {
    return { $bytes: Buffer.from(value.data).toString('base64') }
  }
  return value
}

app.setPath('userData', join(app.getPath('appData'), 'ASTRID Slides'))
app.on('window-all-closed', () => {})

async function closeSession(token: string) {
  const session = sessions.get(token)
  if (!session) return
  sessions.delete(token)
  await session.queue.catch(() => {})
  if (!session.win.isDestroyed()) session.win.destroy()
  await rm(session.dir, { recursive: true, force: true })
}

void app.whenReady().then(async () => {
  setUiLang('ru')
  const originalHandle = ipcMain.handle
  ipcMain.handle = function (channel, handler) {
    handlers.set(channel, handler)
    return originalHandle.call(this, channel, handler)
  }
  registerSlidesIpc()
  ipcMain.handle = originalHandle

  const server = createServer(async (req, res) => {
    const reply = (data: unknown, status = 200) => {
      res.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' })
      res.end(JSON.stringify(data, encode))
    }
    try {
      const [, token, ...parts] = (req.url || '').split('?')[0].split('/')
      const session = sessions.get(token)
      if (!session) return reply({ error: 'Сеанс закрыт' }, 404)
      const asset = parts.join('/')
      if (req.method === 'POST' && asset === 'rpc') {
        if (req.headers['x-astrid-slides'] !== '1') return reply({ error: 'Forbidden' }, 403)
        const chunks: Buffer[] = []
        let length = 0
        for await (const chunk of req) {
          if ((length += chunk.length) > 40 * 1024 * 1024) return reply({ error: 'Слишком большой запрос' }, 413)
          chunks.push(chunk)
        }
        const { channel, args = [] } = JSON.parse(Buffer.concat(chunks).toString(), decode)
        const run = async () => {
          const sender = session.win.webContents
          const event = { sender, senderFrame: sender.mainFrame }
          if (channel === 'astrid:events') return session.messages.splice(0)
          if (channel === 'app:get-theme') return 'dark'
          if (channel === 'app:get-language') return 'ru'
          if (channel === 'slides:recent') return []
          if (channel === 'slides:consume-pending-open') {
            if (session.opened) return null
            const opened = await openAndBuild(sender, session.path, Number(args[0]) || 1280)
            session.opened = true
            return { ...opened, path: 'Workspace.pptx' }
          }
          if (sendFromRenderer.has(channel)) {
            ipcMain.emit(channel, event, ...args)
            return null
          }
          if (denied.has(channel) || !channel.startsWith('slides:') || !handlers.has(channel)) return null
          const value = await handlers.get(channel)!(event, ...args)
          if (channel === 'slides:save' && value?.ok) {
            return { ...value, path: 'Workspace.pptx', astridPptx: new Uint8Array(await readFile(session.path)) }
          }
          return value
        }
        if (channel === 'astrid:events') return reply(session.messages.splice(0))
        const action = session.queue.then(run)
        session.queue = action.catch(() => {})
        return reply({ value: await action })
      }
      if (req.method !== 'GET') return reply({ error: 'Method not allowed' }, 405)
      const file = resolve(renderer, asset || 'index.html')
      if (!file.startsWith(renderer + sep)) return reply({ error: 'Not found' }, 404)
      const info = await stat(file)
      if (!info.isFile()) return reply({ error: 'Not found' }, 404)
      res.writeHead(200, {
        'Content-Type': mime[extname(file)] || 'application/octet-stream',
        'Cache-Control': asset.startsWith('assets/') ? 'private, max-age=3600' : 'no-store',
        'Referrer-Policy': 'no-referrer',
      })
      createReadStream(file).pipe(res)
    } catch (error) {
      if (!res.headersSent) reply({ error: String(error) }, 500)
      else res.destroy()
    }
  })
  await new Promise<void>(ready => server.listen(0, '127.0.0.1', ready))
  const address = server.address()
  if (!address || typeof address === 'string') throw Error('Slides server unavailable')

  const pipe = process.argv.find(arg => arg.startsWith('--astrid-pipe='))?.slice(14)
  if (!pipe) { app.quit(); return }
  const connection = createConnection(pipe)
  connection.on('error', () => app.quit())
  const requests = createInterface({ input: connection })
  requests.on('line', async line => {
    let id: string | undefined
    try {
      const command = JSON.parse(line)
      id = command.id
      if (command.action === 'close') {
        await closeSession(command.token)
        return
      }
      if (command.action !== 'open' || sessions.size >= 12) throw Error('Слишком много открытых презентаций')
      const token = randomBytes(24).toString('hex')
      const dir = await mkdtemp(join(tmpdir(), 'astrid-slides-'))
      const path = join(dir, 'Workspace.pptx')
      try {
        await writeFile(path, Buffer.from(command.bytes, 'base64'))
        const win = new BrowserWindow({ show: false, webPreferences: { sandbox: true } })
        const messages: unknown[][] = []
        win.webContents.send = (channel, ...args) => {
          if (messages.length >= 100) messages.shift()
          messages.push([channel, ...args])
        }
        sessions.set(token, { win, dir, path, opened: false, messages, queue: Promise.resolve() })
        connection.write(JSON.stringify({ id, url: 'http://127.0.0.1:' + address.port + '/' + token + '/', token }) + '\n')
      } catch (error) {
        await rm(dir, { recursive: true, force: true })
        throw error
      }
    } catch (error) {
      connection.write(JSON.stringify({ id, error: String(error) }) + '\n')
    }
  })
  requests.on('close', () => {
    void Promise.allSettled([...sessions.keys()].map(closeSession)).finally(() => app.quit())
  })
})

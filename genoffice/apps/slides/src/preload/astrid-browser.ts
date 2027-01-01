const listeners = new Map<string, Set<(...args: any[]) => void>>()
const pendingSaves = new Map<string, (error?: string) => void>()
const parentOrigin = document.referrer ? new URL(document.referrer).origin : '*'
const channelId = location.pathname.split('/')[1]

function messageParent(data: object, transfer: Transferable[] = []) {
  window.parent.postMessage({ ...data, channelId }, parentOrigin === 'null' ? '*' : parentOrigin, transfer)
}

window.addEventListener('message', event => {
  if (event.source !== window.parent || event.data?.channelId !== channelId) return
  if (parentOrigin !== '*' && parentOrigin !== 'null' && event.origin !== parentOrigin) return
  if (event.data.type === 'astrid-slides-saved') {
    pendingSaves.get(event.data.requestId)?.(event.data.error)
  }
  if (event.data.type === 'astrid-slides-flush') {
    void (window as any).astridSlidesFlush?.().then((ok: boolean) => {
      messageParent({ type: 'astrid-slides-flushed', requestId: event.data.requestId, ok })
    }, () => messageParent({ type: 'astrid-slides-flushed', requestId: event.data.requestId, ok: false }))
  }
})

async function rpc(channel: string, args: any[] = []) {
  const response = await fetch('./rpc', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Astrid-Slides': '1' },
    body: JSON.stringify({ channel, args }, (_key, value) => {
      if (value instanceof ArrayBuffer) return { $bytes: new Uint8Array(value).toBase64() }
      if (value instanceof Uint8Array) return { $bytes: value.toBase64() }
      return value
    }),
  })
  const data = JSON.parse(await response.text(), (_key, value) =>
    value && typeof value.$bytes === 'string' ? Uint8Array.fromBase64(value.$bytes) : value)
  if (!response.ok) throw Error(data.error || 'GenOffice Slides недоступен')
  return data
}

async function persist(bytes: Uint8Array) {
  const requestId = crypto.randomUUID()
  await new Promise<void>((complete, fail) => {
    const timer = setTimeout(() => {
      pendingSaves.delete(requestId)
      fail(Error('Workspace не подтвердил сохранение'))
    }, 25000)
    pendingSaves.set(requestId, error => {
      clearTimeout(timer)
      pendingSaves.delete(requestId)
      if (error) fail(Error(error))
      else complete()
    })
    messageParent({ type: 'astrid-slides-save', requestId, bytes: bytes.buffer }, [bytes.buffer])
  })
}

export const ipcRenderer = {
  async invoke(channel: string, ...args: unknown[]) {
    if (channel.startsWith('ai:') || channel.startsWith('project:')) return null
    if (channel === 'slides:save-as') {
      const saved = await ipcRenderer.invoke('slides:save')
      if (saved?.ok) messageParent({ type: 'astrid-slides-download' })
      return saved
    }
    if (channel === 'slides:show-fullscreen') {
      if (args[0]) await document.documentElement.requestFullscreen().catch(() => {})
      else if (document.fullscreenElement) await document.exitFullscreen().catch(() => {})
      return null
    }
    const { value } = await rpc(channel, args)
    if (channel === 'slides:save' && value?.ok && value.astridPptx) {
      const { astridPptx, ...result } = value
      try {
        await persist(astridPptx)
        return result
      } catch (error) {
        return { ok: false, error: String(error) }
      }
    }
    return value
  },
  send(channel: string, ...args: unknown[]) {
    if (['slides:autosave-pref', 'slides:close-save-result', 'slides:command-state'].includes(channel)) {
      void rpc(channel, args).catch(() => {})
    }
  },
  on(channel: string, fn: (...args: any[]) => void) {
    if (!listeners.has(channel)) listeners.set(channel, new Set())
    listeners.get(channel)!.add(fn)
  },
  removeListener(channel: string, fn: (...args: any[]) => void) {
    listeners.get(channel)?.delete(fn)
  },
}

export const contextBridge = {
  exposeInMainWorld(name: string, api: unknown) {
    Object.defineProperty(window, name, { value: api, configurable: true })
  },
}
export const webUtils = { getPathForFile: () => '' }

async function poll() {
  try {
    const messages = await rpc('astrid:events')
    for (const [channel, ...args] of messages) {
      for (const listener of listeners.get(channel) || []) listener(null, ...args)
    }
    setTimeout(poll, 350)
  } catch {
    setTimeout(poll, 1500)
  }
}
void poll()

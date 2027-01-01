import { MOOD_DURATION, type LightMode, type PetMood } from './moods'

export const SETTINGS_KEY = 'dsh.pixel-mini.v1'

export interface PixelSettings {
  overlay: boolean
  x: number | null
  y: number | null
  light: LightMode
}

export interface PixelSnapshot {
  settings: PixelSettings
  autoMood: PetMood
  /** The mood currently shown in the 3D scenes and in the overlay. */
  mood: PetMood
  /** Present while a manual reaction is owning the expression. */
  manual: PetMood | null
  manualUntil: number
}

interface StatusFact {
  running: boolean | undefined
  failed: boolean | undefined
}

interface StatusLike {
  running?: boolean
  pendingInteraction?: unknown
  completionFailed?: boolean
}

const DEFAULT_SETTINGS: PixelSettings = { overlay: true, x: null, y: null, light: 'dusk' }
const INITIAL: PixelSnapshot = {
  settings: DEFAULT_SETTINGS,
  autoMood: 'idle',
  mood: 'idle',
  manual: null,
  manualUntil: 0,
}

let current: PixelSnapshot = INITIAL
let listeners = new Set<() => void>()
let attached = false
let manualTimer: ReturnType<typeof setTimeout> | undefined
let previousStatuses = new Map<string, StatusFact>()
let storageListener: ((event: StorageEvent) => void) | undefined

function emit() {
  for (const listener of [...listeners]) listener()
}

function replace(next: PixelSnapshot) {
  current = next
  emit()
}

function validLight(value: unknown): value is LightMode {
  return value === 'dusk' || value === 'dawn' || value === 'night'
}

function parseSettings(raw: string | null): PixelSettings | null {
  if (!raw) return null
  try {
    const value = JSON.parse(raw) as Partial<PixelSettings>
    return {
      overlay: typeof value.overlay === 'boolean' ? value.overlay : DEFAULT_SETTINGS.overlay,
      x: typeof value.x === 'number' && Number.isFinite(value.x) ? value.x : null,
      y: typeof value.y === 'number' && Number.isFinite(value.y) ? value.y : null,
      light: validLight(value.light) ? value.light : DEFAULT_SETTINGS.light,
    }
  } catch {
    return null
  }
}

function persist(settings: PixelSettings) {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings))
  } catch {
    // A private or quota-limited browser still gets the in-memory companion.
  }
}

function clearManualTimer() {
  if (manualTimer !== undefined) {
    clearTimeout(manualTimer)
    manualTimer = undefined
  }
}

function scheduleManualEnd(until: number) {
  clearManualTimer()
  manualTimer = setTimeout(() => {
    if (!current.manual || current.manualUntil > Date.now()) return
    replace({ ...current, manual: null, manualUntil: 0, mood: current.autoMood })
  }, Math.max(0, until - Date.now()))
}

function withManual(state: PixelSnapshot, mood: PetMood, duration: number): PixelSnapshot {
  const until = Date.now() + duration
  scheduleManualEnd(until)
  return { ...state, mood, manual: mood, manualUntil: until }
}

export const pixelStore = {
  subscribe(listener: () => void) {
    listeners.add(listener)
    return () => listeners.delete(listener)
  },

  getSnapshot() {
    return current
  },

  attach() {
    if (attached) return () => {}
    attached = true
    previousStatuses = new Map()
    try {
      const loaded = parseSettings(localStorage.getItem(SETTINGS_KEY))
      if (loaded) current = { ...current, settings: loaded }
    } catch {
      // ignore storage access failures
    }
    storageListener = (event) => {
      if (event.key !== SETTINGS_KEY) return
      const settings = parseSettings(event.newValue)
      if (settings) current = { ...current, settings }
      emit()
    }
    window.addEventListener('storage', storageListener)
    return () => {
      window.removeEventListener('storage', storageListener as (event: StorageEvent) => void)
      clearManualTimer()
      attached = false
      storageListener = undefined
    }
  },

  updateSettings(patch: Partial<PixelSettings>) {
    const settings = { ...current.settings, ...patch }
    persist(settings)
    replace({ ...current, settings })
  },

  /** User-triggered reaction (pat, gallery, quick action). */
  react(mood: PetMood, duration = MOOD_DURATION[mood]) {
    replace(withManual(current, mood, duration))
  },

  setAutoMood(mood: PetMood) {
    if (current.autoMood === mood) return
    const next: PixelSnapshot = { ...current, autoMood: mood }
    if (!next.manual || next.manualUntil <= Date.now()) {
      next.manual = null
      next.manualUntil = 0
      next.mood = mood
    }
    replace(next)
  },

  /**
   * Derive a companion reaction from DSH session status. Called from the
   * components that receive the host's useSessionStatus selector hook.
   * It never writes to a session and only remembers transition flags.
   */
  observeStatuses(statuses: ReadonlyMap<string, StatusLike> | undefined) {
    if (!statuses) return
    let anyRunning = false
    let anyPending = false
    let anyEnded = false
    let anyFailed = false
    const nextPrevious = new Map<string, StatusFact>()
    for (const [id, status] of statuses) {
      const was = previousStatuses.get(id)
      if (status.running) anyRunning = true
      if (status.pendingInteraction) anyPending = true
      if (was?.running === true && status.running === false) {
        anyEnded = true
        if (status.completionFailed) anyFailed = true
      }
      nextPrevious.set(id, { running: status.running, failed: status.completionFailed })
    }
    // A running Session can leave the table when it is archived. Treat that
    // just like a completed run so the companion still acknowledges it.
    for (const [id, was] of previousStatuses) {
      if (was.running === true && !statuses.has(id)) {
        anyEnded = true
        if (was.failed) anyFailed = true
      }
    }
    previousStatuses = nextPrevious

    const auto: PetMood = anyPending ? 'curious' : anyRunning ? 'think' : 'idle'
    let next: PixelSnapshot = current
    if (current.autoMood !== auto) {
      next = { ...next, autoMood: auto }
      if (!next.manual || next.manualUntil <= Date.now()) {
        next = { ...next, manual: null, manualUntil: 0, mood: auto }
      }
    }
    if (anyEnded && !anyRunning && !anyPending) {
      next = withManual(next, anyFailed ? 'error' : 'done', MOOD_DURATION[anyFailed ? 'error' : 'done'])
    }
    if (next !== current) replace(next)
  },
}

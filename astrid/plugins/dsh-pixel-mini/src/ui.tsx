import React from 'react'
import { createIslandWorld, type IslandWorld } from './island'
import { createFloatingPet, type FloatingPet } from './overlay-pet'
import { LIGHT_MODES, PET_MOODS, type PetMood } from './moods'
import { pixelStore, type PixelSnapshot } from './store'
import { FACE_SVG } from './generated/faces'

const { useState, useEffect, useRef, useMemo, useCallback, useSyncExternalStore } = React

const FACE_URLS: Record<string, string> = Object.fromEntries(
  Object.entries(FACE_SVG).map(([mood, svg]) => [mood, `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`]),
)

const subscribePixel = (listener: () => void) => {
  const unsubscribe = pixelStore.subscribe(listener)
  return () => { unsubscribe() }
}
const getPixelSnapshot = () => pixelStore.getSnapshot()

function usePixelSnapshot(): PixelSnapshot {
  return useSyncExternalStore(subscribePixel, getPixelSnapshot, getPixelSnapshot)
}

function useTranslate(ctx: any) {
  useSyncExternalStore(
    useCallback((listener: () => void) => ctx.locale.subscribe(listener), [ctx]),
    useCallback(() => ctx.locale.getLocale(), [ctx]),
  )
  return useMemo(() => ctx.locale.bind('pixelMini') as (key: string) => string, [ctx])
}

function FaceImage({ mood, className }: { mood: PetMood; className?: string }) {
  return (
    <img
      className={className}
      src={FACE_URLS[mood] || FACE_URLS.idle}
      alt=""
      aria-hidden="true"
      draggable={false}
    />
  )
}

const ICONS: Record<string, string> = {
  plus: 'M12 5v14M5 12h14',
  minus: 'M5 12h14',
  reset: 'M4 4v6h6M5.6 15.5A7.5 7.5 0 1 0 6 7.5L4 10',
  heart: 'M12 20s-7.2-4.4-7.2-10.1A4.1 4.1 0 0 1 12 7.2a4.1 4.1 0 0 1 7.2 2.7C19.2 15.6 12 20 12 20Z',
  sparkle: 'm12 3 2.2 5.9L20 11l-5.8 2.1L12 19l-2.2-5.9L4 11l5.8-2.1L12 3ZM19 2v5m-2.5-2.5h5',
  close: 'M6 6l12 12M18 6 6 18',
  external: 'M9 15 20 4M14 4h6v6M19 14v5H5V5h5',
  drag: 'M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01',
}

function Icon({ name, size = 18 }: { name: string; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={ICONS[name] || ICONS.close} />
    </svg>
  )
}

function captionFor(snapshot: PixelSnapshot, t: (key: string) => string) {
  if (snapshot.manual) return t(`pet.${snapshot.mood}`)
  if (snapshot.mood === 'think') return t('mode.think')
  if (snapshot.mood === 'curious') return t('mode.curious')
  return t('mode.idle')
}

function overlayCaption(snapshot: PixelSnapshot, t: (key: string) => string) {
  if (snapshot.manual) return t(`pet.${snapshot.mood}`)
  if (snapshot.mood === 'think') return t('mode.think')
  if (snapshot.mood === 'curious') return t('mode.curious')
  return null
}

function moodTone(mood: PetMood) {
  if (mood === 'error' || mood === 'angry') return 'error'
  if (mood === 'done' || mood === 'happy' || mood === 'love') return 'success'
  if (mood === 'curious' || mood === 'wow' || mood === 'load') return 'warn'
  if (mood === 'sleep' || mood === 'tired' || mood === 'sad' || mood === 'shy') return 'idle'
  return 'brand'
}

function PixelPanelIcon({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <rect x="4.2" y="4.6" width="15.6" height="14.8" rx="5" stroke="currentColor" strokeWidth="1.65" />
      <rect x="7.4" y="8.2" width="9.2" height="7" rx="2.3" fill="currentColor" opacity=".16" />
      <g fill="currentColor">
        <rect x="9.2" y="9.7" width="1.9" height="2" rx=".45" />
        <rect x="12.9" y="9.7" width="1.9" height="2" rx=".45" />
        <rect x="9.2" y="12.4" width="1.9" height="1.2" rx=".4" />
        <rect x="12.9" y="12.4" width="1.9" height="1.2" rx=".4" />
      </g>
      <rect x="19.2" y="8.8" width="1.5" height="5.5" rx=".75" fill="currentColor" opacity=".75" />
    </svg>
  )
}

function IslandStage({
  mood, lighting, caption, onPat, onCall, t,
}: {
  mood: PetMood
  lighting: 'dusk' | 'dawn' | 'night'
  caption: string
  onPat: () => void
  onCall: () => void
  t: (key: string) => string
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const wrapRef = useRef<HTMLDivElement>(null)
  const worldRef = useRef<IslandWorld | null>(null)
  const moodRef = useRef(mood)
  const lightingRef = useRef(lighting)
  moodRef.current = mood
  lightingRef.current = lighting
  const [state, setState] = useState<'loading' | 'ready' | 'failed'>('loading')
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    let animation = 0
    let world: IslandWorld | null = null
    animation = requestAnimationFrame(() => {
      if (cancelled || !canvasRef.current) return
      try {
        world = createIslandWorld(canvasRef.current, { lighting: lightingRef.current })
        world.setMood(moodRef.current)
        worldRef.current = world
        if (!cancelled) setState('ready')
      } catch (cause) {
        if (cancelled) return
        setError(cause instanceof Error ? cause.message : String(cause))
        setState('failed')
      }
    })
    return () => {
      cancelled = true
      cancelAnimationFrame(animation)
      worldRef.current = null
      world?.dispose()
    }
  }, [])

  useEffect(() => {
    if (state === 'ready') worldRef.current?.setMood(mood)
  }, [mood, state])

  useEffect(() => {
    if (state === 'ready') worldRef.current?.setLighting(lighting)
  }, [lighting, state])

  function handleKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    if (event.target !== event.currentTarget) return
    if (worldRef.current?.handleKey(event.key, event.shiftKey)) event.preventDefault()
  }

  return (
    <section className="pm-stage" aria-label={t('stage.a11y')}>
      <div
        ref={wrapRef}
        className="pm-canvas-wrap"
        tabIndex={state === 'ready' ? 0 : -1}
        onKeyDown={handleKeyDown}
        aria-label={t('stage.a11y')}
        aria-describedby="pm-stage-help"
      >
        <canvas ref={canvasRef} aria-hidden="true" />
      </div>
      <div className="pm-stage-badge">
        <small>{t('stage.badgeHint')}</small>
        <strong>{t('stage.badge')}</strong>
      </div>
      <div className="pm-stage-hint" id="pm-stage-help">
        <Icon name="drag" size={15} />
        <span>{t('stage.hint')}</span>
      </div>
      <div className="pm-stage-tools">
        <button type="button" aria-label={t('stage.zoomIn')} title={t('stage.zoomIn')} onClick={() => worldRef.current?.zoomBy(0.88)} disabled={state !== 'ready'}>
          <Icon name="plus" />
        </button>
        <button type="button" aria-label={t('stage.zoomOut')} title={t('stage.zoomOut')} onClick={() => worldRef.current?.zoomBy(1.14)} disabled={state !== 'ready'}>
          <Icon name="minus" />
        </button>
        <button type="button" aria-label={t('stage.reset')} title={t('stage.reset')} onClick={() => worldRef.current?.resetView()} disabled={state !== 'ready'}>
          <Icon name="reset" />
        </button>
      </div>
      {state === 'ready' && (
        <div className="pm-stage-dock">
          <FaceImage mood={mood} className="pm-dock-face" />
          <div className="pm-dock-caption">
            <small>{t('pet.now')}</small>
            <strong>{caption}</strong>
          </div>
          <div className="pm-dock-actions">
            <button type="button" className="pm-art-btn pm-art-btn-primary" onClick={onPat}>
              <Icon name="heart" size={16} />
              <span>{t('actions.pat')}</span>
            </button>
            <button type="button" className="pm-art-btn" onClick={onCall}>
              <Icon name="sparkle" size={16} />
              <span>{t('actions.call')}</span>
            </button>
          </div>
        </div>
      )}
      {state !== 'ready' && (
        <div className="pm-stage-state" role="status">
          <FaceImage mood={mood} className="pm-stage-state-face" />
          {state === 'loading' ? (
            <p>{t('stage.loading')}</p>
          ) : (
            <>
              <p>{t('stage.failed')}</p>
              <small>{t('error.webgl')}</small>
              {error && <code>{error}</code>}
            </>
          )}
        </div>
      )}
    </section>
  )
}

function PixelPage({ ctx, host }: { ctx: any; host: any }) {
  const t = useTranslate(ctx)
  const snapshot = usePixelSnapshot()
  const useSessionStatus = host?.useSessionStatus
  const statuses = useSessionStatus ? useSessionStatus((value: unknown) => value) : undefined
  useEffect(() => {
    pixelStore.observeStatuses(statuses as any)
  }, [statuses])

  const mood = snapshot.mood
  const caption = captionFor(snapshot, t)
  const tone = moodTone(mood)
  const overlayOn = snapshot.settings.overlay
  const lighting = snapshot.settings.light

  function pat() { pixelStore.react('love') }
  function call() { pixelStore.react('happy') }

  return (
    <div className="pm-page">
      <div className="pm-shell">
        <header className="pm-header">
          <div>
            <span className="pm-kicker">{t('page.kicker')}</span>
            <h1>{t('page.title')}</h1>
            <p>{t('page.subtitle')}</p>
          </div>
          <div className="pm-header-chip">
            <span className={`pm-chip-dot pm-tone-${tone}`} aria-hidden="true" />
            <span>{caption}</span>
          </div>
        </header>

        <div className="pm-layout">
          <main className="pm-primary">
            <IslandStage mood={mood} lighting={lighting} caption={caption} onPat={pat} onCall={call} t={t} />

            <section className="pm-card pm-reactions" aria-labelledby="pm-reactions-title">
              <div className="pm-card-head">
                <div>
                  <span className="pm-kicker">18 / PIXEL MINI</span>
                  <h2 id="pm-reactions-title">{t('reactions.title')}</h2>
                </div>
                <span className="pm-count">18</span>
              </div>
              <p className="pm-card-copy">{t('reactions.note')}</p>
              <div className="pm-reactions-grid" role="group" aria-label={t('reactions.group')}>
                {PET_MOODS.map((item) => (
                  <button
                    key={item}
                    type="button"
                    className="pm-reaction"
                    aria-pressed={snapshot.manual === item}
                    title={t(`pet.${item}`)}
                    onClick={() => pixelStore.react(item)}
                  >
                    <FaceImage mood={item} />
                    <span>{t(`pet.${item}`)}</span>
                  </button>
                ))}
              </div>
            </section>
          </main>

          <aside className="pm-side">
            <section className="pm-card pm-pet-card" aria-labelledby="pm-pet-title">
              <div className="pm-pet-head">
                <FaceImage mood={mood} className="pm-pet-face" />
                <div>
                  <span className="pm-kicker">{t('petCard.kind')}</span>
                  <h2 id="pm-pet-title">{t('petCard.title')}</h2>
                </div>
              </div>
              <div className={`pm-now pm-now-${tone}`} role="status" aria-live="polite">
                <span className="pm-now-light" aria-hidden="true" />
                <div>
                  <small>{t('pet.now')}</small>
                  <strong>{caption}</strong>
                  <p>{snapshot.manual ? t('state.manual') : t('mode.help')}</p>
                </div>
              </div>
            </section>

            <section className="pm-card" aria-labelledby="pm-light-title">
              <div className="pm-card-head">
                <h2 id="pm-light-title" className="pm-card-title">{t('light.label')}</h2>
              </div>
              <div className="pm-segmented" role="group" aria-label={t('light.a11y')}>
                {LIGHT_MODES.map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    aria-pressed={lighting === mode}
                    onClick={() => pixelStore.updateSettings({ light: mode })}
                  >
                    {t(`light.${mode}`)}
                  </button>
                ))}
              </div>
            </section>

            <section className="pm-card" aria-labelledby="pm-overlay-title">
              <div className="pm-card-head">
                <h2 id="pm-overlay-title" className="pm-card-title">{t('overlay.title')}</h2>
                <span className="pm-pill">{overlayOn ? t('overlay.on') : t('overlay.off')}</span>
              </div>
              <p className="pm-card-copy">{t('overlay.desc')}</p>
              <button
                type="button"
                role="switch"
                aria-checked={overlayOn}
                className="pm-switch"
                onClick={() => pixelStore.updateSettings({ overlay: !overlayOn })}
              >
                <span>{t('overlay.toggle')}</span>
                <span className="pm-switch-track" aria-hidden="true"><span className="pm-switch-thumb" /></span>
              </button>
              {!overlayOn && <p className="pm-hint">{t('overlay.disabledNote')}</p>}
            </section>

            <section className="pm-card pm-about" aria-labelledby="pm-about-title">
              <h2 id="pm-about-title" className="pm-card-title">{t('world.title')}</h2>
              <p className="pm-card-copy">{t('world.body')}</p>
              <p className="pm-hint">{t('world.local')}</p>
            </section>
          </aside>
        </div>
      </div>
    </div>
  )
}

function FloatingPetCanvas({ mood }: { mood: PetMood }) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const petRef = useRef<FloatingPet | null>(null)
  const moodRef = useRef(mood)
  moodRef.current = mood
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    let animation = 0
    let pet: FloatingPet | null = null
    animation = requestAnimationFrame(() => {
      if (cancelled || !canvasRef.current) return
      try {
        pet = createFloatingPet(canvasRef.current)
        pet.setMood(moodRef.current)
        petRef.current = pet
      } catch {
        if (!cancelled) setFailed(true)
      }
    })
    return () => {
      cancelled = true
      cancelAnimationFrame(animation)
      petRef.current = null
      pet?.dispose()
    }
  }, [])

  useEffect(() => {
    petRef.current?.setMood(mood)
  }, [mood])

  if (failed) return <FaceImage mood={mood} className="pm-float-fallback" />
  return <canvas ref={canvasRef} className="pm-float-canvas" aria-hidden="true" />
}

const FLOAT_MIN_WIDTH = 148
const FLOAT_RESERVED_HEIGHT = 172

function clampFloatPosition(position: { x: number; y: number }) {
  const margin = 10
  const x = Math.max(margin, Math.min(window.innerWidth - FLOAT_MIN_WIDTH - margin, position.x))
  const y = Math.max(margin, Math.min(window.innerHeight - FLOAT_RESERVED_HEIGHT - margin, position.y))
  return { x, y }
}

function defaultFloatPosition() {
  return clampFloatPosition({
    x: window.innerWidth - FLOAT_MIN_WIDTH - 26,
    y: window.innerHeight - FLOAT_RESERVED_HEIGHT - 58,
  })
}

function OverlayPet({
  ctx, snapshot, t,
}: {
  ctx: any
  snapshot: PixelSnapshot
  t: (key: string) => string
}) {
  const [position, setPosition] = useState(() => {
    const { x, y } = snapshot.settings
    return x !== null && y !== null ? clampFloatPosition({ x, y }) : defaultFloatPosition()
  })
  const positionRef = useRef(position)
  positionRef.current = position
  const dragRef = useRef<{
    pointerId: number; startX: number; startY: number; originX: number; originY: number; moved: boolean
  } | null>(null)
  const mood = snapshot.mood
  const caption = overlayCaption(snapshot, t)

  useEffect(() => {
    const onResize = () => setPosition((current) => clampFloatPosition(current))
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  useEffect(() => {
    if (dragRef.current) return
    const { x, y } = snapshot.settings
    if (x !== null && y !== null) setPosition(clampFloatPosition({ x, y }))
  }, [snapshot.settings.x, snapshot.settings.y])

  function pat() { pixelStore.react('love') }
  function openGarden() {
    try { ctx.layout.selectPanel('pixel-mini') } catch { /* the panel may not be registered yet */ }
  }
  function hide() { pixelStore.updateSettings({ overlay: false }) }

  function handlePointerDown(event: React.PointerEvent<HTMLDivElement>) {
    if (event.pointerType === 'mouse' && event.button !== 0) return
    event.currentTarget.setPointerCapture?.(event.pointerId)
    dragRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      originX: positionRef.current.x,
      originY: positionRef.current.y,
      moved: false,
    }
  }

  function handlePointerMove(event: React.PointerEvent<HTMLDivElement>) {
    const drag = dragRef.current
    if (!drag || drag.pointerId !== event.pointerId) return
    const dx = event.clientX - drag.startX
    const dy = event.clientY - drag.startY
    if (!drag.moved && Math.hypot(dx, dy) > 5) drag.moved = true
    if (drag.moved) setPosition(clampFloatPosition({ x: drag.originX + dx, y: drag.originY + dy }))
  }

  function handlePointerUp(event: React.PointerEvent<HTMLDivElement>) {
    const drag = dragRef.current
    if (!drag || drag.pointerId !== event.pointerId) return
    dragRef.current = null
    event.currentTarget.releasePointerCapture?.(event.pointerId)
    if (drag.moved) {
      const next = clampFloatPosition({
        x: drag.originX + (event.clientX - drag.startX),
        y: drag.originY + (event.clientY - drag.startY),
      })
      setPosition(next)
      pixelStore.updateSettings({ x: next.x, y: next.y })
    } else {
      pat()
    }
  }

  function handlePointerCancel() {
    dragRef.current = null
  }

  function handlePetKey(event: React.KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      pat()
    }
  }

  return (
    <div
      className="pm-float"
      style={{ left: `${position.x}px`, top: `${position.y}px` }}
      data-mood={mood}
    >
      <div className="pm-float-pet-wrap">
        <div
          className="pm-float-pet"
          role="button"
          tabIndex={0}
          aria-label={t('overlay.pat')}
          aria-description={t('overlay.drag')}
          title={`${t('overlay.pat')} · ${t('overlay.drag')}`}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerCancel}
          onKeyDown={handlePetKey}
        >
          <FloatingPetCanvas mood={mood} />
        </div>
        <div className="pm-float-tools">
          <button type="button" aria-label={t('overlay.open')} title={t('overlay.open')} onClick={openGarden}>
            <Icon name="external" size={15} />
          </button>
          <button type="button" aria-label={t('overlay.close')} title={t('overlay.close')} onClick={hide}>
            <Icon name="close" size={15} />
          </button>
        </div>
      </div>
      {caption && (
        <div className="pm-float-caption" role="status" aria-live="polite">
          {caption}
        </div>
      )}
    </div>
  )
}

function PixelOverlay({ ctx, host }: { ctx: any; host: any }) {
  const t = useTranslate(ctx)
  const snapshot = usePixelSnapshot()
  const useSessionStatus = host?.useSessionStatus
  const statuses = useSessionStatus ? useSessionStatus((value: unknown) => value) : undefined
  useEffect(() => {
    pixelStore.observeStatuses(statuses as any)
  }, [statuses])
  const usePanelInfo = host?.usePanelInfo
  const activePanel = usePanelInfo ? usePanelInfo((info: any) => info.activePanelId) : null
  if (!snapshot.settings.overlay || activePanel === 'pixel-mini') return null
  return <OverlayPet ctx={ctx} snapshot={snapshot} t={t} />
}

export { PixelPage, PixelOverlay, PixelPanelIcon }

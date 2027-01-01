import * as THREE from 'three'
import { createPetActor, makeGlowTexture } from './pet'
import type { PetMood } from './moods'

export interface FloatingPet {
  setMood(mood: PetMood): void
  dispose(): void
}

/** A tiny transparent WebGL stage for the companion that floats above DSH. */
export function createFloatingPet(canvas: HTMLCanvasElement): FloatingPet {
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' })
  renderer.setClearColor(0x000000, 0)
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.1
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(27, 1, 0.1, 20)
  camera.position.set(0, 0.06, 6.7)
  camera.lookAt(0, 0.02, 0)

  const hemi = new THREE.HemisphereLight(0xfff6ef, 0x382b49, 2.35)
  scene.add(hemi)
  const key = new THREE.DirectionalLight(0xfff1e2, 3.4)
  key.position.set(-2.6, 3.2, 4.2)
  scene.add(key)
  const pink = new THREE.DirectionalLight(0xff9bc4, 1.1)
  pink.position.set(3.4, -1.2, 2.6)
  scene.add(pink)

  const auraMaterial = new THREE.SpriteMaterial({
    map: makeGlowTexture('rgba(255,190,220,1)', 'rgba(255,190,220,0)'),
    color: 0xffffff, transparent: true, opacity: 0.24, depthWrite: false,
    blending: THREE.AdditiveBlending, toneMapped: false,
  })
  const aura = new THREE.Sprite(auraMaterial)
  aura.position.set(0, 0.02, -1)
  aura.scale.set(3.8, 3.2, 1)
  scene.add(aura)

  const actor = createPetActor({ shadows: false })
  actor.root.scale.setScalar(1.04)
  scene.add(actor.root)

  let disposed = false
  let frame = 0
  let last = performance.now()
  let time = 0
  let targetX = 0
  let targetY = 0
  let pointerX = 0
  let pointerY = 0
  let accumulated = 0
  let reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
  const onMotion = (event: MediaQueryListEvent) => { reduced = event.matches }
  motionQuery.addEventListener?.('change', onMotion)

  function resize() {
    const rect = canvas.getBoundingClientRect()
    if (rect.width < 2 || rect.height < 2) return
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(rect.width, rect.height, false)
    camera.aspect = rect.width / rect.height
    camera.updateProjectionMatrix()
  }
  const observer = new ResizeObserver(resize)
  observer.observe(canvas)
  resize()

  const onMove = (event: PointerEvent) => {
    const rect = canvas.getBoundingClientRect()
    targetX = ((event.clientX - rect.left) / rect.width) * 2 - 1
    targetY = ((event.clientY - rect.top) / rect.height) * 2 - 1
  }
  const onLeave = () => { targetX = 0; targetY = 0 }
  canvas.addEventListener('pointermove', onMove)
  canvas.addEventListener('pointerleave', onLeave)

  function loop(now: number) {
    if (disposed) return
    frame = requestAnimationFrame(loop)
    const elapsed = Math.min(now - last, 60)
    last = now
    accumulated += elapsed
    if (accumulated < 30 || document.visibilityState === 'hidden') return
    const dt = Math.min(accumulated / 1000, 0.05)
    accumulated = 0
    time += dt
    pointerX += (targetX - pointerX) * (1 - Math.exp(-5 * dt))
    pointerY += (targetY - pointerY) * (1 - Math.exp(-5 * dt))
    actor.update(time, dt, pointerX, pointerY, reduced)
    auraMaterial.opacity = reduced ? 0.2 : 0.21 + Math.sin(time * 1.1) * 0.035
    renderer.render(scene, camera)
  }
  frame = requestAnimationFrame(loop)

  return {
    setMood(mood) {
      actor.setMood(mood)
    },
    dispose() {
      if (disposed) return
      disposed = true
      cancelAnimationFrame(frame)
      observer.disconnect()
      motionQuery.removeEventListener?.('change', onMotion)
      canvas.removeEventListener('pointermove', onMove)
      canvas.removeEventListener('pointerleave', onLeave)
      actor.dispose()
      auraMaterial.map?.dispose()
      auraMaterial.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
    },
  }
}

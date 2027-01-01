import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import type { PetMood } from './moods'

/**
 * Pixel patterns traced from the 18 Pixel Mini SVGs in ASTRID Design System 1.0.
 * Each eye is a 3 × 4 grid. A falling row reads from top to bottom.
 */
const EYES: Record<PetMood, [string[], string[]]> = {
  idle: [['###', '###', '###', '###'], ['###', '###', '###', '###']],
  happy: [['.#.', '#.#', '...', '...'], ['.#.', '#.#', '...', '...']],
  curious: [['.#.', '###', '###', '.#.'], ['###', '###', '###', '###']],
  wow: [['###', '#.#', '#.#', '###'], ['###', '#.#', '#.#', '###']],
  wink: [['###', '###', '###', '###'], ['...', '###', '...', '...']],
  shy: [['...', '.#.', '...', '...'], ['...', '.#.', '...', '...']],
  sad: [['#..', '.#.', '..#', '...'], ['..#', '.#.', '#..', '...']],
  angry: [['#..', '.#.', '..#', '...'], ['..#', '.#.', '#..', '...']],
  tired: [['...', '###', '...', '...'], ['...', '###', '...', '...']],
  sleep: [['...', '###', '...', '...'], ['...', '###', '...', '...']],
  listen: [['.#.', '###', '###', '.#.'], ['.#.', '###', '###', '.#.']],
  talk: [['###', '###', '###', '###'], ['###', '###', '###', '###']],
  think: [['...', '.#.', '...', '...'], ['.#.', '###', '###', '.#.']],
  done: [['..#', '..#', '#.#', '.#.'], ['..#', '..#', '#.#', '.#.']],
  error: [['#.#', '.#.', '#.#', '...'], ['#.#', '.#.', '#.#', '...']],
  search: [['###', '#.#', '#.#', '###'], ['.#.', '###', '###', '.#.']],
  love: [['#.#', '###', '###', '.#.'], ['#.#', '###', '###', '.#.']],
  load: [['...', '.#.', '...', '...'], ['...', '.#.', '...', '...']],
}

const ROWS = 4
const COLS = 3
const PITCH = 0.061
const CELL = 0.051
const EYE_X = 0.30
const EYE_Y = 0.16
const SCREEN_Y = 0.09
const SCREEN_Z = 0.334

const ACCENT_TARGET: Record<PetMood, number> = {
  idle: 0.35,
  happy: 1.2,
  curious: 0.6,
  wow: 1.1,
  wink: 1.4,
  shy: 0.55,
  sad: 0.35,
  angry: 2.4,
  tired: 0.3,
  sleep: 0.18,
  listen: 2.4,
  talk: 1.1,
  think: 2.0,
  done: 2.0,
  error: 2.2,
  search: 1.6,
  love: 1.8,
  load: 1.8,
}

export interface PetActor {
  /** Position/rotate this group in the parent scene (world path or overlay origin). */
  root: THREE.Group
  setMood(mood: PetMood): void
  update(time: number, delta: number, pointerX: number, pointerY: number, reducedMotion?: boolean): void
  dispose(): void
}

function radialTexture(inner: string, outer: string, size = 128) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size
  const context = canvas.getContext('2d')!
  const gradient = context.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
  gradient.addColorStop(0, inner)
  gradient.addColorStop(0.38, inner.replace(/,[^,]+\)$/, ',0.45)'))
  gradient.addColorStop(1, outer)
  context.fillStyle = gradient
  context.fillRect(0, 0, size, size)
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
}

export function makeGlowTexture(inner = 'rgba(255,255,255,1)', outer = 'rgba(255,255,255,0)') {
  return radialTexture(inner, outer)
}

function letterTexture(letter: string) {
  const canvas = document.createElement('canvas')
  canvas.width = 96
  canvas.height = 96
  const context = canvas.getContext('2d')!
  context.clearRect(0, 0, 96, 96)
  context.font = '700 62px system-ui, sans-serif'
  context.textAlign = 'center'
  context.textBaseline = 'middle'
  context.fillStyle = 'rgba(240, 235, 244, .9)'
  context.fillText(letter, 48, 52)
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
}

export function createPetActor(options: { shadows?: boolean } = {}): PetActor {
  const root = new THREE.Group()
  root.name = 'Pixel Mini'
  const rig = new THREE.Group()
  rig.name = 'Pixel Mini rig'
  root.add(rig)

  const disposables: { dispose(): void }[] = []
  const track = <T extends { dispose(): void }>(resource: T): T => {
    disposables.push(resource)
    return resource
  }

  const ceramic = track(new THREE.MeshPhysicalMaterial({
    color: 0xf3efea,
    roughness: 0.32,
    metalness: 0.03,
    clearcoat: 0.72,
    clearcoatRoughness: 0.24,
  }))
  const ceramicShade = track(new THREE.MeshStandardMaterial({
    color: 0xb9b6bd,
    roughness: 0.52,
    metalness: 0.14,
  }))
  const screen = track(new THREE.MeshPhysicalMaterial({
    color: 0x050507,
    roughness: 0.15,
    metalness: 0.3,
    clearcoat: 0.9,
    clearcoatRoughness: 0.12,
  }))
  const eyeMat = track(new THREE.MeshStandardMaterial({
    color: 0xfffaf0,
    emissive: 0xfff1d6,
    emissiveIntensity: 2.3,
    roughness: 0.42,
    metalness: 0.0,
  }))
  const accentMat = track(new THREE.MeshStandardMaterial({
    color: 0xff5148,
    emissive: 0xff2e25,
    emissiveIntensity: 0.35,
    roughness: 0.36,
    metalness: 0.1,
  }))
  const buttonMat = track(new THREE.MeshStandardMaterial({
    color: 0xc8c5cc,
    roughness: 0.38,
    metalness: 0.28,
  }))
  const grilleMat = track(new THREE.MeshStandardMaterial({
    color: 0x666672,
    roughness: 0.45,
    metalness: 0.35,
  }))

  const bodyGeometry = track(new RoundedBoxGeometry(1.72, 1.42, 0.58, 7, 0.28))
  const backGeometry = track(new RoundedBoxGeometry(1.77, 1.46, 0.54, 7, 0.28))
  const screenGeometry = track(new RoundedBoxGeometry(1.42, 1.03, 0.06, 5, 0.022))
  const cellGeometry = track(new RoundedBoxGeometry(CELL, CELL, 0.026, 2, 0.009))
  const dotGeometry = track(new THREE.SphereGeometry(0.022, 10, 8))
  const barGeometry = track(new RoundedBoxGeometry(0.2, 0.052, 0.02, 2, 0.022))

  const back = new THREE.Mesh(backGeometry, ceramicShade)
  back.position.set(-0.075, 0.048, -0.035)
  rig.add(back)

  const body = new THREE.Mesh(bodyGeometry, ceramic)
  rig.add(body)

  const glass = new THREE.Mesh(screenGeometry, screen)
  glass.position.set(0, SCREEN_Y, 0.295)
  rig.add(glass)

  const eyeCells: THREE.Mesh[][] = []
  for (const side of [-1, 1] as const) {
    const cells: THREE.Mesh[] = []
    for (let row = 0; row < ROWS; row++) {
      for (let col = 0; col < COLS; col++) {
        const cell = new THREE.Mesh(cellGeometry, eyeMat)
        cell.position.set(
          side * EYE_X + (col - (COLS - 1) / 2) * PITCH,
          EYE_Y + ((ROWS - 1) / 2 - row) * PITCH,
          SCREEN_Z,
        )
        rig.add(cell)
        cells.push(cell)
      }
    }
    eyeCells.push(cells)
  }

  for (let i = 0; i < 7; i++) {
    const hole = new THREE.Mesh(dotGeometry, grilleMat)
    hole.scale.set(1, 0.95, 0.5)
    hole.position.set(-0.24 + i * 0.08, -0.56, 0.293)
    rig.add(hole)
  }

  const sideButton = new THREE.Mesh(track(new RoundedBoxGeometry(0.086, 0.43, 0.19, 3, 0.04)), buttonMat)
  sideButton.position.set(0.89, 0.08, 0.01)
  rig.add(sideButton)

  const accentStrip = new THREE.Mesh(track(new RoundedBoxGeometry(0.038, 0.17, 0.035, 2, 0.018)), accentMat)
  accentStrip.position.set(0.845, -0.03, 0.287)
  rig.add(accentStrip)

  const pin = new THREE.Mesh(track(new THREE.SphereGeometry(0.025, 12, 10)), grilleMat)
  pin.position.set(0.6, -0.56, 0.295)
  rig.add(pin)

  const mouthBar = new THREE.Mesh(barGeometry, eyeMat)
  mouthBar.position.set(0, -0.29, SCREEN_Z)
  rig.add(mouthBar)

  const doneDot = new THREE.Mesh(track(new THREE.SphereGeometry(0.035, 12, 10)), eyeMat)
  doneDot.scale.z = 0.55
  doneDot.position.set(0, -0.29, SCREEN_Z)
  rig.add(doneDot)

  const loadingDots: THREE.Mesh[] = []
  for (let i = 0; i < 3; i++) {
    const dot = new THREE.Mesh(dotGeometry, eyeMat)
    dot.position.set((i - 1) * 0.085, -0.29, SCREEN_Z)
    rig.add(dot)
    loadingDots.push(dot)
  }

  const waveGroup = new THREE.Group()
  waveGroup.position.z = 0.04
  for (const side of [-1, 1] as const) {
    for (const radius of [1.18, 1.42]) {
      const arc = new THREE.Mesh(
        track(new THREE.TorusGeometry(radius, 0.014, 5, 28, 0.62)),
        accentMat,
      )
      arc.rotation.z = side > 0 ? -0.31 : Math.PI - 0.31
      waveGroup.add(arc)
    }
  }
  rig.add(waveGroup)

  const zGroup = new THREE.Group()
  const letterZ = new THREE.Sprite(track(new THREE.SpriteMaterial({
    map: track(letterTexture('z')),
    transparent: true,
    depthWrite: false,
    opacity: 0.9,
  })))
  letterZ.scale.set(0.22, 0.22, 1)
  const letterZZ = new THREE.Sprite(track(new THREE.SpriteMaterial({
    map: track(letterTexture('Z')),
    transparent: true,
    depthWrite: false,
    opacity: 0.9,
  })))
  letterZZ.scale.set(0.3, 0.3, 1)
  letterZZ.position.set(0.25, 0.2, 0)
  zGroup.add(letterZ, letterZZ)
  zGroup.position.set(0.9, 0.6, 0.15)
  rig.add(zGroup)

  if (options.shadows) {
    body.castShadow = true
    body.receiveShadow = true
    back.castShadow = true
    glass.castShadow = false
    sideButton.castShadow = true
  }

  let mood: PetMood = 'idle'
  let paintedKey = ''
  let accentIntensity = ACCENT_TARGET.idle
  const pointer = { x: 0, y: 0 }

  function paint(blink: boolean) {
    const pattern = blink ? EYES.sleep : EYES[mood]
    const key = blink ? 'blink' : mood
    if (key === paintedKey) return
    paintedKey = key
    const sets = [pattern[0], pattern[1]]
    eyeCells.forEach((cells, sideIndex) => {
      const grid = sets[sideIndex]
      for (let row = 0; row < ROWS; row++) {
        for (let col = 0; col < COLS; col++) {
          cells[row * COLS + col].visible = grid[row][col] === '#'
        }
      }
    })
    mouthBar.visible = mood === 'talk'
    doneDot.visible = mood === 'done'
    loadingDots.forEach((dot) => { dot.visible = mood === 'load' })
    waveGroup.visible = mood === 'listen'
    zGroup.visible = mood === 'sleep'
  }

  function setMood(next: PetMood) {
    mood = next
    paint(false)
  }

  function update(time: number, delta: number, pointerX: number, pointerY: number, reducedMotion = false) {
    const dt = Math.min(Math.max(delta, 0), 0.05)
    pointer.x += (pointerX - pointer.x) * (1 - Math.exp(-5 * dt))
    pointer.y += (pointerY - pointer.y) * (1 - Math.exp(-5 * dt))
    const blink = !reducedMotion && mood === 'idle' && ((time + 1.4) % 4.9) < 0.11
    paint(blink)

    const m = reducedMotion ? 0.16 : 1
    let x = 0
    let y = 0
    let z = 0
    let rx = 0
    let ry = 0
    let rz = 0
    let scale = 1
    const sway = Math.sin(time * 1.35) * 0.055
    switch (mood) {
      case 'happy':
        y = 0.08 + Math.abs(Math.sin(time * 5.2)) * 0.12
        rz = Math.sin(time * 5.2) * 0.06
        scale = 1 + Math.abs(Math.sin(time * 5.2)) * 0.018
        break
      case 'curious':
        rz = 0.14
        ry = 0.22
        y = 0.025
        break
      case 'wow':
        y = 0.045 + Math.abs(Math.sin(time * 2.8)) * 0.055
        scale = 1.075
        rz = Math.sin(time * 2.8) * 0.018
        break
      case 'wink':
        rz = Math.sin(time * 4.2) * 0.12
        y = 0.025
        break
      case 'shy':
        rz = -0.12
        ry = -0.24
        y = -0.035
        scale = 0.98
        x = Math.sin(time * 1.6) * 0.012
        break
      case 'sad':
        y = -0.1
        rz = -0.045
        rx = 0.08
        break
      case 'angry':
        x = Math.sin(time * 37) * 0.035
        rz = Math.sin(time * 31) * 0.03
        scale = 1.01
        break
      case 'tired':
        y = -0.085
        rz = 0.028
        scale = 0.985
        break
      case 'sleep':
        y = -0.125 + Math.sin(time * 0.7) * 0.018
        rz = 0.06
        scale = 0.99
        break
      case 'listen':
        y = 0.035 + Math.sin(time * 1.2) * 0.018
        rz = 0.05
        scale = 1.015
        break
      case 'talk':
        y = 0.02 + Math.sin(time * 3) * 0.018
        rx = Math.sin(time * 8) * 0.035
        rz = Math.sin(time * 2.4) * 0.014
        break
      case 'think':
        y = 0.025
        rz = 0.085
        ry = Math.sin(time * 1.1) * 0.08
        rx = -0.025
        break
      case 'done':
        y = 0.055 + Math.abs(Math.sin(time * 5.8)) * 0.16
        rz = Math.sin(time * 5.8) * 0.05
        scale = 1.018
        break
      case 'error':
        x = Math.sin(time * 41) * 0.044
        rz = Math.sin(time * 34) * 0.027
        scale = 1.008
        break
      case 'search':
        ry = Math.sin(time * 2.4) * 0.28
        rz = Math.sin(time * 2.4) * 0.03
        break
      case 'love':
        y = 0.045 + Math.sin(time * 2.1) * 0.055
        rz = Math.sin(time * 2.1) * 0.065
        scale = 1.018
        break
      case 'load':
        y = 0.02
        rz = Math.sin(time * 1.6) * 0.045
        break
      case 'idle':
      default:
        y = sway
        rz = Math.sin(time * 0.65) * 0.022
        break
    }

    if (reducedMotion) {
      y *= 0.25
      x *= 0.15
    }
    ry += pointer.x * 0.12 * m
    rx += -pointer.y * 0.07 * m
    x += pointer.x * 0.018 * m
    z += -pointer.y * 0.012 * m

    rig.position.x = THREE.MathUtils.damp(rig.position.x, x, 9, dt)
    rig.position.y = THREE.MathUtils.damp(rig.position.y, y, 9, dt)
    rig.position.z = THREE.MathUtils.damp(rig.position.z, z, 9, dt)
    rig.rotation.x = THREE.MathUtils.damp(rig.rotation.x, rx, 9, dt)
    rig.rotation.y = THREE.MathUtils.damp(rig.rotation.y, ry, 9, dt)
    rig.rotation.z = THREE.MathUtils.damp(rig.rotation.z, rz, 9, dt)
    const size = THREE.MathUtils.damp(rig.scale.x, scale, 8, dt)
    rig.scale.setScalar(size)

    let accent = ACCENT_TARGET[mood]
    if (['think', 'load', 'listen', 'error', 'angry', 'love', 'done'].includes(mood)) {
      accent += Math.sin(time * 5.2) * 0.55
    }
    accentIntensity = THREE.MathUtils.damp(accentIntensity, Math.max(0.15, accent), 7, dt)
    accentMat.emissiveIntensity = accentIntensity

    if (mood === 'talk') {
      mouthBar.scale.x = 0.55 + (0.5 + 0.5 * Math.sin(time * 11)) * 0.55
      mouthBar.scale.y = 0.85 + Math.abs(Math.sin(time * 7.5)) * 0.2
    }
    if (mood === 'load') {
      loadingDots.forEach((dot, index) => {
        const pulse = 0.55 + 0.55 * (0.5 + 0.5 * Math.sin(time * 6 - index * 1.05))
        dot.scale.setScalar(reducedMotion ? 0.85 : pulse)
      })
    }
    if (mood === 'listen') {
      const pulse = reducedMotion ? 1 : 1 + 0.045 * Math.sin(time * 4.5)
      waveGroup.scale.setScalar(pulse)
    }
    if (mood === 'sleep') {
      zGroup.position.y = 0.6 + (reducedMotion ? 0 : Math.sin(time * 1.4) * 0.06)
      letterZ.position.x = reducedMotion ? 0 : Math.sin(time * 1.9) * 0.035
    }
    if (mood === 'idle') {
      zGroup.visible = false
    }
  }

  return {
    root,
    setMood,
    update,
    dispose() {
      root.traverse((object) => {
        const mesh = object as THREE.Mesh
        if (mesh.isMesh) {
          mesh.geometry.dispose()
        }
      })
      for (const resource of disposables) resource.dispose()
    },
  }
}

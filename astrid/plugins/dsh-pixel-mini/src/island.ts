import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { createPetActor, makeGlowTexture, type PetActor } from './pet'
import type { LightMode, PetMood } from './moods'

const TOP_RADIUS = 4.28
const WATER_CENTER = { x: 1.64, z: 2.15 }
const WATER_Y = -0.12
const CAMERA_TARGET = new THREE.Vector3(0, 1.55, 0)
const PET_Y = 4.96
const PET_SCALE = 1.17

interface Preset {
  skyTop: string
  skyMid: string
  skyBottom: string
  horizon: string
  fog: string
  hemiSky: string
  hemiGround: string
  hemi: number
  key: string
  keyIntensity: number
  keyPos: [number, number, number]
  rim: string
  rimIntensity: number
  rimPos: [number, number, number]
  exposure: number
  window: number
  lantern: number
  houseLight: number
  groveLight: number
  fireflies: number
  stars: number
  moon: number
  moonColor: string
  cloud: string
  mist: number
}

const PRESETS: Record<LightMode, Preset> = {
  dusk: {
    skyTop: '#101327', skyMid: '#3a2348', skyBottom: '#b15b74',
    horizon: 'rgba(255,176,156,.42)', fog: '#55365a',
    hemiSky: '#c5b7ff', hemiGround: '#513a53', hemi: 1.55,
    key: '#ffd9b9', keyIntensity: 4.15, keyPos: [-7, 11, 7],
    rim: '#9a88ff', rimIntensity: 1.45, rimPos: [6, 5, -8],
    exposure: 1.18, window: 3.4, lantern: 3.0, houseLight: 32, groveLight: 15,
    fireflies: 1.0, stars: 0.9, moon: 1.0, moonColor: '#ffe6d8',
    cloud: '#e3c6dc', mist: 0.26,
  },
  dawn: {
    skyTop: '#24345d', skyMid: '#a26287', skyBottom: '#ffc6a3',
    horizon: 'rgba(255,214,170,.55)', fog: '#c48b9d',
    hemiSky: '#ffe2ef', hemiGround: '#5b435d', hemi: 1.4,
    key: '#ffd8bc', keyIntensity: 3.8, keyPos: [-7, 11, 7],
    rim: '#ffb2c8', rimIntensity: 0.95, rimPos: [6, 5, -8],
    exposure: 1.05, window: 1.15, lantern: 0.8, houseLight: 7, groveLight: 3,
    fireflies: 0.42, stars: 0.2, moon: 0.22, moonColor: '#fff0dc',
    cloud: '#ffe0df', mist: 0.26,
  },
  night: {
    skyTop: '#040711', skyMid: '#0c1226', skyBottom: '#272444',
    horizon: 'rgba(120,130,255,.18)', fog: '#12182f',
    hemiSky: '#8b9aff', hemiGround: '#18162c', hemi: 0.82,
    key: '#b9c8ff', keyIntensity: 2.1, keyPos: [-7, 11, 7],
    rim: '#8d68ff', rimIntensity: 1.15, rimPos: [6, 5, -8],
    exposure: 1.12, window: 3.8, lantern: 3.3, houseLight: 38, groveLight: 17,
    fireflies: 1.0, stars: 1.0, moon: 1.0, moonColor: '#fff2e2',
    cloud: '#8a83ae', mist: 0.16,
  },
}

function mulberry32(seed: number) {
  let a = seed >>> 0
  return () => {
    a |= 0
    a = (a + 0x6D2B79F5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** The island surface: gentle knolls, a flat pavilion pad and a sunken pond. */
function terrainHeight(x: number, z: number) {
  let h = 0.27
  h += 0.055 * Math.sin(x * 1.6 + 0.4) * Math.cos(z * 1.4 - 0.2)
  h += 0.34 * Math.exp(-((x + 2.4) ** 2 + (z + 1.5) ** 2) / 2.2)
  h += 0.3 * Math.exp(-((x - 0.75) ** 2 + (z + 1.15) ** 2) / 2.4)
  h += 0.2 * Math.exp(-((x - 3.0) ** 2 + (z + 0.55) ** 2) / 1.8)
  h += 0.18 * Math.exp(-((x + 2.45) ** 2 + (z - 1.65) ** 2) / 1.6)
  h -= 0.8 * Math.exp(-((x - WATER_CENTER.x) ** 2 + (z - WATER_CENTER.z) ** 2) / 1.9)
  h -= 0.045 * Math.exp(-((x - 0.2) ** 2 + (z - 2.65) ** 2) / 1.5)
  const r = Math.hypot(x, z)
  const edge = 1 - THREE.MathUtils.smoothstep(r, TOP_RADIUS - 0.58, TOP_RADIUS)
  return h * edge + 0.12 * (1 - edge)
}

function makeSkyTexture(preset: Preset) {
  const canvas = document.createElement('canvas')
  canvas.width = 768
  canvas.height = 512
  const context = canvas.getContext('2d')!
  const gradient = context.createLinearGradient(0, 0, 0, canvas.height)
  gradient.addColorStop(0, preset.skyTop)
  gradient.addColorStop(0.55, preset.skyMid)
  gradient.addColorStop(1, preset.skyBottom)
  context.fillStyle = gradient
  context.fillRect(0, 0, canvas.width, canvas.height)
  const glow = context.createRadialGradient(canvas.width * 0.3, canvas.height * 0.74, 0, canvas.width * 0.3, canvas.height * 0.74, canvas.width * 0.7)
  glow.addColorStop(0, preset.horizon)
  glow.addColorStop(1, 'rgba(0,0,0,0)')
  context.fillStyle = glow
  context.fillRect(0, 0, canvas.width, canvas.height)
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
}

interface SurfaceData {
  positions: number[]
  colors: number[]
}

function pushTriangle(data: SurfaceData, a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3, color: THREE.Color) {
  data.positions.push(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z)
  for (let i = 0; i < 3; i++) data.colors.push(color.r, color.g, color.b)
}

function createTerrainGeometry(seed = 11) {
  const random = mulberry32(seed)
  const palette = ['#3a6559', '#467560', '#396458', '#537d65', '#31574f'].map((value) => new THREE.Color(value))
  const segments = 28
  const radii = [0.32, 0.76, 1.26, 1.8, 2.35, 2.9, 3.4, 3.86, TOP_RADIUS]
  const rings = radii.map((radius) => Array.from({ length: segments }, (_, index) => {
    const angle = (index / segments) * Math.PI * 2
    const x = Math.cos(angle) * radius
    const z = Math.sin(angle) * radius
    return new THREE.Vector3(x, terrainHeight(x, z), z)
  }))
  const data: SurfaceData = { positions: [], colors: [] }
  const pick = () => palette[Math.floor(random() * palette.length)].clone().multiplyScalar(0.82 + random() * 0.34)
  const center = new THREE.Vector3(0, terrainHeight(0, 0), 0)
  for (let j = 0; j < segments; j++) {
    pushTriangle(data, center, rings[0][(j + 1) % segments], rings[0][j], pick())
  }
  for (let i = 0; i < rings.length - 1; i++) {
    for (let j = 0; j < segments; j++) {
      const a = rings[i][j]
      const b = rings[i][(j + 1) % segments]
      const c = rings[i + 1][(j + 1) % segments]
      const d = rings[i + 1][j]
      const showPond = (a.x + b.x + c.x + d.x) / 4 > 1.05 && (a.z + b.z + c.z + d.z) / 4 > 1.55
      const base = showPond ? new THREE.Color(random() > 0.5 ? '#31574e' : '#3b6254') : new THREE.Color(palette[Math.floor(random() * palette.length)])
      const c1 = base.clone().multiplyScalar(0.86 + random() * 0.28)
      const c2 = base.clone().multiplyScalar(0.86 + random() * 0.28)
      pushTriangle(data, a, b, c, c1)
      pushTriangle(data, a, c, d, c2)
    }
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(data.positions, 3))
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(data.colors, 3))
  geometry.computeVertexNormals()
  return geometry
}

function createRockGeometry(seed = 23) {
  const random = mulberry32(seed)
  const segments = 26
  const bands = [
    { radius: TOP_RADIUS, y: 0.12, colors: ['#4a3e3c', '#574440', '#453a3a'] },
    { radius: 3.96, y: -0.46, colors: ['#585166', '#49445b', '#5c566c'] },
    { radius: 3.38, y: -1.14, colors: ['#4d4a62', '#403e57', '#54516b'] },
    { radius: 2.72, y: -1.88, colors: ['#444159', '#383750', '#4b4862'] },
    { radius: 1.92, y: -2.62, colors: ['#38364f', '#2f2e47', '#3e3c57'] },
    { radius: 1.14, y: -3.32, colors: ['#2f2d46', '#27263d', '#34324b'] },
    { radius: 0.44, y: -3.96, colors: ['#27263d', '#202036', '#2d2c44'] },
  ]
  const rings = bands.map((band, bandIndex) => Array.from({ length: segments }, (_, index) => {
    const angle = (index / segments) * Math.PI * 2
    const top = bandIndex === 0
    const radius = top ? band.radius : band.radius * (0.89 + random() * 0.2)
    const y = top ? band.y : band.y + (random() - 0.5) * 0.22
    return new THREE.Vector3(Math.cos(angle) * radius, y, Math.sin(angle) * radius)
  }))
  const data: SurfaceData = { positions: [], colors: [] }
  bands.forEach((band, index) => {
    if (index === bands.length - 1) return
    for (let j = 0; j < segments; j++) {
      const a = rings[index][j]
      const b = rings[index][(j + 1) % segments]
      const c = rings[index + 1][(j + 1) % segments]
      const d = rings[index + 1][j]
      const colorA = new THREE.Color(band.colors[Math.floor(random() * band.colors.length)]).multiplyScalar(0.86 + random() * 0.26)
      const colorB = new THREE.Color(band.colors[Math.floor(random() * band.colors.length)]).multiplyScalar(0.86 + random() * 0.26)
      pushTriangle(data, a, b, c, colorA)
      pushTriangle(data, a, c, d, colorB)
    }
  })
  const bottomCenter = new THREE.Vector3(0, -4.26, 0)
  const last = rings[rings.length - 1]
  for (let j = 0; j < segments; j++) {
    pushTriangle(data, last[j], last[(j + 1) % segments], bottomCenter, new THREE.Color('#1c1b30').multiplyScalar(0.9 + random() * 0.2))
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(data.positions, 3))
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(data.colors, 3))
  geometry.computeVertexNormals()
  return geometry
}

/** One half of a Chinese hip roof, bent upward at its corners. */
function createRoofGeometry(baseHalf: number, topHalf: number, height: number, upturn: number) {
  const layers = 6
  const edgeSegments = 8
  const point = (side: number, u: number, t: number) => {
    const half = topHalf + (baseHalf - topHalf) * Math.pow(1 - t, 1.08)
    const y = height * Math.pow(t, 1.38) + upturn * Math.pow(1 - t, 2) * Math.pow(Math.abs(u), 2.6)
    let x = 0
    let z = 0
    if (side === 0) { x = u * half; z = half }
    else if (side === 1) { x = half; z = -u * half }
    else if (side === 2) { x = -u * half; z = -half }
    else { x = -half; z = u * half }
    return new THREE.Vector3(x, y, z)
  }
  const positions: number[] = []
  for (let side = 0; side < 4; side++) {
    for (let t = 0; t < layers; t++) {
      for (let u = 0; u < edgeSegments; u++) {
        const t0 = t / layers
        const t1 = (t + 1) / layers
        const u0 = -1 + (u / edgeSegments) * 2
        const u1 = -1 + ((u + 1) / edgeSegments) * 2
        const a = point(side, u0, t0)
        const b = point(side, u1, t0)
        const c = point(side, u1, t1)
        const d = point(side, u0, t1)
        positions.push(a.x, a.y, a.z, c.x, c.y, c.z, b.x, b.y, b.z)
        positions.push(a.x, a.y, a.z, d.x, d.y, d.z, c.x, c.y, c.z)
      }
    }
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geometry.computeVertexNormals()
  const corners: THREE.Vector3[] = []
  for (let side = 0; side < 4; side++) {
    corners.push(point(side, 1, 0))
  }
  return { geometry, corners }
}

function createFunnelGeometry(height: number, capRadius: number, seed: number, inner: boolean) {
  const radialSegments = 18
  const rings = 7
  const stemHeight = height * 0.58
  const wave = (angle: number, weight: number) => (
    Math.sin(angle * 5 + seed) * 0.085 + Math.sin(angle * 3 - seed * 0.7) * 0.05
  ) * weight * capRadius
  const profile = (t: number) => {
    if (inner) {
      const radius = 0.16 * capRadius + (capRadius - 0.16 * capRadius) * Math.pow(t, 1.55)
      const y = stemHeight + (height - stemHeight) * Math.pow(t, 1.5)
      return { radius, y, waveWeight: t * t }
    }
    const radius = capRadius - (capRadius - 0.18 * capRadius) * t
    const y = height - (height - stemHeight) * Math.pow(t, 0.62)
    return { radius, y, waveWeight: Math.pow(1 - t, 2) }
  }
  const positions: number[] = []
  for (let i = 0; i < rings; i++) {
    const t0 = i / rings
    const t1 = (i + 1) / rings
    const p0 = profile(t0)
    const p1 = profile(t1)
    for (let j = 0; j < radialSegments; j++) {
      const a0 = (j / radialSegments) * Math.PI * 2
      const a1 = ((j + 1) / radialSegments) * Math.PI * 2
      const w0 = wave(a0, p0.waveWeight)
      const w1 = wave(a1, p0.waveWeight)
      const w2 = wave(a1, p1.waveWeight)
      const w3 = wave(a0, p1.waveWeight)
      const v0 = [Math.cos(a0) * p0.radius + w0 * 0.3, p0.y + w0 * 0.45, Math.sin(a0) * p0.radius + w0 * 0.3]
      const v1 = [Math.cos(a1) * p0.radius + w1 * 0.3, p0.y + w1 * 0.45, Math.sin(a1) * p0.radius + w1 * 0.3]
      const v2 = [Math.cos(a1) * p1.radius + w2 * 0.3, p1.y + w2 * 0.45, Math.sin(a1) * p1.radius + w2 * 0.3]
      const v3 = [Math.cos(a0) * p1.radius + w3 * 0.3, p1.y + w3 * 0.45, Math.sin(a0) * p1.radius + w3 * 0.3]
      positions.push(...v0, ...v2, ...v1)
      positions.push(...v0, ...v3, ...v2)
    }
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geometry.computeVertexNormals()
  return geometry
}

function createSky(preset: Preset, glow: THREE.Texture) {
  const rig = new THREE.Group()
  rig.name = 'sky'
  const random = mulberry32(91)
  const starPositions: number[] = []
  for (let i = 0; i < 280; i++) {
    const theta = random() * Math.PI * 2
    const cosPhi = random() * 1.4 - 0.35
    const phi = Math.acos(THREE.MathUtils.clamp(cosPhi, -1, 1))
    const radius = 34
    starPositions.push(Math.sin(phi) * Math.cos(theta) * radius, Math.cos(phi) * radius, Math.sin(phi) * Math.sin(theta) * radius)
  }
  const starGeometry = new THREE.BufferGeometry()
  starGeometry.setAttribute('position', new THREE.Float32BufferAttribute(starPositions, 3))
  const starMaterial = new THREE.PointsMaterial({
    map: glow, size: 0.85, sizeAttenuation: true, transparent: true, opacity: preset.stars,
    color: 0xffeedd, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false, fog: false,
  })
  const stars = new THREE.Points(starGeometry, starMaterial)
  rig.add(stars)

  const moonMaterial = new THREE.SpriteMaterial({
    map: glow, color: preset.moonColor, transparent: true, opacity: preset.moon,
    depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false, fog: false,
  })
  const moon = new THREE.Sprite(moonMaterial)
  moon.position.set(-8.5, 6.4, -17.5)
  moon.scale.set(4.2, 4.2, 1)
  rig.add(moon)
  return { rig, stars, moon, starGeometry, starMaterial, moonMaterial }
}

export interface IslandWorld {
  setMood(mood: PetMood): void
  setLighting(mode: LightMode): void
  zoomBy(factor: number): void
  orbitBy(azimuthDelta: number, polarDelta: number): void
  resetView(): void
  handleKey(key: string, shiftKey?: boolean): boolean
  dispose(): void
}

/**
 * A floating low-poly island: sakura, giant chanterelles, a pond and a
 * two-tier Chinese pavilion living in a pool of evening clouds.
 */
export function createIslandWorld(canvas: HTMLCanvasElement, options: { lighting?: LightMode } = {}): IslandWorld {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFShadowMap
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75))
  const scene = new THREE.Scene()
  scene.fog = new THREE.Fog(0x3e2b4b, 21, 58)
  const camera = new THREE.PerspectiveCamera(37, 1.6, 0.1, 150)
  const clock = { last: performance.now(), time: 0 }

  const glow = makeGlowTexture()
  const sky = createSky(PRESETS[options.lighting || 'dusk'], glow)
  sky.rig.position.copy(camera.position)
  scene.add(sky.rig)

  const hemi = new THREE.HemisphereLight(0xaaa6ff, 0x3d2b42, 1.15)
  scene.add(hemi)
  const key = new THREE.DirectionalLight(0xffd5b6, 3.45)
  key.position.set(-7, 11, 7)
  key.castShadow = true
  key.shadow.mapSize.set(1024, 1024)
  key.shadow.camera.left = -7.5
  key.shadow.camera.right = 7.5
  key.shadow.camera.top = 8
  key.shadow.camera.bottom = -7
  key.shadow.camera.near = 1
  key.shadow.camera.far = 35
  key.shadow.bias = -0.0004
  key.shadow.normalBias = 0.025
  scene.add(key)
  const rim = new THREE.DirectionalLight(0x7d83ff, 1.25)
  rim.position.set(6, 5, -8)
  scene.add(rim)
  const petFill = new THREE.DirectionalLight(0xffe2ce, 0.85)
  petFill.position.set(2, 8, 9)
  scene.add(petFill)

  const island = new THREE.Group()
  island.name = 'Sakura island'
  scene.add(island)

  const rockMaterial = new THREE.MeshStandardMaterial({ vertexColors: true, flatShading: true, roughness: 0.94, metalness: 0.02, side: THREE.DoubleSide })
  const rock = new THREE.Mesh(createRockGeometry(), rockMaterial)
  rock.castShadow = true
  rock.receiveShadow = true
  island.add(rock)

  const topMaterial = new THREE.MeshStandardMaterial({ vertexColors: true, flatShading: true, roughness: 0.9, metalness: 0.0 })
  const top = new THREE.Mesh(createTerrainGeometry(), topMaterial)
  top.receiveShadow = true
  top.castShadow = true
  island.add(top)

  const boulders = [
    [-3.6, -0.95, 0.28, 0.62], [3.7, -0.55, 0.36, 0.52], [-3.5, 1.65, 0.4, 0.46], [3.45, 2.4, 0.35, 0.4],
  ]
  const boulderGeometry = new THREE.DodecahedronGeometry(1, 0)
  for (const [x, z, radius, yOffset] of boulders) {
    const stone = new THREE.Mesh(boulderGeometry, rockMaterial)
    stone.scale.set(radius * 1.25, radius * 0.9, radius)
    stone.position.set(x, terrainHeight(x, z) + yOffset * 0.4, z)
    stone.rotation.set(0.3, x + z, 0.2)
    stone.castShadow = true
    island.add(stone)
  }

  const grassRandom = mulberry32(57)
  const grassMaterial = new THREE.MeshStandardMaterial({ color: 0x568467, roughness: 0.86, flatShading: true })
  const grassGeometry = new THREE.ConeGeometry(0.06, 0.26, 4, 1)
  const grass = new THREE.InstancedMesh(grassGeometry, grassMaterial, 170)
  const dummy = new THREE.Object3D()
  let grassCount = 0
  for (let attempt = 0; attempt < 900 && grassCount < 170; attempt++) {
    const radius = Math.sqrt(grassRandom()) * 4.05
    const angle = grassRandom() * Math.PI * 2
    const x = Math.cos(angle) * radius
    const z = Math.sin(angle) * radius
    if (Math.hypot(x - WATER_CENTER.x, z - WATER_CENTER.z) < 1.0) continue
    if (Math.hypot(x - 0.75, z + 1.2) < 1.55) continue
    if (Math.abs(x + z * 0.28) < 0.72 && z > 0.25 && z < 3.8) continue
    dummy.position.set(x, terrainHeight(x, z) + 0.1, z)
    dummy.rotation.set(0, grassRandom() * Math.PI, (grassRandom() - 0.5) * 0.2)
    dummy.scale.set(0.75 + grassRandom() * 0.8, 0.65 + grassRandom() * 0.7, 0.75 + grassRandom() * 0.8)
    dummy.updateMatrix()
    grass.setMatrixAt(grassCount++, dummy.matrix)
  }
  grass.count = grassCount
  grass.instanceMatrix.needsUpdate = true
  island.add(grass)

  // Stepping stones curve from the pavilion to the lip of the island.
  const stoneMaterial = new THREE.MeshStandardMaterial({ color: 0x97938d, roughness: 0.92, metalness: 0.02, flatShading: true })
  const pathPoints = [
    [0.64, 0.42], [0.28, 0.82], [-0.12, 1.22], [-0.32, 1.64], [-0.15, 2.05], [0.2, 2.45], [0.5, 2.88], [0.58, 3.32],
  ]
  const pathGeometry = new THREE.CylinderGeometry(0.24, 0.27, 0.055, 6, 1)
  pathPoints.forEach(([x, z], index) => {
    const stone = new THREE.Mesh(pathGeometry, stoneMaterial)
    stone.position.set(x, terrainHeight(x, z) + 0.02, z)
    stone.scale.set(1.05 + (index % 3) * 0.12, 1, 0.7 + (index % 2) * 0.15)
    stone.rotation.y = index * 0.7
    stone.receiveShadow = true
    island.add(stone)
  })

  // Pond water, lily pads, lotus and expanding rings.
  const waterMaterial = new THREE.MeshPhysicalMaterial({
    color: 0x1d7f8e, roughness: 0.1, metalness: 0.25, transparent: true, opacity: 0.88,
    clearcoat: 1, clearcoatRoughness: 0.06, emissive: 0x0b3d48, emissiveIntensity: 0.45,
  })
  const water = new THREE.Mesh(new THREE.CircleGeometry(1, 48), waterMaterial)
  water.rotation.x = -Math.PI / 2
  water.scale.set(1.28, 0.82, 1)
  water.position.set(WATER_CENTER.x, WATER_Y, WATER_CENTER.z)
  island.add(water)

  const lilyMaterial = new THREE.MeshStandardMaterial({ color: 0x407a56, roughness: 0.8, flatShading: true, side: THREE.DoubleSide })
  const lotusMaterial = new THREE.MeshStandardMaterial({ color: 0xffa6c3, emissive: 0x7a1a36, emissiveIntensity: 0.3, roughness: 0.72, flatShading: true })
  const lilyGeometry = new THREE.CircleGeometry(0.16, 9)
  const lilySpots = [[1.1, 1.85], [1.95, 2.55], [2.15, 1.95], [1.35, 2.42]]
  lilySpots.forEach(([x, z], index) => {
    const pad = new THREE.Mesh(lilyGeometry, lilyMaterial)
    pad.rotation.x = -Math.PI / 2
    pad.rotation.z = index * 0.8
    pad.scale.set(1.1, 0.8, 1)
    pad.position.set(x, WATER_Y + 0.012, z)
    island.add(pad)
    if (index === 0 || index === 2) {
      const flower = new THREE.Group()
      for (let petal = 0; petal < 6; petal++) {
        const leaf = new THREE.Mesh(new THREE.ConeGeometry(0.045, 0.11, 5), lotusMaterial)
        leaf.position.set(Math.cos(petal / 6 * Math.PI * 2) * 0.07, 0.065, Math.sin(petal / 6 * Math.PI * 2) * 0.07)
        leaf.rotation.z = Math.cos(petal / 6 * Math.PI * 2) * -0.6
        leaf.rotation.x = Math.sin(petal / 6 * Math.PI * 2) * 0.6
        flower.add(leaf)
      }
      const heart = new THREE.Mesh(new THREE.SphereGeometry(0.035, 8, 6), new THREE.MeshStandardMaterial({ color: 0xffe7a4, emissive: 0xffb63f, emissiveIntensity: 0.7 }))
      heart.position.y = 0.075
      flower.add(heart)
      flower.position.set(x, WATER_Y + 0.025, z)
      island.add(flower)
    }
  })

  const ripples: THREE.Mesh[] = []
  const rippleGeometry = new THREE.RingGeometry(0.93, 0.975, 40)
  for (let i = 0; i < 3; i++) {
    const rippleMaterial = new THREE.MeshBasicMaterial({ color: 0xd7f4f1, transparent: true, opacity: 0.2, side: THREE.DoubleSide, depthWrite: false, toneMapped: false })
    const ripple = new THREE.Mesh(rippleGeometry, rippleMaterial)
    ripple.rotation.x = -Math.PI / 2
    ripple.position.set(WATER_CENTER.x, WATER_Y + 0.018, WATER_CENTER.z)
    island.add(ripple)
    ripples.push(ripple)
  }

  // Rocks around the pond lip.
  const pondStones = [[0.75, 1.42], [0.45, 2.12], [0.92, 2.9], [1.74, 3.16], [2.52, 2.8], [2.82, 2.1], [2.52, 1.52], [1.7, 1.36]]
  pondStones.forEach(([x, z], index) => {
    const stone = new THREE.Mesh(boulderGeometry, stoneMaterial)
    const r = 0.16 + (index % 3) * 0.065
    stone.scale.set(r * 1.25, r * 0.85, r)
    stone.position.set(x, terrainHeight(x, z) + 0.03, z)
    stone.rotation.set(index * 0.35, index, 0.2)
    stone.castShadow = true
    island.add(stone)
  })

  // --- The pavilion -------------------------------------------------------
  const woodDark = new THREE.MeshStandardMaterial({ color: 0x4d3029, roughness: 0.8, metalness: 0.02 })
  const woodRed = new THREE.MeshStandardMaterial({ color: 0x9d3b32, roughness: 0.56, metalness: 0.06 })
  const plaster = new THREE.MeshStandardMaterial({ color: 0xe9d6b6, roughness: 0.85 })
  const stoneLight = new THREE.MeshStandardMaterial({ color: 0x9c9792, roughness: 0.93, flatShading: true })
  const roofMat = new THREE.MeshStandardMaterial({ color: 0x21454d, roughness: 0.58, metalness: 0.18, flatShading: true, side: THREE.DoubleSide })
  const goldMat = new THREE.MeshStandardMaterial({ color: 0xe6b65d, roughness: 0.34, metalness: 0.72, emissive: 0x4d2a0c, emissiveIntensity: 0.35 })
  const windowMat = new THREE.MeshStandardMaterial({ color: 0xffe2a8, emissive: 0xffa04c, emissiveIntensity: 2.9, roughness: 0.58 })
  const lanternMat = new THREE.MeshStandardMaterial({ color: 0xff6a4e, emissive: 0xff5a2f, emissiveIntensity: 2.5, roughness: 0.44 })

  const pavilion = new THREE.Group()
  pavilion.name = 'Chinese pavilion'
  const addBox = (width: number, height: number, depth: number, x: number, y: number, z: number, material: THREE.Material) => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(width, height, depth), material)
    mesh.position.set(x, y, z)
    mesh.castShadow = true
    mesh.receiveShadow = true
    pavilion.add(mesh)
    return mesh
  }
  addBox(2.35, 0.12, 2.0, 0, 0.06, 0, stoneLight)
  addBox(2.05, 0.22, 1.74, 0, 0.17, 0, stoneLight)
  addBox(1.76, 0.055, 1.5, 0, 0.305, 0, woodDark)
  addBox(0.5, 0.12, 0.3, 0, 0.05, 1.15, stoneLight)
  addBox(0.7, 0.18, 0.38, 0, 0.12, 1.0, stoneLight)
  addBox(1.38, 1.25, 0.08, 0, 0.95, -0.57, plaster)
  // Tall scarlet columns at the four corners.
  const columnGeometry = new THREE.CylinderGeometry(0.062, 0.075, 1.3, 8)
  for (const x of [-0.68, 0.68]) {
    for (const z of [-0.56, 0.56]) {
      const column = new THREE.Mesh(columnGeometry, woodRed)
      column.position.set(x, 0.98, z)
      column.castShadow = true
      pavilion.add(column)
    }
  }
  // Low side rails.
  addBox(0.06, 0.06, 1.05, -0.68, 0.56, 0.02, woodRed)
  addBox(0.06, 0.06, 1.05, 0.68, 0.56, 0.02, woodRed)
  for (const z of [-0.35, -0.05, 0.25]) {
    addBox(0.035, 0.27, 0.035, -0.68, 0.42, z, woodRed)
    addBox(0.035, 0.27, 0.035, 0.68, 0.42, z, woodRed)
  }
  // Glowing window and wooden lattice.
  addBox(0.82, 0.54, 0.025, 0, 1.16, -0.522, windowMat)
  for (const x of [-0.28, -0.09, 0.09, 0.28]) addBox(0.028, 0.59, 0.035, x, 1.16, -0.505, woodDark)
  for (const y of [1.05, 1.16, 1.27]) addBox(0.87, 0.026, 0.035, 0, y, -0.505, woodDark)
  // Lower curved roof.
  const lowerRoof = createRoofGeometry(1.22, 0.14, 0.72, 0.48)
  const lowerRoofMesh = new THREE.Mesh(lowerRoof.geometry, roofMat)
  lowerRoofMesh.position.y = 1.63
  lowerRoofMesh.castShadow = true
  pavilion.add(lowerRoofMesh)
  for (const corner of lowerRoof.corners) {
    const tip = new THREE.Mesh(new THREE.SphereGeometry(0.045, 8, 6), goldMat)
    tip.position.set(corner.x, corner.y + 1.63, corner.z)
    pavilion.add(tip)
  }
  // Upper storey.
  addBox(0.68, 0.46, 0.6, 0, 2.53, 0, woodRed)
  addBox(0.49, 0.36, 0.02, 0, 2.53, 0.312, plaster)
  addBox(0.34, 0.25, 0.024, 0, 2.53, 0.324, windowMat)
  for (const x of [-0.1, 0.0, 0.1]) addBox(0.022, 0.29, 0.03, x, 2.53, 0.34, woodDark)
  addBox(0.38, 0.022, 0.03, 0, 2.53, 0.34, woodDark)
  for (const x of [-0.33, 0.33]) {
    for (const z of [-0.29, 0.29]) {
      const post = new THREE.Mesh(columnGeometry, woodRed)
      post.scale.set(0.62, 0.4, 0.62)
      post.position.set(x, 2.53, z)
      pavilion.add(post)
    }
  }
  const upperRoof = createRoofGeometry(0.88, 0.07, 0.45, 0.3)
  const upperRoofMesh = new THREE.Mesh(upperRoof.geometry, roofMat)
  upperRoofMesh.position.y = 2.77
  upperRoofMesh.castShadow = true
  pavilion.add(upperRoofMesh)
  for (const corner of upperRoof.corners) {
    const tip = new THREE.Mesh(new THREE.SphereGeometry(0.032, 8, 6), goldMat)
    tip.position.set(corner.x, corner.y + 2.77, corner.z)
    pavilion.add(tip)
  }
  const finial = new THREE.Mesh(new THREE.SphereGeometry(0.085, 12, 8), goldMat)
  finial.position.y = 3.26
  pavilion.add(finial)
  const finialTip = new THREE.Mesh(new THREE.ConeGeometry(0.055, 0.22, 8), goldMat)
  finialTip.position.y = 3.4
  pavilion.add(finialTip)
  // Paper lanterns under the lower eave.
  const lanternGlowSprites: THREE.Sprite[] = []
  const lanternGeometry = new THREE.SphereGeometry(0.09, 12, 8)
  for (const x of [-0.52, 0.52]) {
    const cord = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.28, 5), woodDark)
    cord.position.set(x, 1.64, 0.52)
    pavilion.add(cord)
    const lantern = new THREE.Mesh(lanternGeometry, lanternMat)
    lantern.scale.set(1, 1.25, 1)
    lantern.position.set(x, 1.43, 0.52)
    pavilion.add(lantern)
    const capA = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.042, 0.025, 8), goldMat)
    capA.position.set(x, 1.55, 0.52)
    pavilion.add(capA)
    const capB = capA.clone()
    capB.position.y = 1.31
    pavilion.add(capB)
    const glowMaterial = new THREE.SpriteMaterial({ map: glow, color: 0xff9d65, transparent: true, opacity: 0.7, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false })
    const halo = new THREE.Sprite(glowMaterial)
    halo.position.set(x, 1.43, 0.53)
    halo.scale.set(0.62, 0.62, 1)
    pavilion.add(halo)
    lanternGlowSprites.push(halo)
  }
  const windowHalo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow, color: 0xffb26f, transparent: true, opacity: 0.55, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }))
  windowHalo.position.set(0, 1.15, -0.2)
  windowHalo.scale.set(1.7, 1.25, 1)
  pavilion.add(windowHalo)
  const houseLight = new THREE.PointLight(0xffb06a, 23, 7.5, 2)
  houseLight.position.set(0, 1.35, 0.45)
  pavilion.add(houseLight)

  const pavilionX = 0.74
  const pavilionZ = -1.2
  pavilion.position.set(pavilionX, terrainHeight(pavilionX, pavilionZ) + 0.025, pavilionZ)
  pavilion.rotation.y = -0.11
  island.add(pavilion)

  // --- Stone lanterns along the path -------------------------------------
  const stoneLanterns: THREE.Sprite[] = []
  const makeStoneLantern = (x: number, z: number, scale: number) => {
    const group = new THREE.Group()
    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.26, 0.16, 6), stoneMaterial)
    base.position.y = 0.08
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.1, 0.6, 6), stoneMaterial)
    post.position.y = 0.44
    const box = new THREE.Mesh(new RoundedBoxGeometry(0.3, 0.26, 0.3, 2, 0.035), stoneMaterial)
    box.position.y = 0.86
    const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.15, 0.32), windowMat)
    lamp.position.y = 0.87
    const pyramid = new THREE.Mesh(new THREE.ConeGeometry(0.3, 0.24, 4), stoneMaterial)
    pyramid.position.y = 1.12
    pyramid.rotation.y = Math.PI / 4
    for (const mesh of [base, post, box, lamp, pyramid]) {
      mesh.castShadow = true
      group.add(mesh)
    }
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow, color: 0xffb65f, transparent: true, opacity: 0.5, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }))
    halo.position.y = 0.88
    halo.scale.set(0.85, 0.85, 1)
    group.add(halo)
    stoneLanterns.push(halo)
    group.scale.setScalar(scale)
    group.position.set(x, terrainHeight(x, z), z)
    group.rotation.y = x * 3.1
    island.add(group)
  }
  makeStoneLantern(-0.68, 0.9, 0.92)
  makeStoneLantern(2.0, 0.1, 0.8)

  // --- Sakura trees ------------------------------------------------------
  const blossomMaterials = ['#f58fb3', '#ffa9c7', '#ffc2d8', '#f27aa4', '#e86b96'].map((color) => new THREE.MeshStandardMaterial({
    color, roughness: 0.9, metalness: 0.0, flatShading: true, emissive: 0x511a33, emissiveIntensity: 0.18,
  }))
  const blossomGeometry = new THREE.IcosahedronGeometry(1, 1)
  const trunkMaterial = new THREE.MeshStandardMaterial({ color: 0x4b302d, roughness: 0.94, flatShading: true })
  const addBranch = (group: THREE.Group, start: THREE.Vector3, end: THREE.Vector3, rStart: number, rEnd: number) => {
    const direction = end.clone().sub(start)
    const length = direction.length()
    const geometry = new THREE.CylinderGeometry(rEnd, rStart, length, 6, 1)
    const mesh = new THREE.Mesh(geometry, trunkMaterial)
    mesh.position.copy(start).add(end).multiplyScalar(0.5)
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.normalize())
    mesh.castShadow = true
    mesh.receiveShadow = true
    group.add(mesh)
  }
  const treeRandom = mulberry32(41)
  const createSakura = (scale: number, rotation: number) => {
    const tree = new THREE.Group()
    const s = scale
    const points = [
      new THREE.Vector3(0, 0, 0), new THREE.Vector3(0.1, 0.5, 0.03), new THREE.Vector3(-0.03, 1.0, 0.02),
      new THREE.Vector3(0.12, 1.42, 0.05), new THREE.Vector3(0.03, 1.86, 0.12),
    ].map((point) => point.multiplyScalar(s))
    const trunkRadii = [0.18, 0.135, 0.1, 0.075, 0.05].map((radius) => radius * s)
    for (let i = 0; i < points.length - 1; i++) addBranch(tree, points[i], points[i + 1], trunkRadii[i], trunkRadii[i + 1])
    const branches = [
      [points[2], new THREE.Vector3(-0.82, 1.62, 0.12)],
      [points[3], new THREE.Vector3(0.82, 1.95, -0.08)],
      [points[3], new THREE.Vector3(0.16, 2.35, 0.18)],
      [points[2], new THREE.Vector3(0.55, 1.42, 0.5)],
      [points[1], new THREE.Vector3(-0.56, 1.08, -0.3)],
      [points[2], new THREE.Vector3(-0.35, 1.35, -0.55)],
    ] as [THREE.Vector3, THREE.Vector3][]
    const ends: THREE.Vector3[] = []
    for (const [start, rawEnd] of branches) {
      const end = rawEnd.clone().multiplyScalar(s)
      addBranch(tree, start, end, 0.075 * s, 0.028 * s)
      ends.push(end)
    }
    ends.push(points[points.length - 1].clone().add(new THREE.Vector3(0.02, 0.32, 0.02).multiplyScalar(s)))
    ends.forEach((anchor, index) => {
      const count = 2 + (index % 2)
      for (let k = 0; k < count; k++) {
        const blob = new THREE.Mesh(blossomGeometry, blossomMaterials[Math.floor(treeRandom() * blossomMaterials.length)])
        const spread = 0.28 * s
        blob.position.set(
          anchor.x + (treeRandom() - 0.5) * spread * 2.1,
          anchor.y + (treeRandom() - 0.5) * spread + 0.1 * s,
          anchor.z + (treeRandom() - 0.5) * spread * 1.7,
        )
        const base = (0.54 + treeRandom() * 0.25) * s
        blob.scale.set(base * (1.05 + treeRandom() * 0.25), base * (0.75 + treeRandom() * 0.15), base * (0.9 + treeRandom() * 0.2))
        blob.rotation.set(treeRandom() * 0.6, treeRandom() * Math.PI, treeRandom() * 0.5)
        blob.castShadow = true
        blob.receiveShadow = true
        tree.add(blob)
      }
    })
    tree.rotation.y = rotation
    return tree
  }
  const treeSpots = [
    { x: -2.42, z: -1.45, scale: 1.13, rotation: -0.3 },
    { x: 2.94, z: -1.36, scale: 0.9, rotation: 0.85 },
    { x: -1.05, z: -2.95, scale: 0.62, rotation: 2.1 },
  ]
  for (const spot of treeSpots) {
    const tree = createSakura(spot.scale, spot.rotation)
    tree.position.set(spot.x, terrainHeight(spot.x, spot.z) + 0.02, spot.z)
    island.add(tree)
  }

  // --- Giant chanterelle grove ------------------------------------------
  const capInner = new THREE.MeshStandardMaterial({
    color: 0xffae32, emissive: 0xff7d10, emissiveIntensity: 0.22, roughness: 0.5, metalness: 0.03,
    flatShading: true, side: THREE.DoubleSide,
  })
  const capOuter = new THREE.MeshStandardMaterial({
    color: 0xffcf63, emissive: 0xff8f1a, emissiveIntensity: 0.14, roughness: 0.68, metalness: 0.0,
    flatShading: true, side: THREE.DoubleSide,
  })
  const stemMaterial = new THREE.MeshStandardMaterial({ color: 0xe4bd68, roughness: 0.76, flatShading: true })
  const groveRandom = mulberry32(73)
  const mushroomSpots = [
    { x: -2.45, z: 1.55, height: 2.45, radius: 1.02, seed: 1 },
    { x: -1.82, z: 2.1, height: 1.6, radius: 0.68, seed: 2 },
    { x: -2.95, z: 2.24, height: 1.45, radius: 0.62, seed: 3 },
    { x: -2.86, z: 1.1, height: 1.15, radius: 0.52, seed: 4 },
    { x: -1.45, z: 1.42, height: 0.95, radius: 0.42, seed: 5 },
    { x: 2.86, z: 0.52, height: 2.15, radius: 0.9, seed: 6 },
    { x: 2.38, z: 1.08, height: 1.22, radius: 0.53, seed: 7 },
    { x: 3.28, z: 1.15, height: 1.05, radius: 0.48, seed: 8 },
    { x: 2.8, z: 1.92, height: 0.8, radius: 0.36, seed: 9 },
    { x: -3.3, z: 0.68, height: 0.62, radius: 0.28, seed: 10 },
    { x: -2.12, z: 2.55, height: 0.52, radius: 0.24, seed: 11 },
    { x: 2.12, z: 0.58, height: 0.5, radius: 0.23, seed: 12 },
  ]
  for (const spot of mushroomSpots) {
    const group = new THREE.Group()
    const stemH = spot.height * 0.58
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(spot.radius * 0.2, spot.radius * 0.135, stemH + 0.08, 8), stemMaterial)
    stem.position.y = (stemH + 0.08) / 2
    stem.castShadow = true
    group.add(stem)
    const inner = new THREE.Mesh(createFunnelGeometry(spot.height, spot.radius, spot.seed, true), capInner)
    inner.castShadow = true
    inner.receiveShadow = true
    group.add(inner)
    const outer = new THREE.Mesh(createFunnelGeometry(spot.height, spot.radius, spot.seed, false), capOuter)
    outer.castShadow = true
    group.add(outer)
    group.position.set(spot.x, terrainHeight(spot.x, spot.z) - 0.02, spot.z)
    group.rotation.y = groveRandom() * Math.PI * 2
    group.rotation.z = (groveRandom() - 0.5) * 0.1
    island.add(group)
  }
  const groveLight = new THREE.PointLight(0xffa63a, 10, 6.5, 2)
  groveLight.position.set(-2.3, 2.1, 1.6)
  island.add(groveLight)
  const groveHalo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow, color: 0xffae4a, transparent: true, opacity: 0.35, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }))
  groveHalo.position.set(-2.35, 1.75, 1.5)
  groveHalo.scale.set(3.4, 2.4, 1)
  island.add(groveHalo)

  // --- Cloud sea ---------------------------------------------------------
  const cloudMaterial = new THREE.MeshStandardMaterial({
    color: 0xd8bfd6, roughness: 1.0, metalness: 0.0, flatShading: true,
    emissive: 0x5e405f, emissiveIntensity: 0.25,
  })
  const cloudGeometry = new THREE.IcosahedronGeometry(1, 1)
  const cloudRig = new THREE.Group()
  cloudRig.name = 'cloud sea'
  const cloudRandom = mulberry32(109)
  for (let i = 0; i < 11; i++) {
    const angle = (i / 11) * Math.PI * 2 + cloudRandom() * 0.5
    const radius = 3.2 + cloudRandom() * 3.4
    const cloud = new THREE.Mesh(cloudGeometry, cloudMaterial)
    cloud.position.set(Math.cos(angle) * radius, -3.4 - cloudRandom() * 1.3, Math.sin(angle) * radius)
    cloud.scale.set(1.6 + cloudRandom() * 1.7, 0.48 + cloudRandom() * 0.32, 1.2 + cloudRandom() * 1.4)
    cloud.rotation.set(cloudRandom() * 0.4, cloudRandom() * Math.PI, cloudRandom() * 0.3)
    cloudRig.add(cloud)
  }
  island.add(cloudRig)
  const mistMaterial = new THREE.SpriteMaterial({ map: glow, color: 0xf2d5e8, transparent: true, opacity: 0.22, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false })
  const mistSprites: THREE.Sprite[] = []
  for (const [x, y, z, scale] of [[-4.4, -3.1, -2.8, 9], [4.2, -3.3, 0.4, 10], [0, -3.6, -4.2, 9]] as const) {
    const mist = new THREE.Sprite(mistMaterial)
    mist.position.set(x, y, z)
    mist.scale.set(scale, scale * 0.5, 1)
    island.add(mist)
    mistSprites.push(mist)
  }

  // A few small shards of rock drifting in the distance.
  const shardMaterial = new THREE.MeshStandardMaterial({ color: 0x514c67, roughness: 0.95, flatShading: true })
  for (const [x, y, z, s] of [[-6.2, 1.0, -4.0, 0.7], [6.6, 2.1, -3.1, 0.5], [5.0, -1.1, 3.4, 0.32]] as const) {
    const shard = new THREE.Mesh(cloudGeometry, shardMaterial)
    shard.position.set(x, y, z)
    shard.scale.set(s, s * 0.9, s)
    shard.rotation.set(x, y, z)
    island.add(shard)
  }

  // --- Fireflies, petals and the companion ------------------------------
  const fireflyGeometry = new THREE.BufferGeometry()
  const fireflyPositions: number[] = []
  const fireflyRandom = mulberry32(127)
  for (let i = 0; i < 90; i++) {
    const angle = fireflyRandom() * Math.PI * 2
    const radius = 1.2 + fireflyRandom() * 5.2
    fireflyPositions.push(Math.cos(angle) * radius, 0.5 + fireflyRandom() * 4.6, Math.sin(angle) * radius)
  }
  fireflyGeometry.setAttribute('position', new THREE.Float32BufferAttribute(fireflyPositions, 3))
  const fireflyMaterial = new THREE.PointsMaterial({
    map: glow, color: 0xffd593, size: 0.3, sizeAttenuation: true, transparent: true, opacity: 0.95,
    depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false,
  })
  const fireflies = new THREE.Points(fireflyGeometry, fireflyMaterial)
  fireflies.name = 'fireflies'
  island.add(fireflies)

  const petalRandom = mulberry32(149)
  const petalCount = 46
  const petalGeometry = new THREE.CircleGeometry(0.065, 5)
  const petalMaterial = new THREE.MeshStandardMaterial({
    color: 0xffb3cc, emissive: 0x6c1c36, emissiveIntensity: 0.3, roughness: 0.85, side: THREE.DoubleSide,
  })
  const petals = new THREE.InstancedMesh(petalGeometry, petalMaterial, petalCount)
  const petalData: { x: number; y: number; z: number; phase: number; speed: number; spin: number; drift: number }[] = []
  for (let i = 0; i < petalCount; i++) {
    petalData.push({
      x: -3.8 + petalRandom() * 7.8, y: -0.5 + petalRandom() * 5.4, z: -2.8 + petalRandom() * 5.8,
      phase: petalRandom() * 10, speed: 0.17 + petalRandom() * 0.22, spin: 0.6 + petalRandom() * 1.9, drift: 0.3 + petalRandom() * 0.6,
    })
  }
  island.add(petals)

  const pet = createPetActor({ shadows: true })
  pet.root.scale.setScalar(PET_SCALE)
  scene.add(pet.root)

  const sparkleGeometry = new THREE.BufferGeometry()
  const sparklePositions: number[] = []
  for (let i = 0; i < 22; i++) {
    const angle = (i / 22) * Math.PI * 2
    const radius = 1.05 + (i % 4) * 0.17
    sparklePositions.push(Math.cos(angle) * radius, 0.35 + Math.sin(i * 1.7) * 0.55, Math.sin(angle) * radius * 0.6)
  }
  sparkleGeometry.setAttribute('position', new THREE.Float32BufferAttribute(sparklePositions, 3))
  const sparkleMaterial = new THREE.PointsMaterial({
    map: glow, color: 0xffe2a0, size: 0.32, sizeAttenuation: true, transparent: true, opacity: 0.95,
    depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false,
  })
  const sparkles = new THREE.Points(sparkleGeometry, sparkleMaterial)
  scene.add(sparkles)

  // Camera and pointer controls.
  let azimuth = 0.52
  let polar = 1.32
  let distance = 14.6
  let targetAzimuth = azimuth
  let targetPolar = polar
  let targetDistance = distance
  let pointerX = 0
  let pointerY = 0
  let targetPointerX = 0
  let targetPointerY = 0
  let aspect = 1.6
  let currentLight: LightMode = options.lighting || 'dusk'
  let dragging = false
  let dragX = 0
  let dragY = 0
  let activeMood: PetMood = 'idle'
  let disposed = false
  let inView = true
  let reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  let frame = 0

  function setLighting(mode: LightMode) {
    const preset = PRESETS[mode]
    currentLight = mode
    if (scene.background && scene.background !== sky.rig) {
      const old = scene.background
      if (old instanceof THREE.Texture) old.dispose()
    }
    scene.background = makeSkyTexture(preset)
    ;(scene.fog as THREE.Fog).color.set(preset.fog)
    hemi.color.set(preset.hemiSky)
    hemi.groundColor.set(preset.hemiGround)
    hemi.intensity = preset.hemi
    key.color.set(preset.key)
    key.intensity = preset.keyIntensity
    key.position.set(...preset.keyPos)
    rim.color.set(preset.rim)
    rim.intensity = preset.rimIntensity
    rim.position.set(...preset.rimPos)
    renderer.toneMappingExposure = preset.exposure
    windowMat.emissiveIntensity = preset.window
    lanternMat.emissiveIntensity = preset.lantern
    houseLight.intensity = preset.houseLight
    groveLight.intensity = preset.groveLight
    fireflyMaterial.opacity = preset.fireflies
    sky.starMaterial.opacity = preset.stars
    sky.moonMaterial.opacity = preset.moon
    sky.moonMaterial.color.set(preset.moonColor)
    cloudMaterial.color.set(preset.cloud)
    mistMaterial.opacity = preset.mist
    const glowFactor = mode === 'night' ? 1.25 : mode === 'dawn' ? 0.38 : 1
    for (const halo of lanternGlowSprites) halo.material.opacity = 0.68 * glowFactor
    for (const halo of stoneLanterns) halo.material.opacity = 0.48 * glowFactor
    windowHalo.material.opacity = 0.55 * glowFactor
    groveHalo.material.opacity = 0.35 * glowFactor
    petFill.color.set(mode === 'night' ? 0xc7d4ff : 0xffe2ce)
    petFill.intensity = mode === 'night' ? 1.1 : 0.85
  }

  function setMood(mood: PetMood) {
    activeMood = mood
    pet.setMood(mood)
  }

  function constrainPolar(value: number) {
    return THREE.MathUtils.clamp(value, 0.95, 1.52)
  }

  function zoomBy(factor: number) {
    targetDistance = THREE.MathUtils.clamp(targetDistance * factor, 10.5, 21.5)
  }

  function orbitBy(azimuthDelta: number, polarDelta: number) {
    targetAzimuth += azimuthDelta
    targetPolar = constrainPolar(targetPolar + polarDelta)
  }

  function resetView() {
    targetAzimuth = 0.52
    targetPolar = 1.32
    targetDistance = 14.6
  }

  function handleKey(key: string, shiftKey = false) {
    const step = shiftKey ? 0.24 : 0.13
    if (key === 'ArrowLeft') { orbitBy(-step, 0); return true }
    if (key === 'ArrowRight') { orbitBy(step, 0); return true }
    if (key === 'ArrowUp') { orbitBy(0, -step * 0.55); return true }
    if (key === 'ArrowDown') { orbitBy(0, step * 0.55); return true }
    if (key === '+' || key === '=') { zoomBy(0.88); return true }
    if (key === '-' || key === '_') { zoomBy(1.14); return true }
    if (key === 'Home' || key === '0') { resetView(); return true }
    return false
  }

  function resize() {
    const rect = canvas.getBoundingClientRect()
    if (rect.width < 2 || rect.height < 2) return
    aspect = rect.width / rect.height
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75))
    renderer.setSize(rect.width, rect.height, false)
    camera.aspect = aspect
    camera.updateProjectionMatrix()
  }

  const resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(canvas)
  const intersectionObserver = new IntersectionObserver((entries) => {
    inView = entries.some((entry) => entry.isIntersecting)
  }, { rootMargin: '80px' })
  intersectionObserver.observe(canvas)
  const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
  const onMotionChange = (event: MediaQueryListEvent) => { reduced = event.matches }
  motionQuery.addEventListener?.('change', onMotionChange)

  const onPointerDown = (event: PointerEvent) => {
    if (event.pointerType === 'mouse' && event.button !== 0) return
    dragging = true
    dragX = event.clientX
    dragY = event.clientY
    canvas.setPointerCapture?.(event.pointerId)
  }
  const onPointerMove = (event: PointerEvent) => {
    const rect = canvas.getBoundingClientRect()
    targetPointerX = ((event.clientX - rect.left) / rect.width) * 2 - 1
    targetPointerY = ((event.clientY - rect.top) / rect.height) * 2 - 1
    if (!dragging) return
    const dx = event.clientX - dragX
    const dy = event.clientY - dragY
    dragX = event.clientX
    dragY = event.clientY
    targetAzimuth -= dx * 0.006
    targetPolar = constrainPolar(targetPolar - dy * 0.004)
  }
  const endDrag = (event: PointerEvent) => {
    dragging = false
    canvas.releasePointerCapture?.(event.pointerId)
  }
  const onPointerLeave = () => { targetPointerX = 0; targetPointerY = 0 }
  canvas.addEventListener('pointerdown', onPointerDown)
  canvas.addEventListener('pointermove', onPointerMove)
  canvas.addEventListener('pointerup', endDrag)
  canvas.addEventListener('pointercancel', endDrag)
  canvas.addEventListener('pointerleave', onPointerLeave)
  canvas.addEventListener('webglcontextlost', (event) => { event.preventDefault() })

  resize()
  setLighting(options.lighting || 'dusk')
  setMood('idle')

  function updatePet(time: number, dt: number) {
    const motion = reduced ? 0.22 : 1
    const px = Math.sin(time * 0.24 + 0.6) * 1.25 * motion + 0.12
    const pz = Math.cos(time * 0.21) * 0.4 * motion + 0.58
    const py = PET_Y + Math.sin(time * 0.9) * 0.11 * motion
    pet.root.position.set(px, py, pz)
    pet.root.rotation.y = azimuth
    pet.root.scale.setScalar(PET_SCALE * (1 + Math.sin(time * 0.6) * 0.008 * motion))
    pet.update(time, dt, pointerX, pointerY, reduced)
    sparkles.position.set(px, py + 0.15, pz)
    sparkles.rotation.y = reduced ? 0.4 : time * 0.8
    const showSparkles = activeMood === 'happy' || activeMood === 'done' || activeMood === 'love' || activeMood === 'wow'
    sparkles.visible = showSparkles
    sparkleMaterial.opacity = reduced ? 0.75 : 0.72 + Math.sin(time * 5) * 0.18
  }

  function updatePetals(time: number) {
    for (let i = 0; i < petalCount; i++) {
      const petal = petalData[i]
      if (!reduced) {
        petal.y -= petal.speed * 0.016 * 1.6
        if (petal.y < -0.65) {
          petal.y = 5.4 + petalRandom() * 0.6
          petal.x = -3.8 + petalRandom() * 7.8
          petal.z = -2.8 + petalRandom() * 5.8
        }
      }
      const sway = Math.sin(time * petal.drift + petal.phase) * 0.32
      dummy.position.set(petal.x + sway, petal.y, petal.z + Math.cos(time * petal.drift * 0.8 + petal.phase) * 0.2)
      dummy.rotation.set(time * petal.spin * 0.55, petal.phase, Math.sin(time * petal.spin + petal.phase))
      dummy.scale.set(1, 0.66, 1)
      dummy.updateMatrix()
      petals.setMatrixAt(i, dummy.matrix)
    }
    petals.instanceMatrix.needsUpdate = true
  }

  function frameLoop(now: number) {
    if (disposed) return
    frame = requestAnimationFrame(frameLoop)
    const dt = Math.min((now - clock.last) / 1000, 0.05)
    clock.last = now
    if (!inView || document.visibilityState === 'hidden') return
    clock.time += dt
    const time = clock.time
    const k = 1 - Math.exp(-6 * dt)
    azimuth += (targetAzimuth - azimuth) * k
    polar += (targetPolar - polar) * k
    distance += (targetDistance - distance) * k
    pointerX += (targetPointerX - pointerX) * (1 - Math.exp(-4 * dt))
    pointerY += (targetPointerY - pointerY) * (1 - Math.exp(-4 * dt))
    const fit = Math.max(1, 1.04 / Math.max(aspect, 0.35))
    const radius = distance * fit
    camera.position.set(
      CAMERA_TARGET.x + radius * Math.sin(polar) * Math.sin(azimuth),
      CAMERA_TARGET.y + radius * Math.cos(polar),
      CAMERA_TARGET.z + radius * Math.sin(polar) * Math.cos(azimuth),
    )
    camera.lookAt(CAMERA_TARGET)
    sky.rig.position.copy(camera.position)
    if (!reduced) {
      sky.stars.rotation.y = time * 0.006
      sky.rig.position.y += Math.sin(time * 0.6) * 0.25
      cloudRig.rotation.y = time * 0.007
      cloudRig.position.y = Math.sin(time * 0.45) * 0.09
      fireflies.rotation.y = time * 0.018
      fireflyMaterial.opacity = PRESETS[currentLight].fireflies * (0.85 + Math.sin(time * 1.1) * 0.12)
    }
    ripples.forEach((ripple, index) => {
      const phase = (time * 0.2 + index * 0.33) % 1
      ripple.scale.set(0.36 + phase * 0.98, 0.3 + phase * 0.68, 1)
      ;(ripple.material as THREE.MeshBasicMaterial).opacity = (reduced ? 0.12 : 0.28) * (1 - phase)
    })
    updatePetals(time)
    updatePet(time, dt)
    renderer.render(scene, camera)
  }

  frame = requestAnimationFrame(frameLoop)

  return {
    setMood,
    setLighting,
    zoomBy,
    orbitBy,
    resetView,
    handleKey,
    dispose() {
      if (disposed) return
      disposed = true
      cancelAnimationFrame(frame)
      resizeObserver.disconnect()
      intersectionObserver.disconnect()
      motionQuery.removeEventListener?.('change', onMotionChange)
      canvas.removeEventListener('pointerdown', onPointerDown)
      canvas.removeEventListener('pointermove', onPointerMove)
      canvas.removeEventListener('pointerup', endDrag)
      canvas.removeEventListener('pointercancel', endDrag)
      canvas.removeEventListener('pointerleave', onPointerLeave)
      pet.dispose()
      const materials = new Set<THREE.Material>()
      const geometries = new Set<THREE.BufferGeometry>()
      scene.traverse((object) => {
        const mesh = object as THREE.Mesh
        if (mesh.isMesh) {
          if (mesh.geometry) geometries.add(mesh.geometry)
          const materialList = Array.isArray(mesh.material) ? mesh.material : [mesh.material]
          for (const material of materialList) if (material) materials.add(material)
        }
        const points = object as THREE.Points
        if (points.isPoints) materials.add(points.material as THREE.Material)
      })
      geometries.forEach((geometry) => geometry.dispose())
      materials.forEach((material) => {
        const list = material as THREE.Material & { map?: THREE.Texture | null }
        list.map?.dispose()
        material.dispose()
      })
      sky.starGeometry.dispose()
      sky.starMaterial.dispose()
      sky.moonMaterial.map?.dispose()
      sky.moonMaterial.dispose()
      if (scene.background instanceof THREE.Texture) scene.background.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
    },
  }
}

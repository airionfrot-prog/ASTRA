/** All expressions from ASTRID Design System v1.0 / Pixel Mini. */
export const PET_MOODS = [
  'idle', 'happy', 'curious', 'wow', 'wink', 'shy', 'sad', 'angry', 'tired',
  'sleep', 'listen', 'talk', 'think', 'done', 'error', 'search', 'love', 'load',
] as const

export type PetMood = (typeof PET_MOODS)[number]

export const MOOD_DURATION: Record<PetMood, number> = {
  idle: 1800,
  happy: 2600,
  curious: 3000,
  wow: 2400,
  wink: 2000,
  shy: 2800,
  sad: 3000,
  angry: 2600,
  tired: 3200,
  sleep: 4200,
  listen: 3000,
  talk: 2800,
  think: 3600,
  done: 3400,
  error: 3600,
  search: 3200,
  love: 3000,
  load: 3000,
}

export const LIGHT_MODES = ['dusk', 'dawn', 'night'] as const
export type LightMode = (typeof LIGHT_MODES)[number]

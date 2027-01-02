import { z } from 'zod'

import { MAP_ZONES } from '@/domain/opggCoordinates'

export const healthSchema = z.object({
  ok: z.boolean(),
  version: z.string(),
  anchor: z.tuple([z.number(), z.number()]),
  active: z.boolean(),
  x: z.number(),
  y: z.number(),
  label: z.string(),
})

export const ocrStateSchema = z.object({
  ok: z.boolean(),
  active: z.boolean().optional(),
  status: z.enum(['idle', 'selecting', 'reading', 'copied', 'error', 'cancelled']),
  text: z.string().default(''),
  error: z.string().default(''),
})

export const gameMarkerStateSchema = z.object({
  ok: z.boolean(),
  active: z.boolean(),
  status: z.enum([
    'idle',
    'selecting',
    'calibrating',
    'moving',
    'marking',
    'completed',
    'cancelled',
    'error',
  ]),
  target: z.tuple([z.number(), z.number()]).nullable(),
  current: z.tuple([z.number(), z.number()]).nullable(),
  distanceMeters: z.number().nullable(),
  message: z.string(),
  error: z.string(),
})

export const mouseLoopStateSchema = z.object({
  ok: z.boolean(),
  active: z.boolean(),
  status: z.enum(['idle', 'running', 'waiting', 'cancelled', 'error']),
  intervalSeconds: z.number().nonnegative().default(40),
  message: z.string().default(''),
  error: z.string().default(''),
})

export const autoLoopStateSchema = z.object({
  ok: z.boolean(),
  active: z.boolean(),
  calibrating: z.boolean().default(false),
  status: z.enum(['idle', 'running', 'paused', 'calibrating', 'stopped', 'error']),
  step: z.string().default(''),
  stepIndex: z.number().int().default(-1),
  iterations: z.number().int().nonnegative().default(0),
  message: z.string().default(''),
  error: z.string().default(''),
  coords: z.record(z.string(), z.tuple([z.number(), z.number()]).nullable()).default({}),
  missingCoords: z.array(z.string()).default([]),
  steps: z.array(z.string()).default([]),
})

export const hatcheryCollectStateSchema = z.object({
  ok: z.boolean(),
  active: z.boolean(),
  status: z.enum(['idle', 'running', 'paused', 'stopped', 'error']),
  step: z.string().default(''),
  stepIndex: z.number().int().default(-1),
  iterations: z.number().int().nonnegative().default(0),
  complete: z.number().int().nonnegative().default(0),
  hatchery: z.boolean().default(false),
  message: z.string().default(''),
  error: z.string().default(''),
})

export const arenaLoopStateSchema = z.object({
  ok: z.boolean(),
  active: z.boolean(),
  status: z.enum(['idle', 'running', 'paused', 'stopped', 'error']),
  step: z.string().default(''),
  stepIndex: z.number().int().default(-1),
  iterations: z.number().int().nonnegative().default(0),
  message: z.string().default(''),
  error: z.string().default(''),
  steps: z.array(z.string()).default([]),
})

export const playerPositionSchema = z.object({
  gameX: z.number().finite(),
  gameY: z.number().finite(),
  gameZ: z.number().finite(),
  mapZone: z.enum(MAP_ZONES),
  updatedAt: z.string(),
})

export const playerPositionStateSchema = z.object({
  ok: z.boolean(),
  status: z.enum([
    'ready',
    'not_running',
    'access_denied',
    'unsupported',
    'unsupported_build',
    'waiting_for_player',
    'invalid_position',
    'probe_error',
  ]),
  processFound: z.boolean(),
  readAccess: z.boolean(),
  pid: z.number().int().nullable(),
  position: playerPositionSchema.nullable(),
  error: z.string(),
})

export const collectedEffigiesSchema = z.object({
  ok: z.boolean(),
  status: z.enum(['ready', 'no_save', 'error']),
  collected: z.number(),
  matched: z.number(),
  markerIds: z.array(z.string()),
  error: z.string(),
})

const listChecksSchema = z.object({
  alphas: z.array(z.string()).default([]),
  bounties: z.array(z.string()).default([]),
  effigies: z.array(z.string()).default([]),
  dungeons: z.array(z.string()).default([]),
  towers: z.array(z.string()).default([]),
  journals: z.array(z.string()).default([]),
  oilrigs: z.array(z.string()).default([]),
  camps: z.array(z.string()).default([]),
  collectibles: z.array(z.string()).default([]),
  travel: z.array(z.string()).default([]),
})

export const collectedListsSchema = z.object({
  ok: z.boolean(),
  status: z.enum(['ready', 'no_save', 'error']),
  matched: z.number(),
  checks: listChecksSchema,
  error: z.string(),
})

export const basePalSchema = z.object({
  instanceId: z.string(),
  characterId: z.string(),
  species: z.string(),
  nickname: z.string(),
  level: z.number().int(),
  stars: z.number().int().min(0).max(4),
  alpha: z.boolean(),
})

export const baseCampSchema = z.object({
  id: z.string(),
  index: z.number().int(),
  name: z.string(),
  pals: z.array(basePalSchema),
})

export const basePalsStateSchema = z.object({
  ok: z.boolean(),
  status: z.enum(['ready', 'no_save', 'error']),
  bases: z.array(baseCampSchema),
  error: z.string(),
})

export const ownedPalsStateSchema = z.object({
  ok: z.boolean(),
  status: z.enum(['ready', 'no_save', 'error']),
  species: z.array(z.string()),
  error: z.string(),
})

export const dungeonPortalsSchema = z.object({
  ok: z.boolean(),
  status: z.enum(['ready', 'no_save', 'error']),
  matched: z.number(),
  active: z.number(),
  cooldown: z.number(),
  activeMarkerIds: z.array(z.string()),
  cooldownMarkerIds: z.array(z.string()),
  error: z.string(),
})

export const liveEggSchema = z.object({
  id: z.string(),
  eggId: z.string(),
  eggName: z.string(),
  palId: z.string(),
  palName: z.string(),
  alpha: z.boolean(),
  distanceMeters: z.number().finite(),
  gameX: z.number().finite(),
  gameY: z.number().finite(),
  gameZ: z.number().finite(),
  mapZone: z.enum(MAP_ZONES).nullable(),
  loaded: z.boolean().default(true),
})

export const liveNamedSkillSchema = z.object({
  id: z.string(),
  name: z.string(),
})

export const livePalSchema = z.object({
  id: z.string(),
  palId: z.string(),
  name: z.string(),
  alpha: z.boolean(),
  lucky: z.boolean(),
  wild: z.boolean().default(true),
  predator: z.boolean(),
  gender: z.string(),
  level: z.number().int(),
  rank: z.number().int(),
  hpIv: z.number().int(),
  attackIv: z.number().int(),
  defenseIv: z.number().int(),
  averageIv: z.number().int(),
  elements: z.array(z.string()),
  passives: z.array(liveNamedSkillSchema),
  skills: z.array(liveNamedSkillSchema),
  distanceMeters: z.number().finite(),
  gameX: z.number().finite(),
  gameY: z.number().finite(),
  gameZ: z.number().finite(),
  mapZone: z.enum(MAP_ZONES).nullable(),
})

export const liveTrackObjectSchema = z.object({
  id: z.string(),
  category: z.string(),
  className: z.string(),
  name: z.string(),
  palId: z.string(),
  alpha: z.boolean(),
  contents: z
    .array(
      z.object({
        id: z.string(),
        name: z.string(),
        count: z.number().int(),
      }),
    )
    .default([]),
  distanceMeters: z.number().finite(),
  gameX: z.number().finite(),
  gameY: z.number().finite(),
  gameZ: z.number().finite(),
  mapZone: z.enum(MAP_ZONES).nullable(),
})

const liveTrackingStatusSchema = z.enum([
  'ready',
  'not_running',
  'access_denied',
  'unsupported',
  'unsupported_build',
  'waiting_for_player',
  'invalid_position',
  'probe_error',
])

export const liveTrackingPresentSchema = z.object({
  ok: z.boolean(),
  present: z.boolean(),
  status: liveTrackingStatusSchema.optional(),
  error: z.string(),
})

export const liveTrackingStateSchema = z.object({
  ok: z.boolean(),
  status: liveTrackingStatusSchema,
  pals: z.array(livePalSchema),
  fishable: z.array(liveTrackObjectSchema),
  mineables: z.array(liveTrackObjectSchema),
  gatherables: z.array(liveTrackObjectSchema),
  effigies: z.array(liveTrackObjectSchema),
  loot: z.array(liveTrackObjectSchema),
  treasures: z.array(liveTrackObjectSchema),
  other: z.array(liveTrackObjectSchema),
  updatedAt: z.string(),
  error: z.string(),
})

export const liveEggsStateSchema = z.object({
  ok: z.boolean(),
  status: z.enum([
    'ready',
    'not_running',
    'access_denied',
    'unsupported',
    'unsupported_build',
    'waiting_for_player',
    'invalid_position',
    'probe_error',
  ]),
  eggs: z.array(liveEggSchema),
  updatedAt: z.string(),
  error: z.string(),
})

export const directionArrowStateSchema = z.object({
  ok: z.boolean(),
  active: z.boolean(),
  status: z.enum(['idle', 'waiting', 'guiding', 'hidden', 'wrong_zone', 'error']),
  target: z
    .object({
      gameX: z.number(),
      gameY: z.number(),
      gameZ: z.number().nullable(),
      label: z.string(),
    })
    .nullable(),
  distanceMeters: z.number().nullable(),
  message: z.string(),
  error: z.string(),
})

export type HealthState = z.infer<typeof healthSchema>
export type OcrState = z.infer<typeof ocrStateSchema>
export type GameMarkerState = z.infer<typeof gameMarkerStateSchema>
export type MouseLoopState = z.infer<typeof mouseLoopStateSchema>
export type ArenaLoopState = z.infer<typeof arenaLoopStateSchema>
export type AutoLoopState = z.infer<typeof autoLoopStateSchema>
export type HatcheryCollectState = z.infer<typeof hatcheryCollectStateSchema>
export type PlayerPosition = z.infer<typeof playerPositionSchema>
export type PlayerPositionState = z.infer<typeof playerPositionStateSchema>
export type DirectionArrowState = z.infer<typeof directionArrowStateSchema>
export type DirectionTarget = NonNullable<DirectionArrowState['target']>
export type LiveEgg = z.infer<typeof liveEggSchema>
export type LiveEggsState = z.infer<typeof liveEggsStateSchema>
export type LivePal = z.infer<typeof livePalSchema>
export type LiveTrackObject = z.infer<typeof liveTrackObjectSchema>
export type LiveTrackingState = z.infer<typeof liveTrackingStateSchema>
export type LiveTrackingPresent = z.infer<typeof liveTrackingPresentSchema>
export type CollectedEffigiesState = z.infer<typeof collectedEffigiesSchema>
export type CollectedListsState = z.infer<typeof collectedListsSchema>
export type BasePal = z.infer<typeof basePalSchema>
export type BasePalsState = z.infer<typeof basePalsStateSchema>
export type OwnedPalsState = z.infer<typeof ownedPalsStateSchema>
export type DungeonPortalsState = z.infer<typeof dungeonPortalsSchema>

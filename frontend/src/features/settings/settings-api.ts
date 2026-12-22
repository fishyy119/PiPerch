import { z } from 'zod'

import { api } from '@/shared/http'

export const settingsSchema = z.object({
  pixivCookie: z.string().nullable(),
  proxyUrl: z.string().nullable(),
  libraryRoot: z.string(),
  downloadConcurrency: z.number().int().min(1).max(8),
  requestIntervalMs: z.number().int().min(0).max(60_000),
  autoBookmarkOnDownload: z.boolean(),
  webpEnabled: z.boolean(),
  webpQuality: z.number().int().min(1).max(100),
})
export type Settings = z.infer<typeof settingsSchema>
export type SettingsPatch = Partial<Omit<Settings, 'libraryRoot'>>

const cookieValidationSchema = z.object({ valid: z.boolean() })
export type CookieValidationResult = z.infer<typeof cookieValidationSchema>

const libraryMigrationSchema = z.discriminatedUnion('status', [
  z.object({ status: z.literal('cancelled'), message: z.string() }),
  z.object({
    status: z.literal('started'),
    message: z.string(),
    targetPath: z.string(),
    instanceId: z.string(),
  }),
])
export type LibraryMigrationResult = z.infer<typeof libraryMigrationSchema>

const healthSchema = z.object({
  status: z.literal('ok'),
  database: z.literal('ok'),
  instanceId: z.string(),
})
export type HealthStatus = z.infer<typeof healthSchema>

export async function getSettings(): Promise<Settings> {
  return settingsSchema.parse(await api.get<unknown>('/api/settings'))
}

export async function patchSettings(settings: SettingsPatch): Promise<Settings> {
  return settingsSchema.parse(await api.patch<unknown>('/api/settings', settings))
}

export async function validatePixivCookie(value: string): Promise<CookieValidationResult> {
  return cookieValidationSchema.parse(
    await api.post<unknown>('/api/settings/pixiv-cookie/validate', { value }),
  )
}

export async function migrateLibraryRoot(): Promise<LibraryMigrationResult> {
  return libraryMigrationSchema.parse(await api.post<unknown>('/api/settings/library-root/migrate'))
}

export async function getHealth(): Promise<HealthStatus> {
  return healthSchema.parse(await api.get<unknown>('/api/health'))
}

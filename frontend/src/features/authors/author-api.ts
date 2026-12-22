import { z } from 'zod'

import { api, type ApiRequestOptions } from '@/shared/http'

const userProfileSchema = z.object({
  avatarUrl: z.string().startsWith('/api/pixiv-images?url=').nullable(),
  isFollowed: z.boolean().nullable(),
})

export type UserProfile = z.infer<typeof userProfileSchema>

export const authorSummarySchema = z.object({
  userId: z.number().int().positive(),
  name: z.string(),
  avatarUrl: z.string().startsWith('/api/pixiv-images?url=').nullable(),
})

export type AuthorSummary = z.infer<typeof authorSummarySchema>

export function userProfileKey(userId: number): readonly ['user-profile', number] {
  return ['user-profile', userId]
}

function userFollowPath(userId: number): string {
  return `/api/authors/${encodeURIComponent(String(userId))}/follow`
}

export async function getUserProfile(
  userId: number,
  options?: ApiRequestOptions,
): Promise<UserProfile> {
  const path = `/api/authors/${encodeURIComponent(String(userId))}/profile`
  return userProfileSchema.parse(await api.get<unknown>(path, options))
}

export async function listFollowedUsers(refresh = false): Promise<AuthorSummary[]> {
  const schema = z.object({ items: z.array(authorSummarySchema) })
  const query = refresh ? '?refresh=true' : ''
  return schema.parse(await api.get<unknown>(`/api/authors/followed${query}`)).items
}

export async function followUser(userId: number): Promise<void> {
  await api.post<undefined>(userFollowPath(userId))
}

export async function unfollowUser(userId: number): Promise<void> {
  await api.delete<undefined>(userFollowPath(userId))
}

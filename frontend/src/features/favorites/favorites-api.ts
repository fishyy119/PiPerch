import { z } from 'zod'

import { api } from '@/shared/http'

const favoriteStateSchema = z
  .object({
    artworkId: z.number().int().positive(),
    isFavorite: z.boolean(),
    pixivSynced: z.boolean(),
  })
  .transform(({ artworkId, ...item }) => ({ ...item, localArtworkId: artworkId }))
export type FavoriteState = z.infer<typeof favoriteStateSchema>

const favoriteSyncPlanSchema = z.object({
  planId: z.string(),
  pixivFavoriteCount: z.number().int().nonnegative(),
  localArtworkCount: z.number().int().nonnegative(),
  localFavoriteCount: z.number().int().nonnegative(),
  matchedFavoriteCount: z.number().int().nonnegative(),
  unavailableLocallyCount: z.number().int().nonnegative(),
  addCount: z.number().int().nonnegative(),
  removeCount: z.number().int().nonnegative(),
  preservedFavoriteCount: z.number().int().nonnegative(),
})
export type FavoriteSyncPlan = z.infer<typeof favoriteSyncPlanSchema>

const favoriteSyncResultSchema = z.object({
  added: z.number().int().nonnegative(),
  removed: z.number().int().nonnegative(),
})
export type FavoriteSyncResult = z.infer<typeof favoriteSyncResultSchema>

export async function replaceFavoriteState(
  artworkId: number,
  isFavorite: boolean,
): Promise<FavoriteState> {
  return favoriteStateSchema.parse(
    await api.put<unknown>(`/api/artworks/${String(artworkId)}/favorite`, {
      isFavorite,
    }),
  )
}

export async function createFavoriteSyncPlan(): Promise<FavoriteSyncPlan> {
  return favoriteSyncPlanSchema.parse(await api.post<unknown>('/api/favorite-sync-plans'))
}

export async function applyFavoriteSyncPlan(planId: string): Promise<FavoriteSyncResult> {
  return favoriteSyncResultSchema.parse(
    await api.post<unknown>(`/api/favorite-sync-plans/${encodeURIComponent(planId)}/apply`),
  )
}

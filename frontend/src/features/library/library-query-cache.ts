import type { QueryClient } from '@tanstack/vue-query'

import type { ArtworkDetail, ArtworkListFilters } from '../artworks/artworks-api'

export const artworkQueryKeys = {
  all: ['artworks'] as const,
  list: (filters: ArtworkListFilters) => ['artworks', 'list', filters] as const,
  detail: (artworkId: number) => ['artworks', 'detail', artworkId] as const,
  images: (artworkIds: readonly number[]) => ['artworks', 'images', artworkIds] as const,
  relatedByArtwork: (artworkId: number) => ['artworks', 'related', artworkId] as const,
  related: (artworkId: number, limit: number) => ['artworks', 'related', artworkId, limit] as const,
  tags: (search: string, includeIds: number[]) => ['artworks', 'tags', search, includeIds] as const,
  authors: (search: string, includeIds: number[]) =>
    ['artworks', 'authors', search, includeIds] as const,
  series: (page: number, search: string) => ['artworks', 'series', page, search] as const,
}

export const groupQueryKeys = {
  all: ['groups'] as const,
  list: () => ['groups', 'list'] as const,
}

export const statisticsQueryKeys = {
  groupCombinations: () => ['statistics', 'group-combinations'] as const,
}

export function updateArtworkDetail(
  queryClient: QueryClient,
  artworkId: number,
  update: (artwork: ArtworkDetail) => ArtworkDetail,
): void {
  queryClient.setQueryData<ArtworkDetail>(artworkQueryKeys.detail(artworkId), (artwork) =>
    artwork ? update(artwork) : artwork,
  )
}

export function removeArtworkData(queryClient: QueryClient, artworkId: number): void {
  queryClient.removeQueries({ queryKey: artworkQueryKeys.detail(artworkId), exact: true })
  queryClient.removeQueries({ queryKey: artworkQueryKeys.relatedByArtwork(artworkId) })
}

export async function invalidateArtworkData(queryClient: QueryClient): Promise<void> {
  await queryClient.invalidateQueries({
    queryKey: artworkQueryKeys.all,
    predicate: ({ queryKey }) => queryKey[1] !== 'images',
  })
}

export function invalidateArtworkImages(
  queryClient: QueryClient,
  artworkIds: readonly number[],
): Promise<void> {
  const changedIds = new Set(artworkIds)
  return queryClient.invalidateQueries({
    queryKey: ['artworks', 'images'],
    predicate: ({ queryKey }) =>
      Array.isArray(queryKey[2]) &&
      queryKey[2].some((id: unknown) => typeof id === 'number' && changedIds.has(id)),
  })
}

export async function invalidateGroupQueries(queryClient: QueryClient): Promise<void> {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: groupQueryKeys.all }),
    queryClient.invalidateQueries({ queryKey: statisticsQueryKeys.groupCombinations() }),
  ])
}

export async function invalidateArtworkGroupData(queryClient: QueryClient): Promise<void> {
  await Promise.all([invalidateArtworkData(queryClient), invalidateGroupQueries(queryClient)])
}

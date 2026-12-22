import { z } from 'zod'

import { api } from '@/shared/http'

import { artworkGroupSchema } from '../groups/groups-api'
import { artworkTypeSchema } from './artwork'
import { artworkSourceSchema } from './artwork-source'

export const tagSchema = z.object({
  tagId: z.number().int(),
  name: z.string(),
  translatedName: z.string().nullable().optional(),
  artworkCount: z.number().int().nullable().optional(),
})
export type Tag = z.infer<typeof tagSchema>

const artworkImageSchema = z.object({
  artworkId: z.number().int().positive(),
  role: z.enum(['page', 'ugoira']),
  pageIndex: z.number().int().nonnegative().nullable(),
  width: z.number().int().positive().nullable(),
  height: z.number().int().positive().nullable(),
})
export type ArtworkImage = z.infer<typeof artworkImageSchema>

const artworkSummaryWireSchema = z.object({
  artworkId: z.number().int().positive(),
  source: artworkSourceSchema,
  remoteId: z.number().int().positive(),
  title: z.string(),
  artworkType: artworkTypeSchema,
  authorId: z.number().int().positive(),
  authorName: z.string(),
  seriesId: z.number().int().positive().nullable(),
  seriesTitle: z.string().nullable(),
  pageCount: z.number().int().positive(),
  xRestrict: z.number().int().nonnegative().nullable(),
  isAi: z.boolean().nullable(),
  publishedAt: z.string().nullable(),
  downloadedAt: z.string(),
  isFavorite: z.boolean(),
  groupIds: z.array(z.number().int().positive()),
})
export const artworkSummarySchema = artworkSummaryWireSchema.transform(
  ({ artworkId, ...item }) => ({
    ...item,
    localArtworkId: artworkId,
  }),
)
export type ArtworkSummary = z.infer<typeof artworkSummarySchema>

const artworkPageSchema = z.object({
  items: z.array(artworkSummarySchema),
  page: z.number().int(),
  size: z.number().int(),
  totalElements: z.number().int(),
  totalPages: z.number().int(),
})
export type ArtworkPage = z.infer<typeof artworkPageSchema>

const namedCountSchema = z.object({
  itemId: z.number().int().positive(),
  name: z.string(),
  count: z.number().int(),
  subtitle: z.string().nullable(),
})
export type NamedCount = z.infer<typeof namedCountSchema>

const namedCountPageSchema = z.object({
  items: z.array(namedCountSchema),
  page: z.number().int(),
  size: z.number().int(),
  totalElements: z.number().int(),
  totalPages: z.number().int(),
})
export type NamedCountPage = z.infer<typeof namedCountPageSchema>

const artworkLinkSchema = z.object({
  source: artworkSourceSchema,
  remoteId: z.number().int().positive(),
  localArtworkId: z.number().int().positive().nullable(),
})
export type ArtworkLink = z.infer<typeof artworkLinkSchema>

export const artworkDetailSchema = artworkSummaryWireSchema
  .extend({
    description: z.string(),
    artworkLinks: z.record(z.string(), artworkLinkSchema),
    externalLinks: z.record(z.string(), z.string().nullable()).default({}),
    tags: z.array(tagSchema),
    groups: z.array(artworkGroupSchema.pick({ groupId: true, name: true, description: true })),
    images: z.array(artworkImageSchema),
    ugoiraFrames: z.array(z.object({ fileName: z.string(), delayMs: z.number().int() })),
  })
  .transform(({ artworkId, ...item }) => ({ ...item, localArtworkId: artworkId }))
export type ArtworkDetail = z.infer<typeof artworkDetailSchema>

export type MultiValueMatch = 'any' | 'all'
export type AuthorFilter = number | 'followed' | 'unfollowed'

export interface ArtworkListFilters {
  page: number
  size: number
  search: string
  tagIds: number[]
  tagMatch: MultiValueMatch
  authorId?: AuthorFilter
  seriesId?: number
  artworkType?: string
  rating: string
  ai: string
  favorite: string
  groupIds: number[]
  groupMatch: MultiValueMatch
  sort: string
  order: string
  randomSeed?: number
}

function artworkListQuery(filters: ArtworkListFilters): URLSearchParams {
  const params = new URLSearchParams({
    page: String(filters.page),
    size: String(filters.size),
    search: filters.search,
    tagMatch: filters.tagMatch,
    rating: filters.rating,
    ai: filters.ai,
    favorite: filters.favorite,
    groupMatch: filters.groupMatch,
    sort: filters.sort,
    order: filters.order,
  })
  filters.tagIds.forEach((id) => params.append('tagId', String(id)))
  filters.groupIds.forEach((id) => params.append('groupId', String(id)))
  if (filters.authorId !== undefined) params.set('authorId', String(filters.authorId))
  if (filters.seriesId !== undefined) params.set('seriesId', String(filters.seriesId))
  if (filters.artworkType) params.set('artworkType', filters.artworkType)
  if (filters.randomSeed !== undefined) params.set('randomSeed', String(filters.randomSeed))
  return params
}

export async function listArtworks(filters: ArtworkListFilters): Promise<ArtworkPage> {
  return artworkPageSchema.parse(
    await api.get<unknown>(`/api/artworks?${artworkListQuery(filters).toString()}`),
  )
}

export async function listArtworkImages(
  artworkIds: readonly number[],
  signal?: AbortSignal,
): Promise<ArtworkImage[]> {
  const params = new URLSearchParams()
  artworkIds.forEach((id) => params.append('artworkId', String(id)))
  return z
    .array(artworkImageSchema)
    .parse(
      await api.get<unknown>(`/api/artworks/images?${params.toString()}`, signal ? { signal } : {}),
    )
}

export async function listTags(search = '', includeIds: number[] = []): Promise<Tag[]> {
  const params = new URLSearchParams({ search, limit: '100' })
  includeIds.forEach((id) => params.append('includeId', String(id)))
  return z.array(tagSchema).parse(await api.get<unknown>(`/api/tags?${params.toString()}`))
}

export async function listAuthors(
  search: string,
  includeIds: number[] = [],
): Promise<NamedCount[]> {
  const params = new URLSearchParams({ search, limit: '100' })
  includeIds.forEach((id) => params.append('includeId', String(id)))
  return z
    .array(namedCountSchema)
    .parse(await api.get<unknown>(`/api/authors?${params.toString()}`))
}

export async function listSeries(page: number, search: string): Promise<NamedCountPage> {
  const params = new URLSearchParams({ page: String(page), search })
  return namedCountPageSchema.parse(await api.get<unknown>(`/api/series?${params.toString()}`))
}

export async function getArtwork(artworkId: number): Promise<ArtworkDetail> {
  const artwork = artworkDetailSchema.parse(
    await api.get<unknown>(`/api/artworks/${String(artworkId)}`),
  )
  artwork.groups.sort((left, right) =>
    left.name.localeCompare(right.name, undefined, { numeric: true, sensitivity: 'base' }),
  )
  return artwork
}

const randomArtworkSchema = z.object({ artworkId: z.number().int().positive().nullable() })

export async function getRandomArtworkId(excludeArtworkId?: number): Promise<number | null> {
  const params = new URLSearchParams()
  if (excludeArtworkId !== undefined) params.set('excludeArtworkId', String(excludeArtworkId))
  const result = randomArtworkSchema.parse(
    await api.get<unknown>(`/api/artworks/random?${params.toString()}`, { cache: 'no-store' }),
  )
  return result.artworkId
}

export async function listRelatedArtworks(
  artworkId: number,
  limit = 12,
): Promise<ArtworkSummary[]> {
  return z
    .array(artworkSummarySchema)
    .parse(
      await api.get<unknown>(`/api/artworks/${String(artworkId)}/related?limit=${String(limit)}`),
    )
}

const artworkDeleteResultSchema = z.object({
  deleted: z.number().int().nonnegative(),
  skippedFavoriteArtworkIds: z.array(z.number().int().positive()),
})
export type ArtworkDeleteResult = z.infer<typeof artworkDeleteResultSchema>

export type DeleteArtworksRequest =
  { mode: 'single'; localArtworkId: number } | { mode: 'bulk'; localArtworkIds: number[] }

export async function deleteArtworks(request: DeleteArtworksRequest): Promise<ArtworkDeleteResult> {
  const response =
    request.mode === 'single'
      ? await api.delete<unknown>(`/api/artworks/${String(request.localArtworkId)}`)
      : await api.post<unknown>('/api/artworks/bulk-delete', {
          artworkIds: request.localArtworkIds,
        })
  return artworkDeleteResultSchema.parse(response)
}

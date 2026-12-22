import { z } from 'zod'

import { api } from '@/shared/http'

export const artworkGroupSchema = z.object({
  groupId: z.number().int().positive(),
  name: z.string(),
  description: z.string().nullable(),
  artworkCount: z.number().int().nonnegative(),
  coverArtworkId: z.number().int().positive().nullable(),
})
export type ArtworkGroup = z.infer<typeof artworkGroupSchema>

const artworkGroupMembershipCountSchema = z.object({
  groupId: z.number().int().positive(),
  selectedCount: z.number().int().positive(),
})
export type ArtworkGroupMembershipCount = z.infer<typeof artworkGroupMembershipCountSchema>

export async function listGroups(): Promise<ArtworkGroup[]> {
  const groups = z.array(artworkGroupSchema).parse(await api.get<unknown>('/api/groups'))
  return groups.sort((left, right) =>
    left.name.localeCompare(right.name, undefined, { numeric: true, sensitivity: 'base' }),
  )
}

export async function createGroup(
  name: string,
  description?: string | null,
): Promise<ArtworkGroup> {
  return artworkGroupSchema.parse(await api.post<unknown>('/api/groups', { name, description }))
}

export async function updateGroup(
  groupId: number,
  changes: Partial<Pick<ArtworkGroup, 'name' | 'description'>>,
): Promise<ArtworkGroup> {
  return artworkGroupSchema.parse(
    await api.patch<unknown>(`/api/groups/${String(groupId)}`, changes),
  )
}

export async function deleteGroup(groupId: number): Promise<{ deleted: number }> {
  return z
    .object({ deleted: z.number().int() })
    .parse(await api.delete<unknown>(`/api/groups/${String(groupId)}`))
}

export async function listArtworkGroupMembershipCounts(
  artworkIds: readonly number[],
): Promise<ArtworkGroupMembershipCount[]> {
  return z
    .array(artworkGroupMembershipCountSchema)
    .parse(await api.post<unknown>('/api/artworks/groups/lookup', { artworkIds }))
}

export async function bulkUpdateArtworkGroups(
  artworkIds: readonly number[],
  addGroupIds: number[],
  removeGroupIds: number[],
): Promise<void> {
  await api.patch<undefined>('/api/artworks/groups', { artworkIds, addGroupIds, removeGroupIds })
}

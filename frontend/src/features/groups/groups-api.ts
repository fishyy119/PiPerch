import { z } from 'zod'

import { api } from '@/shared/api/http'

export const artworkGroupSchema = z.object({
  groupId: z.number().int().positive(),
  name: z.string(),
  description: z.string().nullable(),
  artworkCount: z.number().int().nonnegative(),
  coverArtworkId: z.number().int().positive().nullable(),
})
export type ArtworkGroup = z.infer<typeof artworkGroupSchema>

export async function listGroups() {
  const groups = z.array(artworkGroupSchema).parse(await api.get<unknown>('/api/groups'))
  return groups.sort((left, right) =>
    left.name.localeCompare(right.name, undefined, { numeric: true, sensitivity: 'base' }),
  )
}

export async function createGroup(name: string, description?: string | null) {
  return artworkGroupSchema.parse(await api.post<unknown>('/api/groups', { name, description }))
}

export async function updateGroup(
  groupId: number,
  changes: Partial<Pick<ArtworkGroup, 'name' | 'description'>>,
) {
  return artworkGroupSchema.parse(
    await api.patch<unknown>(`/api/groups/${String(groupId)}`, changes),
  )
}

export async function deleteGroup(groupId: number) {
  return z
    .object({ deleted: z.number().int() })
    .parse(await api.delete<unknown>(`/api/groups/${String(groupId)}`))
}

export async function listArtworkGroupMembershipCounts(artworkIds: readonly number[]) {
  return z
    .array(
      z.object({
        groupId: z.number().int().positive(),
        selectedCount: z.number().int().positive(),
      }),
    )
    .parse(await api.post<unknown>('/api/artworks/groups/lookup', { artworkIds }))
}

export async function bulkUpdateArtworkGroups(
  artworkIds: readonly number[],
  addGroupIds: number[],
  removeGroupIds: number[],
) {
  await api.patch<undefined>('/api/artworks/groups', { artworkIds, addGroupIds, removeGroupIds })
}

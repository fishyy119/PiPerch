import { z } from 'zod'

import { api } from '@/shared/http'

const groupCombinationSchema = z.object({
  groupIds: z.array(z.number().int().positive()).nonempty(),
  artworkCount: z.number().int().positive(),
})
export type GroupCombination = z.infer<typeof groupCombinationSchema>

export async function listGroupCombinations(): Promise<GroupCombination[]> {
  return z
    .array(groupCombinationSchema)
    .parse(await api.get<unknown>('/api/statistics/group-combinations'))
}

import { bulkUpdateArtworkGroups, createGroup } from './groups-api'

export interface CreateGroupAndAddArtworkRequest {
  localArtworkId: number
  name: string
}

export async function createGroupAndAddArtwork(
  request: CreateGroupAndAddArtworkRequest,
): Promise<void> {
  const group = await createGroup(request.name)
  return bulkUpdateArtworkGroups([request.localArtworkId], [group.groupId], [])
}

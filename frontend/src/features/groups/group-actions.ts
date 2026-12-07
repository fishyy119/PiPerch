import { bulkUpdateArtworkGroups, createGroup } from './groups-api'

export interface CreateGroupAndAddArtworkRequest {
  localArtworkId: number
  name: string
}

export async function createGroupAndAddArtwork(request: CreateGroupAndAddArtworkRequest) {
  const group = await createGroup(request.name)
  return bulkUpdateArtworkGroups([request.localArtworkId], [group.groupId], [])
}

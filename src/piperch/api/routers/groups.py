from __future__ import annotations

from fastapi import APIRouter, Response, status
from fastapi import Path as PathParameter

from piperch.domain.groups import ArtworkGroup

from ..dependencies import GroupsDep
from ..models import (
    ArtworkGroupLookupRequest,
    ArtworkGroupMembershipCountResponse,
    ArtworkGroupResponse,
    BulkArtworkGroupsRequest,
    DeleteResponse,
    GroupCreateRequest,
    GroupUpdateRequest,
)

router = APIRouter(tags=["groups"])


def _group_response(group: ArtworkGroup) -> ArtworkGroupResponse:
    return ArtworkGroupResponse(
        group_id=group.group_id,
        name=group.name,
        description=group.description,
        artwork_count=group.artwork_count,
        cover_artwork_id=group.cover_artwork_id,
    )


@router.get("/groups", response_model=list[ArtworkGroupResponse])
def list_groups(groups: GroupsDep) -> list[ArtworkGroupResponse]:
    return [_group_response(group) for group in groups.list_groups()]


@router.post("/groups", response_model=ArtworkGroupResponse)
def create_group(request: GroupCreateRequest, groups: GroupsDep) -> ArtworkGroupResponse:
    return _group_response(groups.create_group(request.name, description=request.description))


@router.patch("/groups/{group_id}", response_model=ArtworkGroupResponse)
def update_group(
    request: GroupUpdateRequest,
    groups: GroupsDep,
    group_id: int = PathParameter(gt=0),
) -> ArtworkGroupResponse:
    group = groups.update_group(group_id, **request.model_dump(exclude_unset=True))
    return _group_response(group)


@router.delete("/groups/{group_id}", response_model=DeleteResponse)
def delete_group(
    groups: GroupsDep,
    group_id: int = PathParameter(gt=0),
) -> DeleteResponse:
    groups.delete_group(group_id)
    return DeleteResponse(deleted=1)


@router.patch("/artworks/groups", status_code=status.HTTP_204_NO_CONTENT)
def bulk_update_artwork_groups(request: BulkArtworkGroupsRequest, groups: GroupsDep) -> Response:
    groups.bulk_update_groups(
        request.artwork_ids,
        add_group_ids=request.add_group_ids,
        remove_group_ids=request.remove_group_ids,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/artworks/groups/lookup", response_model=list[ArtworkGroupMembershipCountResponse])
def list_artwork_group_membership_counts(
    request: ArtworkGroupLookupRequest,
    groups: GroupsDep,
) -> list[ArtworkGroupMembershipCountResponse]:
    return [
        ArtworkGroupMembershipCountResponse(group_id=group_id, selected_count=count)
        for group_id, count in groups.count_selected_artworks_by_group(request.artwork_ids).items()
    ]

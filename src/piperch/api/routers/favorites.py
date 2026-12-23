from __future__ import annotations

from uuid import UUID

from anyio import to_thread
from fastapi import APIRouter
from fastapi import Path as PathParameter

from piperch.domain.bookmarks import BookmarkFolderReference, BookmarkVisibility
from piperch.domain.sources import ArtworkSource
from piperch.errors import UpstreamError

from ..dependencies import ArtworksDep, FavoritesDep, FavoriteSyncDep, PixivDep, SettingsDep, SettingsManagerDep
from ..models import (
    FavoriteStateRequest,
    FavoriteStateResponse,
    FavoriteSyncPlanResponse,
    FavoriteSyncResultResponse,
)

router = APIRouter(tags=["favorites"])


@router.post("/favorite-sync-plans", response_model=FavoriteSyncPlanResponse)
async def create_favorite_sync_plan(
    settings: SettingsDep,
    pixiv: PixivDep,
    favorite_sync: FavoriteSyncDep,
) -> FavoriteSyncPlanResponse:
    artwork_ids = await pixiv.list_bookmark_artwork_ids(
        [
            BookmarkFolderReference(BookmarkVisibility.PUBLIC, None),
            BookmarkFolderReference(BookmarkVisibility.PRIVATE, None),
        ],
        settings.pixiv_cookie,
    )
    plan = await favorite_sync.create_plan(artwork_ids, settings.pixiv_cookie)
    diff = plan.diff
    return FavoriteSyncPlanResponse(
        plan_id=str(plan.plan_id),
        pixiv_favorite_count=diff.pixiv_favorite_count,
        local_artwork_count=diff.local_artwork_count,
        local_favorite_count=diff.local_favorite_count,
        matched_favorite_count=diff.matched_favorite_count,
        unavailable_locally_count=diff.unavailable_locally_count,
        add_count=len(diff.add_artwork_ids),
        remove_count=len(diff.remove_artwork_ids),
        preserved_favorite_count=diff.preserved_favorite_count,
    )


@router.post(
    "/favorite-sync-plans/{plan_id}/apply",
    response_model=FavoriteSyncResultResponse,
)
async def apply_favorite_sync_plan(
    favorite_sync: FavoriteSyncDep,
    plan_id: UUID = PathParameter(),
) -> FavoriteSyncResultResponse:
    result = await to_thread.run_sync(lambda: favorite_sync.apply_plan(plan_id))
    return FavoriteSyncResultResponse(added=result.added, removed=result.removed)


@router.put("/artworks/{artwork_id}/favorite", response_model=FavoriteStateResponse)
async def replace_favorite_state(
    request: FavoriteStateRequest,
    settings_manager: SettingsManagerDep,
    artworks: ArtworksDep,
    favorites: FavoritesDep,
    pixiv: PixivDep,
    artwork_id: int = PathParameter(gt=0),
) -> FavoriteStateResponse:
    detail = await to_thread.run_sync(artworks.get_detail, artwork_id)
    pixiv_synced = False
    if detail.summary.source is ArtworkSource.PIXIV:
        settings = await to_thread.run_sync(settings_manager.get)
        try:
            await pixiv.sync_bookmark_state(
                detail.summary.remote_id,
                request.is_favorite,
                settings.pixiv_cookie,
            )
            pixiv_synced = True
        except UpstreamError as error:
            if error.code != "pixiv_artwork_not_found":
                raise
    state = await to_thread.run_sync(
        lambda: favorites.replace_state(
            artwork_id,
            is_favorite=request.is_favorite,
        )
    )
    return FavoriteStateResponse(
        artwork_id=state.artwork_id,
        is_favorite=state.is_favorite,
        pixiv_synced=pixiv_synced,
    )

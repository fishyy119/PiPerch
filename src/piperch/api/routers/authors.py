from __future__ import annotations

from fastapi import APIRouter, Path, Query, Request, Response, status

from ..dependencies import PixivDep, SettingsDep
from ..models import (
    AuthorResponse,
    AuthorsResponse,
    UserProfileResponse,
)
from ..request_tasks import run_until_disconnect
from .pixiv_images import proxied_image_url

router = APIRouter(prefix="/authors", tags=["authors"])


@router.get("/followed", response_model=AuthorsResponse)
async def followed_authors(
    settings: SettingsDep,
    pixiv: PixivDep,
    refresh: bool = Query(default=False),
) -> AuthorsResponse:
    items = await pixiv.list_followed_users(settings.pixiv_cookie, refresh=refresh)
    return AuthorsResponse(
        items=[
            AuthorResponse(
                user_id=item.user_id,
                name=item.name,
                avatar_url=proxied_image_url(item.avatar_url),
            )
            for item in items
        ]
    )


@router.get("/{author_id}/profile", response_model=UserProfileResponse)
async def author_profile(
    request: Request,
    settings: SettingsDep,
    pixiv: PixivDep,
    author_id: int = Path(gt=0),
) -> UserProfileResponse:
    profile = await run_until_disconnect(request, pixiv.get_user_profile(author_id, settings.pixiv_cookie))
    return UserProfileResponse(
        avatar_url=proxied_image_url(profile.avatar_url),
        is_followed=profile.is_followed,
    )


@router.post("/{author_id}/follow", status_code=status.HTTP_204_NO_CONTENT)
async def follow_author(
    settings: SettingsDep,
    pixiv: PixivDep,
    author_id: int = Path(gt=0),
) -> Response:
    await pixiv.follow_user(author_id, settings.pixiv_cookie)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{author_id}/follow", status_code=status.HTTP_204_NO_CONTENT)
async def unfollow_author(
    settings: SettingsDep,
    pixiv: PixivDep,
    author_id: int = Path(gt=0),
) -> Response:
    await pixiv.unfollow_user(author_id, settings.pixiv_cookie)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

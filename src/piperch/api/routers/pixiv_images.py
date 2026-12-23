from __future__ import annotations

from pathlib import PurePosixPath
from typing import TYPE_CHECKING
from urllib.parse import quote, unquote, urlsplit

from anyio import to_thread
from fastapi import APIRouter, Request, Response

from ..dependencies import PixivDep, SettingsManagerDep
from ..request_tasks import run_until_disconnect

if TYPE_CHECKING:
    from piperch.platforms.pixiv import PixivClient
    from piperch.settings import SettingsManager

router = APIRouter(prefix="/pixiv-images", tags=["pixiv"])


def proxied_image_url(url: str | None) -> str | None:
    if not url:
        return None
    return f"/api/pixiv-images?url={quote(url, safe='')}"


@router.get("", response_class=Response)
async def get_pixiv_image(
    url: str,
    request: Request,
    pixiv: PixivDep,
    settings_manager: SettingsManagerDep,
) -> Response:
    content, media_type = await run_until_disconnect(request, _fetch_image(url, pixiv, settings_manager))

    filename = PurePosixPath(unquote(urlsplit(url).path).replace("\\", "/")).name or "image"
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(filename, safe='')}",
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    )


async def _fetch_image(url: str, pixiv: PixivClient, settings_manager: SettingsManager) -> tuple[bytes, str]:
    settings = await to_thread.run_sync(settings_manager.get)
    return await pixiv.fetch_thumbnail(url, settings.pixiv_cookie)

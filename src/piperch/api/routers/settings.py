from __future__ import annotations

from anyio import to_thread
from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from starlette.background import BackgroundTask

from piperch.settings.models import AppSettings
from piperch.utils.urls import redact_url_password

from ..dependencies import (
    FanboxDep,
    InstanceIdDep,
    PixivDep,
    SettingsDep,
    SettingsManagerDep,
    StorageDep,
    SupervisorDep,
)
from ..models import (
    CookieValidationRequest,
    CookieValidationResponse,
    LibraryMigrationCancelledResponse,
    LibraryMigrationResponse,
    LibraryMigrationStartedResponse,
    SettingsPatch,
    SettingsResponse,
)

router = APIRouter(prefix="/settings", tags=["settings"])


def _response(settings: AppSettings) -> SettingsResponse:
    return SettingsResponse(
        pixiv_cookie=settings.pixiv_cookie,
        proxy_url=redact_url_password(settings.proxy_url),
        library_root=str(settings.library_root),
        download_concurrency=settings.download_concurrency,
        request_interval_ms=settings.request_interval_ms,
        auto_bookmark_on_download=settings.auto_bookmark_on_download,
        webp_enabled=settings.webp_enabled,
        webp_quality=settings.webp_quality,
    )


@router.get("", response_model=SettingsResponse)
def get_settings(settings: SettingsDep) -> SettingsResponse:
    return _response(settings)


@router.patch("", response_model=SettingsResponse)
async def patch_settings(
    request: SettingsPatch,
    settings_manager: SettingsManagerDep,
    pixiv: PixivDep,
    fanbox: FanboxDep,
    supervisor: SupervisorDep,
) -> SettingsResponse:
    changes = request.model_dump(exclude_unset=True)
    settings = await to_thread.run_sync(lambda: settings_manager.patch(**changes))
    if "proxy_url" in changes:
        await pixiv.reconfigure(settings.proxy_url)
        await fanbox.reconfigure(settings.proxy_url)
    if "download_concurrency" in changes:
        supervisor.notify()
    return _response(settings)


@router.post("/library-root/migrate", response_model=LibraryMigrationResponse)
async def migrate_library_root(
    instance_id: InstanceIdDep,
    storage: StorageDep,
) -> LibraryMigrationCancelledResponse | JSONResponse:
    selection = await to_thread.run_sync(storage.prepare_interactive)
    if selection is None:
        return LibraryMigrationCancelledResponse(message="已取消图库迁移。")
    response = LibraryMigrationStartedResponse(
        message="图库迁移已开始，后续状态请查看后端终端。",
        target_path=str(selection.target),
        instance_id=instance_id,
    )
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content=response.model_dump(mode="json", by_alias=True),
        background=BackgroundTask(storage.migrate, selection.target),
    )


@router.post("/pixiv-cookie/validate", response_model=CookieValidationResponse)
async def validate_cookie(request: CookieValidationRequest, pixiv: PixivDep) -> CookieValidationResponse:
    valid = await pixiv.validate_cookie(request.value)
    return CookieValidationResponse(valid=valid)

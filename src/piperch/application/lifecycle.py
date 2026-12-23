from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from threading import Lock
from typing import TYPE_CHECKING

from anyio import to_thread

from piperch.database import Database, run_migrations
from piperch.database.dao import (
    ArtworkDAO,
    ArtworkGroupDAO,
    DownloadDAO,
    FavoriteDAO,
    StatisticsDAO,
)
from piperch.platforms.fanbox import FanboxClient
from piperch.platforms.pixiv import PixivClient
from piperch.services.downloads import ArtworkDownloadCommitService, ArtworkDownloadService, DownloadSupervisor
from piperch.services.events import AppEventBroker
from piperch.services.favorite_sync import FavoriteSyncService
from piperch.services.library import LibraryService
from piperch.services.library_commits import LibraryCommitCoordinator
from piperch.services.library_files import LibraryFileOperations
from piperch.services.media_metadata import backfill_media_dimensions
from piperch.services.storage import StorageMigrationService
from piperch.services.tag_search import TagSearchIndex
from piperch.services.thumbnails import ArtworkThumbnailCache
from piperch.services.ugoira import UgoiraAnimationCache
from piperch.settings import SettingsManager

from .container import AppContainer, DAOs, Platforms, Services

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Awaitable

    from fastapi import FastAPI

    from piperch.paths import AppPaths

    from .control import AppControl

logger = logging.getLogger(__name__)

_SUPERVISOR_STOP_TIMEOUT_SECONDS = 3
_HTTP_CLOSE_TIMEOUT_SECONDS = 2


def _cleanup_staging(paths: AppPaths) -> None:
    for part in paths.staging.rglob("*.part"):
        part.unlink(missing_ok=True)


async def _run_shutdown_step(name: str, operation: Awaitable[None], timeout_seconds: float) -> None:
    try:
        async with asyncio.timeout(timeout_seconds):
            await operation
    except TimeoutError:
        logger.error("%s 未能在 %.1f 秒内结束，继续释放其余资源。", name, timeout_seconds)
    except Exception:
        logger.exception("%s 关闭失败，继续释放其余资源。", name)


async def shutdown_resources(
    supervisor: DownloadSupervisor,
    pixiv: PixivClient,
    database: Database,
    *,
    fanbox: FanboxClient | None = None,
    supervisor_timeout_seconds: float = _SUPERVISOR_STOP_TIMEOUT_SECONDS,
    http_timeout_seconds: float = _HTTP_CLOSE_TIMEOUT_SECONDS,
) -> None:
    """按依赖顺序关闭资源，并避免单个组件让整个进程永久滞留。"""
    try:
        await _run_shutdown_step("下载监督器", supervisor.stop(), supervisor_timeout_seconds)
        await _run_shutdown_step("Pixiv HTTP 客户端", pixiv.close(), http_timeout_seconds)
        if fanbox is not None:
            await _run_shutdown_step("FANBOX HTTP 客户端", fanbox.close(), http_timeout_seconds)
    finally:
        database.close()


@asynccontextmanager
async def lifespan(app: FastAPI, *, paths: AppPaths, control: AppControl) -> AsyncGenerator[None]:
    paths.ensure_directories()
    _cleanup_staging(paths)
    run_migrations(paths)
    database = Database(paths.database)
    tag_search_index = TagSearchIndex(database)
    settings_manager = SettingsManager(paths.settings, paths.default_library)
    settings_manager.initialize()
    current_settings = settings_manager.get()

    platforms = Platforms(
        pixiv=PixivClient(proxy_url=current_settings.proxy_url),
        fanbox=FanboxClient(proxy_url=current_settings.proxy_url),
    )
    dao = DAOs(
        artworks=ArtworkDAO(database),
        favorites=FavoriteDAO(database),
        groups=ArtworkGroupDAO(database),
        statistics=StatisticsDAO(database),
        downloads=DownloadDAO(database),
    )

    events = AppEventBroker()
    thumbnail_cache = ArtworkThumbnailCache(paths)
    animation_cache = UgoiraAnimationCache(paths)
    library_files = LibraryFileOperations()
    library_commits = LibraryCommitCoordinator(events)
    download_commit_service = ArtworkDownloadCommitService(
        database,
        dao.artworks,
        dao.favorites,
        dao.groups,
        tag_search_index,
        library_commits=library_commits,
    )
    download_service = ArtworkDownloadService(
        paths,
        settings_manager,
        dao.artworks,
        platforms.pixiv,
        download_commit_service,
        dao.favorites,
        thumbnail_cache,
        library_files,
        fanbox=platforms.fanbox,
        animations=animation_cache,
    )
    supervisor = DownloadSupervisor(dao.downloads, download_service, events, settings_manager)
    mutation_lock = Lock()
    library_service = LibraryService(
        paths,
        settings_manager,
        dao.artworks,
        thumbnail_cache,
        mutation_lock,
        library_files,
        library_commits=library_commits,
        animations=animation_cache,
    )
    storage_service = StorageMigrationService(
        paths,
        settings_manager,
        dao.downloads,
        supervisor,
        control,
        mutation_lock,
    )
    services = Services(
        favorite_sync=FavoriteSyncService(dao.favorites, platforms.pixiv),
        download_commits=download_commit_service,
        supervisor=supervisor,
        events=events,
        library=library_service,
        thumbnails=thumbnail_cache,
        animations=animation_cache,
        storage=storage_service,
    )

    services.storage.recover()
    settings_manager.get().library_root.mkdir(parents=True, exist_ok=True)
    services.library.recover_pending_deletes()
    app.state.container = AppContainer(
        paths=paths,
        database=database,
        settings=settings_manager,
        dao=dao,
        platforms=platforms,
        services=services,
        instance_id=control.instance_id,
    )
    try:
        await to_thread.run_sync(tag_search_index.synchronize)
        await to_thread.run_sync(backfill_media_dimensions, database, settings_manager.get().library_root)
        await to_thread.run_sync(dao.artworks.initialize_related_artwork_baselines)
        await services.supervisor.start()
        yield
    finally:
        await shutdown_resources(services.supervisor, platforms.pixiv, database, fanbox=platforms.fanbox)

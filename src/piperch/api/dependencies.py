"""从应用容器中取得路由所需的共享组件。"""

from typing import Annotated

from fastapi import Depends, Request

from piperch.application.container import AppContainer
from piperch.application.control import AppControl
from piperch.database import Database
from piperch.database.dao import ArtworkDAO, ArtworkGroupDAO, DownloadDAO, FavoriteDAO, StatisticsDAO
from piperch.platforms.fanbox import FanboxClient
from piperch.platforms.pixiv import PixivClient
from piperch.services.downloads import DownloadSupervisor
from piperch.services.events import AppEventBroker
from piperch.services.favorite_sync import FavoriteSyncService
from piperch.services.library import LibraryService
from piperch.services.storage import StorageMigrationService
from piperch.services.thumbnails import ArtworkThumbnailCache
from piperch.services.ugoira import UgoiraAnimationCache
from piperch.settings import AppSettings, SettingsManager


async def get_container(request: Request) -> AppContainer:
    return request.app.state.container


ContainerDep = Annotated[AppContainer, Depends(get_container)]


async def get_control(request: Request) -> AppControl:
    return request.app.state.control


async def get_database(container: ContainerDep) -> Database:
    return container.database


async def get_instance_id(container: ContainerDep) -> str:
    return container.instance_id


async def get_settings_manager(container: ContainerDep) -> SettingsManager:
    return container.settings


ControlDep = Annotated[AppControl, Depends(get_control)]
DatabaseDep = Annotated[Database, Depends(get_database)]
InstanceIdDep = Annotated[str, Depends(get_instance_id)]
SettingsManagerDep = Annotated[SettingsManager, Depends(get_settings_manager)]


def get_current_settings(settings_manager: SettingsManagerDep) -> AppSettings:
    return settings_manager.get()


SettingsDep = Annotated[AppSettings, Depends(get_current_settings)]


async def get_artworks(container: ContainerDep) -> ArtworkDAO:
    return container.dao.artworks


async def get_downloads(container: ContainerDep) -> DownloadDAO:
    return container.dao.downloads


async def get_favorites(container: ContainerDep) -> FavoriteDAO:
    return container.dao.favorites


async def get_groups(container: ContainerDep) -> ArtworkGroupDAO:
    return container.dao.groups


async def get_statistics(container: ContainerDep) -> StatisticsDAO:
    return container.dao.statistics


ArtworksDep = Annotated[ArtworkDAO, Depends(get_artworks)]
DownloadsDep = Annotated[DownloadDAO, Depends(get_downloads)]
FavoritesDep = Annotated[FavoriteDAO, Depends(get_favorites)]
GroupsDep = Annotated[ArtworkGroupDAO, Depends(get_groups)]
StatisticsDep = Annotated[StatisticsDAO, Depends(get_statistics)]


async def get_pixiv(container: ContainerDep) -> PixivClient:
    return container.platforms.pixiv


async def get_fanbox(container: ContainerDep) -> FanboxClient:
    return container.platforms.fanbox


PixivDep = Annotated[PixivClient, Depends(get_pixiv)]
FanboxDep = Annotated[FanboxClient, Depends(get_fanbox)]


async def get_favorite_sync(container: ContainerDep) -> FavoriteSyncService:
    return container.services.favorite_sync


async def get_supervisor(container: ContainerDep) -> DownloadSupervisor:
    return container.services.supervisor


async def get_events(container: ContainerDep) -> AppEventBroker:
    return container.services.events


async def get_library(container: ContainerDep) -> LibraryService:
    return container.services.library


async def get_thumbnails(container: ContainerDep) -> ArtworkThumbnailCache:
    return container.services.thumbnails


async def get_animations(container: ContainerDep) -> UgoiraAnimationCache:
    return container.services.animations


async def get_storage(container: ContainerDep) -> StorageMigrationService:
    return container.services.storage


FavoriteSyncDep = Annotated[FavoriteSyncService, Depends(get_favorite_sync)]
SupervisorDep = Annotated[DownloadSupervisor, Depends(get_supervisor)]
EventsDep = Annotated[AppEventBroker, Depends(get_events)]
LibraryDep = Annotated[LibraryService, Depends(get_library)]
ThumbnailsDep = Annotated[ArtworkThumbnailCache, Depends(get_thumbnails)]
AnimationsDep = Annotated[UgoiraAnimationCache, Depends(get_animations)]
StorageDep = Annotated[StorageMigrationService, Depends(get_storage)]

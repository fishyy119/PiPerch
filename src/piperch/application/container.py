from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from piperch.database import Database
    from piperch.database.dao import (
        ArtworkDAO,
        ArtworkGroupDAO,
        DownloadDAO,
        FavoriteDAO,
        StatisticsDAO,
    )
    from piperch.paths import AppPaths
    from piperch.platforms.fanbox import FanboxClient
    from piperch.platforms.pixiv import PixivClient
    from piperch.services.downloads import (
        ArtworkDownloadCommitService,
        DownloadSupervisor,
    )
    from piperch.services.events import AppEventBroker
    from piperch.services.favorite_sync import FavoriteSyncService
    from piperch.services.library import LibraryService
    from piperch.services.storage import StorageMigrationService
    from piperch.services.thumbnails import ArtworkThumbnailCache
    from piperch.services.ugoira import UgoiraAnimationCache
    from piperch.settings import SettingsManager


@dataclass(slots=True)
class DAOs:
    artworks: ArtworkDAO
    favorites: FavoriteDAO
    groups: ArtworkGroupDAO
    statistics: StatisticsDAO
    downloads: DownloadDAO


@dataclass(slots=True)
class Platforms:
    pixiv: PixivClient
    fanbox: FanboxClient


@dataclass(slots=True)
class Services:
    favorite_sync: FavoriteSyncService
    download_commits: ArtworkDownloadCommitService
    supervisor: DownloadSupervisor
    events: AppEventBroker
    library: LibraryService
    thumbnails: ArtworkThumbnailCache
    animations: UgoiraAnimationCache
    storage: StorageMigrationService


@dataclass(slots=True)
class AppContainer:
    paths: AppPaths
    database: Database
    settings: SettingsManager
    dao: DAOs
    platforms: Platforms
    services: Services
    instance_id: str

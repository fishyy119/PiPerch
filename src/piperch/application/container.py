from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from piperch.database import Database
    from piperch.fanbox import FanboxClient
    from piperch.paths import AppPaths
    from piperch.pixiv import PixivClient
    from piperch.repositories import (
        ArtworkGroupRepository,
        ArtworkRepository,
        DownloadRepository,
        FavoriteRepository,
        StatisticsRepository,
    )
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
class AppContainer:
    paths: AppPaths
    database: Database
    settings: SettingsManager
    artworks: ArtworkRepository
    favorites: FavoriteRepository
    favorite_sync: FavoriteSyncService
    groups: ArtworkGroupRepository
    statistics: StatisticsRepository
    downloads: DownloadRepository
    download_commits: ArtworkDownloadCommitService
    pixiv: PixivClient
    fanbox: FanboxClient
    supervisor: DownloadSupervisor
    events: AppEventBroker
    library: LibraryService
    thumbnails: ArtworkThumbnailCache
    animations: UgoiraAnimationCache
    storage: StorageMigrationService
    instance_id: str

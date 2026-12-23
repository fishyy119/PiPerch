"""集中注册各业务模块的 API 路由。"""

from fastapi import APIRouter

from . import (
    authors,
    discovery,
    downloads,
    fanbox_images,
    favorites,
    gallery,
    groups,
    health,
    pixiv_images,
    settings,
    statistics,
)

router = APIRouter()
router.include_router(health.router)
router.include_router(settings.router)
router.include_router(authors.router)
router.include_router(discovery.router)
router.include_router(pixiv_images.router)
router.include_router(fanbox_images.router)
router.include_router(downloads.router)
router.include_router(downloads.events_router)
router.include_router(favorites.router)
router.include_router(groups.router)
router.include_router(statistics.router)
router.include_router(gallery.router)

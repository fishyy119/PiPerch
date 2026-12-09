from __future__ import annotations

import asyncio
import json
import logging
import mimetypes
import shutil
import zipfile
from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlparse

from anyio import to_thread
from PIL import Image, ImageOps

from piperch.domain.artworks import ArtworkType, MediaRecord, RemoteArtwork
from piperch.domain.downloads import ItemState
from piperch.domain.groups import validate_imported_group_names
from piperch.domain.sources import ArtworkSource, artwork_directory
from piperch.errors import AppError, UpstreamError
from piperch.services.library_files import LibraryFileOperations
from piperch.services.media_metadata import image_dimensions, ugoira_dimensions
from piperch.services.thumbnails import ArtworkThumbnailCache
from piperch.services.ugoira import UgoiraAnimationCache

if TYPE_CHECKING:
    from collections.abc import Sequence

    from piperch.domain.artworks import UgoiraFrame
    from piperch.fanbox import FanboxClient
    from piperch.paths import AppPaths
    from piperch.pixiv import PixivClient
    from piperch.repositories import ArtworkRepository, FavoriteRepository
    from piperch.settings import SettingsManager

    from .cancellation import DownloadCancellation
    from .commit import ArtworkDownloadCommitService

_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".avif", ".tif", ".tiff"}
logger = logging.getLogger(__name__)


class ArtworkDownloadService:
    def __init__(
        self,
        paths: AppPaths,
        settings: SettingsManager,
        artworks: ArtworkRepository,
        pixiv: PixivClient,
        commits: ArtworkDownloadCommitService,
        favorites: FavoriteRepository,
        thumbnails: ArtworkThumbnailCache | None = None,
        files: LibraryFileOperations | None = None,
        *,
        fanbox: FanboxClient | None = None,
        animations: UgoiraAnimationCache | None = None,
    ) -> None:
        self._settings = settings
        self._artworks = artworks
        self._pixiv = pixiv
        self._fanbox = fanbox
        self._commits = commits
        self._favorites = favorites
        self._thumbnails = thumbnails or ArtworkThumbnailCache(paths)
        self._animations = animations or UgoiraAnimationCache(paths)
        self._files = files or LibraryFileOperations()
        self._last_download_start_by_source: dict[ArtworkSource, float] = {}

    async def download_artwork(
        self,
        artwork_id: int,
        job_id: str,
        cancellation: DownloadCancellation,
        *,
        source: ArtworkSource = ArtworkSource.PIXIV,
        author_id: int | None = None,
    ) -> ItemState:
        settings = await to_thread.run_sync(self._settings.get)
        local_ids = await to_thread.run_sync(lambda: self._artworks.find_local_ids((artwork_id,), source))
        local_id = local_ids.get(artwork_id)
        if local_id is not None and await to_thread.run_sync(
            self._artworks.is_complete,
            local_id,
            settings.library_root,
        ):
            cancellation.raise_if_requested()
            detail = await to_thread.run_sync(self._artworks.get_detail, local_id)
            if detail.summary.artwork_type is ArtworkType.UGOIRA:
                await to_thread.run_sync(
                    self._create_animation,
                    local_id,
                    settings.library_root,
                    detail.media,
                    detail.ugoira_frames,
                    settings.webp_quality,
                )
            return ItemState.SKIPPED
        cancellation.raise_if_requested()

        is_new_artwork = local_id is None
        if source is ArtworkSource.FANBOX:
            if self._fanbox is None or author_id is None:
                raise AppError("fanbox_author_required", "FANBOX 下载缺少作者信息，请从作者页面重新提交。", 400)
            await self._wait_for_download_start(source, settings.request_interval_ms, cancellation)
            artwork = await self._fanbox.get_artwork(author_id, artwork_id)
        else:
            await self._wait_for_download_start(source, settings.request_interval_ms, cancellation)
            artwork = await self._pixiv.get_artwork(artwork_id, settings.pixiv_cookie)
        cancellation.raise_if_requested()
        bookmark_tags: tuple[str, ...] | None = None
        if (
            source is ArtworkSource.PIXIV
            and is_new_artwork
            and artwork.bookmark_data is not None
            and not artwork.bookmark_data.private
        ):
            try:
                bookmark = await self._pixiv.get_public_bookmark(
                    artwork_id,
                    artwork.bookmark_data.bookmark_id,
                    settings.pixiv_cookie,
                )
                bookmark_tags = validate_imported_group_names(bookmark.tags)
            except AppError as error:
                logger.warning(
                    "作品 %d 的 Pixiv 收藏标签导入失败，媒体将继续入库: %s",
                    artwork_id,
                    error.message,
                )
        cancellation.raise_if_requested()
        existing_media = await to_thread.run_sync(self._artworks.list_media, local_id) if local_id is not None else ()
        stage = self._files.download_stage(settings.library_root, job_id, artwork_id, source)
        try:
            await to_thread.run_sync(self._prepare_stage, stage)
            cancellation.raise_if_requested()
            media = await self._download_media(
                artwork,
                stage,
                settings.webp_enabled,
                settings.webp_quality,
                cancellation,
                existing_media,
                settings.library_root,
            )
            cancellation.raise_if_requested()
            await to_thread.run_sync(self._validate_stage, artwork, stage)
            cancellation.raise_if_requested()
            final_dir = artwork_directory(settings.library_root, artwork.source, artwork.author_id, artwork.remote_id)
            final_media = tuple(
                MediaRecord(
                    role=item.role,
                    page_index=item.page_index,
                    relative_path=str(
                        (final_dir / Path(item.relative_path).name).relative_to(settings.library_root)
                    ).replace("\\", "/"),
                    mime_type=item.mime_type,
                    byte_size=item.byte_size,
                    width=item.width,
                    height=item.height,
                )
                for item in media
            )
            # 文件发布后必须完成元数据提交与备份清理，取消只在此提交边界之前生效。
            published = await to_thread.run_sync(self._files.publish, stage, final_dir)
            try:
                if bookmark_tags is None:
                    local_id = await to_thread.run_sync(self._commits.commit, artwork, final_media)
                else:
                    local_id = await to_thread.run_sync(
                        self._commits.commit,
                        artwork,
                        final_media,
                        bookmark_tags,
                    )
            except Exception:
                await to_thread.run_sync(published.rollback)
                raise
            await to_thread.run_sync(published.finalize)
            try:
                await to_thread.run_sync(self._create_thumbnails, local_id, final_dir, final_media)
            except Exception:
                logger.exception("作品 %d 缩略图缓存生成失败，将在访问时重试。", artwork_id)
            if is_new_artwork and settings.auto_bookmark_on_download:
                await self._auto_bookmark(artwork_id, local_id, settings.pixiv_cookie, source=source)
            if artwork.artwork_type is ArtworkType.UGOIRA:
                await to_thread.run_sync(
                    self._create_animation,
                    local_id,
                    settings.library_root,
                    final_media,
                    artwork.ugoira_frames,
                    settings.webp_quality,
                )
            return ItemState.SUCCEEDED
        finally:
            await to_thread.run_sync(self._files.cleanup_download_stage, settings.library_root, stage)

    async def _wait_for_download_start(
        self, source: ArtworkSource, interval_ms: int, cancellation: DownloadCancellation
    ) -> None:
        loop = asyncio.get_running_loop()
        interval = interval_ms / 1000
        while True:
            cancellation.raise_if_requested()
            now = loop.time()
            last_start = self._last_download_start_by_source.get(source)
            if last_start is None or now >= last_start + interval:
                # 作品开始后即占用该来源的间隔，取消下载仍保留间隔。
                self._last_download_start_by_source[source] = now
                return

            with suppress(TimeoutError):
                async with asyncio.timeout_at(last_start + interval):
                    await cancellation.wait()

    async def _auto_bookmark(
        self, artwork_id: int, local_id: int, cookie: str | None, *, source: ArtworkSource
    ) -> None:
        """入库成功后尝试收藏，收藏失败不影响已提交的下载结果。"""
        if source is ArtworkSource.PIXIV:
            try:
                await self._pixiv.sync_bookmark_state(artwork_id, True, cookie)
            except AppError as error:
                logger.warning("作品 %d 的 Pixiv 自动收藏失败，下载已完成: %s", artwork_id, error.message)
                return
            except Exception:
                logger.exception("作品 %d 的 Pixiv 自动收藏失败，下载已完成。", artwork_id)
                return

        try:
            await to_thread.run_sync(lambda: self._favorites.replace_state(local_id, is_favorite=True))
        except Exception:
            if source is ArtworkSource.PIXIV:
                logger.exception("作品 %d 已收藏到 Pixiv，但本地收藏更新失败，下载已完成。", artwork_id)
            else:
                logger.exception("作品 %d 的 FANBOX 本地自动收藏失败，下载已完成。", artwork_id)

    async def _download_media(
        self,
        artwork: RemoteArtwork,
        stage: Path,
        webp_enabled: bool,
        webp_quality: int,
        cancellation: DownloadCancellation,
        existing_media: Sequence[MediaRecord],
        library_root: Path,
    ) -> tuple[MediaRecord, ...]:
        records: list[MediaRecord] = []
        cancellation.raise_if_requested()
        if artwork.artwork_type is ArtworkType.UGOIRA:
            cover_url = artwork.original_urls[0] if artwork.original_urls else artwork.thumbnail_url
            if not cover_url or not artwork.ugoira_zip_url:
                raise UpstreamError("ugoira_incomplete", "Pixiv 没有返回完整的 Ugoira 文件信息。")
            reused_cover = await to_thread.run_sync(
                self._reuse_media,
                existing_media,
                "cover",
                None,
                library_root,
                stage,
            )
            if reused_cover is not None:
                if not webp_enabled and reused_cover.mime_type == "image/webp":
                    (stage / Path(reused_cover.relative_path).name).unlink()
                    reused_cover = None
                else:
                    records.append(
                        await self._finalize_image(
                            stage / Path(reused_cover.relative_path).name,
                            reused_cover.mime_type,
                            reused_cover.byte_size,
                            "cover",
                            None,
                            webp_enabled and reused_cover.mime_type != "image/webp",
                            webp_quality,
                        )
                    )
            if reused_cover is None:
                cover = stage / (f"{artwork.remote_id}_cover{self._extension(cover_url, '.jpg')}")
                cancellation.raise_if_requested()
                mime, size = await self._pixiv.download(cover_url, cover)
                cancellation.raise_if_requested()
                self._require_media_type(mime, "image/", "Ugoira 封面")
                records.append(
                    await self._finalize_image(
                        cover,
                        mime,
                        size,
                        "cover",
                        None,
                        webp_enabled,
                        webp_quality,
                    )
                )
            cancellation.raise_if_requested()
            archive = stage / f"{artwork.remote_id}_ugoira.zip"
            reused_archive = await to_thread.run_sync(
                self._reuse_media,
                existing_media,
                "ugoiraZip",
                None,
                library_root,
                stage,
            )
            if reused_archive is not None:
                archive = stage / Path(reused_archive.relative_path).name
                mime, size = reused_archive.mime_type, reused_archive.byte_size
            else:
                cancellation.raise_if_requested()
                mime, size = await self._pixiv.download(artwork.ugoira_zip_url, archive)
                cancellation.raise_if_requested()
                if mime not in {"application/zip", "application/octet-stream"}:
                    raise UpstreamError("invalid_media_type", "Ugoira ZIP 的媒体类型无效。")
            cancellation.raise_if_requested()
            await to_thread.run_sync(self._validate_zip, archive, artwork)
            cancellation.raise_if_requested()
            width, height = await to_thread.run_sync(ugoira_dimensions, archive, artwork.ugoira_frames[0].file_name)
            records.append(MediaRecord("ugoiraZip", archive.name, mime, size, width=width, height=height))
            metadata_path = stage / "ugoira.json"
            payload = {
                "artworkId": artwork.remote_id,
                "frames": [{"file": frame.file_name, "delay": frame.delay_ms} for frame in artwork.ugoira_frames],
            }
            await to_thread.run_sync(
                metadata_path.write_text,
                json.dumps(payload, ensure_ascii=False, indent=2),
                "utf-8",
            )
            records.append(
                MediaRecord(
                    "ugoiraMetadata",
                    metadata_path.name,
                    "application/json",
                    metadata_path.stat().st_size,
                )
            )
            return tuple(records)

        if not artwork.original_urls:
            raise UpstreamError("missing_image_urls", "来源没有返回作品原图地址。")
        if len(artwork.original_urls) != artwork.page_count:
            raise UpstreamError(
                "incomplete_page_urls",
                f"来源返回了 {len(artwork.original_urls)}/{artwork.page_count} 个作品原图地址。",
            )

        async def download_page(page_index: int, url: str) -> MediaRecord:
            cancellation.raise_if_requested()
            reused = await to_thread.run_sync(
                self._reuse_media,
                existing_media,
                "page",
                page_index,
                library_root,
                stage,
            )
            if reused is not None:
                if not webp_enabled and reused.mime_type == "image/webp":
                    (stage / Path(reused.relative_path).name).unlink()
                else:
                    finalized = await self._finalize_image(
                        stage / Path(reused.relative_path).name,
                        reused.mime_type,
                        reused.byte_size,
                        "page",
                        page_index,
                        webp_enabled and reused.mime_type != "image/webp",
                        webp_quality,
                    )
                    cancellation.raise_if_requested()
                    return finalized
            cancellation.raise_if_requested()
            target = stage / (f"{artwork.remote_id}_p{page_index}{self._extension(url, '.jpg')}")
            if artwork.source is ArtworkSource.FANBOX:
                if self._fanbox is None:
                    raise AppError("source_unavailable", "FANBOX 下载服务尚未初始化。", 400)
                mime, size = await self._fanbox.download(url, target)
                suffix = mimetypes.guess_extension(mime)
                if suffix is not None and suffix in _IMAGE_EXTENSIONS and target.suffix != suffix:
                    target = target.replace(target.with_suffix(suffix))
            else:
                mime, size = await self._pixiv.download(url, target)
            cancellation.raise_if_requested()
            self._require_media_type(mime, "image/", "作品原图")
            finalized = await self._finalize_image(
                target,
                mime,
                size,
                "page",
                page_index,
                webp_enabled,
                webp_quality,
            )
            cancellation.raise_if_requested()
            return finalized

        for index, url in enumerate(artwork.original_urls):
            records.append(await download_page(index, url))
        return tuple(records)

    @staticmethod
    async def _finalize_image(
        source: Path,
        mime_type: str,
        byte_size: int,
        role: str,
        page_index: int | None,
        transcode: bool,
        webp_quality: int,
    ) -> MediaRecord:
        if transcode:
            source, byte_size = await to_thread.run_sync(
                ArtworkDownloadService._transcode_to_webp,
                source,
                webp_quality,
            )
            mime_type = "image/webp"
        width, height = await to_thread.run_sync(image_dimensions, source)
        return MediaRecord(role, source.name, mime_type, byte_size, page_index, width, height)

    @staticmethod
    def _transcode_to_webp(source: Path, quality: int) -> tuple[Path, int]:
        """以临时文件完成 WebP 转码，成功后再移除原文件。"""
        target = source.with_suffix(".webp")
        temporary = target.with_name(f"{target.name}.part")
        temporary.unlink(missing_ok=True)
        try:
            with Image.open(source) as opened:
                image = ImageOps.exif_transpose(opened)
                has_alpha = "A" in image.getbands() or "transparency" in image.info
                if image.mode not in {"RGB", "RGBA"}:
                    image = image.convert("RGBA" if has_alpha else "RGB")
                image.save(temporary, "WEBP", quality=quality, method=4)
            temporary.replace(target)
        except (OSError, ValueError) as error:
            temporary.unlink(missing_ok=True)
            raise UpstreamError("webp_conversion_failed", f"图片 {source.name} 转码为 WebP 失败。") from error
        if source != target:
            source.unlink()
        return target, target.stat().st_size

    @staticmethod
    def _require_media_type(mime_type: str, prefix: str, label: str) -> None:
        if not mime_type.lower().startswith(prefix):
            raise UpstreamError("invalid_media_type", f"{label}的媒体类型无效。")

    @staticmethod
    def _reuse_media(
        existing_media: Sequence[MediaRecord],
        role: str,
        page_index: int | None,
        library_root: Path,
        stage: Path,
    ) -> MediaRecord | None:
        record = next(
            (item for item in existing_media if item.role == role and item.page_index == page_index),
            None,
        )
        if record is None:
            return None
        source = (library_root / record.relative_path).resolve()
        root = library_root.resolve()
        if root not in source.parents or not source.is_file():
            return None
        if source.stat().st_size != record.byte_size:
            return None
        target = stage / source.name
        shutil.copy2(source, target)
        return MediaRecord(
            role=record.role,
            page_index=record.page_index,
            relative_path=target.name,
            mime_type=record.mime_type,
            byte_size=record.byte_size,
            width=record.width,
            height=record.height,
        )

    @staticmethod
    def _extension(url: str, fallback: str) -> str:
        suffix = Path(urlparse(url).path).suffix.lower()
        return suffix if suffix in _IMAGE_EXTENSIONS or suffix == ".zip" else fallback

    @staticmethod
    def _prepare_stage(stage: Path) -> None:
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir(parents=True)

    @staticmethod
    def _validate_zip(archive: Path, artwork: RemoteArtwork) -> None:
        if not artwork.ugoira_frames:
            raise UpstreamError("invalid_ugoira_zip", "Ugoira 缺少帧信息。")
        try:
            with zipfile.ZipFile(archive) as handle:
                names = set(handle.namelist())
                damaged = handle.testzip()
        except zipfile.BadZipFile as error:
            raise UpstreamError("invalid_ugoira_zip", "Ugoira ZIP 文件无效。") from error
        if damaged:
            raise UpstreamError("invalid_ugoira_zip", f"Ugoira ZIP 中的 {damaged} 已损坏。")
        missing = [frame.file_name for frame in artwork.ugoira_frames if frame.file_name not in names]
        if missing:
            raise UpstreamError("invalid_ugoira_zip", "Ugoira ZIP 缺少帧文件。")

    @staticmethod
    def _validate_stage(artwork: RemoteArtwork, stage: Path) -> None:
        files = [path for path in stage.iterdir() if path.is_file()]
        if not files or any(path.stat().st_size <= 0 for path in files):
            raise UpstreamError("incomplete_stage", f"作品 {artwork.remote_id} 的临时文件不完整。")

    def _create_animation(
        self,
        artwork_id: int,
        library_root: Path,
        media: Sequence[MediaRecord],
        frames: Sequence[UgoiraFrame],
        quality: int,
    ) -> None:
        archive = next(item for item in media if item.role == "ugoiraZip")
        self._animations.ensure_animation(artwork_id, library_root / archive.relative_path, frames, quality)

    def _create_thumbnails(
        self,
        artwork_id: int,
        final_dir: Path,
        media: Sequence[MediaRecord],
    ) -> None:
        source_record = next(
            (item for item in media if item.role in {"page", "cover"}),
            None,
        )
        if source_record is None:
            return
        source = final_dir / Path(source_record.relative_path).name
        self._thumbnails.ensure_cover_thumbnail(artwork_id, source)
        self._thumbnails.create_page_thumbnails(artwork_id, final_dir, media)

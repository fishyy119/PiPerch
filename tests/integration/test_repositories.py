from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from anyio import to_thread

from piperch.database import Database, run_migrations
from piperch.database.tables import tag_search_cache
from piperch.domain.artworks import ArtworkType, MediaRecord, RemoteArtwork
from piperch.domain.bookmarks import RemoteBookmarkReference
from piperch.domain.downloads import ItemState
from piperch.domain.sources import ArtworkSource
from piperch.paths import AppPaths
from piperch.repositories import (
    ArtworkGroupRepository,
    ArtworkRepository,
    DownloadRepository,
    FavoriteRepository,
)
from piperch.services.downloads import ArtworkDownloadCommitService
from piperch.services.events import AppEventBroker
from piperch.services.library import LibraryService
from piperch.services.library_commits import LibraryCommitCoordinator
from piperch.services.tag_search import TagSearchIndex
from piperch.services.thumbnails import ArtworkThumbnailCache
from piperch.settings import SettingsManager

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Literal

    from pytest import MonkeyPatch


def _artwork(artwork_id: int, tags: tuple[str, ...]) -> RemoteArtwork:
    return RemoteArtwork(
        remote_id=artwork_id,
        artwork_type=ArtworkType.ILLUST,
        title=f"测试作品 {artwork_id}",
        description="简介",
        author_id=100,
        author_name="测试作者",
        author_account="tester",
        series_id=None,
        series_title=None,
        page_count=1,
        x_restrict=0,
        is_ai=False,
        published_at="2026-09-28T00:00:00Z",
        original_urls=("https://i.pximg.net/img-original/example.jpg",),
        thumbnail_url=None,
        tags=tags,
    )


def _repositories(
    tmp_path: Path,
    *,
    library_commits: LibraryCommitCoordinator | None = None,
) -> tuple[
    AppPaths,
    Database,
    SettingsManager,
    ArtworkRepository,
    ArtworkDownloadCommitService,
    DownloadRepository,
]:
    paths = AppPaths.from_data_dir(tmp_path / "repository")
    paths.ensure_directories()
    run_migrations(paths)
    database = Database(paths.database)
    settings = SettingsManager(paths.settings, paths.default_library)
    settings.initialize()
    artworks = ArtworkRepository(database)
    commits = ArtworkDownloadCommitService(
        database,
        artworks,
        FavoriteRepository(database),
        ArtworkGroupRepository(database),
        TagSearchIndex(database),
        library_commits=library_commits or LibraryCommitCoordinator(AppEventBroker()),
    )
    return paths, database, settings, artworks, commits, DownloadRepository(database)


@pytest.mark.asyncio
async def test_library_events_follow_commits_when_artwork_is_restored_during_delete_cleanup(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    events = AppEventBroker()
    library_commits = LibraryCommitCoordinator(events)
    paths, database, settings, artworks, commits, _ = _repositories(tmp_path, library_commits=library_commits)
    thumbnails = ArtworkThumbnailCache(paths)
    library = LibraryService(paths, settings, artworks, thumbnails, library_commits=library_commits)
    artwork = _artwork(123, ())
    media = [MediaRecord("page", "100/123/123_p0.jpg", "image/jpeg", 10, 0)]

    def restore_during_cleanup(_artwork_id: int) -> None:
        commits.commit(artwork, media)

    monkeypatch.setattr(thumbnails, "delete_artwork", restore_during_cleanup)
    try:
        async with events.subscribe() as queue:
            local_id = await to_thread.run_sync(commits.commit, artwork, media)
            assert queue.get_nowait().name == "library-added"

            result = await to_thread.run_sync(library.delete_artworks, [local_id])

            assert result.deleted == 1
            assert artworks.find_existing_ids([123]) == {123}
            restored_id = artworks.find_local_ids([123])[123]
            assert [(event.name, event.data) for event in (queue.get_nowait(), queue.get_nowait())] == [
                (
                    "library-removed",
                    {
                        "references": [{"localArtworkId": local_id, "source": "pixiv", "remoteId": 123}],
                    },
                ),
                (
                    "library-added",
                    {
                        "references": [{"localArtworkId": restored_id, "source": "pixiv", "remoteId": 123}],
                    },
                ),
            ]
    finally:
        database.close()


def test_gallery_multi_value_filters_apply_selected_match_modes(tmp_path: Path) -> None:
    _, database, _, artworks, commits, _ = _repositories(tmp_path)
    try:
        commits.commit(
            _artwork(1, ("风景", "蓝天")),
            [MediaRecord("page", "100/1/1_p0.jpg", "image/jpeg", 10, 0)],
        )
        commits.commit(
            _artwork(2, ("风景",)),
            [MediaRecord("page", "100/2/2_p0.jpg", "image/jpeg", 10, 0)],
        )
        commits.commit(
            _artwork(3, ("蓝天",)),
            [MediaRecord("page", "100/3/3_p0.jpg", "image/jpeg", 10, 0)],
        )
        available_tags = {tag.name: tag.tag_id for tag in artworks.list_tags("", 50)}
        tag_ids = (available_tags["风景"], available_tags["蓝天"])

        groups = ArtworkGroupRepository(database)
        first_group = groups.create_group("第一组")
        second_group = groups.create_group("第二组")
        groups.bulk_update_groups((1, 2), add_group_ids=(first_group.group_id,), remove_group_ids=())
        groups.bulk_update_groups((2, 3), add_group_ids=(second_group.group_id,), remove_group_ids=())
        group_ids = (first_group.group_id, second_group.group_id)

        def filtered_ids(
            *,
            selected_tag_ids: tuple[int, ...] = (),
            tag_match: Literal["any", "all"] = "any",
            selected_group_ids: tuple[int, ...] = (),
            group_match: Literal["any", "all"] = "any",
        ) -> list[int]:
            items, _ = artworks.list_artworks(
                page=0,
                size=24,
                search="",
                tag_ids=selected_tag_ids,
                tag_match=tag_match,
                author_id=None,
                series_id=None,
                artwork_type=None,
                rating="all",
                ai="all",
                group_ids=selected_group_ids,
                group_match=group_match,
                sort="id",
                order="asc",
            )
            return [item.artwork_id for item in items]

        tag_any_ids = filtered_ids(selected_tag_ids=tag_ids)
        tag_all_ids = filtered_ids(selected_tag_ids=(*tag_ids, tag_ids[0]), tag_match="all")
        group_any_ids = filtered_ids(selected_group_ids=group_ids)
        group_all_ids = filtered_ids(
            selected_group_ids=(*group_ids, group_ids[0]),
            group_match="all",
        )
        intersection_ids = filtered_ids(
            selected_tag_ids=tag_ids,
            tag_match="all",
            selected_group_ids=group_ids,
            group_match="all",
        )
    finally:
        database.close()

    assert tag_any_ids == [1, 2, 3]
    assert tag_all_ids == [1]
    assert group_any_ids == [1, 2, 3]
    assert group_all_ids == [2]
    assert intersection_ids == []


def test_tag_search_cache_supports_incremental_and_startup_sync(tmp_path: Path) -> None:
    _, database, _, artworks, commits, _ = _repositories(tmp_path)
    try:
        commits.commit(
            _artwork(1, ("女戦闘員",)),
            [MediaRecord("page", "100/1/1_p0.jpg", "image/jpeg", 10, 0)],
        )

        by_original_name = artworks.list_tags("女戦闘員", 50)
        after_incremental_sync = artworks.list_tags("女战斗员", 50)

        with database.begin() as connection:
            connection.execute(tag_search_cache.delete())
        TagSearchIndex(database).synchronize()
        after_startup_sync = artworks.list_tags("女战斗员", 50)
    finally:
        database.close()

    assert len(by_original_name) == 1
    assert len(after_incremental_sync) == 1
    assert len(after_startup_sync) == 1
    assert by_original_name[0].tag_id == after_incremental_sync[0].tag_id == after_startup_sync[0].tag_id
    assert after_startup_sync[0].name == "女戦闘員"


def test_download_commit_initializes_bookmark_state_only_for_new_artwork(tmp_path: Path) -> None:
    _, database, _, _, commits, _ = _repositories(tmp_path)
    artwork = replace(
        _artwork(101, ()),
        bookmark_data=RemoteBookmarkReference(bookmark_id=9001, private=False),
    )
    media = [MediaRecord("page", "100/101/101_p0.jpg", "image/jpeg", 10, 0)]
    favorites = FavoriteRepository(database)
    groups = ArtworkGroupRepository(database)
    try:
        local_id = commits.commit(artwork, media, ("Pixiv标签",))
        commits.commit(artwork, media, ("不应覆盖",))

        favorite = favorites.get_state(local_id)
        imported_groups = groups.list_groups()
    finally:
        database.close()

    assert favorite.is_favorite is True
    assert [(group.name, group.artwork_count) for group in imported_groups] == [("Pixiv标签", 1)]


def test_related_artworks_recall_all_relations_and_prefer_rare_tags(tmp_path: Path) -> None:
    _, database, _, artworks, commits, _ = _repositories(tmp_path)
    records = (
        (1, 100, ("常见标签", "稀有标签")),
        (2, 100, ("常见标签",)),
        (3, 200, ("稀有标签",)),
        (4, 201, ("常见标签",)),
        (5, 202, ()),
        (6, 100, ()),
        (7, 203, ("无关标签",)),
    )
    local_ids: dict[int, int] = {}
    try:
        for remote_id, author_id, tags in records:
            artwork = replace(_artwork(remote_id, tags), author_id=author_id)
            local_ids[remote_id] = commits.commit(
                artwork,
                [MediaRecord("page", f"{author_id}/{remote_id}/{remote_id}_p0.jpg", "image/jpeg", 10, 0)],
            )
        groups = ArtworkGroupRepository(database)
        group = groups.create_group("共同分组")
        groups.bulk_update_groups(
            tuple(local_ids[remote_id] for remote_id in (1, 2, 5)),
            add_group_ids=(group.group_id,),
            remove_group_ids=(),
        )
        artworks.initialize_related_artwork_baselines()
        related = artworks.list_related_artworks(local_ids[1], 10)
    finally:
        database.close()

    related_ids = [item.remote_id for item in related]
    assert sorted(related_ids) == [2, 3, 4, 5, 6]
    assert related_ids.index(2) < related_ids.index(4)
    assert related_ids.index(3) < related_ids.index(4)


def test_same_remote_id_stays_isolated_through_pixiv_sync_and_fanbox_deletion(tmp_path: Path) -> None:
    paths, database, settings, artworks, commits, _ = _repositories(tmp_path)
    favorites = FavoriteRepository(database)
    library = LibraryService(paths, settings, artworks, library_commits=LibraryCommitCoordinator(AppEventBroker()))
    root = settings.get().library_root
    pixiv_path = root / "100/101/101_p0.jpg"
    fanbox_path = root / "fanbox/100/101/101_p0.jpg"
    for path in (pixiv_path, fanbox_path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"image")
    try:
        pixiv_id = commits.commit(
            _artwork(101, ()),
            [MediaRecord("page", "100/101/101_p0.jpg", "image/jpeg", 5, 0)],
        )
        fanbox_id = commits.commit(
            replace(
                _artwork(101, ()),
                source=ArtworkSource.FANBOX,
                artwork_type=ArtworkType.FANBOX,
                x_restrict=None,
                is_ai=None,
            ),
            [MediaRecord("page", "fanbox/100/101/101_p0.jpg", "image/jpeg", 5, 0)],
        )
        assert pixiv_id != fanbox_id
        assert artworks.find_local_ids([101], ArtworkSource.PIXIV) == {101: pixiv_id}
        assert artworks.find_local_ids([101], ArtworkSource.FANBOX) == {101: fanbox_id}
        favorites.replace_state(pixiv_id, is_favorite=True)
        favorites.replace_state(fanbox_id, is_favorite=True)
        assert favorites.compare_with_remote([]).remove_artwork_ids == (pixiv_id,)
        favorites.apply_sync(add_artwork_ids=(), remove_artwork_ids=(pixiv_id, fanbox_id))
        assert not favorites.get_state(pixiv_id).is_favorite
        assert favorites.get_state(fanbox_id).is_favorite
        favorites.replace_state(fanbox_id, is_favorite=False)
        assert library.delete_artworks([fanbox_id]).deleted == 1
        assert pixiv_path.is_file()
        assert not fanbox_path.exists()
        assert artworks.is_complete(pixiv_id, root)
    finally:
        database.close()


def test_download_completeness_requires_every_page(tmp_path: Path) -> None:
    _, database, settings, artworks, commits, _ = _repositories(tmp_path)
    artwork = replace(
        _artwork(101, ()),
        page_count=2,
        original_urls=("https://i.pximg.net/101_p0.jpg", "https://i.pximg.net/101_p1.jpg"),
    )
    library_root = settings.get().library_root
    first_path = library_root / "100/101/101_p0.jpg"
    second_path = library_root / "100/101/101_p1.jpg"
    first_path.parent.mkdir(parents=True)
    first_path.write_bytes(b"first")
    try:
        first_page = MediaRecord("page", "100/101/101_p0.jpg", "image/jpeg", 5, 0)
        local_id = commits.commit(artwork, [first_page])
        incomplete = artworks.is_complete(local_id, library_root)

        second_path.write_bytes(b"second")
        second_page = MediaRecord("page", "100/101/101_p1.jpg", "image/jpeg", 6, 1)
        commits.commit(artwork, [first_page, second_page])
        complete = artworks.is_complete(local_id, library_root)
    finally:
        database.close()

    assert incomplete is False
    assert complete is True


def test_delete_metadata_removes_unused_gallery_facets(tmp_path: Path) -> None:
    _, database, _, artworks, commits, _ = _repositories(tmp_path)
    artwork = replace(
        _artwork(101, ("风景",)),
        series_id=200,
        series_title="测试系列",
    )
    try:
        local_id = commits.commit(
            artwork,
            [MediaRecord("page", "100/101/101_p0.jpg", "image/jpeg", 10, 0)],
        )
        deleted = artworks.delete_metadata([local_id])
        available_tags = artworks.list_tags("", 50)
        available_authors = artworks.list_authors("")
        available_series, series_total = artworks.list_series(0, 50, "")
    finally:
        database.close()

    assert deleted == {local_id}
    assert available_tags == []
    assert available_authors == []
    assert available_series == []
    assert series_total == 0


def test_download_job_transitions_and_retry(tmp_path: Path) -> None:
    _, database, _, _, _, downloads = _repositories(tmp_path)
    try:
        job_id = downloads.create_job([1, 1, 2], "测试任务")
        first = downloads.claim_next()
        assert first is not None
        _, first_item = first
        second = downloads.claim_next()
        assert second is not None
        _, second_item = second
        assert downloads.claim_next() is None

        downloads.complete_item(first_item.item_id, ItemState.SUCCEEDED)
        running_job = downloads.get_job(job_id)
        assert running_job.summary.state.value == "running"
        assert running_job.summary.counts[ItemState.RUNNING] == 1
        downloads.complete_item(second_item.item_id, ItemState.FAILED, "模拟失败")

        failed_job = downloads.get_job(job_id)
        assert failed_job.summary.state.value == "partiallySucceeded"
        assert failed_job.summary.error_summary == "模拟失败"
        downloads.retry(job_id)
        retried_job = downloads.get_job(job_id)
        cancel_job_id = downloads.create_job([3], "取消测试")
        downloads.request_cancel(cancel_job_id)
        cancelled_job = downloads.get_job(cancel_job_id)
    finally:
        database.close()

    assert retried_job.summary.state.value == "queued"
    assert retried_job.summary.counts[ItemState.QUEUED] == 1
    assert cancelled_job.summary.state.value == "cancelled"
    assert cancelled_job.summary.counts[ItemState.CANCELLED] == 1


def test_interrupted_delete_is_restored_when_metadata_still_exists(tmp_path: Path) -> None:
    library_commits = LibraryCommitCoordinator(AppEventBroker())
    paths, database, settings, artworks, commits, _ = _repositories(tmp_path, library_commits=library_commits)
    source = settings.get().library_root / "100" / "1"
    pending = paths.staging / "delete" / "100" / "1-interrupted"
    try:
        commits.commit(
            _artwork(1, ("风景",)),
            [MediaRecord("page", "100/1/1_p0.jpg", "image/jpeg", 4, 0)],
        )
        source.mkdir(parents=True)
        (source / "1_p0.jpg").write_bytes(b"test")
        pending.parent.mkdir(parents=True)
        source.replace(pending)

        LibraryService(paths, settings, artworks, library_commits=library_commits).recover_pending_deletes()
    finally:
        database.close()

    assert (source / "1_p0.jpg").read_bytes() == b"test"
    assert not pending.exists()


def test_recovery_requeues_download_with_its_source_and_author_context(tmp_path: Path) -> None:
    _, database, _, _, _, downloads = _repositories(tmp_path)
    try:
        job_id = downloads.create_job([123], "中断任务", ArtworkSource.FANBOX, author_ids={123: 100})
        assert downloads.claim_next() is not None

        downloads.recover_interrupted()
        recovered = downloads.get_job(job_id)
        resumed = downloads.claim_next()
    finally:
        database.close()

    assert recovered.summary.state.value == "queued"
    assert recovered.items[0].state is ItemState.QUEUED
    assert resumed is not None
    assert (resumed[1].source, resumed[1].remote_id, resumed[1].author_id) == (ArtworkSource.FANBOX, 123, 100)

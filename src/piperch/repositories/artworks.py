from __future__ import annotations

import logging
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar, Literal, cast

from sqlalchemy import Select, and_, case, delete, func, insert, literal, or_, select, update

from piperch.database.tables import (
    artwork_group_items,
    artwork_groups,
    artwork_tags,
    artworks,
    authors,
    favorite_artworks,
    media_files,
    series,
    tag_search_cache,
    tags,
    ugoira_frames,
)
from piperch.domain.artworks import (
    ArtworkDetail,
    ArtworkImageSummary,
    ArtworkSummary,
    ArtworkType,
    AuthorSummary,
    MediaRecord,
    RemoteArtwork,
    SeriesSummary,
    TagRecord,
    TagSummary,
    UgoiraFrame,
)
from piperch.domain.groups import ArtworkGroupRecord
from piperch.domain.recommendations import (
    SAME_AUTHOR_EQUIVALENT_TAGS,
    SHARED_GROUP_EQUIVALENT_TAGS,
    inverse_document_frequency,
    shared_idf_baseline,
)
from piperch.domain.sources import ArtworkSource
from piperch.errors import NotFoundError
from piperch.utils.text import normalize_search_text

from ._rows import (
    integer as _integer,
)
from ._rows import (
    optional_integer as _optional_integer,
)
from ._rows import (
    optional_string as _optional_string,
)
from ._rows import (
    string as _string,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence
    from pathlib import Path

    from sqlalchemy.engine import Connection, RowMapping
    from sqlalchemy.sql.elements import ColumnElement

    from piperch.database import Database


logger = logging.getLogger(__name__)


class ArtworkRepository:
    _RANDOM_MODULUS: ClassVar[int] = 2_147_483_647
    _SORT_COLUMNS: ClassVar[dict[str, ColumnElement[object]]] = {
        "downloadedAt": artworks.c.downloaded_at,
        "publishedAt": artworks.c.published_at,
        "title": artworks.c.title,
        "id": artworks.c.remote_id,
    }

    def __init__(self, database: Database) -> None:
        self._database = database
        self._tag_idf_baseline = 1.0
        self._group_idf_baseline = 1.0

    def initialize_related_artwork_baselines(self) -> None:
        """仅在启动时统计推荐分值基准，运行期间保留该尺度。"""
        with self._database.connect() as connection:
            artwork_count = int(connection.scalar(select(func.count()).select_from(artworks)) or 0)
            self._tag_idf_baseline = shared_idf_baseline(
                artwork_count,
                (
                    int(frequency)
                    for frequency in connection.scalars(
                        select(func.count()).select_from(artwork_tags).group_by(artwork_tags.c.tag_id)
                    )
                ),
            )
            self._group_idf_baseline = shared_idf_baseline(
                artwork_count,
                (
                    int(frequency)
                    for frequency in connection.scalars(
                        select(func.count()).select_from(artwork_group_items).group_by(artwork_group_items.c.group_id)
                    )
                ),
            )
        logger.info(
            "相关作品 IDF 基准计算完成: 标签 %.6f，分组 %.6f。",
            self._tag_idf_baseline,
            self._group_idf_baseline,
        )

    def find_existing_ids(self, artwork_ids: Sequence[int], source: ArtworkSource = ArtworkSource.PIXIV) -> set[int]:
        """返回指定来源已经入库的原始作品 ID，供远端预览与选择使用。"""
        unique_ids = tuple(dict.fromkeys(artwork_ids))
        if not unique_ids:
            return set()
        existing_ids: set[int] = set()
        with self._database.connect() as connection:
            for start in range(0, len(unique_ids), 900):
                batch = unique_ids[start : start + 900]
                rows = connection.scalars(
                    select(artworks.c.remote_id).where(
                        artworks.c.source == source.value, artworks.c.remote_id.in_(batch)
                    )
                )
                existing_ids.update(int(artwork_id) for artwork_id in rows)
        return existing_ids

    def find_local_ids(self, remote_ids: Sequence[int], source: ArtworkSource = ArtworkSource.PIXIV) -> dict[int, int]:
        """将平台原始 ID 映射为馆藏主键，不能用原始 ID 直接查询本地关联。"""
        output: dict[int, int] = {}
        unique_ids = tuple(dict.fromkeys(remote_ids))
        with self._database.connect() as connection:
            for start in range(0, len(unique_ids), 900):
                rows = connection.execute(
                    select(artworks.c.remote_id, artworks.c.id).where(
                        artworks.c.source == source.value, artworks.c.remote_id.in_(unique_ids[start : start + 900])
                    )
                )
                output.update((int(remote_id), int(local_id)) for remote_id, local_id in rows)
        return output

    def is_complete(self, artwork_id: int, library_root: Path) -> bool:
        with self._database.connect() as connection:
            artwork = connection.execute(
                select(artworks.c.artwork_type, artworks.c.page_count).where(artworks.c.id == artwork_id)
            ).first()
            media = connection.execute(
                select(
                    media_files.c.role,
                    media_files.c.page_index,
                    media_files.c.relative_path,
                    media_files.c.byte_size,
                ).where(media_files.c.artwork_id == artwork_id)
            ).all()
        if artwork is None or not media:
            return False
        artwork_type = ArtworkType(artwork.artwork_type)
        if artwork_type is ArtworkType.UGOIRA:
            roles = {cast("str", row.role) for row in media}
            if not {"cover", "ugoiraZip", "ugoiraMetadata"} <= roles:
                return False
        else:
            page_indices = {
                cast("int", row.page_index) for row in media if row.role == "page" and row.page_index is not None
            }
            if page_indices != set(range(cast("int", artwork.page_count))):
                return False
        return all(
            (path := library_root / cast("str", row.relative_path)).is_file()
            and path.stat().st_size == cast("int", row.byte_size)
            for row in media
        )

    def list_media(self, artwork_id: int) -> tuple[MediaRecord, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(select(media_files).where(media_files.c.artwork_id == artwork_id)).mappings()
            return tuple(
                MediaRecord(
                    role=_string(row["role"]),
                    page_index=_optional_integer(row["page_index"]),
                    relative_path=_string(row["relative_path"]),
                    mime_type=_string(row["mime_type"]),
                    byte_size=_integer(row["byte_size"]),
                    width=_optional_integer(row["width"]),
                    height=_optional_integer(row["height"]),
                )
                for row in rows
            )

    def list_artwork_images(self, artwork_ids: Sequence[int]) -> list[ArtworkImageSummary]:
        if not artwork_ids:
            return []
        with self._database.connect() as connection:
            rows = connection.execute(
                select(media_files)
                .where(media_files.c.artwork_id.in_(artwork_ids), media_files.c.role.in_(("page", "ugoiraZip")))
                .order_by(media_files.c.artwork_id, media_files.c.page_index)
            ).mappings()
            return [
                ArtworkImageSummary(
                    artwork_id=_integer(row["artwork_id"]),
                    role="ugoira" if row["role"] == "ugoiraZip" else "page",
                    page_index=_optional_integer(row["page_index"]),
                    width=_optional_integer(row["width"]),
                    height=_optional_integer(row["height"]),
                )
                for row in rows
            ]

    @staticmethod
    def upsert_author(connection: Connection, artwork: RemoteArtwork, now: str) -> None:
        values = {
            "id": artwork.author_id,
            "name": artwork.author_name,
            "account": artwork.author_account,
            "updated_at": now,
        }
        exists = connection.scalar(select(authors.c.id).where(authors.c.id == artwork.author_id))
        if exists is None:
            connection.execute(insert(authors).values(**values))
        else:
            # 不用来源缺失的资料清空另一个平台已经保存的账号。
            values = {key: value for key, value in values.items() if value is not None}
            connection.execute(update(authors).where(authors.c.id == artwork.author_id).values(**values))

    @staticmethod
    def upsert_series(connection: Connection, artwork: RemoteArtwork, now: str) -> None:
        if artwork.series_id is None or artwork.series_title is None:
            return
        values = {
            "id": artwork.series_id,
            "title": artwork.series_title,
            "author_id": artwork.author_id,
            "updated_at": now,
        }
        exists = connection.scalar(select(series.c.id).where(series.c.id == artwork.series_id))
        if exists is None:
            connection.execute(insert(series).values(**values))
        else:
            connection.execute(update(series).where(series.c.id == artwork.series_id).values(**values))

    @staticmethod
    def upsert_artwork(connection: Connection, artwork: RemoteArtwork, now: str) -> tuple[int, bool]:
        existing = connection.execute(
            select(artworks.c.id, artworks.c.downloaded_at).where(
                artworks.c.source == artwork.source.value, artworks.c.remote_id == artwork.remote_id
            )
        ).first()
        values = {
            "source": artwork.source.value,
            "remote_id": artwork.remote_id,
            "artwork_type": artwork.artwork_type.value,
            "title": artwork.title,
            "description": artwork.description,
            "author_id": artwork.author_id,
            "series_id": artwork.series_id,
            "page_count": artwork.page_count,
            "x_restrict": artwork.x_restrict,
            "is_ai": artwork.is_ai,
            "published_at": artwork.published_at,
            "downloaded_at": existing.downloaded_at if existing is not None else now,
            "metadata_updated_at": now,
        }
        if existing is None:
            local_id = connection.scalar(insert(artworks).values(**values).returning(artworks.c.id))
            if local_id is None:
                raise RuntimeError("写入作品后未能读取馆藏主键。")
            return int(local_id), True
        connection.execute(update(artworks).where(artworks.c.id == existing.id).values(**values))
        return int(existing.id), False

    @staticmethod
    def replace_tags(
        connection: Connection,
        artwork_id: int,
        tag_names: Sequence[str],
    ) -> list[TagRecord]:
        connection.execute(delete(artwork_tags).where(artwork_tags.c.artwork_id == artwork_id))
        indexed_tags: list[TagRecord] = []
        for name in tag_names:
            tag_id = connection.scalar(select(tags.c.id).where(tags.c.name == name))
            if tag_id is None:
                connection.execute(insert(tags).values(name=name))
                tag_id = connection.scalar(select(tags.c.id).where(tags.c.name == name))
                if tag_id is None:
                    raise RuntimeError("写入标签后未能读取主键。")
            indexed_tags.append(TagRecord(tag_id=tag_id, name=name))
            connection.execute(insert(artwork_tags).values(artwork_id=artwork_id, tag_id=tag_id))
        return indexed_tags

    @staticmethod
    def replace_media(
        connection: Connection,
        artwork_id: int,
        media: Sequence[MediaRecord],
        now: str,
    ) -> None:
        connection.execute(delete(media_files).where(media_files.c.artwork_id == artwork_id))
        if media:
            connection.execute(
                insert(media_files),
                [
                    {
                        "artwork_id": artwork_id,
                        "role": item.role,
                        "page_index": item.page_index,
                        "relative_path": item.relative_path,
                        "mime_type": item.mime_type,
                        "byte_size": item.byte_size,
                        "width": item.width,
                        "height": item.height,
                        "downloaded_at": now,
                    }
                    for item in media
                ],
            )

    @staticmethod
    def replace_ugoira_frames(
        connection: Connection,
        artwork_id: int,
        frames: Sequence[UgoiraFrame],
    ) -> None:
        connection.execute(delete(ugoira_frames).where(ugoira_frames.c.artwork_id == artwork_id))
        if frames:
            connection.execute(
                insert(ugoira_frames),
                [
                    {
                        "artwork_id": artwork_id,
                        "sequence": index,
                        "file_name": frame.file_name,
                        "delay_ms": frame.delay_ms,
                    }
                    for index, frame in enumerate(frames)
                ],
            )

    def list_artworks(
        self,
        *,
        page: int,
        size: int,
        search: str,
        tag_ids: Sequence[int],
        author_id: int | Literal["followed", "unfollowed"] | None,
        series_id: int | None,
        artwork_type: ArtworkType | None,
        rating: str,
        ai: str,
        sort: str,
        order: str,
        random_seed: int = 0,
        favorite: str = "all",
        group_ids: Sequence[int] = (),
        tag_match: Literal["any", "all"] = "any",
        group_match: Literal["any", "all"] = "any",
        followed_author_ids: Collection[int] = (),
    ) -> tuple[list[ArtworkSummary], int]:
        conditions: list[ColumnElement[bool]] = []
        if search:
            search_value = search.strip()
            text_match = or_(
                artworks.c.title.contains(search_value, autoescape=True),
                authors.c.name.contains(search_value, autoescape=True),
            )
            if search_value.isdigit():
                search_id = int(search_value)
                text_match = or_(artworks.c.remote_id == search_id, artworks.c.author_id == search_id, text_match)
            conditions.append(text_match)
        if author_id == "followed":
            conditions.append(artworks.c.author_id.in_(followed_author_ids))
        elif author_id == "unfollowed":
            conditions.append(artworks.c.author_id.not_in(followed_author_ids))
        elif author_id is not None:
            conditions.append(artworks.c.author_id == author_id)
        if series_id is not None:
            conditions.append(artworks.c.series_id == series_id)
        if artwork_type is not None:
            conditions.append(artworks.c.artwork_type == artwork_type.value)
        if rating == "safe":
            conditions.append(artworks.c.x_restrict == 0)
        elif rating == "r18":
            conditions.append(artworks.c.x_restrict > 0)
        if ai == "yes":
            conditions.append(artworks.c.is_ai.is_(True))
        elif ai == "no":
            conditions.append(artworks.c.is_ai.is_(False))
        favorite_exists = select(favorite_artworks.c.artwork_id).where(favorite_artworks.c.artwork_id == artworks.c.id)
        if favorite == "yes":
            conditions.append(favorite_exists.exists())
        elif favorite == "no":
            conditions.append(~favorite_exists.exists())
        if group_ids:
            unique_group_ids = tuple(dict.fromkeys(group_ids))
            matching_groups = select(artwork_group_items.c.artwork_id).where(
                artwork_group_items.c.group_id.in_(unique_group_ids)
            )
            if group_match == "all":
                matching_groups = matching_groups.group_by(artwork_group_items.c.artwork_id).having(
                    func.count(func.distinct(artwork_group_items.c.group_id)) == len(unique_group_ids)
                )
            else:
                matching_groups = matching_groups.distinct()
            conditions.append(artworks.c.id.in_(matching_groups))
        if tag_ids:
            unique_tag_ids = tuple(dict.fromkeys(tag_ids))
            matching_tags = select(artwork_tags.c.artwork_id).where(artwork_tags.c.tag_id.in_(unique_tag_ids))
            if tag_match == "all":
                matching_tags = matching_tags.group_by(artwork_tags.c.artwork_id).having(
                    func.count(func.distinct(artwork_tags.c.tag_id)) == len(unique_tag_ids)
                )
            else:
                matching_tags = matching_tags.distinct()
            conditions.append(artworks.c.id.in_(matching_tags))

        base = artworks.join(authors, artworks.c.author_id == authors.c.id).outerjoin(
            series, artworks.c.series_id == series.c.id
        )
        count_statement = select(func.count()).select_from(base)
        statement: Select[tuple[object, ...]] = select(
            artworks,
            authors.c.name.label("author_name"),
            series.c.title.label("series_title"),
        ).select_from(base)
        if conditions:
            count_statement = count_statement.where(and_(*conditions))
            statement = statement.where(and_(*conditions))
        if sort == "random":
            # 先扩散种子，避免相邻种子只产生相近的线性排序。
            mixed_seed = (random_seed + 0x9E3779B9) & 0xFFFFFFFF
            mixed_seed = ((mixed_seed ^ (mixed_seed >> 16)) * 0x85EBCA6B) & 0xFFFFFFFF
            mixed_seed = ((mixed_seed ^ (mixed_seed >> 13)) * 0xC2B2AE35) & 0xFFFFFFFF
            mixed_seed ^= mixed_seed >> 16
            multiplier = (mixed_seed % (self._RANDOM_MODULUS - 1)) + 1
            random_key = ((artworks.c.id % self._RANDOM_MODULUS) * multiplier + random_seed) % self._RANDOM_MODULUS
            statement = statement.order_by(random_key.asc(), artworks.c.id.desc())
        else:
            sort_column = self._SORT_COLUMNS.get(sort, artworks.c.downloaded_at)
            direction = sort_column.asc() if order == "asc" else sort_column.desc()
            statement = statement.order_by(direction, artworks.c.id.desc())
        statement = statement.offset(page * size).limit(size)

        with self._database.connect() as connection:
            total = int(connection.scalar(count_statement) or 0)
            rows = connection.execute(statement).mappings().all()
            summaries = [self._summary_from_row(row) for row in rows]
            summaries = self._summaries_with_favorites(connection, summaries)
        return summaries, total

    def get_random_artwork_id(self, exclude_artwork_id: int | None = None) -> int | None:
        """从整个馆藏随机选取一件作品，排除当前作品后为空时返回 None。"""
        statement = select(artworks.c.id)
        if exclude_artwork_id is not None:
            statement = statement.where(artworks.c.id != exclude_artwork_id)
        with self._database.connect() as connection:
            artwork_id = connection.scalar(statement.order_by(func.random()).limit(1))
        return int(artwork_id) if artwork_id is not None else None

    def list_related_artworks(self, artwork_id: int, limit: int) -> list[ArtworkSummary]:
        """为同作者和其他作者的相关作品各预留名额，统一按综合分选取和排序。"""
        with self._database.connect() as connection:
            target_author_id = connection.scalar(select(artworks.c.author_id).where(artworks.c.id == artwork_id))
            if target_author_id is None:
                raise NotFoundError("未找到该作品。")
            target_tag_ids = tuple(
                connection.scalars(select(artwork_tags.c.tag_id).where(artwork_tags.c.artwork_id == artwork_id))
            )
            target_group_ids = tuple(
                connection.scalars(
                    select(artwork_group_items.c.group_id).where(artwork_group_items.c.artwork_id == artwork_id)
                )
            )

            artwork_count = int(connection.scalar(select(func.count()).select_from(artworks)) or 0)
            tag_weights = {
                int(tag_id): inverse_document_frequency(artwork_count, int(frequency)) / self._tag_idf_baseline
                for tag_id, frequency in connection.execute(
                    select(artwork_tags.c.tag_id, func.count())
                    .where(artwork_tags.c.tag_id.in_(target_tag_ids))
                    .group_by(artwork_tags.c.tag_id)
                )
            }
            group_weights = {
                int(group_id): inverse_document_frequency(artwork_count, int(frequency)) / self._group_idf_baseline
                for group_id, frequency in connection.execute(
                    select(artwork_group_items.c.group_id, func.count())
                    .where(artwork_group_items.c.group_id.in_(target_group_ids))
                    .group_by(artwork_group_items.c.group_id)
                )
            }
            tag_weight = case(tag_weights, value=artwork_tags.c.tag_id, else_=0.0) if tag_weights else literal(0.0)
            group_weight = (
                case(group_weights, value=artwork_group_items.c.group_id, else_=0.0) if group_weights else literal(0.0)
            )
            # 各自先聚合再关联，确保不同标签或分组即使权重相同也分别计分。
            tag_scores = (
                select(
                    artwork_tags.c.artwork_id,
                    func.sum(tag_weight).label("score"),
                )
                .where(artwork_tags.c.tag_id.in_(target_tag_ids))
                .group_by(artwork_tags.c.artwork_id)
                .subquery()
            )
            group_scores = (
                select(
                    artwork_group_items.c.artwork_id,
                    func.sum(group_weight).label("score"),
                )
                .where(artwork_group_items.c.group_id.in_(target_group_ids))
                .group_by(artwork_group_items.c.artwork_id)
                .subquery()
            )
            same_author_match = artworks.c.author_id == target_author_id
            author_score = case((same_author_match, SAME_AUTHOR_EQUIVALENT_TAGS), else_=0.0)
            score = (
                author_score
                + func.coalesce(tag_scores.c.score, 0.0)
                + func.coalesce(group_scores.c.score, 0.0) * SHARED_GROUP_EQUIVALENT_TAGS
            )
            candidates = (
                select(
                    artworks.c.id,
                    artworks.c.downloaded_at,
                    same_author_match.label("is_same_author"),
                    score.label("score"),
                )
                .select_from(
                    artworks.outerjoin(tag_scores, tag_scores.c.artwork_id == artworks.c.id).outerjoin(
                        group_scores, group_scores.c.artwork_id == artworks.c.id
                    )
                )
                .where(
                    artworks.c.id != artwork_id,
                    or_(
                        same_author_match, tag_scores.c.artwork_id.is_not(None), group_scores.c.artwork_id.is_not(None)
                    ),
                )
                .cte()
            )
            section_limit = limit // 3
            score_order = (candidates.c.score.desc(), candidates.c.downloaded_at.desc(), candidates.c.id.desc())
            same_author = (
                select(candidates.c.id)
                .where(candidates.c.is_same_author)
                .order_by(*score_order)
                .limit(section_limit)
                .cte()
            )
            tags_and_groups = (
                select(candidates.c.id)
                .where(~candidates.c.is_same_author)
                .order_by(*score_order)
                .limit(section_limit)
                .cte()
            )
            # 先保留前两路实际选中的作品，再按综合分补足总名额。
            has_reserved_slot = or_(same_author.c.id.is_not(None), tags_and_groups.c.id.is_not(None))
            selected = (
                select(candidates.c.id, candidates.c.score)
                .select_from(
                    candidates.outerjoin(same_author, same_author.c.id == candidates.c.id).outerjoin(
                        tags_and_groups, tags_and_groups.c.id == candidates.c.id
                    )
                )
                .order_by(has_reserved_slot.desc(), *score_order)
                .limit(limit)
                .subquery()
            )
            base = (
                selected.join(artworks, artworks.c.id == selected.c.id)
                .join(authors, artworks.c.author_id == authors.c.id)
                .outerjoin(series, artworks.c.series_id == series.c.id)
            )
            statement: Select[tuple[object, ...]] = (
                select(
                    artworks,
                    authors.c.name.label("author_name"),
                    series.c.title.label("series_title"),
                )
                .select_from(base)
                .order_by(selected.c.score.desc(), artworks.c.downloaded_at.desc(), artworks.c.id.desc())
            )
            rows = connection.execute(statement).mappings().all()
            summaries = [self._summary_from_row(row) for row in rows]
            summaries = self._summaries_with_favorites(connection, summaries)
        return summaries

    def get_detail(self, artwork_id: int) -> ArtworkDetail:
        base = artworks.join(authors, artworks.c.author_id == authors.c.id).outerjoin(
            series, artworks.c.series_id == series.c.id
        )
        statement = (
            select(
                artworks,
                authors.c.name.label("author_name"),
                series.c.title.label("series_title"),
            )
            .select_from(base)
            .where(artworks.c.id == artwork_id)
        )
        with self._database.connect() as connection:
            row = connection.execute(statement).mappings().first()
            if row is None:
                raise NotFoundError("未找到该作品。")
            summary = self._summaries_with_favorites(connection, [self._summary_from_row(row)])[0]
            local_tags = self._tags_for_artwork(connection, artwork_id)
            local_groups = self._groups_for_artwork(connection, artwork_id)
            media_rows = connection.execute(
                select(media_files)
                .where(media_files.c.artwork_id == artwork_id)
                .order_by(media_files.c.page_index.asc())
            ).mappings()
            frame_rows = connection.execute(
                select(ugoira_frames)
                .where(ugoira_frames.c.artwork_id == artwork_id)
                .order_by(ugoira_frames.c.sequence.asc())
            ).mappings()
            return ArtworkDetail(
                summary=summary,
                description=_string(row["description"]),
                tags=local_tags,
                groups=local_groups,
                media=tuple(
                    MediaRecord(
                        role=_string(item["role"]),
                        page_index=_optional_integer(item["page_index"]),
                        relative_path=_string(item["relative_path"]),
                        mime_type=_string(item["mime_type"]),
                        byte_size=_integer(item["byte_size"]),
                        width=_optional_integer(item["width"]),
                        height=_optional_integer(item["height"]),
                    )
                    for item in media_rows
                ),
                ugoira_frames=tuple(
                    UgoiraFrame(
                        file_name=_string(item["file_name"]),
                        delay_ms=_integer(item["delay_ms"]),
                    )
                    for item in frame_rows
                ),
            )

    def get_media(self, artwork_id: int, role: str, page_index: int | None) -> MediaRecord:
        condition = and_(
            media_files.c.artwork_id == artwork_id,
            media_files.c.role == role,
            media_files.c.page_index.is_(None) if page_index is None else media_files.c.page_index == page_index,
        )
        with self._database.connect() as connection:
            row = connection.execute(select(media_files).where(condition)).mappings().first()
        if row is None:
            raise NotFoundError("未找到对应的本地媒体文件。")
        return MediaRecord(
            role=_string(row["role"]),
            page_index=_optional_integer(row["page_index"]),
            relative_path=_string(row["relative_path"]),
            mime_type=_string(row["mime_type"]),
            byte_size=_integer(row["byte_size"]),
            width=_optional_integer(row["width"]),
            height=_optional_integer(row["height"]),
        )

    def list_tags(
        self,
        search: str,
        limit: int,
        include_ids: Sequence[int] = (),
    ) -> list[TagSummary]:
        included_ids = tuple(dict.fromkeys(include_ids))
        statement = (
            select(
                tags.c.id,
                tags.c.name,
                tag_search_cache.c.cn_name_nfkc,
                func.count(artwork_tags.c.artwork_id).label("artwork_count"),
            )
            .select_from(
                tags.join(artwork_tags, tags.c.id == artwork_tags.c.tag_id).join(
                    tag_search_cache,
                    tags.c.id == tag_search_cache.c.tag_id,
                )
            )
            .group_by(tags.c.id)
        )
        if included_ids:
            statement = statement.order_by(
                case((tags.c.id.in_(included_ids), 0), else_=1),
                func.count(artwork_tags.c.artwork_id).desc(),
                tags.c.name.asc(),
            )
        else:
            statement = statement.order_by(
                func.count(artwork_tags.c.artwork_id).desc(),
                tags.c.name.asc(),
            )
        statement = statement.limit(limit + len(included_ids))
        normalized_search = normalize_search_text(search)
        if normalized_search:
            search_condition = or_(
                tag_search_cache.c.name_nfkc.contains(normalized_search, autoescape=True),
                tag_search_cache.c.cn_name_nfkc.contains(normalized_search, autoescape=True),
            )
            statement = statement.where(
                or_(search_condition, tags.c.id.in_(included_ids)) if included_ids else search_condition
            )
        with self._database.connect() as connection:
            rows = connection.execute(statement).mappings()
            return [
                TagSummary(
                    tag_id=_integer(row["id"]),
                    name=_string(row["name"]),
                    translated_name=_optional_string(row["cn_name_nfkc"]),
                    artwork_count=_integer(row["artwork_count"]),
                )
                for row in rows
            ]

    def list_authors(
        self,
        search: str,
        limit: int = 100,
        include_ids: Sequence[int] = (),
    ) -> list[AuthorSummary]:
        included_ids = tuple(dict.fromkeys(include_ids))
        joined = authors.join(artworks, authors.c.id == artworks.c.author_id)
        statement = (
            select(
                authors.c.id,
                authors.c.name,
                func.count(artworks.c.id).label("artwork_count"),
            )
            .select_from(joined)
            .group_by(authors.c.id, authors.c.name)
        )
        if included_ids:
            statement = statement.order_by(
                case((authors.c.id.in_(included_ids), 0), else_=1),
                func.count(artworks.c.id).desc(),
                authors.c.name.asc(),
            )
        else:
            statement = statement.order_by(
                func.count(artworks.c.id).desc(),
                authors.c.name.asc(),
            )
        statement = statement.limit(limit + len(included_ids))
        if search:
            search_value = search.strip()
            search_condition = authors.c.name.contains(search_value, autoescape=True)
            if search_value.isdigit():
                search_condition = or_(authors.c.id == int(search_value), search_condition)
            statement = statement.where(
                or_(search_condition, authors.c.id.in_(included_ids)) if included_ids else search_condition
            )
        with self._database.connect() as connection:
            rows = connection.execute(statement).mappings()
            return [
                AuthorSummary(
                    author_id=_integer(row["id"]),
                    name=_string(row["name"]),
                    artwork_count=_integer(row["artwork_count"]),
                )
                for row in rows
            ]

    def list_series(self, page: int, size: int, search: str) -> tuple[list[SeriesSummary], int]:
        joined = series.join(artworks, series.c.id == artworks.c.series_id).join(
            authors, series.c.author_id == authors.c.id
        )
        conditions = [series.c.title.contains(search, autoescape=True)] if search else []
        statement = (
            select(
                series.c.id,
                series.c.title,
                authors.c.name.label("author_name"),
                func.count(artworks.c.id).label("artwork_count"),
            )
            .select_from(joined)
            .group_by(series.c.id, authors.c.name)
            .order_by(func.count(artworks.c.id).desc(), series.c.title.asc())
            .offset(page * size)
            .limit(size)
        )
        count_statement = select(func.count(func.distinct(series.c.id))).select_from(joined)
        if conditions:
            statement = statement.where(and_(*conditions))
            count_statement = count_statement.where(and_(*conditions))
        with self._database.connect() as connection:
            total = int(connection.scalar(count_statement) or 0)
            rows = connection.execute(statement).mappings()
            return (
                [
                    SeriesSummary(
                        series_id=_integer(row["id"]),
                        title=_string(row["title"]),
                        author_name=_string(row["author_name"]),
                        artwork_count=_integer(row["artwork_count"]),
                    )
                    for row in rows
                ],
                total,
            )

    def delete_metadata(self, artwork_ids: Sequence[int]) -> set[int]:
        if not artwork_ids:
            return set()
        with self._database.begin() as connection:
            favorite_exists = select(favorite_artworks.c.artwork_id).where(
                favorite_artworks.c.artwork_id == artworks.c.id
            )
            deleted_ids = {
                int(artwork_id)
                for artwork_id in connection.scalars(
                    delete(artworks)
                    .where(artworks.c.id.in_(artwork_ids), ~favorite_exists.exists())
                    .returning(artworks.c.id)
                )
            }
            connection.execute(
                delete(tags).where(~select(artwork_tags.c.tag_id).where(artwork_tags.c.tag_id == tags.c.id).exists())
            )
            connection.execute(
                delete(series).where(~select(artworks.c.id).where(artworks.c.series_id == series.c.id).exists())
            )
            connection.execute(
                delete(authors).where(~select(artworks.c.id).where(artworks.c.author_id == authors.c.id).exists())
            )
            return deleted_ids

    @staticmethod
    def _summary_from_row(row: RowMapping) -> ArtworkSummary:
        return ArtworkSummary(
            artwork_id=_integer(row["id"]),
            source=ArtworkSource(_string(row["source"])),
            remote_id=_integer(row["remote_id"]),
            title=_string(row["title"]),
            artwork_type=ArtworkType(_string(row["artwork_type"])),
            author_id=_integer(row["author_id"]),
            author_name=_string(row["author_name"]),
            series_id=_optional_integer(row["series_id"]),
            series_title=_optional_string(row["series_title"]),
            page_count=_integer(row["page_count"]),
            x_restrict=_optional_integer(row["x_restrict"]),
            is_ai=bool(row["is_ai"]) if row["is_ai"] is not None else None,
            published_at=_optional_string(row["published_at"]),
            downloaded_at=_string(row["downloaded_at"]),
        )

    @staticmethod
    def _tags_for_artwork(connection: Connection, artwork_id: int) -> tuple[TagRecord, ...]:
        rows = connection.execute(
            select(
                tags.c.id,
                tags.c.name,
                tag_search_cache.c.cn_name_nfkc,
            )
            .select_from(
                artwork_tags.join(tags, artwork_tags.c.tag_id == tags.c.id).outerjoin(
                    tag_search_cache, tags.c.id == tag_search_cache.c.tag_id
                )
            )
            .where(artwork_tags.c.artwork_id == artwork_id)
            .order_by(tags.c.name.asc())
        ).mappings()
        return tuple(
            TagRecord(
                tag_id=_integer(row["id"]),
                name=_string(row["name"]),
                translated_name=_optional_string(row["cn_name_nfkc"]),
            )
            for row in rows
        )

    @staticmethod
    def _groups_for_artwork(connection: Connection, artwork_id: int) -> tuple[ArtworkGroupRecord, ...]:
        rows = connection.execute(
            select(artwork_groups.c.id, artwork_groups.c.name, artwork_groups.c.description)
            .select_from(
                artwork_group_items.join(artwork_groups, artwork_group_items.c.group_id == artwork_groups.c.id)
            )
            .where(artwork_group_items.c.artwork_id == artwork_id)
            .order_by(artwork_groups.c.id.asc())
        ).mappings()
        return tuple(
            ArtworkGroupRecord(
                group_id=_integer(row["id"]),
                name=_string(row["name"]),
                description=_optional_string(row["description"]),
            )
            for row in rows
        )

    @staticmethod
    def _summaries_with_favorites(
        connection: Connection,
        summaries: Sequence[ArtworkSummary],
    ) -> list[ArtworkSummary]:
        if not summaries:
            return []
        artwork_ids = [summary.artwork_id for summary in summaries]
        favorite_ids = set(
            connection.scalars(
                select(favorite_artworks.c.artwork_id).where(favorite_artworks.c.artwork_id.in_(artwork_ids))
            )
        )
        group_rows = connection.execute(
            select(artwork_group_items.c.artwork_id, artwork_group_items.c.group_id)
            .where(artwork_group_items.c.artwork_id.in_(artwork_ids))
            .order_by(artwork_group_items.c.group_id.asc())
        )
        groups: dict[int, list[int]] = {}
        for artwork_id, group_id in group_rows:
            groups.setdefault(int(artwork_id), []).append(int(group_id))
        return [
            replace(
                summary,
                is_favorite=summary.artwork_id in favorite_ids,
                group_ids=tuple(groups.get(summary.artwork_id, ())),
            )
            for summary in summaries
        ]

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String, func, select, type_coerce

from piperch.database.tables import artwork_group_items
from piperch.domain.statistics import ArtworkGroupCombination

if TYPE_CHECKING:
    from piperch.database import Database


# TODO: Repo?
class StatisticsRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def list_group_combinations(self) -> list[ArtworkGroupCombination]:
        items = artwork_group_items.c
        # 按作品 ID、分组 ID 依次升序排列，避免同一组合因写入顺序不同而分开计数。
        ordered = select(items.artwork_id, items.group_id).order_by(items.artwork_id, items.group_id).subquery()
        per_artwork = (
            select(ordered.c.artwork_id, func.group_concat(ordered.c.group_id).label("group_ids"))
            .group_by(ordered.c.artwork_id)
            .subquery()
        )
        group_ids_column = type_coerce(per_artwork.c.group_ids, String())
        statement = (
            select(group_ids_column, func.count())
            .group_by(group_ids_column)
            .order_by(func.min(per_artwork.c.artwork_id))
        )
        with self._database.connect() as connection:
            return [
                ArtworkGroupCombination(group_ids=tuple(map(int, group_ids.split(","))), artwork_count=count)
                for group_ids, count in connection.execute(statement)
            ]

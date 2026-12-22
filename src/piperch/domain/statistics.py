"""本地图库的统计结果。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ArtworkGroupCombination:
    """按作品的完整分组组合计数，单组作品也保留，每件已分组作品只计一次。"""

    group_ids: tuple[int, ...]
    artwork_count: int

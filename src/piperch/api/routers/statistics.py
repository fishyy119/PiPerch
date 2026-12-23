from __future__ import annotations

from fastapi import APIRouter

from ..dependencies import StatisticsDep
from ..models import ArtworkGroupCombinationResponse

router = APIRouter(prefix="/statistics", tags=["statistics"])


@router.get("/group-combinations", response_model=list[ArtworkGroupCombinationResponse])
def list_group_combinations(statistics: StatisticsDep) -> list[ArtworkGroupCombinationResponse]:
    return [
        ArtworkGroupCombinationResponse(group_ids=list(item.group_ids), artwork_count=item.artwork_count)
        for item in statistics.list_group_combinations()
    ]

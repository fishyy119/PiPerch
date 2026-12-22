from __future__ import annotations

from fastapi import APIRouter, Depends

from piperch.application.container import AppContainer

from .dependencies import get_container
from .models import ArtworkGroupCombinationResponse

router = APIRouter(prefix="/statistics", tags=["statistics"])


@router.get("/group-combinations", response_model=list[ArtworkGroupCombinationResponse])
def list_group_combinations(
    container: AppContainer = Depends(get_container),
) -> list[ArtworkGroupCombinationResponse]:
    return [
        ArtworkGroupCombinationResponse(group_ids=list(item.group_ids), artwork_count=item.artwork_count)
        for item in container.statistics.list_group_combinations()
    ]

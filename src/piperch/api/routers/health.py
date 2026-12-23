from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from ..dependencies import DatabaseDep, InstanceIdDep
from ..models import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(database: DatabaseDep, instance_id: InstanceIdDep) -> HealthResponse:
    with database.connect() as connection:
        connection.execute(text("SELECT 1"))
    return HealthResponse(instance_id=instance_id)

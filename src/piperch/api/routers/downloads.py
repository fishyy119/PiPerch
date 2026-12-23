from __future__ import annotations

import asyncio
import json
import math
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from anyio import to_thread
from fastapi import APIRouter, Query, Request, status
from fastapi.responses import StreamingResponse

from ..converters import download_job_detail_response, download_job_summary_response
from ..dependencies import ControlDep, DownloadsDep, EventsDep, StorageDep, SupervisorDep
from ..models import (
    DownloadJobCreate,
    DownloadJobCreated,
    DownloadJobDetailResponse,
    DownloadJobPage,
)

if TYPE_CHECKING:
    from piperch.application.control import AppControl
    from piperch.services.events import AppEventBroker

router = APIRouter(prefix="/download-jobs", tags=["downloads"])
events_router = APIRouter(prefix="/events", tags=["downloads"])


@router.post("", response_model=DownloadJobCreated, status_code=status.HTTP_202_ACCEPTED)
async def create_job(
    request: DownloadJobCreate,
    downloads: DownloadsDep,
    supervisor: SupervisorDep,
    events: EventsDep,
    storage: StorageDep,
) -> DownloadJobCreated:
    storage.require_available()
    job_id = await to_thread.run_sync(
        downloads.create_job,
        request.artwork_ids,
        request.source_label,
        request.source,
        request.author_ids,
    )
    supervisor.notify()
    await events.publish_job_update(job_id)
    return DownloadJobCreated(job_id=job_id)


@router.get("", response_model=DownloadJobPage)
def list_jobs(
    downloads: DownloadsDep,
    page: int = Query(default=0, ge=0),
    size: int = Query(default=20, ge=1, le=100),
) -> DownloadJobPage:
    jobs, total = downloads.list_jobs(page, size)
    return DownloadJobPage(
        items=[download_job_summary_response(job) for job in jobs],
        page=page,
        size=size,
        total_elements=total,
        total_pages=math.ceil(total / size),
    )


@router.get("/{job_id}", response_model=DownloadJobDetailResponse)
def get_job(job_id: str, downloads: DownloadsDep) -> DownloadJobDetailResponse:
    return download_job_detail_response(downloads.get_job(job_id))


@router.post("/{job_id}/cancel", status_code=status.HTTP_202_ACCEPTED)
async def cancel_job(job_id: str, supervisor: SupervisorDep) -> None:
    await supervisor.request_cancel(job_id)


@router.post("/{job_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_job(
    job_id: str,
    downloads: DownloadsDep,
    supervisor: SupervisorDep,
    events: EventsDep,
    storage: StorageDep,
) -> None:
    storage.require_available()
    await to_thread.run_sync(downloads.retry, job_id)
    supervisor.notify()
    await events.publish_job_update(job_id)


async def _event_stream(request: Request, events: AppEventBroker, control: AppControl) -> AsyncIterator[str]:
    yield "retry: 2000\n\n"
    loop = asyncio.get_running_loop()
    last_activity = loop.time()
    async with events.subscribe() as queue:
        while not control.is_stopping() and not await request.is_disconnected():
            try:
                # 短间隔检查退出状态，空闲心跳仍保持 15 秒间隔。
                event = await asyncio.wait_for(queue.get(), timeout=0.5)
            except TimeoutError:
                if loop.time() - last_activity >= 15:
                    yield ": heartbeat\n\n"
                    last_activity = loop.time()
                continue
            data = json.dumps(event.data)
            yield f"event: {event.name}\ndata: {data}\n\n"
            last_activity = loop.time()


@events_router.get("/downloads", response_class=StreamingResponse)
async def download_events(
    request: Request,
    events: EventsDep,
    control: ControlDep,
) -> StreamingResponse:
    return StreamingResponse(
        _event_stream(request, events, control),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

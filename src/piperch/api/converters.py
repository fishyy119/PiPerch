from __future__ import annotations

from collections.abc import Sequence

from piperch.domain.artworks import ArtworkDetail, ArtworkImageSummary, ArtworkSummary
from piperch.domain.downloads import DownloadJobDetail, DownloadJobSummary, ItemState

from .models import (
    ArtworkDetailResponse,
    ArtworkGroupRecordResponse,
    ArtworkImageResponse,
    ArtworkLinkResponse,
    ArtworkSummaryResponse,
    DownloadItemResponse,
    DownloadJobDetailResponse,
    DownloadJobSummaryResponse,
    JobCounts,
    TagResponse,
    UgoiraFrameResponse,
)


def artwork_summary_response(summary: ArtworkSummary) -> ArtworkSummaryResponse:
    return ArtworkSummaryResponse(
        artwork_id=summary.artwork_id,
        source=summary.source,
        remote_id=summary.remote_id,
        title=summary.title,
        artwork_type=summary.artwork_type,
        author_id=summary.author_id,
        author_name=summary.author_name,
        series_id=summary.series_id,
        series_title=summary.series_title,
        page_count=summary.page_count,
        x_restrict=summary.x_restrict,
        is_ai=summary.is_ai,
        published_at=summary.published_at,
        downloaded_at=summary.downloaded_at,
        is_favorite=summary.is_favorite,
        group_ids=list(summary.group_ids),
    )


def artwork_image_response(image: ArtworkImageSummary) -> ArtworkImageResponse:
    return ArtworkImageResponse(
        artwork_id=image.artwork_id,
        role=image.role,
        page_index=image.page_index,
        width=image.width,
        height=image.height,
    )


def artwork_detail_response(
    detail: ArtworkDetail,
    artwork_links: dict[str, ArtworkLinkResponse],
    external_links: dict[str, str | None],
    images: Sequence[ArtworkImageSummary],
) -> ArtworkDetailResponse:
    return ArtworkDetailResponse(
        **artwork_summary_response(detail.summary).model_dump(),
        description=detail.description,
        artwork_links=artwork_links,
        external_links=external_links,
        tags=[
            TagResponse(
                tag_id=tag.tag_id,
                name=tag.name,
                translated_name=tag.translated_name,
            )
            for tag in detail.tags
        ],
        groups=[
            ArtworkGroupRecordResponse(group_id=group.group_id, name=group.name, description=group.description)
            for group in detail.groups
        ],
        images=[artwork_image_response(image) for image in images],
        ugoira_frames=[
            UgoiraFrameResponse(file_name=item.file_name, delay_ms=item.delay_ms) for item in detail.ugoira_frames
        ],
    )


def download_job_summary_response(job: DownloadJobSummary) -> DownloadJobSummaryResponse:
    return DownloadJobSummaryResponse(
        job_id=job.job_id,
        source_label=job.source_label,
        state=job.state,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        error_summary=job.error_summary,
        counts=JobCounts(
            queued=job.counts.get(ItemState.QUEUED, 0),
            running=job.counts.get(ItemState.RUNNING, 0),
            skipped=job.counts.get(ItemState.SKIPPED, 0),
            succeeded=job.counts.get(ItemState.SUCCEEDED, 0),
            failed=job.counts.get(ItemState.FAILED, 0),
            cancelled=job.counts.get(ItemState.CANCELLED, 0),
        ),
    )


def download_job_detail_response(job: DownloadJobDetail) -> DownloadJobDetailResponse:
    return DownloadJobDetailResponse(
        **download_job_summary_response(job.summary).model_dump(),
        items=[
            DownloadItemResponse(
                item_id=item.item_id,
                source=item.source,
                remote_id=item.remote_id,
                state=item.state,
                attempts=item.attempts,
                error=item.error,
            )
            for item in job.items
        ],
    )

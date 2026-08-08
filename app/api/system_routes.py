"""System endpoints: health and metrics."""
from __future__ import annotations

from fastapi import APIRouter, Response

from app import __version__
from app.observability.metrics import metrics, render_metrics

router = APIRouter(tags=["System"])


@router.get("/health")
async def health():
    return {
        "status": "ok",
        "version": __version__,
        "cache_hit_ratio": metrics.cache_hit_ratio(),
    }


@router.get("/metrics")
async def metrics_endpoint():
    body, content_type = render_metrics()
    return Response(content=body, media_type=content_type)

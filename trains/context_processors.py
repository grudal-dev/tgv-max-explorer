from django.conf import settings

from datetime import timedelta

from django.utils import timezone

from trains.models import SyncRun
from trains.services import autosync


def last_sync(request):
    last = SyncRun.objects.filter(ok=True).first()
    stale = bool(
        last and last.source == "api"
        and last.started_at < timezone.now() - timedelta(hours=24)
    )
    return {"last_sync": last, "sync_running": autosync.is_running(), "sync_stale": stale}


def map_tiles(request):
    return {
        "map_tiles": {
            "url": settings.MAP_TILE_URL,
            "attribution": settings.MAP_TILE_ATTRIBUTION,
            "subdomains": settings.MAP_TILE_SUBDOMAINS,
            "carto": bool(settings.CARTO_API_KEY),
        }
    }

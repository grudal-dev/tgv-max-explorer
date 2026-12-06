"""Synchronisation automatique en arrière-plan quand les données sont trop vieilles.

Plus besoin de tâche planifiée : à chaque visite, le middleware ``AutoSyncMiddleware``
regarde l'âge de la dernière synchro réussie. Si elle dépasse ``AUTO_SYNC_MAX_AGE_HOURS``,
une synchro (la même que ``manage.py sync_tgvmax``) démarre dans un thread, sans
bloquer la page. La visite suivante affiche les nouvelles données.

Garde-fous :
- une seule synchro à la fois par processus ;
- après un échec, on attend ``AUTO_SYNC_RETRY_MINUTES`` avant de réessayer ;
- si les données viennent de ``load_demo_data`` ou d'un fichier, on ne les écrase pas.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import timedelta

from django.conf import settings
from django.db import close_old_connections, connection
from django.utils import timezone

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_running = threading.Event()
_last_check = 0.0
CHECK_INTERVAL_SECONDS = 60  # au plus une vérification en base par minute et par processus


def is_running() -> bool:
    return _running.is_set()


def is_enabled() -> bool:
    return getattr(settings, "AUTO_SYNC_ENABLED", True) and settings.AUTO_SYNC_MAX_AGE_HOURS > 0


def needs_sync(now=None) -> bool:
    """Vrai si la dernière synchro réussie est trop ancienne (ou absente)."""
    from trains.models import SyncRun

    now = now or timezone.now()
    last_ok = SyncRun.objects.filter(ok=True).first()
    if last_ok and last_ok.source != "api":
        return False  # données de démo / fichier local : on n'y touche pas
    if last_ok and last_ok.started_at >= now - timedelta(hours=settings.AUTO_SYNC_MAX_AGE_HOURS):
        return False
    last_fail = SyncRun.objects.filter(ok=False).first()
    if last_fail and last_fail.started_at >= now - timedelta(minutes=settings.AUTO_SYNC_RETRY_MINUTES):
        return False  # échec récent (API indisponible…) : on ne martèle pas l'API
    return True


def maybe_start_sync() -> bool:
    """Lance une synchro en arrière-plan si nécessaire. Renvoie True si lancée."""
    global _last_check
    if not is_enabled() or _running.is_set():
        return False
    mono = time.monotonic()
    if mono - _last_check < CHECK_INTERVAL_SECONDS:
        return False
    if not _lock.acquire(blocking=False):
        return False
    try:
        _last_check = mono
        if not needs_sync():
            return False
        _running.set()
        threading.Thread(target=_run, name="tgvmax-autosync", daemon=True).start()
        return True
    except Exception:  # noqa: BLE001 - ne jamais casser une page pour la synchro
        logger.exception("Vérification de la synchro automatique impossible")
        _running.clear()
        return False
    finally:
        _lock.release()


def _run() -> None:
    from trains.models import SyncRun
    from trains.services.alerts import check_alerts
    from trains.services.sncf import SNCFError, fetch_records, parse_records
    from trains.services.sync import import_trips

    close_old_connections()
    try:
        logger.info("Synchro automatique : données de plus de %sh", settings.AUTO_SYNC_MAX_AGE_HOURS)
        try:
            records = fetch_records(start=timezone.localdate())
        except SNCFError as exc:
            SyncRun.objects.create(source="api", ok=False, message=f"[auto] {exc}",
                                   finished_at=timezone.now())
            logger.warning("Synchro automatique échouée : %s", exc)
            return
        stats = import_trips(parse_records(records), source="api")
        logger.info("Synchro automatique OK : %s", stats)
        check_alerts()
    except Exception:  # noqa: BLE001
        logger.exception("Synchro automatique interrompue")
        try:
            SyncRun.objects.create(source="api", ok=False, message="[auto] erreur inattendue",
                                   finished_at=timezone.now())
        except Exception:  # noqa: BLE001
            pass
    finally:
        _running.clear()
        connection.close()


class AutoSyncMiddleware:
    """Déclenche ``maybe_start_sync`` sur les pages (pas sur les fichiers statiques ni l'admin)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if request.method == "GET" and not path.startswith(
            (f"/{settings.STATIC_URL.lstrip('/')}", "/admin/", "/favicon")
        ):
            maybe_start_sync()
        return self.get_response(request)

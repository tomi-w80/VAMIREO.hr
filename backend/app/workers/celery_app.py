"""Hintergrundverarbeitung (Celery mit Redis als Broker).

LDAP-Nachprüfung aktiver Sitzungen, Bereinigung von Sitzungen und Anmeldeversuchen, E-Mail-Versand
(Outbox), Update-Mitteilung, tägliche Fristneuberechnung und Wiedervorlagen, Bereinigung gelesener
Benachrichtigungen.
"""

from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_ready

from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

celery_app = Celery("hr", broker=settings.redis_dsn, include=["app.workers.tasks"])
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_backend=None,
    task_ignore_result=True,
    timezone="Europe/Berlin",
    enable_utc=True,
    worker_hijack_root_logger=False,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "ldap-revalidate": {"task": "hr.ldap_revalidate", "schedule": 60.0},
        "sessions-cleanup": {"task": "hr.sessions_cleanup", "schedule": 15 * 60.0},
        "login-attempts-cleanup": {"task": "hr.login_attempts_cleanup", "schedule": 6 * 3600.0},
        # NF-04: erster Versandversuch binnen 60 Sekunden, auch wenn der Sofortanstoß verloren geht
        "mail-dispatch": {"task": "hr.mail_dispatch", "schedule": 15.0},
        # Update-Mitteilung bei neuer Version (einmal je Version; wartet, bis SMTP aktiv ist)
        "release-notify": {"task": "hr.release_notify", "schedule": 300.0},
        # §5.1: Fristberechnung regelmäßig automatisch aktualisieren (Europe/Berlin)
        "cases-recompute": {"task": "hr.cases_recompute", "schedule": crontab(hour=2, minute=17)},
        "reminders-daily": {"task": "hr.reminders_daily", "schedule": crontab(hour=6, minute=43)},
        "notifications-purge": {"task": "hr.notifications_purge", "schedule": crontab(hour=3, minute=7)},
        # Löschkonzept (Phase 5): nur Kategorien mit freigegebener Frist
        "retention-daily": {"task": "hr.retention_daily", "schedule": crontab(hour=3, minute=37)},
    },
)


@worker_ready.connect
def _announce_release(**_: object) -> None:
    """Nach dem Start (z. B. nach einem Update) die Update-Mitteilung sofort prüfen statt erst nach 5 Minuten."""
    celery_app.send_task("hr.release_notify")

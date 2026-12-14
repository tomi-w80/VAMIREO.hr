"""Wiedervorlagen und Erinnerungen (Pflichtenheft §5.1).

Täglich: Fälle, die heute eine Erinnerungsstufe der Maßnahme erreichen (z. B. 90/60/30 Tage vor
Fälligkeit), neu überfällige Fälle und fehlgeschlagene Zustellungen ergeben **eine** zusammengefasste
Benachrichtigung je zuständiger Person. Montags zusätzlich eine E-Mail mit Zählwerten (abschaltbar).
Texte enthalten keine Namen und keine Vorsorgeanlässe (TA-BN02); Details sieht nur, wer den Fall sehen darf.
"""

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authz.policy import case_condition
from app.authz.principal import load_principal
from app.core.time import berlin_today
from app.models import CareCase, Employee, Measure
from app.services import notifications, outbox
from app.services.settings import get_system_settings


def _counts(db: Session, user_scope, today: date) -> dict[str, int]:  # noqa: ANN001
    base = (
        select(CareCase, Measure.reminder_days)
        .join(Employee, Employee.id == CareCase.employee_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .where(user_scope, CareCase.status != "beendet")
    )
    stage = overdue_new = 0
    for case, reminder_days in db.execute(base).all():
        if case.due_date is None:
            continue
        days = (case.due_date - today).days
        if days in (reminder_days or []):
            stage += 1
        if days == -1:
            overdue_new += 1

    def count(*cond) -> int:  # noqa: ANN002
        return db.execute(
            select(func.count(CareCase.id))
            .join(Employee, Employee.id == CareCase.employee_id)
            .where(user_scope, CareCase.status != "beendet", *cond)
        ).scalar_one()

    return {
        "stage": stage,
        "overdue_new": overdue_new,
        "overdue": count(CareCase.light == "rot"),
        "soon": count(CareCase.light == "gelb"),
        "clarifications": count(CareCase.light == "grau"),
    }


def run(db: Session, today: date | None = None) -> dict[str, int]:
    today = today or berlin_today()
    settings = get_system_settings(db)
    sent = mails = 0
    for user in notifications.holders_of(db, "dashboard.read"):
        principal = load_principal(db, user)
        c = _counts(db, case_condition(principal, "case.read"), today)
        if c["stage"] or c["overdue_new"]:
            parts = []
            if c["stage"]:
                parts.append(f"{c['stage']} Fall/Fälle erreichen heute eine Erinnerungsstufe")
            if c["overdue_new"]:
                parts.append(f"{c['overdue_new']} Fall/Fälle seit heute überfällig")
            notifications.notify(
                db,
                user.id,
                type="wiedervorlage",
                text="Wiedervorlage: " + "; ".join(parts) + ".",
                link="/vorsorge/faelle?liste=demnaechst",
                dedup_key=f"reminder:{today.isoformat()}",
            )
            sent += 1
        if (
            settings.reminder_digest_enabled
            and today.weekday() == 0
            and user.email
            and (c["overdue"] or c["soon"] or c["clarifications"])
        ):
            base = settings.app_base_url or ""
            outbox.queue_mail(
                db,
                "wiedervorlage_intern",
                user.email,
                {
                    "vorname": user.first_name,
                    "nachname": user.last_name,
                    "stichtag": today.strftime("%d.%m.%Y"),
                    "anzahl_ueberfaellig": str(c["overdue"]),
                    "anzahl_faellig": str(c["soon"]),
                    "anzahl_klaerfaelle": str(c["clarifications"]),
                    "link": f"{base}/" if base else "VAMIREO.hr → Übersicht",
                    "unternehmen": settings.organization_name,
                },
                idempotency_key=f"digest:{user.id}:{today.isoformat()}",
                recipient_user_id=user.id,
            )
            mails += 1
    return {"notified": sent, "mails": mails, "week": int((today - timedelta(days=today.weekday())).isocalendar()[1])}

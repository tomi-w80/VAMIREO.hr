"""Fristberechnung für Vorsorgefälle (Pflichtenheft §5).

Reine Funktionen ohne Datenbankzugriff, damit jede Regel einzeln testbar ist und der Berechnungsweg
mit Quelle angezeigt werden kann (§5.1 letzter Punkt). Das System unterstützt die fachliche Prüfung,
es ersetzt sie nicht.

Regeln (AMR 2.1, ArbMedVV):

* **Erstvorsorge** vor Aufnahme der Tätigkeit; veranlasst bzw. angeboten frühestens im Vorlauffenster
  (Regelfall drei Monate) davor. Pflichtvorsorge muss vor Tätigkeitsaufnahme *stattgefunden* haben.
* **Zweite Vorsorge** spätestens `second_months` nach Tätigkeitsaufnahme (Regelfall 12, je Anlass 6 oder 24).
* **Weitere Vorsorge** spätestens `repeat_months` (Regelfall 36) nach der vorherigen Vorsorge bzw. dem
  vorherigen Angebot, auch wenn es ausgeschlagen wurde.
* Eine **frühere ärztliche Folgefrist** hat Vorrang; eine spätere verlängert die Maximalfrist nicht.
* Bei Pflichtvorsorge zählt nur die nachgewiesene Teilnahme – nie Einladung oder Ablehnung.
* Fehlende Startdaten oder unbekannte Historie erzeugen einen **Klärfall**, keine angenommene Frist.
"""

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta

LEGAL_TYPES = ("pflicht", "angebot")
#: Strenge der Typen für das Zusammenführen mehrerer Profile (§3.4): kleiner = strenger.
TYPE_RANK = {"pflicht": 0, "angebot": 1, "freiwillig": 2, "wunsch": 3}
TYPE_LABELS = {
    "pflicht": "Pflichtvorsorge",
    "angebot": "Angebotsvorsorge",
    "wunsch": "Wunschvorsorge",
    "freiwillig": "Freiwilliges Gesundheitsangebot",
}


def add_months(day: date, months: int) -> date:
    """Kalendermonate addieren; fehlt der Tag im Zielmonat, gilt dessen letzter Tag (31.01. + 1 → 28./29.02.)."""
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


@dataclass(frozen=True)
class Rule:
    """Wirksame Regel eines Falls (Maßnahme, ggf. mit kürzeren Profilfristen)."""

    type: str
    lead_months: int = 3
    second_months: int | None = 12
    repeat_months: int | None = 36
    horizon_days: int = 90  # „demnächst fällig“ (gelb), größte Erinnerungsstufe


@dataclass(frozen=True)
class OfferEvent:
    offered_on: date
    response: str = "offen"  # offen | angenommen | abgelehnt


@dataclass(frozen=True)
class CompletionEvent:
    performed_on: date
    next_date: date | None = None


@dataclass(frozen=True)
class Step:
    """Ein Schritt des Berechnungswegs mit fachlicher Quelle."""

    text: str
    source: str


@dataclass
class DeadlineResult:
    due_date: date | None
    planning_from: date | None
    light: str | None  # gruen | gelb | rot | grau | None (beendet)
    phase: str  # erstvorsorge | zweite | weitere | keine_frist | beendet
    last_offer_on: date | None
    last_participation_on: date | None
    physician_next_date: date | None
    offer_open_response: bool
    clarifications: list[str] = field(default_factory=list)
    hints: list[str] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)

    @property
    def action_required(self) -> bool:
        return self.light in ("rot", "gelb", "grau")


def _fmt(day: date) -> str:
    return day.strftime("%d.%m.%Y")


def compute(
    rule: Rule,
    *,
    today: date,
    activity_start: date | None,
    offers: list[OfferEvent],
    completions: list[CompletionEvent],
    history: str = "neu",
    target_date: date | None = None,
    status: str = "aktiv",
) -> DeadlineResult:
    offers = sorted(offers, key=lambda o: o.offered_on)
    completions = sorted(completions, key=lambda c: c.performed_on)
    last_offer = offers[-1].offered_on if offers else None
    last_part = completions[-1].performed_on if completions else None
    physician = completions[-1].next_date if completions else None
    res = DeadlineResult(
        due_date=None,
        planning_from=None,
        light="gruen",
        phase="keine_frist",
        last_offer_on=last_offer,
        last_participation_on=last_part,
        physician_next_date=physician,
        offer_open_response=bool(offers) and offers[-1].response == "offen",
    )
    label = TYPE_LABELS.get(rule.type, rule.type)
    if status == "beendet":
        res.light, res.phase = None, "beendet"
        res.steps.append(Step("Fall beendet – keine weitere Frist.", "Vorsorgefall"))
        return res

    # Runden: bei Pflichtvorsorge nur nachgewiesene Teilnahmen, sonst Angebote und Teilnahmen
    if rule.type == "pflicht":
        rounds = sorted({c.performed_on for c in completions})
        if offers and not completions:
            res.hints.append("Einladung bzw. Veranlassung dokumentiert – Teilnahme noch nicht nachgewiesen.")
        if any(o.response == "abgelehnt" for o in offers) and (last_part is None or offers[-1].offered_on > last_part):
            res.hints.append(
                "Pflichtvorsorge abgesagt bzw. nicht wahrgenommen: Handlungsbedarf, die Pflicht bleibt bestehen."
            )
    else:
        rounds = sorted({o.offered_on for o in offers} | {c.performed_on for c in completions})

    if rule.type == "wunsch":
        res.steps.append(
            Step("Wunschvorsorge: auf Initiative der beschäftigten Person, keine periodische Frist.", "§ 5a ArbMedVV")
        )
        if target_date and not (last_part and last_part >= target_date - timedelta(days=366)):
            res.due_date = target_date
            res.phase = "erstvorsorge"
            res.steps.append(Step(f"Vereinbartes Zieldatum {_fmt(target_date)}.", "Individuelle Festlegung (HR)"))
        return _light(res, rule, today)

    if not rounds:
        if history == "unbekannt":
            res.clarifications.append(
                "Vorsorgehistorie unbekannt: Altnachweise prüfen und erfassen oder „keine Vorsorge bekannt“ bestätigen."
            )
        if activity_start is None:
            res.clarifications.append("Beginn der Tätigkeit bzw. Exposition fehlt.")
        if res.clarifications:
            res.steps.append(Step("Keine Frist berechnet – es werden keine angenommenen Daten verwendet.", "§5.1"))
            return _light(res, rule, today)
        assert activity_start is not None
        res.phase = "erstvorsorge"
        res.due_date = activity_start
        res.planning_from = add_months(activity_start, -rule.lead_months)
        verb = "stattgefunden haben" if rule.type == "pflicht" else "angeboten sein"
        res.steps.append(
            Step(
                f"{label}: Erstvorsorge muss vor Aufnahme der Tätigkeit am {_fmt(activity_start)} {verb}.",
                "AMR 2.1 Nr. 3.1; §§ 4, 5 ArbMedVV",
            )
        )
        res.steps.append(
            Step(
                f"Veranlassung bzw. Angebot frühestens {rule.lead_months} Monate vorher, also ab "
                f"{_fmt(res.planning_from)}.",
                "AMR 2.1 Nr. 3.1 (Vorlauffenster)",
            )
        )
    else:
        last_round = rounds[-1]
        legacy = history == "geklaert"
        if len(rounds) == 1 and not legacy:
            res.phase = "zweite"
            if rule.second_months is None:
                res.phase = "keine_frist"
                res.steps.append(Step("Für diesen Anlass ist keine zweite Frist festgelegt.", "Maßnahmenkatalog"))
            else:
                anchor = activity_start or last_round
                if activity_start is None:
                    res.clarifications.append(
                        "Beginn der Tätigkeit fehlt – zweite Frist ab der ersten Vorsorge geschätzt."
                    )
                elif last_round > activity_start:
                    res.hints.append(
                        f"Erstvorsorge am {_fmt(last_round)} lag nach dem Tätigkeitsbeginn – fachlich prüfen."
                    )
                res.due_date = add_months(anchor, rule.second_months)
                res.steps.append(
                    Step(
                        f"Erste Vorsorge am {_fmt(last_round)}. Zweite Vorsorge spätestens {rule.second_months} Monate "
                        f"nach Tätigkeitsaufnahme ({_fmt(anchor)}): {_fmt(res.due_date)}.",
                        "AMR 2.1 Nr. 3.2",
                    )
                )
        else:
            res.phase = "weitere"
            if rule.repeat_months is None:
                res.phase = "keine_frist"
                res.steps.append(
                    Step("Für diesen Anlass ist kein Wiederholungsintervall festgelegt.", "Maßnahmenkatalog")
                )
            else:
                res.due_date = add_months(last_round, rule.repeat_months)
                what = "Teilnahme" if rule.type == "pflicht" else "Vorsorge bzw. Angebot"
                declined = rule.type != "pflicht" and any(
                    o.offered_on == last_round and o.response == "abgelehnt" for o in offers
                )
                res.steps.append(
                    Step(
                        f"Letzte {what} am {_fmt(last_round)}{' (ausgeschlagen)' if declined else ''}. "
                        f"Weitere spätestens {rule.repeat_months} Monate danach: {_fmt(res.due_date)}.",
                        "AMR 2.1 Nr. 3.3",
                    )
                )
                if declined:
                    res.steps.append(
                        Step("Eine Ablehnung beendet nicht die Pflicht zum erneuten Angebot.", "§ 5 Abs. 1 ArbMedVV")
                    )
        # Ärztliche Folgefrist (nur aus der jüngsten Quittierung, wenn sie die letzte Runde ist)
        if physician and last_part == last_round:
            if physician <= last_part:
                res.clarifications.append("Ärztliches Folgedatum liegt nicht nach dem Durchführungsdatum – prüfen.")
            elif res.due_date is None or physician < res.due_date:
                res.steps.append(
                    Step(
                        f"Ärztlich angegebenes Folgedatum {_fmt(physician)} ist früher und hat Vorrang.",
                        "§ 6 Abs. 3 Nr. 3 ArbMedVV (Vorsorgebescheinigung)",
                    )
                )
                res.due_date = physician
                res.phase = res.phase if res.phase != "keine_frist" else "weitere"
            else:
                res.steps.append(
                    Step(
                        f"Ärztliches Folgedatum {_fmt(physician)} liegt später und verlängert die Maximalfrist nicht.",
                        "AMR 2.1",
                    )
                )
                res.hints.append("Ärztliches Folgedatum liegt nach der maßgeblichen Frist.")
        if res.due_date:
            res.planning_from = res.due_date - timedelta(days=rule.horizon_days)

    if target_date and (res.due_date is None or target_date < res.due_date):
        res.due_date = target_date
        res.steps.append(
            Step(
                f"Individuell festgelegter früherer Termin {_fmt(target_date)} hat Vorrang.",
                "Individuelle Festlegung (HR)",
            )
        )
    if status == "nachgehend":
        res.hints.append("Nachgehende Vorsorge: Tätigkeit beendet – Angebot gesondert prüfen.")
    return _light(res, rule, today)


def _light(res: DeadlineResult, rule: Rule, today: date) -> DeadlineResult:
    if res.clarifications:
        res.light = "grau"
    elif res.due_date is None:
        res.light = "gruen"
    elif today > res.due_date:
        res.light = "rot"
    elif (res.due_date - today).days <= rule.horizon_days:
        res.light = "gelb"
    else:
        res.light = "gruen"
    return res


def merge_rules(candidates: list[tuple[str, int | None, int | None]]) -> tuple[str, int | None, int | None, str | None]:
    """Mehrere Profile mit demselben Anlass zusammenführen (§3.4, A01).

    Liefert Typ, zweite Frist, Wiederholungsintervall und – bei Unterschieden – einen Konflikthinweis.
    Es gilt die strengere Anforderung und die kürzeste Frist.
    """
    types = {c[0] for c in candidates}
    seconds = {c[1] for c in candidates}
    repeats = {c[2] for c in candidates}
    strict_type = min(types, key=lambda t: TYPE_RANK[t])

    def shortest(values: set[int | None]) -> int | None:
        known = [v for v in values if v is not None]
        return min(known) if known else None

    conflict = None
    if len(types) > 1 or len(seconds) > 1 or len(repeats) > 1:
        parts = []
        if len(types) > 1:
            parts.append("Typen " + ", ".join(sorted(TYPE_LABELS[t] for t in types)))
        if len(seconds) > 1 or len(repeats) > 1:
            parts.append("unterschiedliche Fristen")
        conflict = "Mehrere Profile mit " + " und ".join(parts) + ": strengere Anforderung und kürzeste Frist gelten."
    return strict_type, shortest(seconds), shortest(repeats), conflict

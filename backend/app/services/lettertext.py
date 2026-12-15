"""Variablen und bedingte Abschnitte in Textvorlagen für Schreiben (Pflichtenheft §8.2).

Syntax (an Mustache angelehnt):

* ``{{variable}}``                  – Wert einsetzen
* ``{{#variable}} … {{/variable}}``  – Abschnitt nur, wenn die Variable einen Wert hat
* ``{{^variable}} … {{/variable}}``  – Abschnitt nur, wenn die Variable **keinen** Wert hat

Nur Variablen aus der Positivliste sind zulässig. Unbekannte Variablen und nicht geschlossene
Abschnitte werden beim Speichern abgewiesen. Beim Erzeugen eines Schreibens blockiert jede
verwendete Variable ohne Wert den Versand (A08) – außer sie steht in einem Abschnitt, der wegen
fehlender Werte ausgeblendet ist.
"""

import html
import re
from dataclasses import dataclass, field

#: Variablen mit Erklärung für das Auswahlmenü (§8.2). `section_only` = nur als Bedingung sinnvoll.
VARIABLES: dict[str, str] = {
    "anrede": "Personalisierte Anrede, z. B. „Sehr geehrte Frau Muster“",
    "mitarbeiter.vorname": "Vorname der beschäftigten Person",
    "mitarbeiter.nachname": "Nachname der beschäftigten Person",
    "mitarbeiter.personalnummer": "Personalnummer – nur bei Bedarf ausgeben",
    "mitarbeiter.anschrift": "Postanschrift der beschäftigten Person",
    "bereich.name": "Organisationseinheit",
    "standort.name": "Standort",
    "massnahme.name": "Vorsorgeanlass (bei mehreren Anlässen aufgezählt)",
    "massnahme.typ": "Kategorie, z. B. Angebotsvorsorge",
    "massnahme.gefaehrdung": "Gefährdung bzw. Anlass laut Maßnahmenkatalog",
    "massnahme.rechtsgrundlage": "Rechtsgrundlage laut Maßnahmenkatalog",
    "massnahmen.liste": "Liste aller Anlässe dieses Schreibens (eigener Absatz)",
    "termin": "Bedingung: Es gibt einen festen Termin",
    "termin.datum": "Datum des Termins",
    "termin.uhrzeit": "Uhrzeit des Termins (kann fehlen)",
    "termin.ort": "Ort des Termins",
    "termin.vorher": "Bisheriger Termin (bei Terminänderung und Absage)",
    "termin.vereinbarungsweg": "Anleitung zur Terminvereinbarung des Dienstes",
    "betriebsarzt.name": "Arbeitsmedizinischer Dienst",
    "betriebsarzt.kontakt": "Kontakt des Dienstes (Telefon, E-Mail)",
    "rueckmeldung.bis": "Rückmeldung erbeten bis",
    "rueckmeldung.kontakt": "Ansprechpartner für Rückmeldungen",
    "absender.name": "Absender (Einstellungen für Schreiben)",
    "absender.kontakt": "Kontakt des Absenders",
    "datum.heute": "Datum des Schreibens",
    "einladung.referenz": "Nicht sprechende Referenz des Schreibens",
    "einladung.qr_code": "QR-Code zur Quittierung durch den Betriebsarzt (nur PDF; Lage und Größe im Briefpapier)",
}
LIST_VARIABLES = frozenset({"massnahmen.liste"})
#: Platzhalter ohne Text: steuert nur, ob der QR-Code ins PDF kommt (§8.2)
QR_VARIABLE = "einladung.qr_code"
#: Variablen, die nicht als Bedingung taugen
NO_CONDITION = LIST_VARIABLES | {QR_VARIABLE}

_TOKEN = re.compile(r"\{\{\s*([#^/]?)\s*([^{}]*?)\s*\}\}")


class TemplateSyntaxError(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


Value = str | list[str] | None


@dataclass
class RenderOutcome:
    text: str
    missing: list[str] = field(default_factory=list)


def _tokens(source: str) -> list[tuple[str, str, str]]:
    """Zerlegt in (art, name, rohtext); art: '' Text, '=' Variable, '#', '^', '/'."""
    out: list[tuple[str, str, str]] = []
    pos = 0
    for m in _TOKEN.finditer(source):
        if m.start() > pos:
            out.append(("", "", source[pos : m.start()]))
        out.append((m.group(1) or "=", m.group(2), m.group(0)))
        pos = m.end()
    if pos < len(source):
        out.append(("", "", source[pos:]))
    return out


def check(source: str, label: str = "Text") -> list[str]:
    """Liefert Fehler: unbekannte Variablen, falsch verschachtelte oder offene Abschnitte."""
    problems: list[str] = []
    stack: list[str] = []
    for kind, name, raw in _tokens(source):
        if kind == "":
            if "{{" in raw or "}}" in raw:
                problems.append(f"{label}: unvollständige Variable – bitte {{{{…}}}} vollständig schreiben")
            continue
        if name not in VARIABLES:
            problems.append(f"{label}: unbekannte Variable {{{{{name}}}}}")
            continue
        if kind in "#^":
            if name in NO_CONDITION:
                problems.append(f"{label}: {{{{{name}}}}} kann nicht als Bedingung verwendet werden")
            stack.append(name)
        elif kind == "/":
            if not stack or stack[-1] != name:
                problems.append(f"{label}: Abschnitt {{{{/{name}}}}} ohne passenden Beginn")
            else:
                stack.pop()
    for name in stack:
        problems.append(f"{label}: Abschnitt {{{{#{name}}}}} wird nicht geschlossen")
    return sorted(set(problems), key=problems.index)


def used_variables(source: str) -> set[str]:
    return {name for kind, name, _ in _tokens(source) if kind and name in VARIABLES}


def _filled(value: Value) -> bool:
    if isinstance(value, list):
        return any(v.strip() for v in value)
    return bool(value and value.strip())


def _format(name: str, value: Value, mode: str) -> str:
    if isinstance(value, list):
        items = [v for v in value if v.strip()]
        if mode == "html":
            return "<ul>" + "".join(f"<li>{html.escape(v)}</li>" for v in items) + "</ul>"
        return "\n".join(f"- {v}" for v in items)
    text = value or ""
    if mode == "html":
        return html.escape(text).replace("\n", "<br>")
    return text


def render(source: str, values: dict[str, Value], mode: str = "text") -> RenderOutcome:
    """Setzt Werte ein. `mode` = "html" (Werte werden maskiert) oder "text"."""
    problems = check(source)
    if problems:
        raise TemplateSyntaxError(problems)
    out: list[str] = []
    missing: list[str] = []
    # Stapel der Abschnitte: (name, sichtbar)
    stack: list[tuple[str, bool]] = []

    def visible() -> bool:
        return all(v for _, v in stack)

    for kind, name, raw in _tokens(source):
        if kind == "":
            if visible():
                out.append(raw)
        elif kind == "#":
            stack.append((name, _filled(values.get(name))))
        elif kind == "^":
            stack.append((name, not _filled(values.get(name))))
        elif kind == "/":
            stack.pop()
        elif name == QR_VARIABLE:
            continue  # Grafik setzt die PDF-Erzeugung, im Text bleibt nichts stehen
        elif visible():
            value = values.get(name)
            if not _filled(value):
                if name not in missing:
                    missing.append(name)
                continue
            out.append(_format(name, value, mode))
    text = "".join(out)
    if mode == "html":
        text = tidy_html(text)
    else:
        text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    return RenderOutcome(text, missing)


_EMPTY_P = re.compile(r"<p>(\s|&nbsp;|<br\s*/?>)*</p>")
_LIST_IN_P = re.compile(r"<p>\s*(<ul>.*?</ul>)\s*</p>", re.S)


def tidy_html(value: str) -> str:
    """Entfernt leere Absätze (ausgeblendete Abschnitte) und Listen in Absätzen."""
    value = _LIST_IN_P.sub(r"\1", value)
    previous = None
    while previous != value:
        previous = value
        value = _EMPTY_P.sub("", value)
    return value.strip()


def labels(names: list[str]) -> str:
    return ", ".join("{{" + n + "}}" for n in names)

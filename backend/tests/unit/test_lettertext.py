"""Vorlagen-Engine und PDF-Erzeugung (Pflichtenheft §8.1, §8.2) – nur fiktive Werte."""

import pytest

from app.services import lettertext, pdfletter


def test_unknown_variable_and_unbalanced_sections_are_reported():
    assert lettertext.check("{{anrede}} {{mitarbeiter.nachname}}") == []
    assert any("diagnose" in p for p in lettertext.check("{{diagnose}}"))
    assert lettertext.check("{{#termin}}offen")
    assert lettertext.check("{{#termin}}x{{/rueckmeldung.bis}}")


def test_render_sections_missing_values_and_escaping():
    src = "{{anrede}}: {{#termin}}Termin {{termin}}{{/termin}}{{^termin}}{{termin.vereinbarungsweg}}{{/termin}}"
    out = lettertext.render(src, {"anrede": "Guten Tag", "termin.vereinbarungsweg": "Bitte anrufen"}, "text")
    assert out.text.strip() == "Guten Tag: Bitte anrufen" and out.missing == []
    out = lettertext.render(src, {"anrede": "Guten Tag", "termin": "01.02.2027"}, "text")
    assert out.text.strip() == "Guten Tag: Termin 01.02.2027"
    # Fehlende Pflichtwerte werden gemeldet, nicht stillschweigend leer gelassen (A08)
    assert lettertext.render("{{rueckmeldung.kontakt}}", {}, "text").missing == ["rueckmeldung.kontakt"]
    # HTML-Ausgabe maskiert Werte
    html = lettertext.render("<p>{{mitarbeiter.nachname}}</p>", {"mitarbeiter.nachname": "<b>X</b>"}, "html")
    assert "<b>" not in html.text and "&lt;b&gt;" in html.text
    lst = lettertext.render("{{massnahmen.liste}}", {"massnahmen.liste": ["A", "B"]}, "html").text
    assert "<li>A</li>" in lst


def test_pdf_has_address_reference_and_page_numbers():
    content = pdfletter.LetterContent(
        body_html="<p>Sehr geehrte Frau Beispiel,</p>" + "<p>Absatz.</p>" * 80 + "<ul><li>Eins</li></ul>",
        address_lines=["Frau", "Erika Beispiel", "Musterweg 1", "00000 Beispielstadt"],
        return_line="Beispiel gGmbH · Musterstraße 1 · 00000 Beispielstadt",
        date_line="14.12.2026",
        reference="TEST-0001",
        subject_line="Angebot (Beispiel)",
        watermark=None,
    )
    pdf = pdfletter.render(content, pdfletter.Layout(), None)
    text = pdfletter.text_of(pdf)
    assert pdfletter.page_count(pdf) >= 2
    assert "Erika Beispiel" in text and "TEST-0001" in text and "Seite 2 von" in text and "VORSCHAU" not in text


def test_letterhead_inspection_rejects_bad_files():
    with pytest.raises(pdfletter.LetterheadError):
        pdfletter.inspect_letterhead(b"kein pdf")

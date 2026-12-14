"""Fristberechnung (Pflichtenheft §5, Abnahmetests A01–A05, A14, A17)."""

from datetime import date

import pytest

from app.services.deadlines import CompletionEvent, OfferEvent, Rule, add_months, compute, merge_rules

SCREEN = Rule("angebot", lead_months=3, second_months=12, repeat_months=36)


def test_add_months_clamps_to_month_end() -> None:
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2027, 2, 1), -3) == date(2026, 11, 1)
    assert add_months(date(2028, 2, 29), 36) == date(2031, 2, 28)


@pytest.mark.at("A02")
def test_new_hire_first_offer_before_start() -> None:
    r = compute(SCREEN, today=date(2026, 12, 14), activity_start=date(2027, 2, 1), offers=[], completions=[])
    assert r.phase == "erstvorsorge"
    assert r.due_date == date(2027, 2, 1)
    assert r.planning_from == date(2026, 11, 1)
    assert r.light == "gelb"


@pytest.mark.at("A02")
def test_example_screen_work_section_5_2() -> None:
    """Beispiel §5.2: Beginn 01.02.2027, Angebot 15.01.2027 → zweite Runde bis 01.02.2028; Ablehnung → 01.02.2031."""
    first = [OfferEvent(date(2027, 1, 15))]
    r = compute(SCREEN, today=date(2027, 3, 1), activity_start=date(2027, 2, 1), offers=first, completions=[])
    assert (r.phase, r.due_date, r.light) == ("zweite", date(2028, 2, 1), "gruen")
    second = [*first, OfferEvent(date(2028, 2, 1), "abgelehnt")]
    r = compute(SCREEN, today=date(2028, 3, 1), activity_start=date(2027, 2, 1), offers=second, completions=[])
    assert (r.phase, r.due_date) == ("weitere", date(2031, 2, 1))
    assert any("Ablehnung beendet nicht" in s.text for s in r.steps)


@pytest.mark.at("A04")
def test_mandatory_invitation_is_not_participation() -> None:
    rule = Rule("pflicht")
    r = compute(
        rule,
        today=date(2027, 2, 2),
        activity_start=date(2027, 2, 1),
        offers=[OfferEvent(date(2027, 1, 10))],
        completions=[],
    )
    assert r.phase == "erstvorsorge" and r.light == "rot"
    assert r.last_participation_on is None


@pytest.mark.at("A17")
def test_mandatory_declined_keeps_action_required() -> None:
    r = compute(
        Rule("pflicht"),
        today=date(2027, 1, 20),
        activity_start=date(2027, 2, 1),
        offers=[OfferEvent(date(2027, 1, 10), "abgelehnt")],
        completions=[],
    )
    assert r.due_date == date(2027, 2, 1) and r.light == "gelb"
    assert any("Pflicht bleibt bestehen" in h for h in r.hints)


@pytest.mark.at("A05")
def test_shorter_physician_date_wins_longer_does_not_extend() -> None:
    rule = Rule("pflicht")
    done = [CompletionEvent(date(2027, 1, 20)), CompletionEvent(date(2028, 1, 10), next_date=date(2029, 1, 10))]
    r = compute(rule, today=date(2028, 2, 1), activity_start=date(2027, 2, 1), offers=[], completions=done)
    assert r.due_date == date(2029, 1, 10)
    late = [CompletionEvent(date(2027, 1, 20)), CompletionEvent(date(2028, 1, 10), next_date=date(2032, 1, 10))]
    r = compute(rule, today=date(2028, 2, 1), activity_start=date(2027, 2, 1), offers=[], completions=late)
    assert r.due_date == date(2031, 1, 10)
    assert r.hints


@pytest.mark.at("A14")
def test_unknown_history_is_clarification_not_fiction() -> None:
    r = compute(
        SCREEN,
        today=date(2026, 12, 14),
        activity_start=date(2015, 4, 1),
        offers=[],
        completions=[],
        history="unbekannt",
    )
    assert r.light == "grau" and r.due_date is None and r.clarifications


def test_missing_start_is_clarification() -> None:
    r = compute(SCREEN, today=date(2026, 12, 14), activity_start=None, offers=[], completions=[])
    assert r.light == "grau" and r.due_date is None


def test_legacy_clarified_history_counts_as_further_round() -> None:
    r = compute(
        SCREEN,
        today=date(2026, 12, 14),
        activity_start=date(2015, 4, 1),
        offers=[],
        completions=[CompletionEvent(date(2025, 3, 1))],
        history="geklaert",
    )
    assert (r.phase, r.due_date) == ("weitere", date(2028, 3, 1))


def test_sensitising_exposure_six_months() -> None:
    rule = Rule("pflicht", second_months=6)
    r = compute(
        rule,
        today=date(2027, 2, 1),
        activity_start=date(2027, 2, 1),
        offers=[],
        completions=[CompletionEvent(date(2027, 1, 25))],
    )
    assert r.due_date == date(2027, 8, 1)


def test_ended_case_has_no_deadline() -> None:
    r = compute(
        SCREEN, today=date(2027, 1, 1), activity_start=date(2020, 1, 1), offers=[], completions=[], status="beendet"
    )
    assert r.light is None and r.due_date is None


def test_target_date_earlier_wins() -> None:
    r = compute(
        SCREEN,
        today=date(2027, 3, 1),
        activity_start=date(2027, 2, 1),
        offers=[OfferEvent(date(2027, 1, 15))],
        completions=[],
        target_date=date(2027, 6, 1),
    )
    assert r.due_date == date(2027, 6, 1)


@pytest.mark.at("A01")
def test_merge_rules_strictest_and_shortest_with_conflict() -> None:
    t, s, rep, conflict = merge_rules([("angebot", 12, 36), ("pflicht", 6, 36)])
    assert (t, s, rep) == ("pflicht", 6, 36) and conflict
    assert merge_rules([("angebot", 12, 36), ("angebot", 12, 36)])[3] is None

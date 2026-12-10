"""Validering af formular og forretningsregler (FR-002–005, SC-001)."""

import uuid
from dataclasses import replace
from datetime import date

import pytest
from pydantic import ValidationError

from app.api.schemas.inquiries import InquiryCreate
from app.services.inquiries import InquiryInput, check_business_rules

SITES = tuple(uuid.uuid4() for _ in range(4))


def valid_input(**overrides) -> InquiryInput:
    base = InquiryInput(
        group_type="sport", group_name="Klub", address="Vej 1", postal_code="1000", city="By",
        country="Danmark", phone="1", leader_name="L", leader_mobile="2", leader_email="kunde01@example.org",
        people=10, men=4, women=4, group_leaders=2, arrival=date(2027, 3, 1), departure=date(2027, 3, 2),
        catering="Morgenmad", member_site_ids=SITES[:1],
    )
    return replace(base, **overrides)


def test_gyldig_med_lige_praecis_en_overnatning_og_valgfrie_felter_tomme():
    assert check_business_rules(valid_input()) == []


@pytest.mark.parametrize("count", [1, 2, 3])
def test_et_til_tre_steder_er_gyldigt(count):
    assert check_business_rules(valid_input(member_site_ids=SITES[:count])) == []


@pytest.mark.parametrize(
    "overrides, code",
    [
        ({"member_site_ids": ()}, "member_sites_count"),
        ({"member_site_ids": SITES}, "member_sites_count"),
        ({"member_site_ids": (SITES[0], SITES[0])}, "member_sites_duplicate"),
        ({"group_leaders": 11}, "leaders_exceed_people"),
        ({"men": 6, "women": 5}, "genders_exceed_people"),
        ({"departure": date(2027, 3, 1)}, "stay_requires_night"),
        ({"departure": date(2027, 2, 27)}, "stay_requires_night"),
        ({"alternative_arrival": date(2027, 4, 1)}, "alternative_dates_incomplete"),
        ({"alternative_arrival": date(2027, 4, 2), "alternative_departure": date(2027, 4, 2)}, "alternative_stay_requires_night"),
    ],
)
def test_ugyldige_kombinationer_afvises(overrides, code):
    assert code in check_business_rules(valid_input(**overrides))


def test_maend_plus_kvinder_maa_godt_vaere_mindre_end_antal_personer():
    # Antal personer inkluderer lederne; der kræves ingen lighed.
    assert check_business_rules(valid_input(people=10, men=0, women=0, group_leaders=0)) == []


def _schema_payload(**overrides):
    payload = {
        "group_type": "gruppe", "group_name": "Gruppe", "address": "Vej 1", "postal_code": "1000",
        "city": "By", "country": "Danmark", "phone": "1", "leader_name": "L", "leader_mobile": "2",
        "leader_email": "kunde01@example.org", "people": 5, "men": 2, "women": 2, "group_leaders": 1,
        "arrival": "2027-03-01", "departure": "2027-03-03", "catering": "Ingen",
        "member_site_ids": [str(SITES[0])],
    }
    payload.update(overrides)
    return payload


@pytest.mark.parametrize("group_type", ["lejrskole", "sport", "gruppe", "moede_og_kursus"])
def test_de_fire_gruppetyper_accepteres(group_type):
    assert InquiryCreate(**_schema_payload(group_type=group_type)).group_type == group_type


@pytest.mark.parametrize(
    "overrides",
    [
        {"group_type": "fest"},
        {"people": 0},
        {"men": -1},
        {"leader_email": "ikke-en-mail"},
        {"group_name": "   "},
        {"member_site_ids": []},
        {"member_site_ids": [str(s) for s in SITES]},
        {"member_site_ids": ["ikke-et-id"]},
        {"ukendt_felt": "x"},
        {"comments": "x" * 5001},
    ],
)
def test_skemaet_afviser_ugyldig_form(overrides):
    with pytest.raises(ValidationError):
        InquiryCreate(**_schema_payload(**overrides))


def test_obligatoriske_felter_skal_vaere_udfyldt():
    payload = _schema_payload()
    del payload["catering"]
    with pytest.raises(ValidationError):
        InquiryCreate(**payload)


def test_ean_bevarer_indledende_nuller():
    assert InquiryCreate(**_schema_payload(ean="0057")).ean == "0057"

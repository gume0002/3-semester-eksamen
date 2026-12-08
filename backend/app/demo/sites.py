"""Fiktive demo-medlemssteder (stednavne) med login-ID og testpostkasse.

Login-ID'et (fx esbjerg@danhostel.dk) er kun et login i demoen, ikke en mailkonto.
Testpostkassen (fx esbjerg@example.org) findes kun i den lokale GreenMail-server.
infra/greenmail/mailboxes.txt skal indeholde de samme postkasser (kontrolleres af test).
"""

from __future__ import annotations

from dataclasses import dataclass

TOWNS = [
    "Esbjerg", "København", "Aarhus", "Odense", "Aalborg", "Vejle", "Horsens", "Randers",
    "Kolding", "Silkeborg", "Herning", "Roskilde", "Næstved", "Fredericia", "Viborg", "Køge",
    "Holstebro", "Slagelse", "Hillerød", "Sønderborg", "Svendborg", "Hjørring", "Frederikshavn",
    "Nykøbing Falster", "Haderslev", "Skive", "Ringsted", "Ribe", "Skagen", "Thisted",
    "Nyborg", "Kalundborg", "Middelfart", "Holbæk", "Grenaa", "Ebeltoft", "Tønder", "Varde",
    "Ringkøbing", "Lemvig", "Faaborg", "Rønne", "Helsingør", "Vordingborg", "Maribo",
    "Aabenraa", "Billund", "Struer", "Hobro", "Læsø",
]

_ASCII = str.maketrans({"æ": "ae", "ø": "oe", "å": "aa", " ": "-"})


@dataclass(frozen=True)
class DemoSite:
    name: str
    login: str
    mailbox: str


def _slug(town: str, ascii_only: bool) -> str:
    lowered = town.lower()
    return lowered.translate(_ASCII) if ascii_only else lowered.replace(" ", "-")


DEMO_SITES = [
    DemoSite(
        name=f"Danhostel {town}",
        login=f"{_slug(town, ascii_only=False)}@danhostel.dk",
        mailbox=f"{_slug(town, ascii_only=True)}@example.org",
    )
    for town in TOWNS
]

HEAD_OFFICE_LOGIN = "hovedkontor@danhostel.dk"
FORM_SENDER_MAILBOX = "formular@example.org"
TEST_CUSTOMER_MAILBOXES = ["kunde01@example.org", "kunde02@example.org", "kunde03@example.org"]


def all_mailboxes() -> list[str]:
    return [FORM_SENDER_MAILBOX, *TEST_CUSTOMER_MAILBOXES, *(s.mailbox for s in DEMO_SITES)]

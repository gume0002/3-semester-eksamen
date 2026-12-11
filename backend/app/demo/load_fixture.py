"""Belastnings- og analysefixture: ca. 3.000 fiktive forespørgsler over 12 måneder (T060, KR-004, SC-009).

Kun fiktive data. Alle fordelinger herunder er ANTAGELSER valgt af projektgruppen, ikke Danhostels tal:
- Omfang: spec'ens 50 steder og 2.000–3.000 forespørgsler om året. Store steder får ca. 250 tickets om
  året (Esbjergs mundtlige skøn i interview); mellemstore og små færre.
- 1–3 steder pr. forespørgsel (40/35/25 %), dvs. ca. 5.500 tickets (højst 9.000, jf. KR-004).
- Gruppetyper og sæson (lejrskoler forår/efterår, sport sommer, møder uden for ferier).
- Udfald: andelen af afgjorte forespørgsler, der ender med booking, er sat pr. gruppetype (se CONVERSION).
  Konverteringen i Tableau viser derfor kun disse antagelser og må ikke præsenteres som Danhostels virkelige
  konvertering (FR-024, analysis/README.md).

Sagerne oprettes og afgøres gennem de samme services som formularen og medlemmernes handlinger
(app.services.inquiries.submit_inquiry og app.services.bookings), så forretningsreglerne kun findes ét sted
(Constitution II). Afvigelser fra en rigtig sag er kun tidsstempler (servicernes `at`, sat tilbage i tiden)
og mailstatus: mailene gemmes som allerede sendt/modtaget historik, så mailworkeren ikke sender
tusindvis af testmails. »Ukendt udfald« findes kun i fiktive fixtures (data-model.md).

Deterministisk: samme RANDOM_SEED giver samme fordeling. Idempotent: hver sag har en fast idempotensnøgle,
så en ny kørsel kun opretter manglende sager og aldrig ændrer eksisterende.
"""

from __future__ import annotations

import random
import uuid
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select

from app.config import get_settings
from app.data.models import FormSubmission, Inquiry, MailMessage, MemberSite, Ticket
from app.demo.sites import DEMO_SITES, TEST_CUSTOMER_MAILBOXES
from app.integrations.mail import OutgoingMail, build_mime, new_message_id
from app.services import bookings as booking_service
from app.services import inquiries as inquiry_service
from app.services import mail as mail_service
from app.services.hq import COPENHAGEN

RANDOM_SEED = 20260060
DEFAULT_INQUIRIES = 3000
NAMESPACE = uuid.UUID("6f1d3c2a-0d6e-4b7a-9c55-3000a0f1c060")  # fast navnerum for idempotensnøgler
GROUP_NAME_PREFIX = "Fiktiv gruppe (belastningsfixture)"

# 12 hele måneder; alt i fixturen sker før REFERENCE (»nu« i fixturen).
PERIOD_START = date(2025, 12, 1)
REFERENCE = datetime(2026, 12, 1, tzinfo=COPENHAGEN)

SITES_PER_INQUIRY = ((1, 0.40), (2, 0.35), (3, 0.25))
LARGE_SITES = {"Esbjerg", "København", "Aarhus", "Odense", "Aalborg", "Skagen"}
MEDIUM_SITES = {"Vejle", "Horsens", "Randers", "Kolding", "Silkeborg", "Herning", "Roskilde", "Fredericia",
                "Viborg", "Ribe", "Svendborg", "Sønderborg", "Helsingør", "Ebeltoft"}
SITE_WEIGHT = {"large": 5.3, "medium": 2.5, "small": 1.5}

GROUP_TYPE_SHARE = {"lejrskole": 0.45, "sport": 0.20, "gruppe": 0.20, "moede_og_kursus": 0.15}
# Relativ efterspørgsel pr. modtagelsesmåned (1 = januar).
SEASON = {
    "lejrskole":       {1: 6, 2: 9, 3: 12, 4: 12, 5: 10, 6: 6, 7: 2, 8: 9, 9: 12, 10: 10, 11: 7, 12: 5},
    "sport":           {1: 6, 2: 7, 3: 9, 4: 10, 5: 12, 6: 12, 7: 9, 8: 10, 9: 9, 10: 8, 11: 6, 12: 4},
    "gruppe":          {1: 7, 2: 8, 3: 9, 4: 10, 5: 11, 6: 11, 7: 9, 8: 9, 9: 9, 10: 9, 11: 8, 12: 7},
    "moede_og_kursus": {1: 10, 2: 11, 3: 11, 4: 9, 5: 9, 6: 6, 7: 2, 8: 8, 9: 11, 10: 11, 11: 10, 12: 5},
}
# Fiktiv andel af AFGJORTE forespørgsler, der ender med booking (antagelse, ikke målt).
CONVERSION = {"lejrskole": 0.45, "sport": 0.35, "gruppe": 0.40, "moede_og_kursus": 0.30}
UNKNOWN_SHARE = 0.02          # udfald ikke dokumenteret
LATE_CANCEL_SHARE = 0.08      # andel af bookinger, der senere aflyses (tæller stadig som konverteret)
OPEN_IF_RECENT = 0.55         # sager modtaget inden for RECENT_DAYS før REFERENCE er ofte stadig åbne
OPEN_IF_OLD = 0.02
RECENT_DAYS = 45
CLOSE_REASONS = (("no_booking", 0.5), ("declined", 0.3), ("customer_withdrew", 0.2))
CATERING = ("Helpension", "Halvpension", "Morgenmad", "Selvforplejning")


def _pick(rng: random.Random, weighted) -> object:
    items, weights = zip(*weighted)
    return rng.choices(items, weights=weights)[0]


def _site_weight(name: str) -> float:
    town = name.removeprefix("Danhostel ")
    size = "large" if town in LARGE_SITES else "medium" if town in MEDIUM_SITES else "small"
    return SITE_WEIGHT[size]


def _choose_sites(rng: random.Random, sites: list[MemberSite], count: int) -> list[MemberSite]:
    chosen: list[MemberSite] = []
    pool = list(sites)
    for _ in range(count):  # vægtet udtræk uden tilbagelægning
        site = rng.choices(pool, weights=[_site_weight(s.name) for s in pool])[0]
        chosen.append(site)
        pool.remove(site)
    return chosen


def _received_at(rng: random.Random, group_type: str) -> datetime:
    months = [(PERIOD_START.year + (PERIOD_START.month - 1 + i) // 12, (PERIOD_START.month - 1 + i) % 12 + 1)
              for i in range(12)]
    year, month = rng.choices(months, weights=[SEASON[group_type][m] for _, m in months])[0]
    next_month = date(year + (month == 12), month % 12 + 1, 1)
    day = date(year, month, 1) + timedelta(days=rng.randrange((next_month - date(year, month, 1)).days))
    local = datetime.combine(day, time(rng.randint(7, 21), rng.randrange(60)), tzinfo=COPENHAGEN)
    return local.astimezone(timezone.utc)


def _input(rng: random.Random, n: int, group_type: str, received: datetime, site_ids) -> inquiry_service.InquiryInput:
    people = rng.randint(8, 60) if group_type != "moede_og_kursus" else rng.randint(6, 30)
    leaders = rng.randint(1, max(1, min(5, people // 8)))
    men = rng.randint(0, people - leaders)
    women = rng.randint(0, people - leaders - men)
    arrival = received.date() + timedelta(days=rng.randint(14, 180))
    departure = arrival + timedelta(days=rng.choice((1, 2, 2, 3, 4)))
    alternative = rng.random() < 0.3
    alt_arrival = arrival + timedelta(days=7) if alternative else None
    return inquiry_service.InquiryInput(
        group_type=group_type, group_name=f"{GROUP_NAME_PREFIX} {n:04d}", address=f"Fiktivvej {n}",
        postal_code="0000", city="Fiktivby", country="Danmark", phone="+45 00 00 00 00",
        leader_name="Fiktiv Leder", leader_mobile="+45 00 00 00 01",
        leader_email=TEST_CUSTOMER_MAILBOXES[n % len(TEST_CUSTOMER_MAILBOXES)],
        people=people, men=men, women=women, group_leaders=leaders,
        arrival=arrival, departure=departure, catering=rng.choice(CATERING), member_site_ids=tuple(site_ids),
        alternative_arrival=alt_arrival,
        alternative_departure=alt_arrival + (departure - arrival) if alt_arrival else None,
    )


def _plan_outcome(rng: random.Random, group_type: str, received: datetime) -> str:
    if rng.random() < UNKNOWN_SHARE:
        return "unknown"
    recent = (REFERENCE - received) <= timedelta(days=RECENT_DAYS)
    if rng.random() < (OPEN_IF_RECENT if recent else OPEN_IF_OLD):
        return "open"
    return "converted" if rng.random() < CONVERSION[group_type] else "closed_without_booking"


def _at(rng: random.Random, after: datetime, min_days: float, max_days: float) -> datetime:
    """Et tidspunkt efter `after`, men altid før REFERENCE."""
    moment = after + timedelta(days=rng.uniform(min_days, max_days))
    latest = REFERENCE.astimezone(timezone.utc) - timedelta(minutes=1)
    return min(moment, latest) if moment > after else after


def _history_mail(db, ticket: Ticket, site: MemberSite, customer: str, kind: str, at: datetime) -> MailMessage:
    """Gemt dialoghistorik (allerede sendt/modtaget). Fiktivt indhold uden persondata."""
    texts = {
        "offer": ("Tilbud på jeres gruppeophold", "Fiktivt tilbud fra belastningsfixturen."),
        "rejection": ("Desværre ingen plads", "Fiktivt afslag fra belastningsfixturen."),
        "customer_reply": ("Re: Tilbud på jeres gruppeophold", "Fiktivt kundesvar fra belastningsfixturen."),
    }
    subject, body = texts[kind]
    subject = f"[{ticket.reference}] {subject}"
    inbound = kind == "customer_reply"
    sender, recipient = (customer, site.mailbox_address) if inbound else (site.mailbox_address, customer)
    message_id = new_message_id("example.org" if inbound else get_settings().message_id_domain)
    raw = build_mime(OutgoingMail(from_address=sender, to_address=recipient, subject=subject, text_body=body),
                     message_id, at)
    message = MailMessage(
        ticket_id=ticket.id, kind=kind, direction="inbound" if inbound else "outbound",
        internet_message_id=message_id, from_address=sender, to_address=recipient, subject=subject,
        text_body=body, raw_mime=raw, content_hash=mail_service._hash(raw),
        status="received" if inbound else "sent", created_at=at, accepted_at=None if inbound else at,
    )
    db.add(message)
    return message


def _mark_sent(db, ticket: Ticket, at: datetime) -> None:
    for message in db.scalars(select(MailMessage).where(MailMessage.ticket_id == ticket.id,
                                                        MailMessage.status == "pending")):
        message.status, message.created_at, message.accepted_at = "sent", at, at


def _create_one(db, rng: random.Random, n: int, sites: list[MemberSite]) -> bool:
    key = uuid.uuid5(NAMESPACE, f"load-{n}")
    group_type = _pick(rng, GROUP_TYPE_SHARE.items())
    received = _received_at(rng, group_type)
    chosen = _choose_sites(rng, sites, _pick(rng, SITES_PER_INQUIRY))
    data = _input(rng, n, group_type, received, [s.id for s in chosen])
    outcome = _plan_outcome(rng, group_type, received)
    # Alle tilfældige valg for sagen trækkes, før vi ser i databasen, så fordelingen er ens ved genkørsel.
    sub_rng = random.Random(rng.random())
    if db.scalar(select(FormSubmission.id).where(FormSubmission.idempotency_key == key)):
        return False

    receipt = inquiry_service.submit_inquiry(db, data, key, at=received)
    inquiry = db.get(Inquiry, receipt.inquiry_id)
    tickets = list(db.scalars(select(Ticket).where(Ticket.inquiry_id == inquiry.id).order_by(Ticket.reference)))
    site_by_id = {s.id: s for s in chosen}
    customer = data.leader_email
    for ticket in tickets:
        _mark_sent(db, ticket, received)
    db.commit()  # formularmails er historik med det samme, så mailworkeren ikke sender dem

    def answer(ticket: Ticket) -> datetime:
        """Medlemmet svarer med tilbud, og kunden svarer måske. Returnerer tidspunktet for sidste mail."""
        offered = _at(sub_rng, received, 0.2, 4)
        _history_mail(db, ticket, site_by_id[ticket.member_site_id], customer, "offer", offered)
        if sub_rng.random() < 0.6:
            replied = _at(sub_rng, offered, 0.5, 6)
            _history_mail(db, ticket, site_by_id[ticket.member_site_id], customer, "customer_reply", replied)
            return replied
        return offered

    def close(ticket: Ticket, reason: str, at: datetime) -> None:
        booking_service.close_without_booking(db, ticket.member_site_id, ticket.id, reason, ticket.version, at=at)

    # Udfald registreres gennem de samme services som medlemmernes handlinger; kun tidspunktet er historisk.
    if outcome == "converted":
        winner = sub_rng.choice(tickets)
        last = answer(winner)
        confirmed = _at(sub_rng, last, 0.5, 10)
        for sister in tickets:
            if sister.id != winner.id and sub_rng.random() < 0.5:
                answer(sister)
        result = booking_service.register_booking(
            db, winner.member_site_id, winner.id, inquiry.arrival, inquiry.departure, True, winner.version,
            at=confirmed)
        _mark_sent(db, winner, confirmed)
        db.commit()  # bekræftelsen er historik, ikke en mail der skal sendes nu
        if sub_rng.random() < LATE_CANCEL_SHARE:  # senere aflysning: forespørgslen forbliver konverteret
            cancelled = _at(sub_rng, confirmed, 1, 60)
            if cancelled > confirmed:
                booking_service.cancel(db, winner.member_site_id, result.booking.id, True, winner.version,
                                       at=cancelled)
    elif outcome == "closed_without_booking":
        for ticket in tickets:
            last = answer(ticket) if sub_rng.random() < 0.7 else received
            reason = _pick(sub_rng, CLOSE_REASONS)
            if reason == "declined":
                last = _at(sub_rng, received, 0.2, 5)
                _history_mail(db, ticket, site_by_id[ticket.member_site_id], customer, "rejection", last)
            close(ticket, reason, _at(sub_rng, last, 0.5, 20))
    elif outcome == "open":
        # Mindst én ticket forbliver åben; de øvrige kan være afsluttet.
        for ticket in tickets[1:]:
            if sub_rng.random() < 0.4:
                close(ticket, _pick(sub_rng, CLOSE_REASONS), _at(sub_rng, received, 1, 10))
        if sub_rng.random() < 0.5:
            answer(tickets[0])
    else:  # unknown: findes kun i fiktive fixtures (data-model.md)
        inquiry.outcome_known = False
    db.commit()
    return True

def load(db, inquiries: int = DEFAULT_INQUIRIES) -> dict[str, int]:
    """Opret de manglende fixture-sager. Kræver de 50 demo-steder (kør seed først)."""
    names = [s.name for s in DEMO_SITES]
    sites = list(db.scalars(select(MemberSite).where(MemberSite.name.in_(names), MemberSite.active)))
    if len(sites) != len(names):
        raise SystemExit("Demo-stederne mangler. Kør først: python -m app.demo seed")
    sites.sort(key=lambda s: names.index(s.name))
    rng = random.Random(RANDOM_SEED)
    created = 0
    for n in range(1, inquiries + 1):
        created += _create_one(db, rng, n, sites)  # hver sag committes af servicerne
    return {"load_inquiries_created": created}

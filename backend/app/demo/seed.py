"""Idempotent indlæsning af fiktive demo-steder og -konti.

Eksisterende steder, konti og sager overskrives aldrig; kun manglende rækker oprettes.
Demo-adgangskoden kommer fra DEMO_ACCOUNT_PASSWORD (se .env.example) og er ikke en mailkonto.
"""

from __future__ import annotations

import os

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.data.models import Account, MemberSite
from app.demo.sites import DEMO_SITES, HEAD_OFFICE_LOGIN
from app.services.auth import hash_password, normalize_login


def _demo_password() -> str:
    password = os.environ.get("DEMO_ACCOUNT_PASSWORD", "")
    if not password:
        raise SystemExit("DEMO_ACCOUNT_PASSWORD mangler")
    return password


def seed(db: Session) -> dict[str, int]:
    password_hash = hash_password(_demo_password())
    created_sites = created_accounts = 0
    sites_by_name = {s.name: s for s in db.scalars(select(MemberSite))}
    logins = set(db.scalars(select(Account.login_normalized)))

    for demo in DEMO_SITES:
        site = sites_by_name.get(demo.name)
        if site is None:
            site = MemberSite(name=demo.name, active=True, mailbox_address=demo.mailbox)
            db.add(site)
            db.flush()
            created_sites += 1
        if normalize_login(demo.login) not in logins:
            db.add(Account(login_normalized=normalize_login(demo.login), password_hash=password_hash,
                           role="member", member_site_id=site.id, active=True))
            created_accounts += 1

    if normalize_login(HEAD_OFFICE_LOGIN) not in logins:
        db.add(Account(login_normalized=normalize_login(HEAD_OFFICE_LOGIN), password_hash=password_hash,
                       role="head_office", member_site_id=None, active=True))
        created_accounts += 1
    db.commit()
    return {"sites_created": created_sites, "accounts_created": created_accounts}


# Rækkefølge: afhængige tabeller først. Tabeller, der endnu ikke findes, springes over.
RESET_TABLES = [
    "send_attempts", "mailbox_receipts", "bookings", "mail_messages", "tickets", "inquiries",
    "form_submissions", "demo_calendar_connections", "sessions", "accounts", "member_sites",
]


def reset(db: Session) -> dict[str, int]:
    """Slet ALLE data og indlæs demo-data igen. Kun tilladt med DEMO_MODE=true."""
    if not get_settings().demo_mode:
        raise SystemExit("reset er kun tilladt, når DEMO_MODE=true")
    existing = set(db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()")))
    tables = [t for t in RESET_TABLES if t in existing]
    if tables:
        db.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))
        db.execute(text("ALTER SEQUENCE IF EXISTS ticket_reference_seq RESTART WITH 1"))
    db.commit()
    return seed(db)

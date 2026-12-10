"""Belastningsprøve for læseendpoints (T060/T061, KR-004, SC-009).

Profil (plan.md »Belastningsprofil«):
- 50 medlemskonti og én hovedkontorkonto er logget ind samtidig (51 brugere).
- Hver bruger udfører én handling pr. sekund. Medlemmer læser deres egen ticketliste, åbner egne tickets og
  genhenter den åbne tickets mailhistorik (normale historikpolls). Hovedkontoret henter dashboardet.
- To minutters opvarmning og ti minutters måling. Kun målingen tæller.
- Data: 3.000 fiktive forespørgsler fra belastningsfixturen (tests/performance/seed_load.py).

Alle kald går gennem nginx (WEB_BASE_URL) som i drift. Testen kræver, at p95 er højst to sekunder for
ticketliste, ticketdetalje og dashboard hver for sig, og at ingen kald fejler (hurtige fejl må ikke skjule
problemer). Rå målinger og opsummering skrives til test-results/performance/.

Kør: docker compose -p danhostel-test --env-file .env.test --profile test run --rm test \
         pytest tests/performance --run-performance -s
Kortere prøvekørsel: LOAD_WARMUP_S=10 LOAD_MEASURE_S=30 (tæller ikke som dokumenteret måling).
"""

from __future__ import annotations

import asyncio
import csv
import json
import math
import os
import platform
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from app.demo.sites import DEMO_SITES, HEAD_OFFICE_LOGIN

pytestmark = pytest.mark.performance

WARMUP_S = float(os.environ.get("LOAD_WARMUP_S", 120))
MEASURE_S = float(os.environ.get("LOAD_MEASURE_S", 600))
P95_LIMIT_S = 2.0
TARGETS = ("ticket_list", "ticket_detail", "dashboard")  # KR-004: vurderes hver for sig
MEMBER_MIX = (("ticket_list", 0.30), ("ticket_detail", 0.30), ("message_poll", 0.40))
RESULTS_DIR = Path(os.environ.get("LOAD_RESULTS_DIR", "test-results/performance"))
RANDOM_SEED = 20260061


@dataclass
class Sample:
    endpoint: str
    user: str
    started: float
    seconds: float
    status: int
    error: str = ""


@dataclass
class Recorder:
    measure_from: float = 0.0
    measure_to: float = 0.0
    samples: list[Sample] = field(default_factory=list)

    def add(self, sample: Sample) -> None:
        if self.measure_from <= sample.started < self.measure_to:
            self.samples.append(sample)


def percentile(values: list[float], pct: float) -> float:
    """Nærmeste rang (ingen interpolation): mindst pct % af målingerne er ≤ resultatet."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(pct / 100 * len(ordered)) - 1)]


async def timed(client: httpx.AsyncClient, rec: Recorder, endpoint: str, user: str, url: str) -> httpx.Response | None:
    start = time.monotonic()
    try:
        response = await client.get(url)
        rec.add(Sample(endpoint, user, start, time.monotonic() - start, response.status_code,
                       "" if response.status_code == 200 else response.text[:200]))
        return response
    except httpx.HTTPError as exc:  # timeout/forbindelsesfejl tæller som fejl, ikke som hurtigt svar
        rec.add(Sample(endpoint, user, start, time.monotonic() - start, 0, type(exc).__name__))
        return None


async def login(base_url: str, login_name: str, password: str) -> httpx.AsyncClient:
    client = httpx.AsyncClient(base_url=base_url, timeout=30, headers={"Origin": base_url})
    for _attempt in range(5):  # nginx' loginbegrænsning gælder pr. IP, og alle testbrugere deler én IP
        response = await client.post("/api/auth/login", json={"login": login_name, "password": password})
        if response.status_code != 429:
            break
        await asyncio.sleep(1)
    assert response.status_code == 200, f"login fejlede for {login_name}: {response.status_code}"
    return client


async def member_user(client: httpx.AsyncClient, user: str, rec: Recorder, stop_at: float, rng: random.Random) -> None:
    ticket_ids: list[str] = []
    open_ticket: str | None = None
    await asyncio.sleep(rng.uniform(0, 1))  # spred brugerne over første sekund
    next_tick = time.monotonic()
    while next_tick < stop_at:
        action = rng.choices([a for a, _ in MEMBER_MIX], weights=[w for _, w in MEMBER_MIX])[0]
        if action == "ticket_list" or not ticket_ids:
            page = rng.choice((1, 1, 1, 2))  # oftest første side
            response = await timed(client, rec, "ticket_list", user, f"/api/member/tickets?page={page}&page_size=25")
            if response is not None and response.status_code == 200 and page == 1:
                ticket_ids = [t["id"] for t in response.json()["items"]]
        elif action == "ticket_detail" or open_ticket is None:
            open_ticket = rng.choice(ticket_ids)
            await timed(client, rec, "ticket_detail", user, f"/api/member/tickets/{open_ticket}")
        else:  # historikpoll på den åbne ticket (frontend: hvert andet sekund, mens ticketen er åben)
            await timed(client, rec, "message_poll", user, f"/api/member/tickets/{open_ticket}/messages?page_size=100")
        next_tick += 1.0
        await asyncio.sleep(max(0.0, next_tick - time.monotonic()))


async def hq_user(client: httpx.AsyncClient, rec: Recorder, stop_at: float) -> None:
    next_tick = time.monotonic()
    while next_tick < stop_at:
        await timed(client, rec, "dashboard", "hq", "/api/hq/dashboard")
        next_tick += 1.0
        await asyncio.sleep(max(0.0, next_tick - time.monotonic()))


async def run_load(base_url: str, password: str) -> Recorder:
    rng = random.Random(RANDOM_SEED)
    members = []
    for site in DEMO_SITES:  # ét login ad gangen (før opvarmningen, så det ikke påvirker målingen)
        members.append(await login(base_url, site.login, password))
        await asyncio.sleep(0.15)
    hq = await login(base_url, HEAD_OFFICE_LOGIN, password)
    now = time.monotonic()
    rec = Recorder(measure_from=now + WARMUP_S, measure_to=now + WARMUP_S + MEASURE_S)
    try:
        await asyncio.gather(
            *(member_user(c, s.login, rec, rec.measure_to, random.Random(rng.random()))
              for c, s in zip(members, DEMO_SITES)),
            hq_user(hq, rec, rec.measure_to),
        )
    finally:
        await asyncio.gather(*(c.aclose() for c in [*members, hq]))
    return rec


def summarize(rec: Recorder) -> dict:
    summary: dict = {}
    for endpoint in sorted({s.endpoint for s in rec.samples}):
        rows = [s for s in rec.samples if s.endpoint == endpoint]
        times = [s.seconds for s in rows]
        errors = [s for s in rows if s.status != 200]
        summary[endpoint] = {
            "samples": len(rows),
            "errors": len(errors),
            "error_rate": len(errors) / len(rows),
            "p50_s": round(percentile(times, 50), 4),
            "p95_s": round(percentile(times, 95), 4),
            "p99_s": round(percentile(times, 99), 4),
            "max_s": round(max(times), 4),
            "within_2s_share": round(sum(t <= P95_LIMIT_S for t in times) / len(times), 4),
            "target": endpoint in TARGETS,
        }
    return summary


def write_results(rec: Recorder, summary: dict, data: dict) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw = RESULTS_DIR / f"read-endpoints-{stamp}.csv"
    with raw.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["endpoint", "user", "offset_s", "seconds", "status", "error"])
        for s in rec.samples:
            writer.writerow([s.endpoint, s.user, round(s.started - rec.measure_from, 3), round(s.seconds, 5),
                             s.status, s.error])
    report = {
        "finished_at": stamp,
        "profile": {"users": len(DEMO_SITES) + 1, "actions_per_user_per_s": 1, "warmup_s": WARMUP_S,
                    "measure_s": MEASURE_S, "member_mix": dict(MEMBER_MIX), "via": "nginx (WEB_BASE_URL)"},
        "data": data,
        "client": {"python": platform.python_version(), "httpx": httpx.__version__,
                   "machine": platform.machine(), "cpus_visible": os.cpu_count()},
        "summary": summary,
        "raw_samples_file": raw.name,
    }
    path = RESULTS_DIR / f"read-endpoints-{stamp}.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def test_read_endpoints_under_load(migrated_engine):
    base_url = os.environ.get("WEB_BASE_URL")
    if not base_url:
        pytest.skip("WEB_BASE_URL er ikke sat (kør i Docker-testprofilen)")
    from sqlalchemy import func, select, text

    from app.data.database import get_session_factory
    from app.data.models import Account, Inquiry, MailMessage, Ticket
    from app.demo.seed import reset
    from seed_load import seed_load  # samme mappe (pytest lægger testmappen på sys.path)

    with get_session_factory()() as db:
        reset(db)
        seed_load(db)
        data = {
            "accounts": db.scalar(select(func.count()).select_from(Account)),
            "inquiries": db.scalar(select(func.count()).select_from(Inquiry)),
            "tickets": db.scalar(select(func.count()).select_from(Ticket)),
            "mails": db.scalar(select(func.count()).select_from(MailMessage)),
            "postgres": db.scalar(text("SHOW server_version")),
        }
    assert data["accounts"] == 51 and data["inquiries"] == 3000 and data["tickets"] <= 9000

    rec = asyncio.run(run_load(base_url, os.environ["DEMO_ACCOUNT_PASSWORD"]))
    summary = summarize(rec)
    path = write_results(rec, summary, data)
    print(f"\nData: {data}\nResultat: {path}")
    for endpoint, s in summary.items():
        print(f"{endpoint:14} n={s['samples']:6} fejl={s['errors']:3} p50={s['p50_s']:.3f}s "
              f"p95={s['p95_s']:.3f}s p99={s['p99_s']:.3f}s max={s['max_s']:.3f}s")

    for endpoint in TARGETS:
        assert endpoint in summary, f"ingen målinger for {endpoint}"
        assert summary[endpoint]["errors"] == 0, f"{endpoint}: {summary[endpoint]['errors']} fejlede kald"
        assert summary[endpoint]["p95_s"] <= P95_LIMIT_S, f"{endpoint}: p95 {summary[endpoint]['p95_s']} s > 2 s"

# Kør projektet lokalt

**Status:** Fase 1–6 er implementeret: kundeformular → tickets → formularmails (US1), medlemmets
ticketoversigt, maildialog og kalender med fiktiv demokilde (US2), booking, lukning og aflysning (US3) samt
hovedkontorets overblik over forespørgsler og udfald (US4) og dashboard med CSV-eksport til Tableau (US5).
Se [analysis/README.md](../analysis/README.md) for Tableau.
Alle data er fiktive.

## Forudsætninger

Docker Desktop (Compose v2), Git og en browser. Til maildemo eventuelt Thunderbird.

## Start

```bash
cp .env.example .env            # kun fiktive værdier – skift SESSION_SECRET
docker compose up -d --build    # db, mail, migrate (kører én gang), api, mailworker, web
docker compose run --rm api python -m app.demo seed --profile walkthrough
docker compose ps
```

Migrationen (`alembic upgrade head`) kører automatisk som tjenesten `migrate`, før API og mailworker starter.
Seed er eksplicit, idempotent og overskriver ikke eksisterende sager.

Flere data til dashboard og Tableau (fiktiv belastningsfixture, ca. 3.000 sager over 12 måneder, ca. 20 sekunder):

```bash
docker compose run --rm api python -m app.demo seed --profile load
```

Mailene i fixturen gemmes som allerede sendt/modtaget historik, så mailworkeren sender ingen testmails. Vil du tilbage
til en tom demo, nulstiller `python -m app.demo reset --confirm-fictional-data` **alle** data. Se
[validation/load-fixture.md](validation/load-fixture.md).

| Adresse | Indhold |
|---|---|
| http://localhost:8080/ | Login for medlemssteder og hovedkontor |
| http://localhost:8080/form.html | Kundeformular (uden login) |
| http://localhost:8080/docs | Swagger UI |
| http://localhost:8080/openapi.json | OpenAPI fra den kørende backend |

## Demo-login

Adgangskode `1234` (sættes med `DEMO_ACCOUNT_PASSWORD`). Login-ID'erne er ikke rigtige mailkonti.

- Medlemssteder: `esbjerg@danhostel.dk`, `københavn@danhostel.dk`, … (50 steder, se `backend/app/demo/sites.py`)
- Hovedkontor: `hovedkontor@danhostel.dk`

## Testpostkasser (GreenMail)

Kun lokalt på `127.0.0.1`: SMTP port 3025, IMAP port 3143, ingen kryptering (kun lokal test).
Brugernavn = hele mailadressen, adgangskode = `MAILBOX_PASSWORD` fra `.env` (standard `demo-mail`).

- Testkunder: `kunde01@example.org`, `kunde02@example.org`, `kunde03@example.org`
- Medlemssteder: fx `esbjerg@example.org`, `koebenhavn@example.org` (se `infra/greenmail/mailboxes.txt`)

Når en forespørgsel sendes til fx Esbjerg, kan formularmailen ses i `esbjerg@example.org`.
GreenMail gemmer ikke mails ved genstart; systemets egen mailhistorik ligger i PostgreSQL.

## Tests

```bash
cp .env.test.example .env.test
docker compose -p danhostel-test --env-file .env.test --profile test build
docker compose -p danhostel-test --env-file .env.test --profile test up -d --wait db mail api web
docker compose -p danhostel-test --env-file .env.test --profile test run --rm test pytest tests -q
docker compose -p danhostel-test --env-file .env.test --profile test down -v   # ryd op
```

Testprofilen har eget projektnavn, egen database og egne porte. Mailworkeren startes ikke i testprofilen;
testene kalder workerens afsendelsesfunktion direkte, så resultaterne er deterministiske.

Belastningsprøven (T060/T061, KR-004) springes over i den almindelige kørsel. Den nulstiller testdatabasen,
indlæser 3.000 fiktive sager og kører 51 samtidige brugere i 2 minutters opvarmning + 10 minutters måling
(ca. 13 minutter). Rå målinger og opsummering skrives til `test-results/performance/`:

```bash
mkdir -p test-results/performance
docker compose -p danhostel-test --env-file .env.test --profile test run --rm \
  -v "$PWD/test-results:/app/test-results" test pytest tests/performance --run-performance -s -q
```

Resultater: [validation/performance.md](validation/performance.md).

Unit-tests kan også køres uden Docker: `cd backend && uv venv --python 3.12 .venv && uv pip install -r requirements-test.lock && .venv/bin/pytest ../tests/unit`.

## Nulstil demodata

```bash
docker compose run --rm api python -m app.demo reset --confirm-fictional-data   # kun når DEMO_MODE=true
```

Stop uden at slette data: `docker compose down`. Slet også databasen: `docker compose down -v`.

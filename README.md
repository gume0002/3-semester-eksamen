# Danhostel – gruppeforespørgsler

Eksamensprojekt (IT-arkitektur, 3. semester). Et internt ticket management-system, hvor en kunde udfylder
én formular, vælger 1–3 Danhostels, og hvert valgt sted automatisk får sin egen sag (ticket) og en mail.
Hovedkontoret skal ikke længere afklare og videresende forespørgsler manuelt.

> **Demo med fiktive data.** Login, mail og kalender er simuleret lokalt. Der er ingen forbindelse til
> Danhostels rigtige systemer, mailkonti eller bookingsystemer. Se [Simuleret og begrænset](#simuleret-og-begrænset).

## Status

| Del | Status |
|---|---|
| Kundeformular → forespørgsel → én ticket pr. valgt sted → formularmail (US1) | ✅ Implementeret og testet |
| Login, sessioner og rollekontrol i backend | ✅ Implementeret og testet |
| Medlemmets ticketoversigt, maildialog og kalender (US2) | ⏳ Ikke implementeret |
| Booking, lukning og aflysning (US3) | ⏳ Ikke implementeret |
| Hovedkontorets overblik (US4) | ⏳ Ikke implementeret |
| Dashboard, konvertering og CSV til Tableau (US5) | ⏳ Ikke implementeret |
| Sletning/anonymisering efter opbevaringsperiode | ⛔ Afventer Danhostels godkendte periode |

Den fulde opgaveliste og status findes i [tasks.md](specs/001-danhostel-gruppeforespoergsler/tasks.md).

## Installation og opstart

### 1. Forudsætninger

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (med Docker Compose v2), og at det **kører**
- Git
- En browser. Til maildemoen eventuelt Thunderbird.

### 2. Hent projektet og lav en miljøfil

```bash
git clone https://github.com/gume0002/3-semester-eksamen.git
cd 3-semester-eksamen
cp .env.example .env
```

`.env` indeholder kun lokale, fiktive værdier og versionsstyres ikke. Skift `SESSION_SECRET` til en lang,
tilfældig værdi, fx med `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.

### 3. Byg og start

```bash
docker compose up -d --build --wait
docker compose run --rm api python -m app.demo seed
```

Første build tager et par minutter. `--wait` venter, til alle tjenester er sunde. Databasen migreres automatisk.
`seed` indlæser 50 fiktive vandrerhjem og deres konti. Den kan køres igen uden at overskrive noget.

### 4. Prøv systemet

| Adresse | Hvad |
|---|---|
| http://localhost:8080/form.html | Kundeformularen (uden login) |
| http://localhost:8080/ | Login for medlemssteder og hovedkontor |
| http://localhost:8080/docs | Swagger UI: API-dokumentation, som kan afprøves |

**Demo-login** (adgangskode `1234`):

- Medlemssted: `esbjerg@danhostel.dk` (eller `københavn@danhostel.dk`, `odense@danhostel.dk`, …)
- Hovedkontor: `hovedkontor@danhostel.dk`

**Se mailene:** send en forespørgsel til fx Esbjerg. Opret derefter en IMAP-konto i Thunderbird med
server `127.0.0.1`, port `3143`, ingen kryptering, brugernavn `esbjerg@example.org` og adgangskode
`demo-mail`. Alle testpostkasser står i [infra/greenmail/mailboxes.txt](infra/greenmail/mailboxes.txt).

### 5. Stop og nulstil

```bash
docker compose down        # stop – data bevares
docker compose up -d       # start igen
docker compose down -v     # stop og slet ALLE data
docker compose run --rm api python -m app.demo reset --confirm-fictional-data   # nulstil demodata
```

### Fejlfinding

| Problem | Løsning |
|---|---|
| `Cannot connect to the Docker daemon` | Start Docker Desktop og vent, til det kører |
| `port is already allocated` | Skift `WEB_PORT` (og evt. `MAIL_*_HOST_PORT`) i `.env`, og ret `ALLOWED_ORIGINS` til samme port |
| Login giver 403 | Åbn siden på en adresse fra `ALLOWED_ORIGINS` (fx `http://localhost:8080`) |
| Ingen steder i formularen | Kør `seed`-kommandoen fra trin 3 |
| Se logs | `docker compose logs api mailworker` |

## Tests

```bash
cp .env.test.example .env.test
docker compose -p danhostel-test --env-file .env.test --profile test build
docker compose -p danhostel-test --env-file .env.test --profile test up -d --wait db mail api web
docker compose -p danhostel-test --env-file .env.test --profile test run --rm test pytest tests -q
docker compose -p danhostel-test --env-file .env.test --profile test down -v
```

Testprofilen har egen database, egne postkasser og egne porte, så demodata ikke påvirkes.
Testene omfatter unit-tests, integrationstests mod rigtig PostgreSQL og GreenMail samt browsertests (Playwright).
Seneste resultater står i [docs/validation/](docs/validation/).

## Arkitektur

```
Browser ──► Nginx (frontend + proxy) ──► FastAPI (api → services → data) ──► PostgreSQL
                                              ▲
                     Mailworker (samme kode) ─┴──► GreenMail (SMTP/IMAP) ◄── testkundens mailprogram
```

| Mappe | Indhold |
|---|---|
| `backend/app/api/` | HTTP-endpoints, validering af input, adgangskontrol (rolle, CSRF, origin) |
| `backend/app/services/` | Forretningsregler og transaktioner (forespørgsler, login, mail) |
| `backend/app/data/` | Databasemodeller og dataadgang (SQLAlchemy) |
| `backend/app/integrations/` | SMTP-protokol |
| `backend/app/mailworker.py` | Baggrundsproces, der sender mails uafhængigt af browseren |
| `backend/migrations/` | Databaseændringer (Alembic) |
| `frontend/` | HTML, CSS og JavaScript uden framework |
| `infra/` | Nginx- og GreenMail-opsætning |
| `tests/` | Automatiske tests |
| `specs/` | Spec Kit: specifikation, plan, opgaver og kontrakter |

Begrundelser for valgene står i [research.md](specs/001-danhostel-gruppeforespoergsler/research.md) og
[plan.md](specs/001-danhostel-gruppeforespoergsler/plan.md).

## Simuleret og begrænset

- **Mail:** GreenMail er en lokal testmailserver. Mails sendes ikke ud på internettet. GreenMail kræver ikke
  login til SMTP (IMAP-login håndhæves). GreenMails postkasser tømmes ved genstart, mens systemets egen
  mailhistorik ligger i PostgreSQL.
- **Login:** faste demokonti med fælles adgangskode `1234`. Det er en loginmockup, ikke produktionssikker
  autentificering. Ingen HTTPS lokalt.
- **Kalender og kapacitet** (kommer i US2): kun en tydeligt markeret, fiktiv demokilde. Ingen rigtig
  integration til medlemmernes bookingsystemer.
- **Swagger UI** henter sine scripts fra en CDN og kræver derfor internet. Formular og login gør ikke.
- **Historiske data** (`danhostelbookingdata/`) bruges kun til analyse og indlæses aldrig i systemet.

## Data og fortrolighed

Kun fiktive kunder, mails og bookinger bruges i udvikling, test og demo. `.env`-filer, backups og logs
versionsstyres ikke. Logs indeholder kun ID'er og fejlkoder, aldrig mailtekst, adresser eller adgangskoder.

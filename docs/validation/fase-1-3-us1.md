# Valideringsbevis: Fase 1–3 (Setup, Foundational, US1)

**Dato:** 2026-12-08 · **Branch:** `us1-kundeformular-og-fordeling` · **Data:** kun fiktive

## Miljø

macOS (arm64, 12 CPU, 8 GB til Docker), Docker 29.7.2, Compose v5.4.0.
Images: `postgres:17.12-alpine`, `nginx:1.30.8-alpine`, `greenmail/standalone:2.1.17`, `python:3.12-slim`.
Python-pakker er fastlåst i `backend/requirements.lock` og `backend/requirements-test.lock`.

## Automatiske tests

Kørt i den isolerede testprofil fra en tom database (`down -v` og derefter `up --wait`):

```
94 passed in 5.16s
```

| Testfil | Antal | Dækker |
|---|---:|---|
| `tests/unit/test_auth.py` | 4 | Unicode-login, Argon2, CSRF-token pr. session |
| `tests/unit/test_safe_logging.py` | 8 | Følsomme felter kan ikke logges |
| `tests/unit/test_demo_sites.py` | 2 | 50 steder, GreenMail-postkasser matcher |
| `tests/unit/test_inquiry_validation.py` | 30 | Gruppetyper, antal, overnatning, alternative datoer, 1–3 steder, skemaafvisning |
| `tests/integration/test_authorization.py` | 14 | Ugyldigt login, cookieattributter, logout, udløb, CSRF/origin, forkert rolle (403), ingen logning af password/login |
| `tests/integration/test_public_inquiries.py` | 28 | Én ticket pr. sted for 4 typer × 1/2/3 steder, ingen delvise poster, idempotens, samme afsender, inaktive steder |
| `tests/integration/test_inquiry_distribution.py` | 5 | Rigtig SMTP/IMAP mod GreenMail, fejlisolering, `unknown` uden retry, genstart efter nedbrud |
| `tests/browser/test_customer_form.py` | 3 | Formular i Chromium: indsendelse, maks. 3 steder, fejl uden medlemsvalg |

## Manuel kontrol (gennem Nginx på http://localhost:8080)

| Kontrol | Forventet | Faktisk |
|---|---|---|
| `/`, `/form.html`, `/docs`, `/openapi.json`, `/api/health/ready` | 200 | 200 |
| `GET /api/public/member-sites` | 50 steder med kun `id`, `name` | OK |
| Indsend til Esbjerg, København, Skagen | 201, `ticket_count=3` | OK, tickets DH-000001…003 |
| Mailworker sender formularmails | 3 × `status=sent` i log, uden mailindhold | OK |
| IMAP fra værten (som Thunderbird) | 1 mail i hver valgt postkasse, 0 i Odense | OK |
| Login `esbjerg@danhostel.dk` / session | Rolle `member` og Esbjergs ID | OK |
| 25 hurtige login-forsøg | 429 efter burst | 10 × 401, derefter 429 |
| Seed igen | Ingen nye rækker | `sites_created=0 accounts_created=0` |
| `docker compose stop mailworker` | Kontrolleret stop | `mailworker_stopped` i log |

Runtime-OpenAPI er sammenlignet med `contracts/openapi.json` for de seks implementerede operationer:
felterne matcher, og ukendte felter afvises. `403` er tilføjet til `createInquiry` i kontrakten, fordi
formularen kræver tilladt Origin (fælles regel i kontrakten).

## Afvigelser, antagelser og begrænsninger

1. **Mailtabeller oprettet allerede i US1.** `MailMessage` og `SendAttempt` (planlagt i T026) var nødvendige
   for T022 (formularmail gemt sammen med ticketen). `MailboxReceipt` (IMAP) kommer i US2.
2. **Mailtype for kundesvar.** Datamodellen nævner ingen type for indgående svar; `customer_reply` er tilføjet.
3. **Én migration.** `0001` dækker både fundament og US1. Senere faser tilføjer nye migrationer.
4. **GreenMail kræver ikke SMTP-login.** IMAP-login håndhæves (forkert adgangskode afvises), og systemet logger ind
   på SMTP, men testserveren accepterer også mails uden login. Det er en begrænsning ved testserveren, ikke ved en
   rigtig mailtjeneste.
5. **Swagger UI henter sine scripts fra CDN** (FastAPI-standard). Det gælder kun `/docs`; frontend og formular
   bruger ingen CDN.
6. **Nginx' 429-svar** følger fejlformatet, men har et nul-`request_id`, fordi det afvises før backend.
7. **Mailworkeren kører ikke i testprofilen**; testene kalder dens afsendelsesfunktion direkte.
8. **`crypto.randomUUID`** findes kun i sikre kontekster, så formularen danner idempotensnøglen med
   `crypto.getRandomValues`.

## Åbne punkter

- **T008, delvist:** testen for adgang til et andet medlemssteds ressource (404) kræver ticket-endpoints og
  tilføjes med T027 i US2.
- **CHK011** er stadig umarkeret. Gruppen valgte at fortsætte, og godkendelsen dokumenteres i PR'en.
- **G-HQ-DASHBOARD:** gruppen har besluttet, at konvertering først vises i US5's dashboard.
- **G-RETENTION** er uændret og blokerer T058–T059.

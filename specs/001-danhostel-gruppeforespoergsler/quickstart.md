# Planlagt køre- og valideringsvejledning

**Status 2026-12-09:** Acceptvejledning for implementeringen. Fase 1–7 (Setup, Foundational, US1–US5) er implementeret; den faktiske kørevejledning findes i [docs/quickstart.md](../../docs/quickstart.md) og testbeviset i [docs/validation/fase-1-3-us1.md](../../docs/validation/fase-1-3-us1.md) [docs/validation/member-mail-calendar.md](../../docs/validation/member-mail-calendar.md) [docs/validation/booking-flow.md](../../docs/validation/booking-flow.md) [docs/validation/role-access.md](../../docs/validation/role-access.md) og [docs/validation/analytics.md](../../docs/validation/analytics.md). Tableau-kontrollen (T055) og trinene for fase 8 (drift, belastning, opbevaring) nedenfor er stadig mål, ikke afviklede resultater.

## Forudsætninger og opsætning

Docker med Compose v2, Git og en browser. Til maildemonstration bruges et mailprogram, fx Thunderbird. Første build kræver adgang til de fastlåste afhængigheder; almindelig demo skal kunne køre uden CDN eller virkelige Danhostel-konti. Tableau Desktop/Public bruges separat til CSV-analyse.

Fra repositoryroden er det planlagte opstartsforløb:

```bash
cp .env.example .env
docker compose build
docker compose up -d db mail
docker compose run --rm api alembic upgrade head
docker compose run --rm api python -m app.demo seed --profile walkthrough
docker compose up -d web api mailworker
docker compose ps
```

`.env.example` skal dokumentere webport 8080, loopback-bindings, DB-credentials, intern SMTP/IMAP, testpostkasser, demo-mode, sessions-/CSRF-hemmelighed, teknisk kalendergyldighed og størrelses-/timeoutgrænser. Ingen rigtige credentials. API/worker starter først efter migration. Der seedes ikke automatisk ved almindelig genstart.

Forventede adresser: `http://localhost:8080/` (login), `/form.html` (kundeformular), `/docs` (Swagger UI) og `/openapi.json` (FastAPIs runtimekontrakt). Nginx skal proxy disse dokumentationsstier sammen med `/api/`. Runtimekontrakten afstemmes med [den planlagte OpenAPI-kontrakt](contracts/openapi.json).

Login: eksempelvis `esbjerg@danhostel.dk` / `1234` og `københavn@danhostel.dk` / `1234`. Seeder dokumenterer alle 50 medlemskonti samt HQ-demologin `hovedkontor@danhostel.dk` / `1234`. Disse login-ID'er er ikke virkelige mailkonti.

GreenMail-klientopsætning dokumenteres med de faktiske hostporte i `.env`: foreslået SMTP 3025 og IMAP 3143, begge loopback. Testkunde `kunde01@example.org` og medlemspostkasser såsom `esbjerg@example.org` oprettes eksplicit. Auth er aktiveret. Mailklienten forbinder til localhost, ikke Danhostels servere. Eventuel ukrypteret testtransport gælder kun dette lokale miljø.

## Gennemfør det centrale brugerforløb

1. Åbn formularen uden login. Indsend en fiktiv overnatningsforespørgsel til tre forskellige steder. Kontrollér én parent, tre tickets og faktisk formularmail i hver medlemsindbakke. Ugyldige eller fire steder afvises uden delvis oprettelse. Prøv alle fire gruppetyper.
2. Log ind som Esbjerg. Åbn egen ticket og kalender: ønskede/alternative datoer vises uden forbindelse, kapacitet er ukendt. Vælg »Forbind demokalender« og se klart mærkede fiktive begivenheder og vejledende kapacitet. Afbryd eller fremprovokér manglende/udløbet kilde: kalenderen består, indikationen bliver ukendt. Der er intet rigtigt PMS-kald.
3. Gem og send et tilbud fra ticketen. Åbn testkundens mailprogram og svar på den modtagne mail. Svaret skal vises på korrekt ticket inden ti sekunder fra ankomst i testpostkassen. Log ind som andet valgt sted og som HQ: tilbud/mailindhold fra Esbjerg må ikke kunne hentes, heller ikke ved direkte API-kald.
4. Send to nye forespørgsler fra samme kundeadresse og besvar hvert tilbud. Svarene skal havne i hver sin korrekte sag. Direkte ny mail uden sikker reference starter ingen ticket. Gentaget teknisk indsendelse med samme idempotensnøgle må ikke give ekstra tickets.
5. Fremprovokér kendt SMTP-fejl. Teksten bevares, status er fejl, og »Prøv at sende igen« kan bruges efter genopretning. Test separat uafklaret timeout: hverken falsk leveringsstatus eller automatisk gensendelse. SMTP-accept omtales som »sendt til mailserver«, ikke læst af kunden.
6. Forklar, at bookingen først registreres i medlemmets officielle bookingsystem. Markér derefter ticketen booket med aftalte datoer. Kontrollér én bekræftelse, egen kalenderbooking og automatisk lukning af de to andre tickets. Simulér bekræftelsesmailfejl: bookingen består, mailen kan genforsøges manuelt ved kendt fejl.
7. Ret officielle datoer og aflys efterfølgende i demoen. Medlemskalender og HQ-status følger ændringerne; søstertickets genåbnes ikke, og inquiry forbliver historisk konverteret. Hovedkontoret har dashboard uden kalender. Prøv også en forespørgsel, hvor alle tickets afsluttes uden booking.
8. Åbn HQ-dashboard. Kontrollér 30-sekundershentning og synlig sidste korrekte opdatering/fejl. Eksportér CSV til Tableau; den indeholder ingen mail-/kontaktfelter. Tableau kræver nyt udtræk og refresh for nye data. Følg [analysekontrakten](contracts/analytics.md) for tællere og historisk kildekritik.

Gem relevant evidens med versions-/commitreference, rolle, fiktive fixture-ID'er, forventet/faktisk resultat og tidspunkt. Ændrede flows gennemgås manuelt og de tre øvrige gruppemedlemmer reviewer før merge; forfatterens tilslutning fremgår særskilt.

## Automatiske prøver og belastning

Den kommende testprofil skal have egne DB-/maildata og egne hostporte gennem `.env.test.example`. Compose-projektnavnet adskiller netværk/volumes; miljøfilen adskiller porte fra walkthrough-miljøet. Planlagte kommandoer:

```bash
cp .env.test.example .env.test
docker compose -p danhostel-test --env-file .env.test --profile test up -d --build
docker compose -p danhostel-test --env-file .env.test --profile test run --rm test pytest tests/unit tests/integration tests/browser
docker compose -p danhostel-test --env-file .env.test --profile test run --rm test pytest tests/performance --run-performance
```

Testprofilen omfatter en værktøjscontainer `test` med versionslåste testpakker og Playwright-browser. Den må kun bruge testprojektets services, ikke walkthrough-data. GitHub Actions genbruger de relevante kommandoer ved PR; belastningsprøven køres separat ved dokumenteret milepæl. CI-workflow og testkode skrives først i Implement.

For belastningsprøven seedes 50 medlemssteder, én HQ-konto, 3.000 fiktive inquiries og op til 9.000 tickets med mailhistorik og realistisk dataspredning som reproducerbart grundlag (KR-004, plan.md). 51 samtidige brugere, to minutters opvarmning og ti minutters måling følger profil i planen. Inkludér normale historikpolls i belastningen. Rapportér separat p95 for ticketliste, ticketdetalje og dashboard; målet er ≤ 2 sekunder med ingen skjulte funktionsfejl. Hardware, image-/pakkeversioner, datamængder, stikprøveantal og fejlrate skal fremgå. Første beståede måling (lokal maskine) er dokumenteret i `docs/validation/performance.md`.

Analysefixture med seks inquiries skal give 2/4 = 50 % og demand 6 i både API og CSV, inklusive en senere aflysning. Den ukendte fiktive sag er ikke et historisk kundedatasæt.

## Persistens, backup og gendannelse

1. Notér fiktive ticket-ID'er, mailantal, bookingudfald og konvertering. Stop/start og genopret API-/DB-container uden at slette volume. Samme data og adgang skal bestå.
2. Tag custom-format backup med `pg_dump -Fc` fra DB til en lokal fil uden for Git. Opret en tom isoleret restoredatabase, gendan med `pg_restore`, og kontrollér samme sager, mailtekster, bookingstatusser og tællere. Runbook i Implement skal give de konkrete kommandoer, roller/privilegier og dokumenteret restore-resultat; en fil der blot kan listes tæller ikke som restorebevis.
3. Nulstil GreenMail separat og kontroller, at permanent tickethistorik stadig findes i PostgreSQL, og nye IMAP-identiteter ikke giver forkert kobling/dubletter.
4. Den planlagte eksplicitte nulstilling er `docker compose run --rm api python -m app.demo reset --confirm-fictional-data`. Den skal være begrænset til demo-mode og genindlæse fiktive data; almindelig opstart må ikke udføre den.

Opbevarings-/anonymiseringstesten kan først afsluttes mod et rigtigt krav, når Danhostels periode er godkendt. Tidsgrænsetests kan bruge en tydelig fiktiv testværdi; den må ikke dokumenteres som Danhostels politik. Se G-RETENTION i [planen](plan.md).

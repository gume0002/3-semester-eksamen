# Beslutningsgrundlag for Danhostel

**Dato:** 2026-12-08 · **Branch:** `plan` · **Grundlag:** [spec](spec.md), [Constitution v1.0.0](../../.specify/memory/constitution.md) og brugerens Plan-afklaringer i projektchatten.

Dette dokument fastholder de godkendte valg og deres faglige begrundelse. Det er design, ikke dokumentation for en færdig eller afprøvet implementering. Biblioteksdokumentation er undersøgt; ingen containerbygning eller integrationstest er udført i Plan-fasen.

## R1. Modulopdelt monolit i tre lag

**Decision:** HTML/CSS/JavaScript → REST/FastAPI → forretningsservices → SQLAlchemy/PostgreSQL. API og mailworker anvender samme Pythonpakke, modeller og regler, men kører i hver sin proces. Nginx er fælles indgang.

**Rationale:** Constitution II fastlægger arkitekturen. Med 50 medlemssteder og 2.000–3.000 årlige forespørgsler er der ikke begrundet behov for uafhængige domæneservices. To køremåder giver automatisk mailhentning uden at gøre browseren ansvarlig. Moduler gør ansvar og samarbejde på branches tydeligt.

**Alternatives considered:** Microservices kræver flere grænseflader, deploymentforløb og distribuerede fejlsituationer. En mailpoller bundet til en åben browser stopper med browseren. Begge fravalgt. FastAPI understøtter [egne Dockerimages](https://fastapi.tiangolo.com/deployment/docker/); Compose kan vente på [sunde afhængigheder](https://docs.docker.com/compose/how-tos/startup-order/).

**Spor:** Constitution II, Backend, Lokal kørsel; FR-006/011/012; KR-003. Godkendt i chatten, herunder separat mailhenter med fælles kodebase.

## R2. PostgreSQL, SQLAlchemy og Alembic

**Decision:** PostgreSQL 17 med understøttet patchversion, SQLAlchemy 2.0, Psycopg 3 og Alembic 1.x. Synkron dataadgang; almindelige synkrone FastAPI-routes til blokerende DB-/SMTP-operationer. Ingen blanding af asynkrone og synkrone databasesessioner.

**Rationale:** Forespørgsler, tickets, medlemssteder og bookinger er relationelle. Unikke nøgler, fremmednøgler og transaktioner understøtter integritet. Alembic gør databasestrukturen versionsstyret for fire bidragydere. Booking og lukning af søstertickets skal ske samlet. SQLAlchemy dokumenterer [Psycopg 3-driveren](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#module-sqlalchemy.dialects.postgresql.psycopg). PostgreSQL beskriver [transaktioner](https://www.postgresql.org/docs/current/tutorial-transactions.html) og [rækkelåse](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

**Alternatives considered:** SQLite er let lokalt, men giver en anden samtidigheds- og databaseopsætning end den valgte flerbrugerleverance. MySQL er også muligt, men tilfører ingen projektspecifik fordel. SQLModel forener flere modelansvar; SQLAlchemy med separate API-skemaer gør adgangsgrænser mere eksplicitte. Asynkron ORM tilfører kompleksitet uden dokumenteret behov her.

**Spor:** FR-006/007/013–016; Constitution II. Database og ORM/migreringer godkendt i chatten; driver og synkron udførelse er teknisk konkretisering.

## R3. Enkel frontend og FullCalendar Standard

**Decision:** HTML, CSS og almindelig JavaScript med ES-moduler. FullCalendar Standard 7.1.5 til medlemskalenderen; bibliotek og licens medleveres lokalt. Ingen Premium-plugins, frontendframework eller obligatorisk CDN under demonstration.

**Rationale:** Få centrale skærme kan kobles direkte til REST-API'et uden ekstra state management eller frameworkopsætning. ES-moduler opdeler koden efter ansvar. FullCalendar håndterer månedsvisning og datointervaller; biblioteket beregner ikke medlemsstedets reelle gruppekapacitet. Se [JavaScript-moduler](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules), [FullCalendar uden framework](https://fullcalendar.io/docs/vanilla-js), [JSON-feed](https://fullcalendar.io/docs/events-json-feed) og [Standard-licens](https://fullcalendar.io/license).

**Alternatives considered:** React/Vue kan hjælpe store interaktive brugerflader, men gruppen valgte den enklere opsætning. Håndskrevet kalender giver unødvendigt arbejde med datoer og visning. En rigtig iCalendar/API-integration kræver en tilgængelig kilde og afklaret betydning af dens data; det blev fravalgt til fordel for en tydelig simulation.

**Spor:** FR-001/008/009/017–020; godkendte frontend- og kalenderbeslutninger i chatten.

## R4. Mail med GreenMail og sikker ticketkobling

**Decision:** GreenMail 2.1.17 i Compose med eksplicit konfigurerede testpostkasser og autentificering. Python bruger SMTP/IMAP. Kun formularen opretter nye sager. Ét originalt formularsnapshot og én konkret RFC-mail pr. valgt medlem gemmes sammen med tickets; mailworker foretager første afsendelse af afventende systemmails og henter svar.

**Rationale:** Testkunden kan bruge et almindeligt mailprogram, mens tests er lokale og gentagelige. GreenMail er en [mailtestserver med SMTP/IMAP og Docker](https://greenmail-mail-test.github.io/greenmail/), ikke internetlevering. Medlemslogin såsom `københavn@danhostel.dk` er et login-ID; testpostkasser kan have ASCII-adresser under `example.org` uden forbindelse til Danhostels virkelige mail.

Svar kobles med modtagerpostkasse, forventet kundeafsender og kendte `In-Reply-To`/`References` til ticketens udgående mails. Afsender alene er utilstrækkelig, fordi samme kunde kan have flere sager. Modstrid eller usikkerhed giver ingen automatisk tilknytning. IMAP-behandling registreres med postkasse, UIDVALIDITY og UID; kendt Message-ID og indholdshash håndterer genindlæsning efter reset. Se [RFC 5322 om mailreferencer](https://www.rfc-editor.org/rfc/rfc5322.html#section-3.6.4) og [RFC 9051 om IMAP-identiteter](https://www.rfc-editor.org/rfc/rfc9051.html#section-2.3.1.1).

**Alternatives considered:** Ekstern mailtjeneste giver konto-, netværks- og legitimationsafhængigheder. Ren mailsimulation beviser ikke afsendelse/modtagelse fra mailprogram. Generelle mails som nye tickets blev udtrykkeligt trukket tilbage af brugeren. Ingen automatisk sammenlægning af sager eller manuel visiteringsfunktion tilføjes.

**Spor:** FR-006/007/010–012; KR-002/005; Constitution VI. GreenMail og mailworker godkendt i chatten. Detaljer: [mailkontrakt](contracts/mail.md).

## R5. Hold mailstatus og bookingstatus adskilt

**Decision:** Gem tekst før afsendelse. Kendt afvisning giver `failed` og manuelt genforsøg. Mulig overdragelse efterfulgt af timeout eller procesnedbrud giver `unknown`. Ingen automatisk gensendelse af fejlede eller uafklarede mails. `sent` betyder SMTP-accept, ikke læsning eller accept af tilbud.

**Rationale:** En database og en mailserver deler ikke én transaktion. Bekræftet booking, lukning af søstertickets og én afventende bekræftelse gemmes atomisk; SMTP sker efter commit. En mailfejl kan derfor ikke ophæve en booking, som allerede findes i medlemmets officielle system. [RFC 5321](https://www.rfc-editor.org/rfc/rfc5321.html#section-4.2.5) beskriver SMTP-accept; tidsudløb kan give usikkert udfald og dubletrisiko.

**Alternatives considered:** Automatisk retry af tilbud kan sende dubletter. At kalde et gemt tilbud »leveret« skjuler fejl. At rulle en booking tilbage ved mailfejl giver forkert forretningsstatus. Ingen af delene anvendes. Første afsendelse af systemmails fra en gemt `pending`-post er almindelig afvikling, ikke automatisk retry.

**Spor:** FR-010–016; KR-002; godkendt fejlforløb i chatten.

## R6. Reel sessionskontrol med fiktive konti

**Decision:** 50 forudoprettede medlemskonti og én hovedkontorkonto. Backend kontrollerer et Argon2-hashet password. Et tilfældigt sessions-ID opbevares i HttpOnly-cookie; kun dets hash gemmes i PostgreSQL med konto, udløb og CSRF-token. Ingen JWT, brugeroprettelse, nulstilling af password eller eksternt login.

**Rationale:** Det demonstrerer faktisk autentificering og serverhåndhævet adskillelse med et let forståeligt login. Kendt demo-password `1234` er kun til det lokale, fiktive miljø. Samme origin, SameSite-cookie, origin-kontrol og CSRF-token beskytter tilstandsændringer. Se [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) og [Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

**Alternatives considered:** JWT giver ikke en nødvendig fordel for én browserapplikation og tilføjer tokenlivscyklus. Identitetstjeneste og personlige medarbejderkonti ligger uden for aftalt demo. Et frontend-rolleskift uden backend-login opfylder ikke Constitutionen.

**Spor:** FR-018–020; Constitution IV og Loginmockup; godkendt i chatten.

## R7. Medlemskalender med en valgfri demokilde

**Decision:** Kalenderen viser ønskede datoer og egne registrerede gruppebookinger. Knappen »Forbind demokalender« aktiverer en intern, fiktiv datakilde. Ingen rigtig synkronisering eller hovedkontorkalender. En lille adapter med én demoimplementering afgrænser datakilden; der bygges ingen generel integrationsplatform.

**Rationale:** Gruppen har ingen medlems-API'er. Fiktive begivenheder demonstrerer den tilsluttede visning. Et eksplicit, komplet demogrundlag med frie senge pr. nat kan begrunde automatisk vejledende kapacitet: nok hver nat, utilstrækkeligt ved kendt underskud, ellers ukendt. Generiske begivenheder alene kan ikke begrunde den beregning. Uden forbindelse vises kalenderen stadig, men indikationen er ukendt. Medlemmet sammenligner selv og beslutter tilbud/afslag.

Demoens tekniske snapshotgyldighed sættes til fem minutter og testes med styret ur; det er en fiktiv testværdi, ikke Danhostels godkendte gyldighedspolitik. Snapshotfejl og udløb giver ukendt. Virkelig kildegyldighed og datakontrakt er en ekstern afhængighed for en eventuel senere integration.

**Alternatives considered:** Obligatorisk manuel sengeadministration blev erstattet af brugerens kalenderafklaring. En faktisk PMS-/ICS-integration kan hverken loves eller valideres uden adgang. At udlede ledighed af en tom kalender strider mod ukendt-reglen.

**Spor:** FR-008/009/016/017; SC-002/004; Constitution VI. Senere chatpræcisering er ført ind i spec'en.

## R8. Dashboard via API og CSV til Tableau

**Decision:** Hovedkontorets dashboard bruger et backend-API og henter nye data hvert 30. sekund. En hovedkontorbeskyttet CSV-eksport bruger samme opgørelsesfunktion. Tableau læser CSV som et øjebliksbillede; et nyt udtræk og genindlæsning opdaterer analysen.

**Rationale:** Backend er fælles sted for adgangskontrol, dataminimering og tælleregler. Ingen direkte databaseadgang fra Tableau, indlejret Tableau eller Cloud-afhængighed. CSV indeholder tællere pr. modtagelsesmåned/gruppetype og ingen mailtekst, tilbud eller kontaktfelter. [Tableau understøtter tekst/CSV](https://help.tableau.com/current/pro/desktop/en-us/examples_text.htm); [refresh](https://help.tableau.com/current/pro/desktop/en-us/refresh.htm) er et særskilt skridt.

**Alternatives considered:** Direkte PostgreSQL-forbindelse er mulig, men tilføjer en databasekonto, netværksadgang og et separat sikkerhedspunkt. CSV kan kopieres og tilbagekaldes ikke ved logout; adgangen til eksporterede filer skal derfor håndteres særskilt. Ingen af løsningerne er automatisk sikker alene. Historisk analyse holdes adskilt fra operationelle demodata; ukendte historiske udfald bliver ikke opdigtede bookinger.

**Spor:** FR-019/020/022–024; KR-005; godkendt CSV-valg og opdateringsinterval i chatten. [Analysekontrakt](contracts/analytics.md).

## R9. Tests, dimensionering og drift

**Decision:** pytest til regler/API/ægte PostgreSQL og GreenMail; få Playwright Python-tests af centrale browserflows. GitHub Actions ved pull requests. Vedvarende PostgreSQL-volume, eksplicit nulstilling og dokumenteret `pg_dump`/`pg_restore`.

**Rationale:** Tests skal bevise adgangsgrænser, mailkobling og atomiske udfald frem for blot skærmbilleder. Brugeren har godkendt 3.000 forespørgsler, op til 9.000 tickets og 51 samtidige testbrugere som en konservativ prøve. p95 ≤ 2 sekunder betyder, at mindst 95 % af de målte kald opfylder målet; det er ikke dokumenteret kapacitet, før målingen er gennemført. Et volume bevarer data ved containerudskiftning, men er ikke en backup. Se [pytest](https://docs.pytest.org/en/stable/getting-started.html), [Playwright Python](https://playwright.dev/python/docs/intro), [GitHub Actions Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python), [Docker-volumes](https://docs.docker.com/engine/storage/volumes/) og [PostgreSQL backup](https://www.postgresql.org/docs/current/backup-dump.html).

**Alternatives considered:** Kun manuelle prøver gentages dårligt; omfattende browsertests af alle detaljer er dyrere at vedligeholde. SQLite-only tests beviser ikke valgte PostgreSQL-låse og constraints. Offentlig hosting er ikke påkrævet og er ikke del af denne leverance.

**Spor:** KR-001–005; SC-001–009; Constitution III, V og Udviklingsworkflow.

## Versionspolitik og resterende eksterne gates

- Python 3.12, PostgreSQL 17, SQLAlchemy 2.0, Psycopg 3, Alembic 1.x og Pydantic 2 er målserier. FastAPI, Uvicorn, pwdlib/Argon2 og testpakker vælges i kompatible, vedligeholdte udgaver og fastlåses med præcise versioner i Implement. PostgreSQL-serier har en [offentlig supportpolitik](https://www.postgresql.org/support/versioning/); FastAPI anbefaler [fastlåsning og tests ved opgradering](https://fastapi.tiangolo.com/deployment/versions/).
- Nginx 1.30 stable, GreenMail 2.1.17 og FullCalendar 7.1.5 er undersøgte mål. Ved implementering verificeres faktisk image-/pakkeadgang, processorarkitektur og kompatibilitet; containerimages fastlåses til patch/digest. Et væsentligt versionsskifte begrundes og opdaterer planen. Versionsnumre her er ikke bevis for et gennemført build.
- **G-RETENTION:** FR-024/SC-008 kræver Danhostels godkendte opbevaringsperiode før implementering. Den er endnu ikke aftalt og er en gate for den berørte funktion. Planen opfinder ikke en varighed eller en godkendelse; tests kan bruge eksplicit fiktive tidsværdier. Ingen virkelige persondata må indlæses.
- **G-REVIEW:** Alle fire skal gennemgå ændringerne før merge. Specifikationens CHK011 er fortsat umarkeret. Brugerens tilladelse til at udarbejde planen er ikke dokumentation for fire personers review.
- Virkelig kalenderintegration, produktionsmail, internetdrift og deres legitimationsoplysninger er fremtidige afhængigheder, ikke skjulte forudsætninger for den lokale demo.

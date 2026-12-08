# Implementation Plan: Danhostels gruppeforespørgsler

**Branch**: `plan` | **Date**: 2026-12-08 | **Spec**: [spec.md](spec.md)

**Input**: `/specs/001-danhostel-gruppeforespoergsler/spec.md`, inklusive Clarify og godkendte Plan-afklaringer i projektchatten. Constitution v1.0.0 er uændret. Status: teknisk design til gruppens review; ingen Tasks eller Implement er startet.

## Summary

Et internt ticket management-system fordeler en ekstern formular til 1–3 medlemssteder og samler hvert steds egen maildialog og bookingudfald. Kunden har ingen konto. Medlemmet bruger ticket og medlemskalender; hovedkontoret bruger dashboard og statusoverblik uden adgang til tilbud/mailindhold og uden kalender.

Løsningen er en modulopdelt Python/FastAPI-backend med PostgreSQL, en enkel HTML/CSS/JavaScript-frontend og REST/OpenAPI. Nginx leverer frontend og proxyer API'et. Samme backendkode kører desuden som mailworker mod en lokal GreenMail-server. FullCalendar Standard viser ønskede datoer, egne gruppebookinger og valgfri, tydeligt fiktiv kalenderkilde. CSV fra backend bruges i Tableau. Begrundelser og alternativer findes i [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12; HTML5/CSS og JavaScript ES-moduler. Versionsmål og fastlåsningspolitik i research.md.

**Primary Dependencies**: FastAPI/Pydantic 2, Uvicorn, SQLAlchemy 2.0, Psycopg 3, Alembic 1.x, pwdlib med Argon2; FullCalendar Standard 7.1.5; Nginx 1.30; GreenMail 2.1.17. Standardbibliotekets mailparser/SMTP/IMAP, ingen mailbroker.

**Storage**: PostgreSQL 17 med named volume. Relationelle applikationsdata og mailhistorik inkl. rå MIME-data. GreenMail-postkasser er testtransport, ikke applikationens permanente historik. Ingen filupload/vedhæftningsfunktion.

**Testing**: pytest, HTTPX/FastAPI-testklient, faktisk PostgreSQL og GreenMail til integration; få Playwright Python-tests; GitHub Actions ved PR. Fiktive testdata, separat testdatabase og postkasser. Manuel rollegennemgang supplerer testene.

**Target Platform**: Lokal Docker Compose på gruppens og bedømmernes computere; Linux-containere. Browser og valgfrit Thunderbird på værten. Processorarkitektur kontrolleres ved første build.

**Project Type**: Webapplikation med én backendkodebase og to procesroller: API og mailworker.

**Performance Goals**: p95 ≤ 2 sekunder særskilt for ticketliste, ticketdetalje og dashboard-API ved 51 samtidige testbrugere; svarmail synlig ≤ 10 sekunder efter ankomst i testpostkasse under normal drift; dashboardopdatering hvert 30. sekund.

**Constraints**: Kun fiktive driftsdata. Ingen virkelig PMS-integration, ingen offentlig deployment, ingen generelle mails som nye tickets, ingen automatisk booking/accept fra kapacitetsvisningen. SMTP-accept er ikke en leveringsgaranti. Danhostels opbevaringsperiode er en ekstern gate, jf. G-RETENTION.

**Scale/Scope**: 50 medlemssteder og én hovedkontorkonto; ca. 2.000–3.000 forespørgsler årligt. Test med 3.000 forespørgsler, op til 9.000 tickets og fiktiv mailhistorik. 51 samtidige brugere er en godkendt testantagelse, ikke målt faktisk samtidighed.

## Constitution Check

Forhåndskontrol: de valgte teknologier og roller passer til Constitution v1.0.0. Efterkontrol af design: nedenstående tabel. »Opfyldt i design« er ikke en påstand om implementeret eller testet funktionalitet.

| Gate | Resultat efter design | Designbevis |
|---|---|---|
| I: Fælles arbejde og branches | Opfyldt i design | Fælles funktionsmoduler; ingen personopdeling. Alt review via PR. |
| II: Tre lag, én modulopdelt backend | Opfyldt i design | UI → API/services → repositories/SQLAlchemy; mailworker genbruger samme services. |
| III: Dokumenteret kvalitet | Opfyldt i design | Testmatrix og quickstart; runtimebevis skal produceres i Implement. |
| IV: Rolle- og medlemsgrænser | Opfyldt i design | Backendafgrænsede opslag, særskilte HQ-skemaer/eksport og negative adgangstests. |
| V: Fiktiv drift, fortrolig analyse | Opfyldt i design | Fiktive seeds; historisk analyse uden for appens database; dataminimeret CSV. |
| VI: Tickets, mail og vejledende kapacitet | Opfyldt i design | Én ticket pr. valgt medlem, separate tråde, kildebaseret demoindikation og ukendt uden grundlag. |
| Python/FastAPI, REST/OpenAPI, Nginx/Compose | Opfyldt i design | Teknisk kontekst og kontrakter. |
| Booking, BPMN og Tableau | Opfyldt i design | Officielt PMS først; atomisk udfald; TO-BE og analyseleverancer beskrevet nedenfor. |
| Review og ændringsstyring | Afventer faktisk review | Alle fire tilslutter sig før merge, forfatter + tre reviewers. CHK011 er ikke selvmarkeret. |

Ingen undtagelser fra Constitutionen foreslås. Spec'ens tidligere manuelle kapacitetsmodel og hovedkontorkalender er afstemt med brugerens senere svar. **G-RETENTION** er fortsat åben: FR-024/SC-008 kræver en Danhostel-godkendt varighed før implementering af den berørte funktion. Designet kan reviewes nu; denne plan giver ikke tilladelse til at springe gaten over.

## Project Structure

### Documentation (this feature)

```text
specs/001-danhostel-gruppeforespoergsler/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/requirements.md
└── contracts/
    ├── openapi.json
    ├── mail.md
    └── analytics.md
```

Der oprettes ingen `tasks.md` i denne fase.

### Source Code (repository root)

Følgende er den planlagte struktur. Mapper og filer oprettes først i Implement.

```text
backend/
├── app/
│   ├── main.py                 # FastAPI-samling, konfiguration/livscyklus
│   ├── mailworker.py           # samme applikation, automatisk mailhentning
│   ├── api/                    # routes, request/response-skemaer, aktørkontrol
│   ├── services/               # inquiries, tickets, bookings, mail, calendar, analytics, auth
│   ├── data/                   # SQLAlchemy-modeller, sessions og konkrete repositories
│   ├── integrations/           # SMTP/IMAP og én intern demokalenderadapter
│   └── demo/                   # deterministiske fiktive data og CLI
├── migrations/                 # Alembic
├── pyproject.toml
└── requirements.lock
frontend/
├── index.html                  # login/indgang
├── form.html                   # ekstern demoformular
├── css/
├── js/                         # API-klient, auth, tickets, calendar, dashboard
└── vendor/fullcalendar/        # fastlåst Standard-bundle og licens
infra/nginx/
tests/
├── unit/
├── integration/
├── browser/
└── performance/
analysis/                       # metode, transformationer, Tableau og kildebegrænsninger
docs/                           # drift, BPMN TO-BE, valideringsbeviser og AI-beslutninger
compose.yaml
.env.example
.env.test.example
.github/workflows/ci.yml
```

**Structure Decision**: Én backendpakke og konkret dataadgang uden generiske repository-frameworks. Services ejer forretningsregler og transaktionsgrænser; routes ejer HTTP/validering, integrationsadaptere ejer protokoller. Frontend har ingen SQL eller forretningsautoritet. De eksisterende kildematerialer i `models/`, `danhostel-info/`, `danhostelbookingdata/` og `opgavebeskrivelse/` bevares.

## Arkitektur og centrale forløb

```mermaid
flowchart LR
  B[Browser: formular / medlem / hovedkontor] --> N[Nginx: statiske filer + API-proxy]
  N --> A[FastAPI: routes og services]
  A --> D[(PostgreSQL)]
  A --> G[GreenMail SMTP / IMAP]
  W[Mailworker: samme backendpakke] --> D
  W --> G
  C[Kundens testmailprogram] <--> G
  A --> K[Intern fiktiv kalenderkilde]
  A --> X[Afgrænset CSV]
  X --> T[Tableau]
```

1. **Indsendelse:** Backend validerer alle formularfelter og 1–3 forskellige aktive steder. Én transaktion gemmer formularsnapshot, forespørgsel, tickets og de konkrete formularmails til stederne. Klientens idempotensnøgle forhindrer tekniske gentagelser; en ny bevidst indsendelse får en ny nøgle og en ny forespørgsel, også fra samme kunde. API-kvittering betyder gemt sag, ikke leveret mail. Arbejdet fordeles til alle valgte steder uden manuel HQ-visitation.
2. **Tilbud og svar:** Medlemmet gemmer sin tekst på egen ticket og sender til formularens kundeadresse. SMTP-status fremgår særskilt. Worker henter mails med højst to sekunders pause mellem færdige pollrunder, begrænsede netværkstimeouts og isolerede fejl pr. postkasse. Korrekt koblede svar gemmes automatisk. Frontend henter den åbne tickethistorik hvert andet sekund uden overlappende kald; det indgår i målingen af ti-sekundersmålet. Et ukendt mailmatch bliver ikke en ny ticket.
3. **Kapacitetsvurdering:** Backend leverer kalender-JSON til FullCalendar og særskilt rådgivende vurdering for primær/alternativ periode. Ingen tilslutning giver ukendt. Demotilslutningen har eksplicit fiktive begivenheder, frie senge, datadækning og snapshotgyldighed. Krav om overnatning betyder datoer som `[ankomst, afrejse)`. Ingen automatisk reservation eller ændring af tilbud/udfald.
4. **Bekræftet booking:** Medlemmet registrerer først officielt og angiver derefter de aftalte datoer i ticketen. Services låser forespørgslen, kontrollerer tilstand, gemmer booking og første konvertering, lukker øvrige åbne tickets og opretter én afventende bekræftelse i én DB-transaktion. SMTP følger efter commit. Gentaget identisk registrering skaber ikke ny booking/mail; konkurrerende anden vinder afvises med 409. Et sendt/valgt tilbud er stadig dialog.
5. **Ændring/aflysning:** Officiel ændring først, derefter appen. Medlemskalender og HQ-status opdateres. Aflysning genåbner ingen tickets og fjerner ikke den historiske konvertering. Kalenderen er ikke en fuldstændig kopi af PMS.
6. **Overblik:** HQ ser minimale forespørgsels-/ticketstatusser, bookingudfald og fælles optællinger. Dashboard og CSV deler beregning på én række pr. forespørgsel. Nye data hentes hvert 30. sekund; fejl og sidste korrekte opdatering vises.

Ingen SMTP-netværksoperation udføres med en åben bookingtransaktion. Mailworkerens lille scanning af afventende første systemafsendelser genbruger beskedtabellen; der indføres ingen ekstern jobkø eller automatiske retries af fejlede tilbud.

## Sikkerhed og adgangsstyring

- Backend bestemmer rolle og medlemssted ud fra sessionen. Medlemsopslag afgrænses på medlems-ID i databasen; ændret URL eller skjulte input giver ikke adgang. Andre medlemmers ressource-ID'er giver 404; forkert rolle giver 403. HQ har særskilte svarmodeller uden mail-/tilbudsindhold. Samme regler gælder Swagger UI og CSV.
- Passwords hashes med Argon2. Sessions-ID'er er kryptografisk tilfældige, gemmes som hash, roteres ved login og ugyldiggøres ved logout. Teknisk demosessionsudløb: otte timers absolut levetid. Konti er faste; ingen personadministration bygges.
- HttpOnly, SameSite=Strict, Path=/ og Secure ved HTTPS. Lokal HTTP-undtagelse tillades kun i eksplicit demoopsætning på loopback. Tilstandsændringer kræver origin-kontrol og sessionsbundet CSRF-header; login kræver korrekt origin og JSON. CSRF-token kan genberegnes stabilt fra sessionscookie og serverhemmelighed, så sessionsopslag ikke ugyldiggør andre åbne faner. Ingen tværgående CORS-adgang. API-kontrakten beskriver mekanismen.
- Beskeder vises som escaped tekst. Ingen rendering af aktiv HTML eller eksterne billeder fra mails. Ingen vedhæftningsdownload; MIME parseres med størrelsesgrænse og kan markeres som ikke understøttet. Bevar tekst og fejlstatus uden at skrive indhold/passwords/sessionstokens i logs.
- Nginx begrænser login-/formularhastighed og requeststørrelse. Inputgrænser konkretiseres i API-kontrakten. SQLAlchemy-parametre erstatter sammensat SQL med brugerinput. Ingen klientstyrede mailheaders, modtagere eller statusfelter.
- PostgreSQL og interne services eksponeres ikke på værten. Kun webport og nødvendige GreenMail-klientporte bindes til `127.0.0.1`. SMTP/IMAP-auth konfigureres eksplicit; GreenMails åbne auth-standard kopieres ikke. Produktionshemmeligheder indgår aldrig i Git; `.env.example` har kun fiktive værdier.
- Fast periode for sletning/anonymisering, inklusive rå MIME, formularsnapshot og kontakter, skal godkendes af Danhostel (G-RETENTION). Derefter testes grænsetid og at irreversibelt anonymiserede tællere kan bevares uden personkobling. Der må ikke gennemføres automatisk sletning med en opdigtet produktionsfrist.

## Infrastruktur og drift

Compose har `web` (Nginx/frontend), `api`, `mailworker`, `db` og `mail` (GreenMail). API/worker genbruger samme backendimage. En engangs migrationskørsel afsluttes før API/worker; seeder er eksplicit og idempotent og må ikke overskrive eksisterende sager. DB-healthcheck og API-readiness indgår. Worker signalerer livstegn og fejl uden persondata; én aktiv worker afvikler hver postkasse, så 50 postkasser ikke håndteres sekventielt med lange timeouts. En lille begrænset pulje af I/O-arbejdere inden for samme proces kan bruges; samlet pollforsinkelse skal måles mod KR-005.

PostgreSQL-volume bevares ved stop/opstart og containerudskiftning. Reset er en særskilt bevidst demooperation. Backup er et konsistent custom-format `pg_dump`; gendannelse sker med `pg_restore` til en isoleret database, hvorefter antal sager, mailhistorik, udfald og adgang kontrolleres. Backupfiler og credentials versionsstyres ikke. GreenMail må nulstilles uafhængigt; appens historik forbliver i DB, og IMAP-identiteter genlæses sikkert.

Et senere driftsforslag skal beskrive HTTPS/reverse proxy, stærke konti eller aftalt identitetsløsning, rigtig mailtjeneste med TLS, mindst mulige DB-rettigheder, adskilte hemmeligheder, patchning, overvågning, backup/restore og godkendte opbevarings-/kalenderpolitikker. Udgangspunkt kan være én Linuxvært med Compose og vedvarende DB, men Danhostels miljø og krav skal vurderes før faktisk idriftsættelse. Der er intet cloud- eller orkestreringsbehov dokumenteret af den nuværende volumen. Den lokale demo er ikke bevis for godkendt produktionsdrift; kvalitet og risici dokumenteres til eksamen.

## Teststrategi og evidens

| Område | Automatisk prøve | Manuel dokumentation / krav |
|---|---|---|
| Formular | Fire typer, obligatoriske felter, én nat, primær/alternativ periode, antal, 1–3 unikke gyldige steder; ingen delvise poster ved fejl; idempotent transport vs ny indsendelse | Kundeformular → rigtige medlemsindbakker; FR-001–007, SC-001 |
| Adgang | Forkert password, udløb/logout, CSRF, anden medlems URL/ID, HQ-mail/kalenderadgang, beskyttet eksport og begrænsede svarfelter | Esbjerg, andet sted og HQ; FR-018–020, SC-003 |
| Mail | SMTP-afvisning, timeout/ukendt, bevaret kladde, manuelt retry, eget formularbrev, to sager fra samme afsender, referencekonflikt, IMAP-dublet/reset og worker-genstart | Tilbud og svar fra testkundens mailprogram; ti-sekundersmåling; FR-010–012, KR-002/005 |
| Booking | Samtidig registrering på to søstertickets, gentaget HTTP-kald, atomisk lukning, mailfejl uden tilbagerulning, ændring og aflysning | Officiel registrering forklaret, derefter ticket, kalender og HQ-status; FR-013–017, SC-004 |
| Kalender | Frakoblet, dækkende/nok, underskud, manglende nætter, udløbet snapshot og kildefejl; primær/alternativ; ingen automatisk handling | Tydelig demomarkering og ukendt uden grundlag; FR-008/009, SC-002 |
| Analyse | 6-sagsfixture: 2 konverterede, 2 tabte, 1 åben, 1 ukendt = 50 %; nulnævner; aflysning; flere modtagere; måned/DST; CSV = dashboard | Tableau-demand, konvertering og historisk kildekritik; FR-022–024, SC-005/007 |
| Drift og data | Migration fra tom DB, persistent genstart, seed uden overskrivning, restore-kontrol; retention først efter ekstern godkendelse | Compose-kørsel og backup/restore-evidens; KR-003, SC-008 |
| Belastning | Reproducerbar HTTPX/pytest-prøve: 51 loggede brugere, 3.000 sager/op til 9.000 tickets, mailhistorik, separat p95 pr. målendpoint | Hardware, versionslås, tidsrum, fejlrate og rå måleresultat; KR-004, SC-009 |

Belastningsprofil: 50 medlemmer læser egne lister og åbner egne tickets; HQ læser dashboard. To minutters opvarmning og ti minutters måling med én handling pr. bruger pr. sekund og realistisk dataspredning. Rapportér også fejlprocent, antal samples og svartider, så hurtige fejl ikke skjuler problemer. Afsendelse gennem ekstern transport indgår ikke i de tre læseendpointmål. Mailmålingen omfatter IMAP-polling og den åbne tickets efterfølgende hentning. Ændr kun målene ved en begrundet, godkendt kravændring.

CI bruger isolerede services og fiktive fixtures, kører backend/integration og de få kritiske browserflows ved PR. Den længere belastnings-/restoreprøve køres dokumenteret ved relevant milepæl; ikke som unødigt dyr kontrol af enhver tekstrettelse. Grænsefladekontrakt testes mod FastAPIs genererede OpenAPI. Alle fire reviewer før merge; AI kan ikke erstatte deres tilslutning.

## Proces, analyse og sporbarhed

Eksisterende procesbilleder og Danhostels svar er AS-IS-grundlag. Et særskilt BPMN TO-BE skal vise gyldigt medlemsvalg, automatisk parallel fordeling, medlemsdialog og registreret udfald. Manuelle HQ-aktiviteter med at afklare sted og videresende fjernes; medlemmets officielle bookingproces bevares. FR-021/SC-006 valideres mod modellen, ikke blot kode.

`analysis/` skal dokumentere ark/felter, periode, rensning, anonymisering og manglende udfaldskoblinger fra det historiske materiale. Filnavnet »2023« er ikke bevis for ensartet år/periode på alle ark. Tableau viser efterspørgsel over tid og konvertering pr. type, hvor udfald er kendt. Fiktive systemdata beviser beregningsregler særskilt; de blandes ikke med virkelige historiske data. Dermed understøtter BPMN emneområde 2 og datakilde/Tableau emneområde 3 uden at opfinde datakvalitet.

| Kravkilde | Designbeslutning | Artefakt |
|---|---|---|
| Constitution II, Backend, REST, lokal drift | R1/R2/R3; tre lag, FastAPI, PostgreSQL, Nginx | Denne plan; OpenAPI |
| FR-001–007 | Formularsnapshot, atomiske tickets, kilde-mail, idempotens | Data-model; mailkontrakt |
| FR-008/009/016/017, senere Plan-svar | Valgfri demokalender, ukendt-regel, intet HQ-kalenderfeed | Data-model; kalenderendpoints |
| FR-010–016, KR-002/005 | SMTP/IMAP, sikre referencer, separat mailstatus og bookingtransaktion | R4/R5; mailkontrakt |
| FR-018–020, Constitution IV | Backend-session, medlemsafgrænsning, separate HQ-skemaer | R6; OpenAPI; adgangstests |
| FR-021–024, Constitution V | BPMN TO-BE, én forespørgsel som tælleenhed, CSV og adskilt historik | R8; analysekontrakt; G-RETENTION |
| KR-001–005, SC-001–009 | Testmatrix, persistens, restore, aftalte belastningsmål | R9; quickstart |

## Tekniske risici og afhængigheder

| Risiko / afhængighed | Konsekvens | Håndtering |
|---|---|---|
| Ingen virkelige medlems-API'er | Reel ledighed kan ikke bevises | Tydelig demo, ukendt uden kilde, ingen faktisk synkroniseringspåstand |
| Mailreferencer mangler eller strider mod hinanden | Forkert match ville lække oplysninger | Intet sender-only match; isolér uafklaret mail uden ny ticket |
| SMTP-timeout eller nedbrud efter accept | Mulig dublet ved gensendelse | `unknown`, ingen blind retry; dokumentér manglende exactly-once-garanti |
| To medlemmer registrerer samtidig | To vindere og forkert konvertering | Parentlås, unikke nøgler, samtidighedstest |
| 50 postkasser giver pollforsinkelse | Ti-sekundersmålet overskrides | Begrænsede timeouts, begrænset I/O-parallelitet, mål alle aktive postkasser |
| GreenMail-reset | Gamle UID'er er ugyldige | UIDVALIDITY og dedup; permanent historik i PostgreSQL |
| G-RETENTION: ukendt godkendt opbevaringstid | Berørt funktion kan ikke afsluttes iht. spec | Indhent godkendelse før implementering; ingen virkelig PII i demo |
| Historiske data mangler udfald | Historisk konvertering kan ikke fastslås | Ukendt udfald og dokumenteret datadækning, særskilt fiktiv test |
| Versions-/arkitekturforskelle på maskiner | Compose kan fejle hos bedømmer | Fastlåste versioner, verificeret build og kørselsvejledning i Implement |
| Faste demo-passwords og HTTP | Uegnet til offentlig eksponering | Loopback, fiktive data, eksplicit driftstilpasning før internetbrug |

## Complexity Tracking

Ingen Constitution-afvigelser. API og worker er to processer af samme modulopdelte backend, ikke to selvstændige domæneservices. Ingen Redis, Celery, mikroserviceplatform, generel integrationsmotor eller egentlig bookingmotor tilføjes.

Planfasen afsluttes med disse designartefakter. Næste fase kræver særskilt instruks; G-RETENTION og gruppens review må ikke skjules som færdige beslutninger.

## Kontrol af planartefakter 2026-12-08

OpenAPI-JSON er indlæst, og 158 interne referencer, 24 entydige operationer, pathparametre samt medlems-/HQ- og CSRF-markeringer er kontrolleret. Lokale Markdown-links, kodeblokke og tekstformat er kontrolleret. Mailkontraktens uforanderlige systemmails og grænser for indgående/udgående tekst er afstemt med datamodel og API. `.specify/extensions.yml` findes ikke, så der er ingen før-/efterhooks. Der er kun ændret dokumentation for denne feature; Constitutionen er uændret, og der er ingen `tasks.md`, applikationskode eller runtime-testresultater fra denne fase.

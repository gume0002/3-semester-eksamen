# Tasks: Danhostels gruppeforespørgsler

**Grundlag**: Constitution (../../.specify/memory/constitution.md), Specification (spec.md), Plan (plan.md), Research (research.md), datamodel (data-model.md), OpenAPI-kontrakt (contracts/openapi.json), mailkontrakt (contracts/mail.md), analysekontrakt (contracts/analytics.md) og køre-/valideringsvejledning (quickstart.md).

**Prioritering**: User stories følger Specificationens rækkefølge: US1–US4 er P1; US5 er P2. Ingen krav er omprioriteret eller fjernet. Opgaverne er ordnet sekventielt til Mob Programming på én computer; derfor er ingen opgaver mærket [P].

**Omfang**: Lokal demo med fiktive driftsdata, FastAPI, PostgreSQL, HTML/CSS/JavaScript, Nginx, Docker Compose, GreenMail, medlemskalender med valgfri fiktiv kilde og Tableau via dataminimeret CSV. Ingen kundekonti, rigtigt PMS-/kalender-API, virkelige mailkonti, offentlig deployment, generel mailvisitation eller funktion uden for godkendt scope.

## Uafklarede forhold og gates

- **G-RETENTION (FR-024, SC-008)**: Danhostel har endnu ikke godkendt opbevaringsperiodens længde. Gruppen må indhente og dokumentere godkendelsen og afklare, hvordan perioden gælder for backupkopier, før automatisk sletning eller anonymisering sættes i drift. Opdatér spec.md/plan.md og den berørte driftsvejledning; der må ikke vælges en produktionsfrist eller backupregel på gruppens vegne. Andre funktioner blokeres ikke af denne gate.
- **G-REVIEW (CHK011)**: Specificationen står fortsat som udkast, og CHK011 er umarkeret. Gruppens formelle gennemgang og tilslutning skal dokumenteres efter Constitutionens reviewregler; denne taskliste udgør ikke en sådan godkendelse.
- **G-HQ-DASHBOARD (US4/US5)**: US4's acceptscenario nævner konvertering på tværs af steder, mens P2-US5 beskriver konvertering pr. gruppetype og over tid. Specificationen fastlægger ikke, om US4 skal have en samlet konverteringsrate, eller om konvertering først leveres i US5. Gruppen skal afklare og opdatere spec/plan før dashboardets målinger fastlåses; tasklisten vælger ikke mellem mulighederne. *Beslutning 2026-12-08 (Implement): konvertering vises først i US5-dashboardet; US4 viser forespørgsler, status og bookingudfald uden konverteringsrate.*
- **G-CALENDAR-POLICY (FR-009)**: Den fiktive demo har en teknisk fem minutters snapshotgyldighed. En fælles gyldighedspolitik for en eventuel virkelig kalendersource er ikke aftalt og er uden for den lokale demo; den må ikke fremstilles som besluttet.
- **Fremtidige integrationer**: Rigtig kalender/PMS, rigtig mailtjeneste og internetdrift er ikke forudsætninger for den lokale demo. Hvis projektets godkendte scope ændres, skal spec og plan afklares først.

## Fase 1: Setup – fælles projektgrundlag

**Formål**: Opret den planlagte projektstruktur og en reproducerbar lokal udviklings- og teststart.

- [X] T001 Opret backend-, frontend-, infra-, tests-, analysis- og docs-strukturen fra plan.md i backend/, frontend/, infra/nginx/, tests/, analysis/ og docs/; accept: mapperne følger den planlagte struktur uden ekstra services eller features (KR-003, Constitution II).
- [X] T002 Fastlås kompatible Python 3.12-afhængigheder for FastAPI/Pydantic, Uvicorn, SQLAlchemy, Psycopg, Alembic og Argon2 i backend/pyproject.toml og backend/requirements.lock; accept: versionsvalg er reproducerbare og afspejler plan.md/research.md (KR-003, Constitution II).
- [X] T003 Opret Docker Compose for web, api, mailworker, db og mail i compose.yaml; accept: PostgreSQL 17, Nginx 1.30 og GreenMail 2.1.17 er fastlåst/verificeret, DB og interne tjenester er ikke eksponeret offentligt, GreenMail-klientporte bindes kun til loopback, og API/worker bruger samme backendimage (KR-001, KR-003, Constitution V).
- [X] T004 Konfigurér Nginx som fælles indgang, statisk frontendserver og API-proxy i infra/nginx/default.conf (nu skabelonen infra/nginx/templates/default.conf.template); accept: /, /form.html, /api/, /docs og /openapi.json routes som beskrevet i plan.md, requeststørrelse samt login-/formularhastighed begrænses som aftalt, og browseren har ingen direkte databaseadgang (FR-001, KR-003, Constitution II).
- [X] T005 Dokumentér kun fiktive lokale værdier, testporte og hemmelighedsvariabler i .env.example, .env.test.example og .gitignore; accept: ingen rigtige credentials eller personhenførbare testdata versionsstyres (KR-001, KR-003, Constitution V).
- [X] T006 Opsæt pytest, HTTPX/FastAPI-testklient, separat testdatabase/mailprofil og få Playwright-tests i backend/pyproject.toml, tests/conftest.py og compose.yaml; accept: testfixtures er fiktive og isoleret fra walkthrough-data (KR-001–003).
- [X] T007 Opret PR-workflow, der kører relevante backend-, integrations- og browserkontroller, i .github/workflows/ci.yml; accept: workflow bruger testprofilen og udskriver ikke mailindhold, credentials eller sessionsdata (KR-001–002, Constitution III).

**Milepælsaccept**: Repoet kan bygges lokalt med Compose, og isoleret testprofil kan startes. Ingen featurefunktionalitet er implementeret endnu.

## Fase 2: Foundational – fælles backend, dataadgang og sikkerhed

**Formål**: Gennemfør de blokerende fundamenter, som alle user stories bruger.

- [X] T008 Skriv fælles tests for ugyldigt login, session/logout, CSRF, forkert rolle, adgang til et andet medlemssted og følsomme logfelter i tests/unit/test_auth.py, tests/integration/test_authorization.py og tests/unit/test_safe_logging.py; accept: testene beskriver afvisning og datagrænser fra Constitution IV og FR-018–020/KR-002. *Status 2026-12-09: færdig – opslag på et andet medlemssteds ticket, mails og kalender giver 404 (`test_anden_medlems_ticket_giver_404_paa_alle_endpoints` i tests/integration/test_member_mail.py).*
- [X] T009 Opret FastAPI-app, konfiguration og modulgrænser mellem routes, services, repositories og integrationer i backend/app/main.py, backend/app/api/, backend/app/services/, backend/app/data/ og backend/app/integrations/; accept: UI/API-services/dataadgang følger trelagsretningen, og UI har ingen direkte DB-adgang (Constitution II, KR-003).
- [X] T010 Opret SQLAlchemy-session, PostgreSQL-forbindelse og Alembic-baseline i backend/app/data/database.py, backend/migrations/env.py og backend/migrations/versions/; accept: tom database kan migreres, og transaktioner styres i services (FR-006, FR-013–016, KR-003).
- [X] T011 Implementér MemberSite, Account og Session samt constraints i backend/app/data/models.py og backend/migrations/versions/; følg data-model.md for MemberSite.active, MemberSite.mailbox_address, Account.login_normalized, Account.password_hash, Account.role, Account.member_site_id, Account.active, Session.id_hash, Session.account_id, Session.csrf_token_hash, Session.created_at, Session.expires_at og Session.revoked_at samt de angivne unikke/rolleafhængige regler (FR-018–020, Constitution IV).
- [X] T012 Implementér login, logout, sessioncookie, CSRF-, origin- og backend-rolle-/medlemskontrol i backend/app/services/auth.py, backend/app/api/auth.py og backend/app/api/dependencies.py; accept: backend bestemmer aktør fra session, password hashes med Argon2, cookie-attributter følger plan.md, logout ugyldiggør session, og ugyldige/udløbne sessioner afvises (FR-018–020, Constitution IV).
- [X] T013 Indfør fiktive demo-steder og konti via idempotent seeder i backend/app/demo/seed.py; accept: 50 medlemssteder og én HQ-konto kan indlæses uden overskrivning af eksisterende sager, og demo-loginoplysninger er ikke virkelige mailcredentials (FR-018, KR-001, KR-003).
- [X] T014 Indfør fælles API-fejlformat, request-ID, readiness og dataminimeret logging i backend/app/api/errors.py, backend/app/main.py og backend/app/services/; accept: fejl indeholder ikke stack traces, mailtekst, passwords, SMTP/IMAP-hemmeligheder eller sessionsværdier i API/logs (KR-001–003, Constitution IV–V).
- [X] T015 Opret GreenMail-konfiguration og mailworkerens proceslivscyklus i backend/app/mailworker.py, backend/app/integrations/mail.py og compose.yaml; accept: worker kører uafhængigt af browseren, kan stoppes kontrolleret, bruger eksplicit testauth og isolerer fejl pr. postkasse (FR-012, KR-003, Constitution VI).

**Milepælsaccept**: API og worker kan starte mod PostgreSQL/GreenMail; login, session og rollegrænser er automatiseret testbare. Featurehistorier begynder først herefter.

## Fase 3: User Story 1 – Kunden sender en forespørgsel (P1, MVP)

**Mål**: Kunden udfylder formularen én gang, vælger 1–3 steder, og hvert valgt sted får sin egen ticket og konkrete formularmail.

**Selvstændig test**: For alle fire gruppetyper indsendes fiktive forespørgsler med ét, to og tre steder. Ugyldige valg afvises uden delvise poster. To nye indsendelser fra samme afsender forbliver adskilte og får forskellige ticket-ID'er. Medlemsindbakker i GreenMail modtager de forventede formularmails.

- [X] T016 [US1] Skriv validerings- og API-tests for obligatoriske/valgfrie felter, de fire gruppetyper, people ≥ 1, øvrige antal ≥ 0, group_leaders ≤ people, men + women ≤ people, departure > arrival, alternative datoer parvist, 1–3 aktive unikke steder, idempotens og gentagne indsendelser i tests/unit/test_inquiry_validation.py og tests/integration/test_public_inquiries.py; accept: gyldige grænsetilfælde accepteres, og ugyldige requests efterlader ingen delvise poster (FR-001–006, SC-001, KR-002).
- [X] T017 [US1] Opret FormSubmission, Inquiry og Ticket modeller/migrationer i backend/app/data/models.py og backend/migrations/versions/; følg data-model.md for FormSubmission.idempotency_key, FormSubmission.payload_hash, FormSubmission.accepted_at, FormSubmission.originalt valideret formularsnapshot, FormSubmission.customer_email, Inquiry.submission_id, Inquiry.received_at, Inquiry.group_type, Inquiry.first_confirmed_at, Inquiry.outcome_known, Ticket.id, Ticket.reference, Ticket.inquiry_id, Ticket.member_site_id, Ticket.state, Ticket.close_reason, Ticket.closed_at, Ticket.created_at og Ticket.version (FR-002, FR-006–007, SC-001).
- [X] T018 [US1] Implementér servervalidering af formularskema og forretningsregler i backend/app/api/schemas/inquiries.py og backend/app/services/inquiries.py; følg data-model.md for Inquiry.group_type, Inquiry.group_name, Inquiry.address, Inquiry.postal_code, Inquiry.city, Inquiry.country, Inquiry.phone, Inquiry.leader_name, Inquiry.leader_mobile, Inquiry.leader_email, Inquiry.people, Inquiry.men, Inquiry.women, Inquiry.group_leaders, Inquiry.arrival, Inquiry.departure, Inquiry.catering, Inquiry.alternative_arrival, Inquiry.alternative_departure, Inquiry.ean og Inquiry.comments samt grænserne i contracts/openapi.json (FR-002–005, SC-001).
- [X] T019 [US1] Implementér offentlig liste over aktive medlemssteder i backend/app/api/public.py og backend/app/services/member_sites.py; accept: kun aktive steder returneres uden credentials, og output matcher MemberSite i contracts/openapi.json (FR-005–006).
- [X] T020 [US1] Byg den selvstændige formular uden kundekonto i frontend/form.html, frontend/js/form.js og frontend/css/; accept: obligatoriske/valgfrie felter og medlemsvalg er forståelige, og frontendens kontrol suppleres altid af backendvalidering (FR-001–005).
- [X] T021 [US1] Implementér atomisk indsendelsesservice og idempotens i backend/app/services/inquiries.py og backend/app/data/repositories/; accept: én accepteret indsendelse opretter én inquiry og præcis én ticket pr. valgt medlem, samme idempotensnøgle giver samme kvittering, og ny nøgle skaber ny inquiry (FR-005–006, SC-001).
- [X] T022 [US1] Opret og gem én konkret formularmail pr. ticket med kildeindsendelse, afsenderrelation, unik Message-ID og korrekt medlemsmodtager i backend/app/services/mail.py, backend/app/data/models.py og backend/app/integrations/mail.py; accept: formularmail, inquiry og tickets committes sammen, og én mailfejl forhindrer ikke andre valgte steder (FR-006, SC-001, KR-002).
- [X] T023 [US1] Implementér GET /api/public/member-sites og POST /api/public/inquiries i backend/app/api/public.py, og afstem contracts/openapi.json; accept: statuskoder, kvittering og servervalidering matcher den dokumenterede kontrakt (FR-001–006, KR-003).
- [X] T024 [US1] Gennemfør integration/browserforløb mod PostgreSQL og GreenMail i tests/integration/test_inquiry_distribution.py og tests/browser/test_customer_form.py; accept: alle fire typer, 1/2/3 modtagere, afvisning uden delvise data, samme afsender på to forespørgsler og særskilte ticket-ID'er kan efterprøves (SC-001, KR-001–002).

**Checkpoint**: Kunden kan indsende en gyldig fiktiv forespørgsel, og valgte testpostkasser modtager hver deres ticketknyttede mail. Dette er første MVP, ikke hele eksamensleverancen.

## Fase 4: User Story 2 – Medlemsstedet behandler ticket, mail og kapacitetsvisning (P1)

**Mål**: Medlemmet ser egne tickets, kommunikerer med kunden fra ticketen og får en vejledende kalender-/kapacitetsvisning uden falske tilgængelighedspåstande.

**Selvstændig test**: Et fiktivt mailforløb med to steder viser hver dialog kun på den korrekte medlems-ticket. Tvetydige svar kobles ikke. Kalenderen viser ønskede datoer uden kilde og »ukendt«; fiktiv tilslutning viser mærkede data og korrekte tilstrækkelig/utilstrækkelig/ukendt-vurderinger.

- [X] T025 [US2] Skriv tests for medlemsafgrænset ticket-/mailadgang, sikre svarmatch, afsendelsesfejl, dublet/IMAP-reset og kalenderens datadækning i tests/integration/test_member_mail.py, tests/integration/test_calendar.py og tests/unit/test_mail_matching.py; accept: tests dækker læst svar, samme afsender på flere sager, modstridende referencer, usikker levering og manglende kalendergrundlag (FR-007–012, SC-002–003, KR-002/005).
- [X] T026 [US2] Tilføj mail- og kvitteringsmodeller i backend/app/data/models.py og migrations; følg data-model.md for MailMessage.id, MailMessage.ticket_id, MailMessage.submission_id, MailMessage.booking_id, MailMessage.kind, MailMessage.direction, MailMessage.internet_message_id, MailMessage.from_address, MailMessage.to_address, MailMessage.reply_to, MailMessage.subject, MailMessage.text_body, MailMessage.raw_mime, MailMessage.content_hash, MailMessage.status, MailMessage.created_at, MailMessage.accepted_at, MailMessage.error_code, SendAttempt.id, SendAttempt.mail_message_id, SendAttempt.content_hash, SendAttempt.started_at, SendAttempt.ended_at, SendAttempt.result, SendAttempt.transport_error_code, MailboxReceipt.id, MailboxReceipt.member_site_id, MailboxReceipt.mailbox, MailboxReceipt.uidvalidity, MailboxReceipt.uid, MailboxReceipt.internet_message_id, MailboxReceipt.content_hash, MailboxReceipt.result, MailboxReceipt.mail_message_id og MailboxReceipt.received_at (FR-006–012, Constitution VI).
- [X] T027 [US2] Implementér medlemsafgrænset ticketliste/-detalje og mailhistorik-API i backend/app/api/member_tickets.py, backend/app/services/tickets.py og backend/app/data/repositories/tickets.py; accept: direkte opslag på en anden medlems ticket giver 404, forkert rolle giver 403, og HQ-/medlemslister eksponerer ikke andre steders mail (FR-007, FR-019–020, SC-003).
- [X] T028 [US2] Implementér kladde, redigering af tilladte kladder/fejlede mails og sikker tekstvisning i backend/app/services/mail.py, backend/app/api/member_messages.py og frontend/js/messages.js; accept: modtager og headers kommer fra ticket/konfiguration, tekst escapes, HTML/vedhæftninger renderes ikke, og længdegrænser følger contracts/mail.md og contracts/openapi.json (FR-010–011, KR-002, Constitution IV).
- [X] T029 [US2] Implementér udgående SMTP-forsøg og statusovergange i backend/app/services/mail.py, backend/app/integrations/mail.py og backend/app/mailworker.py; accept: kendt fejl bevarer tekst og kan genforsøges manuelt, usikkert udfald bliver unknown uden blind retry, og sent betyder kun SMTP-accept (FR-010, FR-012, KR-002/005).
- [X] T030 [US2] Implementér IMAP-hentning, sikker matchning og deduplikering i backend/app/services/mail.py, backend/app/integrations/mail.py og backend/app/mailworker.py; accept: match kræver korrekt medlemsindbakke, forventet kundeadresse og kendt reference til præcis én ticket, domænenormalisering følger mailkontrakten, og UIDVALIDITY/UID-genbehandling skaber ikke dubletter (FR-011–012, SC-003, KR-002/005).
- [X] T031 [US2] Byg medlems-ticketliste, ticketdetalje og mailskærm i frontend/js/tickets.js, frontend/js/messages.js, frontend/index.html og frontend/css/; accept: kunden bruger eget mailprogram, mailhistorik/tilbud vises kun i medlemssessionens egen ticket, og åben tickethistorik genhentes uden overlappende kald efter planens interval (FR-007, FR-010–012, FR-019–020, KR-005).
- [X] T032 [US2] Opret DemoCalendarConnection og deterministisk fiktiv kalender-/kapacitetsfixture i backend/app/data/models.py, backend/app/demo/calendar.py og migrationer; følg data-model.md for DemoCalendarConnection.member_site_id, DemoCalendarConnection.connected, DemoCalendarConnection.snapshot_at, DemoCalendarConnection.valid_until, DemoCalendarConnection.fiktive begivenheder, DemoCalendarConnection.daglige ledige senge og DemoCalendarConnection.dækningsperiode; accept: demo-snapshot bruger planens tekniske fem minutters gyldighed og er tydeligt fiktivt (FR-008–009, FR-017, SC-002).
- [X] T033 [US2] Implementér kalender- og kapacitetstjeneste for ønskede perioder, egne bookinger og tydeligt fiktivt demolag i backend/app/services/calendar.py og backend/app/integrations/demo_calendar.py; accept: daginterval følger [ankomst, afrejse), primær/alternativ vurderes særskilt, almindelige kalenderbegivenheder beviser ikke ledighed, og manglende/udløbne/fejlede data giver »ukendt« (FR-008–009, FR-017, SC-002).
- [X] T034 [US2] Implementér kalender-API og FullCalendar-visning i backend/app/api/member_calendar.py, frontend/js/calendar.js, frontend/vendor/fullcalendar/ og frontend/css/; accept: kun medlemmet ser sin kalender, demokilden er tydeligt mærket, og HQ har intet kalenderendpoint/-feed (FR-008–009, FR-017, FR-020, SC-002).
- [X] T035 [US2] Gennemfør GreenMail- og kalenderintegrationstest samt manuel testvejledning i tests/integration/test_mail_roundtrip.py, tests/browser/test_member_ticket.py og docs/validation/member-mail-calendar.md; accept: mail vises på korrekt ticket inden ti sekunder under normal testdrift og lækage til andre steder/HQ afvises (SC-002–003, KR-002/005).

**Checkpoint**: Medlemsstedet kan gennemføre sit eget fiktive mailforløb og bruge kalenderen uden at systemet opfinder kapacitet.

*Status 2026-12-09: nået. Bevis og afvigelser: [docs/validation/member-mail-calendar.md](../../docs/validation/member-mail-calendar.md). Kalenderlaget »egne bookinger« (`own_booking`) er klar i API og visning, men får først data, når bookinger findes (US3, T036–T042).*

## Fase 5: User Story 3 – Medlemsstedet registrerer booking eller afslutter uden booking (P1)

**Mål**: Medlemmet registrerer det officielle bookingudfald, og systemet holder forespørgsel, søstertickets, bekræftelse og kalender konsistente.

**Selvstændig test**: På en forespørgsel med tre åbne tickets vinder én bekræftet booking, sender én bookingbekræftelse og lukker to søstertickets. Datoændring og aflysning opdaterer medlemskalender/HQ-status, genåbner ikke søstertickets og fjerner ikke historisk konvertering. En anden forespørgsel afsluttes uden booking.

- [X] T036 [US3] Skriv tests for ticketlukning, atomisk booking, samtidige vindere, gentaget kald, datoændring, aflysning og fejl i bookingbekræftelse i tests/unit/test_booking_rules.py og tests/integration/test_booking_lifecycle.py; accept: præcis én vinder, ingen dobbeltbekræftelse, ingen rollback af booking ved mailfejl og ingen genåbning efter aflysning (FR-013–016, SC-004, KR-002).
- [X] T037 [US3] Opret Booking-model og migrationer i backend/app/data/models.py og backend/migrations/versions/; følg data-model.md for Booking.id, Booking.inquiry_id, Booking.ticket_id, Booking.member_site_id, Booking.arrival, Booking.departure, Booking.status, Booking.confirmed_at, Booking.updated_at, Booking.cancelled_at, Booking.official_registration_acknowledged og Ticket.version (FR-013–016, SC-004).
- [X] T038 [US3] Implementér service til afslutning uden booking og atomisk bookingvinder i backend/app/services/bookings.py og repositories; accept: inquiry/tickets låses i aftalt rækkefølge, én booking lukker kun åbne søstertickets, konkurrerende vinder får 409, og gentaget identisk registrering skaber ikke en ny booking (FR-013–015, SC-004).
- [X] T039 [US3] Implementér bookingbekræftelse som afventende systemmail efter DB-commit i backend/app/services/bookings.py, backend/app/services/mail.py og backend/app/mailworker.py; accept: én uforanderlig bekræftelse følger den registrerede booking, mailfejl ændrer ikke booking, og forældet bekræftelse kan ikke genforsøges (FR-014–015, SC-004, KR-002).
- [X] T040 [US3] Implementér medlems-API til lukning, booking, datoændring og aflysning i backend/app/api/member_bookings.py; accept: officielle ændringer skal bekræftes i request, forventet version kræves, forældede mutationer giver 409, og kun ticketens medlem kan udføre handlingen (FR-013–016, FR-020, SC-004).
- [X] T041 [US3] Vis bookingstatus, lukning uden booking, datoændring og aflysning i frontend/js/tickets.js, frontend/js/calendar.js og frontend/css/; accept: tilbud/tilbudsvalg udløser ikke booking, og brugerfladen viser den officielle registrering som forudsætning (FR-013–017, SC-004).
- [X] T042 [US3] Gennemfør end-to-end-forløb og dokumentér bookingbevis i tests/integration/test_sibling_tickets.py, tests/browser/test_booking_flow.py og docs/validation/booking-flow.md; accept: SC-004 kan reproduceres med fiktive data, inkl. fejlende bekræftelsesmail og inquiry uden booking (SC-004, KR-001–002).

**Checkpoint**: Booking, ticketstatus, søstertickets og medlemskalender stemmer efter bekræftelse, ændring, aflysning og afslutning uden booking.

*Status 2026-12-09: nået. Bevis og afvigelser: [docs/validation/booking-flow.md](../../docs/validation/booking-flow.md).*

## Fase 6: User Story 4 – Hovedkontoret følger forespørgsler og bookingudfald (P1)

**Mål**: HQ ser forespørgsler, ticketstatus og bookingudfald på tværs, men aldrig tilbuds-/mailindhold eller en medlemskalender.

**Selvstændig test**: Log ind som HQ og to medlemssteder. HQ kan se status/bookingudfald på begge steder, men ikke mail, tilbud eller kalenderdata. Hvert medlem kan kun hente egne sager. Konverteringsvisning afventer G-HQ-DASHBOARD.

- [X] T043 [US4] Skriv negative API-/browsertests for HQ- og medlemsdataadskillelse i tests/integration/test_hq_access.py og tests/browser/test_role_boundaries.py; accept: mail-/tilbudsindhold og kalender er utilgængeligt for HQ, og anden medlems data kan ikke hentes ved ændret URL eller ID (FR-017–020, SC-003–004, KR-002, Constitution IV).
- [X] T044 [US4] Opret separate, dataminimerede HQ-response-skemaer og queries i backend/app/api/schemas/hq.py, backend/app/services/hq.py og backend/app/data/repositories/hq.py; accept: felter omfatter forespørgsel, status pr. sted og bookingudfald, men aldrig mailtekst, tilbud, rå MIME, kontaktfelter eller kalender (FR-019–020, SC-003–004).
- [X] T045 [US4] Implementér paginerede HQ-forespørgsels- og detaljeendpoints i backend/app/api/hq.py; accept: kun HQ-session får adgang, opgørelser er på inquiry-niveau, og output følger HQInquiryList/HQInquiry i contracts/openapi.json (FR-019–020, SC-003–004).
- [X] T046 [US4] Byg HQ-overblik over forespørgsler, status pr. sted og bookingudfald i frontend/js/hq-inquiries.js, frontend/index.html og frontend/css/; accept: brugerfladen viser ikke tilbud, korrespondance eller kalender, heller ikke ved direkte API-kald (FR-019–020, SC-003–004).
- [X] T047 [US4] Gennemfør manuel rollegennemgang med HQ, Esbjerg og et andet fiktivt medlemssted og dokumentér forventet/faktisk adgang i docs/validation/role-access.md; accept: negative opslag og tilladte visninger er dokumenteret uden persondata (FR-018–020, KR-001–002, Constitution IV).

**Checkpoint**: HQ kan følge den fælles sag uden at få indblik i medlemsstedernes dialog eller kalender.

*Status 2026-12-09: nået. Bevis: [docs/validation/role-access.md](../../docs/validation/role-access.md).*

## Fase 7: User Story 5 – Hovedkontoret analyserer efterspørgsel og konvertering (P2)

**Mål**: HQ analyserer efterspørgsel og kendte udfald pr. modtagelsesmåned og gruppetype og kan hente et dataminimeret Tableau-udtræk.

**Selvstændig test**: En fiktiv fixture med seks forespørgsler giver demand 6, 2 konverterede, 2 afsluttet uden booking, 1 åben, 1 ukendt, nævner 4 og konvertering 50 %. Flere tickets tæller én gang; en booking i april tælles på en martsforespørgsel; aflysning fjerner ikke konverteringen.

- [X] T048 [US5] Skriv tests for seks-sags-fixture, deduplikering, modtagelsesmåned, nulnævner, aflysning og CSV-/dashboardlighed i tests/unit/test_analytics.py og tests/integration/test_analytics_export.py; accept: de forventede tællere/rate matcher contracts/analytics.md, inkl. tom rate ved nulnævner (FR-022–023, SC-005, KR-002).
- [X] T049 [US5] Implementér én fælles analysetjeneste på inquiry-niveau i backend/app/services/analytics.py; følg data-model.md for Inquiry.received_at, Inquiry.group_type, Inquiry.first_confirmed_at, Inquiry.outcome_known, Ticket.state og Booking.status, og contracts/analytics.md for tidszone, statusklasser, deduplikering og beregning (FR-022–023, SC-005).
- [X] T050 [US5] Implementér HQ-dashboardendpoint og filtervalidering i backend/app/api/hq_analytics.py; accept: tællere grupperes efter Europe/Copenhagen-modtagelsesmåned og gruppetype, er kun tilgængelige for HQ, og generated_at/datasettype følger contracts/openapi.json (FR-019–020, FR-022–023, KR-005).
- [X] T051 [US5] Implementér CSV-eksport fra samme analysetjeneste i backend/app/api/hq_analytics.py og backend/app/services/analytics.py; accept: RFC4180-kompatibelt UTF-8 indeholder kun de aftalte tællefelter, ingen kontakter/mail/tilbud, samme filtre som dashboard og afvisning af medlemskonto (FR-020, FR-022–024, SC-005, KR-001).
- [X] T052 [US5] Byg HQ-dashboard med efterspørgsel, konvertering, åbne/ukendte udfald, friskhed og fejlvisning i frontend/js/hq-dashboard.js og frontend/css/; accept: dashboard henter data hvert 30. sekund, viser tidspunkt for seneste vellykkede hentning og fremstiller ikke gamle data som friske efter fejl (FR-022–023, KR-005, SC-009).
- [X] T053 [US5] Dokumentér Tableau-import, aggregering af tællere og datakildegrænser i analysis/README.md og analysis/tableau/; accept: samlet konvertering beregnes som summeret converted divideret med summeret denominator, og historiske udfald opfindes ikke (FR-022–024, SC-005/007, KR-001).
- [X] T054 [US5] Dokumentér ark/felter, periode, rensning, anonymisering og manglende inquiry-booking-koblinger for 2023-datasættet i analysis/historical-data.md; accept: historiske analysedata holdes adskilt fra fiktive runtime-/testfixtures, og eksisterende anonymiseret datasæt behandles som godkendt kilde uden personhenførbare rådata (FR-024, SC-007, KR-001, Constitution V).
- [ ] T055 [US5] Gennemfør Tableau- og dashboardkontrol med den kontrollerede fixture i docs/validation/analytics.md; accept: SC-005 kan efterprøves i både app og CSV/Tableau, og kildemærkning gør fiktive driftsdata tydelige (FR-022–024, SC-005/007, KR-001–002).

**Checkpoint**: HQ-dashboard og Tableau-CSV viser samme dokumenterede beregning uden person- eller mailindhold.

*Status 2026-12-09: dashboard og CSV er identiske for kontrolfixturen ([docs/validation/analytics.md](../../docs/validation/analytics.md)). T055 er åben: selve kontrollen i Tableau skal udføres af gruppen (vejledning og kontrol-CSV findes).*

## Fase 8: Proces, retention-gate og samlet kvalitet

**Formål**: Afslut tværgående leverancer, dokumentér kravbeviser og gør projektet afprøveligt; retention implementeres kun efter ekstern godkendelse.

- [ ] T056 Dokumentér AS-IS-grundlag og tegn BPMN TO-BE med obligatorisk medlemsvalg, afvisning af ugyldig indsendelse, parallel fordeling, medlemsdialog og udfald i docs/process/as-is.md og docs/process/to-be.bpmn; accept: modellen fjerner HQ's manuelle stedafklaring/videresendelse og stemmer med FR-021/SC-006 (FR-021, SC-006, KR-003).
  *Status 2026-12-10: Gruppen har besluttet at samle alle modeller i `models/`. TO-BE ligger derfor som `models/bpmn-to-be.svg`/`.png` ved siden af `models/BPMN AS-IS.png` og ikke i `docs/process/`. T056 er ikke afkrydset.*
- [ ] T057 Indhent Danhostels godkendte opbevaringsperiode og afklaring om backupkopier; registrér beslutning/begrundelse i specs/001-danhostel-gruppeforespoergsler/spec.md, specs/001-danhostel-gruppeforespoergsler/plan.md, specs/001-danhostel-gruppeforespoergsler/research.md og docs/operations/backup-restore.md; accept: periode og backupbehandling kan spores, og ingen implementationstest eller dokumentation fremstiller en fiktiv værdi som politik (G-RETENTION, FR-024, SC-008).
- [ ] T058 Først efter T057: implementér godkendt sletning/anonymisering af kontaktfelter, formularsnapshot, rå MIME og mailindhold i backend/app/services/retention.py, backend/app/data/repositories/ og migrations efter behov; følg data-model.md for FormSubmission.originalt valideret formularsnapshot, FormSubmission.customer_email, Inquiry.group_name, Inquiry.address, Inquiry.postal_code, Inquiry.city, Inquiry.country, Inquiry.phone, Inquiry.leader_name, Inquiry.leader_mobile, Inquiry.leader_email, Inquiry.ean, Inquiry.comments, MailMessage.raw_mime, MailMessage.text_body, MailMessage.subject, MailMessage.from_address og MailMessage.to_address (FR-024, SC-008, KR-001, Constitution V).
- [ ] T059 Først efter T057: tilføj tidsgrænse-, slette-/anonymiserings- og aggregeringsbevaringstests i tests/integration/test_retention.py; accept: fiktive testperioder bruges alene som testværdier, personkobling fjernes efter den godkendte grænse, og aggregerede tællere kan kun bevares uden personkobling (FR-024, SC-008, KR-001–002).
- [X] T060 Opret reproducerbar performancefixture og belastningstest i tests/performance/seed_load.py og tests/performance/test_read_endpoints.py; accept: 50 medlemskonti, én HQ-konto, 3.000 fiktive forespørgsler, op til 9.000 tickets/mailhistorik og 51 samtidige brugere indgår som beskrevet (KR-004, SC-009).
  *Status 2026-12-10: fixturen (`backend/app/demo/load_fixture.py`, `tests/performance/seed_load.py`, seed-profil `load`) opretter og afgør sagerne gennem `inquiries.submit_inquiry` og `app.services.bookings` med et valgfrit historisk tidspunkt (`at`), så forretningsreglerne kun findes i servicelaget, og er testet i `tests/integration/test_load_fixture.py` ([load-fixture.md](../../docs/validation/load-fixture.md)). Belastningstesten `tests/performance/test_read_endpoints.py` kører 51 samtidige brugere mod 3.000 forespørgsler/5.529 tickets.*
- [X] T061 Kør og dokumentér p95-/fejlresultater for ticketliste, ticketdetalje og dashboard i docs/validation/performance.md; accept: hardware, versionslåse, datamængde, profil, måleperiode, stikprøveantal og fejlrate fremgår, og p95-målet på to sekunder vurderes særskilt pr. endpoint (KR-004, SC-009).
  *Status 2026-12-10: målt og dokumenteret i [docs/validation/performance.md](../../docs/validation/performance.md): p95 ticketliste 0,014 s, ticketdetalje 0,012 s, dashboard 0,050 s, 0 fejl i 30.600 kald (lokal maskine; begrænsninger står i dokumentet).*
- [ ] T062 Dokumentér lokal build/start, testmailprogram, demo-login, migrations, fiktiv seeding og afgrænsede demo-reset i docs/quickstart.md og .env.example; accept: en ny gruppemedarbejder/bedømmer kan følge quickstart uden virkelige credentials eller eksterne Danhostel-konti (KR-001, KR-003, Constitution V).
- [ ] T063 Dokumentér Compose-drift, HTTPS/reverse-proxyforudsætninger, secrets, backup/restore og driftsbegrænsninger i docs/operations/deployment.md og docs/operations/backup-restore.md; accept: lokalt volume forveksles ikke med backup, restore valideres mod fiktive sager, og ingen offentlig deployment påstås gennemført (KR-003, Constitution V).
- [ ] T064 Saml manuel rolletest, end-to-end-evidens, relevante testresultater og AI-beslutningseksempler i docs/validation/acceptance.md og docs/ai/decisions.md; accept: fiktive fixture-ID'er og commitreferencer dokumenteres, og ændrede flows er gennemgået manuelt (KR-001–003, Constitution III/V).
- [ ] T065 Opdatér berørte Spec Kit-artefakter og API-/kørevejledning i samme ændrings-PR som deres implementering i specs/001-danhostel-gruppeforespoergsler/, docs/ og backend/app/main.py; accept: Specification, Plan, Tasks, OpenAPI og faktisk funktion stemmer overens uden at beskrive uafklarede beslutninger som godkendte (KR-003, Constitution: Dokumentation og færdigdefinition).
- [ ] T066 Gennemfør samlet regression, manuel brugergennemgang og Constitution-check før afsluttende PR i docs/validation/acceptance.md; accept: relevante tests består, ændrede flows er gennemgået for kunde/medlem/HQ, Docker Compose er verificeret ved infrastrukturændringer, og alle fire gruppemedlemmers reviews/tilslutning dokumenteres før merge (KR-002–003, Constitution I–VI og Pull requests og review).

**Milepælsaccept**: SC-001–SC-009 har et dokumenteret bevis eller en eksplicit åben gate. Ingen opgave er færdig alene ved at være implementeret; relevante tests, manuel kontrol og docs skal være fulgt.

## Afhængigheder og rækkefølge

### Faser

- **Setup (T001–T007)**: ingen featureafhængigheder; etablerer projekt, test- og lokal kørselsstruktur.
- **Foundational (T008–T015)**: afhænger af Setup; blokerer alle stories.
- **US1 (T016–T024, P1)**: første selvstændige MVP; kræver DB, auth/site-data og mailtransportfundament.
- **US2 (T025–T035, P1)**: kræver tickets og testpostkasser fra US1.
- **US3 (T036–T042, P1)**: kræver ticket-/mailforløb fra US1–US2.
- **US4 (T043–T047, P1)**: bygger på inquiry-/bookingstatus fra US1 og US3; kan testes selvstændigt med fiktive fixtures.
- **US5 (T048–T055, P2)**: kræver inquiry-/udfaldsmodellen; kan først integreres realistisk efter US3–US4.
- **Tværgående (T056–T066)**: procesartefakt kan udarbejdes efter kravbaseline; retentionkode T058–T059 er blokeret af G-RETENTION/T057. Samlet accept afhænger af ønskede stories og afsluttede gates.

```mermaid
flowchart TD
  S[Setup T001–T007] --> F[Foundational T008–T015]
  F --> U1[US1 T016–T024 · P1]
  U1 --> U2[US2 T025–T035 · P1]
  U2 --> U3[US3 T036–T042 · P1]
  U1 --> U4[US4 T043–T047 · P1]
  U3 --> U4
  U1 --> U5[US5 T048–T055 · P2]
  U3 --> U5
  U4 --> U5
  U5 --> X[Tværgående accept T056–T066]
  G[G-RETENTION godkendelse T057] --> R[Retention T058–T059]
```

### User story-kobling

| Story | Prioritet | Krav og succeskriterier |
|---|---:|---|
| US1 Kunden indsender og fordeler | P1 | FR-001–006, SC-001, KR-001–003 |
| US2 Medlem behandler ticket, mail og kalender | P1 | FR-007–012, FR-017/019/020, SC-002–003, KR-001–002/005 |
| US3 Medlem registrerer udfald/booking | P1 | FR-013–017, SC-004, KR-002 |
| US4 HQ følger sager og udfald | P1 | FR-018–020, SC-003–004, KR-002 |
| US5 HQ analyserer | P2 | FR-019–024, SC-005/007–009, KR-001–005 |
| Tværgående leverance | — | FR-021, SC-006, KR-003–004, Constitution I–VI |

## Mob Programming og paralleliseringsmuligheder

- Arbejdet udføres sekventielt på én computer. Derfor findes ingen [P]-opgaver og ingen samtidige filændringer.
- For hver story: gennemgå den selvstændige test sammen, skriv/ret testene først, implementér derefter i rækkefølgen model → service → API/integration → UI, og stop ved checkpoint for fælles review.
- Rotér driver/navigator efter en lille opgave eller et checkpoint; alle fire kan bidrage inden for samme funktionsområde uden fast personansvar (Constitution I).
- Uafhængige testforberedelser kan drøftes i mobben, men udføres ikke som parallelle brancher i denne plan.

## MVP- og leveringsstrategi

1. Gennemfør Setup og Foundational.
2. Lever US1 som første MVP: formular → valideret inquiry → 1–3 særskilte tickets → faktiske GreenMail-testmails.
3. Stop ved checkpoint og verificér SC-001 med fiktive data.
4. Fortsæt sekventielt med US2, US3 og US4 for et komplet internt sagsforløb.
5. Lever US5 som P2-milepæl, inklusive Tableau-CSV og seks-sags-acceptfixture.
6. Afslut proces-, performance-, drifts- og reviewbeviser. Implementér retention kun efter den godkendte eksterne periode.

## Sporbarhed for krav og kvalitetskrav

- **FR-001–006 / SC-001**: T016–T024.
- **FR-007–012 / SC-002–003**: T025–T035.
- **FR-013–017 / SC-004**: T036–T042.
- **FR-018–020 / SC-003–004**: T008–T014 og T043–T047.
- **FR-021 / SC-006**: T056.
- **FR-022–023 / SC-005**: T048–T053, T055.
- **FR-024 / SC-007–008**: T053–T059; T058–T059 er gated af T057.
- **KR-001**: T003, T005–T007, T013, T024, T054, T062–T064.
- **KR-002**: story-specifikke tests T008, T016, T025, T036, T043, T048 samt T059/T064–T066.
- **KR-003**: T001–T007, T009–T015, T056, T062–T066.
- **KR-004 / SC-009**: T060–T061.
- **KR-005 / SC-009**: T029–T030, T035, T050–T052.

## Acceptkriterier pr. user story

- **US1**: Fire gruppetyper fungerer; ét-to-tre aktive unikke medlemssteder opretter præcis én ticket pr. valgt sted; ugyldigt input efterlader ingen poster; samme afsender kan indsende to adskilte forespørgsler med unikke ticketreferencer; testmails når valgte GreenMail-postkasser.
- **US2**: Hvert medlem ser kun egne tickets/dialoger; sikkert match kræver postkasse, forventet afsender og kendt mailreference; tvetydige mails placeres ikke; mailfejl/status er ærlig; ønskede perioder vises uden kilde, demodata er mærket, og kapacitet bliver »ukendt« uden tilstrækkeligt grundlag.
- **US3**: Tilbud giver ikke booking; booking forudsætter officiel registrering; én bookingvinder sender én bekræftelse og lukker åbne søstertickets; ændring/aflysning opdaterer medlemskalender/HQ-status, og aflysning genåbner ikke tickets eller sletter konverteringshistorik.
- **US4**: HQ ser sager/status/bookingudfald på tværs, men aldrig mail/tilbud/medlemskalender; adgang afvises både i UI og API for forkert rolle/sted.
- **US5**: Seks-fixture giver demand 6 og conversion 50 % (2/4); åbne/ukendte sager holdes ude af nævneren; modtagermultiplicitet ændrer ikke antal; Tableau og API/CSV bruger samme tælledefinition; historiske udfald opfindes ikke.

## Phase 9: Convergence

Tilføjet af `/speckit.converge` 2026-12-08 efter gennemgang af kode mod constitution, spec, plan og tasks. Kun mangler, der **ikke** allerede er dækket af en åben opgave, er tilføjet. Den ikke-implementerede funktionalitet i US2–US5 og fase 8 er fortsat dækket af T025–T066 (og resten af T008). Fejl rettet under gennemgangen fremgår af docs/validation/converge-2026-12-08.md.

- [ ] T067 HIGH: Gruppen gennemgår navnekolonnen (skole-/gruppenavne) i danhostelbookingdata/ og bekræfter, at datasættet ikke indeholder personhenførbare oplysninger, før det bruges i rapport/Tableau. Dokumentér vurderingen i analysis/historical-data.md per Constitution V, FR-024, SC-007 (partial)
- [ ] T068 HIGH: Fastlæg og dokumentér mapping fra de historiske arktyper (Lejrskole, Grupper, Kursus, Træningsophold, Udenlandske, Lej et vandrerhjem) til de fire gruppetyper, betydningen af stedmarkeringer (1, 0, andre tal, tekst) og udeladelse af sumrækker per FR-022, FR-024 (missing)
- [ ] T069 MEDIUM: Byg et reproducerbart, navnefrit udtræk i long-format (år, gruppetype, sted, antal forespørgsler) fra det historiske datasæt til Tableau i analysis/, og dokumentér, at datasættet kun har årsniveau og ingen bookingudfald, så historisk konvertering ikke kan beregnes per FR-022, FR-024, contracts/analytics.md (missing)
- [ ] T070 MEDIUM: Kør CI-workflowet på GitHub (kræver push med `workflow`-tilladelse) og dokumentér resultatet i PR'en per Constitution: Test før merge, T007 (partial)
- [ ] T071 LOW: Lever Swagger UI's scripts lokalt eller dokumentér internetkravet for /docs per research R3 (ingen obligatorisk CDN under demonstration) (partial)
- [ ] T072 LOW: Giv Nginx' egne 429-/413-svar et rigtigt request-ID og tilføj healthcheck for web-tjenesten per contracts/openapi.json Error, plan: infrastruktur og drift (partial)
- [ ] T073 LOW: Sikr ticketreferencer efter 999.999 tickets (lpad afkorter længere tal) per data-model: unik læsbar reference (partial)


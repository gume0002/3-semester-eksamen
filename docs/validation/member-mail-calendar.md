# Validering: US2 – ticket, mail og kalender for medlemsstedet (2026-12-09)

**Branch:** `us2-ticketoversigt-og-maildialog` (bygger på `us1-kundeformular-og-fordeling`, PR #8)
**Opgaver:** T008-rest og T025–T035. Kun fiktive data.

## 1. Hvad er bygget

| Del | Hvor | Krav |
|---|---|---|
| Egen ticketliste (sideopdelt, statusfilter) og ticketdetalje med formularens oplysninger | `api/member_tickets.py`, `services/tickets.py`, `data/repositories/tickets.py` | FR-007, FR-019–020 |
| Mailhistorik pr. ticket, kladder (tilbud/afslag/dialog), rettelse, afsendelse og manuelt genforsøg | `api/member_messages.py`, `services/mail.py` | FR-010–012 |
| IMAP-indlæsning af kundesvar med sikker matchning og dublethåndtering | `integrations/mail.py`, `services/mail_matching.py`, `services/mail.py`, `mailworker.py` | FR-011–012, SC-003 |
| Tabeller `mailbox_receipts` og `demo_calendar_connections` | `data/models.py`, migration `0002` | T026, T032 |
| Fiktiv demokalender, adapter og kapacitetsvurdering | `demo/calendar.py`, `integrations/demo_calendar.py`, `services/calendar.py`, `api/member_calendar.py` | FR-008–009, FR-017, SC-002 |
| Brugerflade: tickets, mailskærm (opdateres hvert 2. sekund uden overlappende kald) og kalender | `frontend/js/tickets.js`, `messages.js`, `calendar.js`, `app.js` | T031, T034 |
| FullCalendar Standard 7.1.5, medleveret lokalt (MIT) | `frontend/vendor/fullcalendar/` (med licens og SHA256SUMS) | research.md R3 |

## 2. Testresultater

| Kørsel | Resultat |
|---|---|
| Fuld suite i Docker-testprofilen fra tom database | **139 passed** (59 unit, 74 integration, 6 browser) |
| `alembic check` efter migration `0002` | Ingen forskel mellem modeller og migrationer |
| `alembic downgrade 0001` → `upgrade head` | OK |
| Rundtur i demostakken gennem Nginx og den rigtige mailworker | Formularmail sendt → tilbud sendt fra ticket → kunden modtog tilbuddet i `kunde02@example.org` → svar fra kunden **synligt på ticketen efter 1,5 s** (krav: ≤ 10 s) |
| Én pollrunde over alle 50 medlemsindbakker (8 IMAP-tråde) | ca. 1,0 s pr. runde (5 målinger: 0,94–1,06 s) + 2 s pause |
| Workerlog under rundturen | Kun ID'er, status og fejlkoder; ingen mailtekst eller adresser |

### Dækning af mailkontraktens »Acceptbevis«

| Krav | Test |
|---|---|
| Tilbud og kundesvar i adskilte tråde; intet indhold hos andre steder/HQ | `test_svar_paa_tilbud_knyttes_til_rette_ticket_og_ses_kun_af_stedet`, `test_tilbud_og_kundesvar_gennem_greenmail` |
| To forespørgsler fra samme adresse | `test_samme_afsender_med_to_sager_faar_svar_paa_den_rigtige` |
| Læst svar bliver stadig indlæst | `test_tilbud_og_kundesvar_gennem_greenmail` (svaret markeres `\Seen` før indlæsning) |
| Tvetydig/modstridende reference bliver ikke placeret | `test_samme_afsender_...` (ambiguous_reference), `test_usikre_mails_bliver_kun_kvitteringer` |
| SMTP-fejl, rettelse og manuelt genforsøg | `test_kendt_fejl_bevarer_tekst_kan_rettes_og_genforsoeges` |
| Timeout/ukendt uden gensendelse | `test_uafklaret_afsendelse_kan_ikke_gensendes_eller_redigeres` (+ US1-testene for workeren) |
| Processtop midt i afsendelse | `test_afbrudt_afsendelse_markeres_unknown_ved_genstart` (US1) |
| IMAP-dublet og reset (ny UIDVALIDITY) | `test_dublet_og_reset_skaber_ikke_dubletter` |
| Egen formularmail i indbakken bliver ikke et svar | `test_egen_formularmail_i_indbakken_bliver_ikke_et_kundesvar` |
| Logs uden mailtekst | `caplog`-kontrol i `test_svar_paa_tilbud_...` |
| Bookingbekræftelsesfejl uden tilbagerulning | **Ikke endnu**: kræver bookinger (US3) |

### Kalender

| Krav | Test |
|---|---|
| Uden tilslutning: ønskede datoer vises, kapacitet »ukendt« | `test_uden_tilslutning_vises_oenskede_datoer_og_kapaciteten_er_ukendt`, browsertest |
| Demotilslutning tydeligt fiktiv; primær og alternativ vurderes hver for sig | `test_demotilslutning_giver_maerkede_data_og_separat_vurdering_pr_periode` |
| Nok hver nat / kendt underskud / manglende nat / udløbet / kildefejl / ingen data | `tests/unit/test_calendar_capacity.py`, `test_kildefejl_vises_...` |
| Afrejsedagen er ikke en overnatning (`[ankomst, afrejse)`) | `test_afrejsedagen_er_ikke_en_overnatning` |
| Kun egen kalender; HQ har intet kalenderendpoint | `test_kalender_er_kun_medlemmets_egen`, `test_hovedkontoret_har_ingen_adgang_...` |

## 3. Manuel testvejledning (demo)

Forudsætning: stakken kører og er seedet (se README).

1. Send en forespørgsel på http://localhost:8080/form.html til Esbjerg og Odense med kundemail `kunde01@example.org`.
2. Log ind på http://localhost:8080/ som `esbjerg@danhostel.dk` / `1234`. Ticketen står under **Tickets**.
   Formularmailens status skifter til »Sendt« inden for få sekunder.
3. Åbn ticketen, skriv et **Tilbud** og klik **Gem og send**. Status bliver »Sendt (modtaget af mailserveren)«.
4. I Thunderbird: IMAP-konto `kunde01@example.org`, server `127.0.0.1`, port `3143`, ingen kryptering,
   adgangskode `demo-mail`. SMTP: `127.0.0.1`, port `3025`, ingen kryptering. Tilbuddet ligger i indbakken.
5. Svar på tilbuddet fra Thunderbird. Svaret dukker op i ticketens mailhistorik uden genindlæsning af siden.
6. Log ind som `odense@danhostel.dk`: Odenses ticket viser kun sin egen formularmail, ikke Esbjergs dialog.
   Som `hovedkontor@danhostel.dk` er der ingen tickets eller kalender.
7. Klik **Vis i kalender og vurdér kapacitet** på ticketen. Uden tilslutning er kapaciteten »Ukendt«.
   Klik **Forbind demokalender (fiktive data)**: begivenheder er mærket »DEMO«, og hver periode får sin egen vurdering.

## 4. Afvigelser og beslutninger

Ingen godkendte krav er ændret. Følgende implementeringsvalg er dokumenteret her og i `data-model.md`:

- **Indgående svar i API'et:** gemmes med intern type `customer_reply` (US1-noten), men vises som
  `kind: "dialogue"`, `direction: "incoming"`, da kontraktens `Message.kind` ikke har en særskilt type.
  Intern `outbound/inbound` vises som kontraktens `outgoing/incoming`.
- **Emne:** ticketreferencen tilføjes automatisk forrest i emnet, hvis medlemmet ikke selv har skrevet den,
  og det gemte emne er præcis det, der sendes.
- **`MailboxReceipt.reason_code`:** ekstra kolonne til mailkontraktens »teknisk kvittering og årsagskode«.
  En dublet efter reset får samme resultat som originalen og `reason_code = duplicate`.
- **Mail uden Message-ID:** behandles normalt første gang (dedupliceres via IMAP-identiteten). Efter et reset
  (ny UIDVALIDITY) knyttes den ikke, fordi den ikke sikkert kan skelnes fra en allerede indlæst mail.
- **Afsendelse fra ticketen sker synkront** i API-kaldet (SMTP-timeout 5 s), så svaret viser `sent/failed/unknown`
  som beskrevet i kontrakten. Workeren sender stadig kun systemmails (formularmails).
- **Kalenderen genhenter demodata ved hver åbning/navigation**. Derfor ses »udløbet« i praksis kun, hvis en
  genhentning fejler; dette er dækket af unit-tests.
- **Nginx-rettelse:** Nginx slår nu API'ets adresse op via Dockers DNS ved kørsel. Før gav Nginx 502, når
  `api`-containeren blev genskabt uden at `web` blev genstartet (fx `docker compose up -d --build`). Verificeret
  manuelt med `docker compose up -d --force-recreate api`.

## 5. Ikke med endnu

- Kalenderlaget »egne bookinger« og bookingbekræftelser (US3, T036–T042).
- Belastningsprøven for ticketliste/-detalje (T060–T061).
- Sletning/anonymisering af mailhistorik efter opbevaringsperioden (G-RETENTION).

# Validering: US4 – hovedkontorets overblik og rollegrænser (2026-12-09)

**Branch:** `us4-hovedkontor-overblik` (bygger på `us3-booking-og-udfald`, PR #10)
**Opgaver:** T043–T047. Kun fiktive data; ingen persondata i dette dokument.

## 1. Hvad er bygget

| Del | Hvor | Krav |
|---|---|---|
| Separate, dataminimerede HQ-skemaer | `api/schemas/hq.py` | FR-019–020, SC-003 |
| Queries, der kun henter tilladte kolonner (ingen kontakt-, navne- eller mailfelter) | `data/repositories/hq.py` | T044 |
| Udfald pr. forespørgsel med samme regel som resten af systemet | `services/hq.py` (`derive_inquiry_status`) | FR-013, SC-004 |
| Sideopdelt liste med filtre (gruppetype, modtaget fra/til i dansk lokal tid) og detalje | `api/hq.py` | T045 |
| HQ-skærm: forespørgsler, status pr. sted og booking | `frontend/js/hq-inquiries.js`, `app.js` | T046 |

HQ-svar indeholder kun: modtagelsestid, gruppetype, antal personer, ønsket ophold, udfald, status og lukkeårsag pr. sted
samt bookingens sted, datoer og status. **Ikke:** gruppenavn, kontaktpersoner, adresse, telefon, mail, EAN,
bemærkninger, mailtekst, tilbud, rå MIME eller kalender. Konverteringsrater kommer i US5 (G-HQ-DASHBOARD).

## 2. Manuel rollegennemgang (T047)

Udført i demostakken gennem Nginx med tre konti: Esbjerg, Aalborg (et andet medlemssted) og hovedkontoret.
»{Esbjerg}« betyder et ID, der tilhører Esbjergs ticket.

| Rolle | Handling | Kald | Faktisk | Forventet | OK |
|---|---|---|---|---|---|
| Esbjerg | Egen ticketliste | `GET /api/member/tickets` | 200 | 200 | ✅ |
| Esbjerg | Egen ticket og mailhistorik | `GET …/tickets/{egen}/messages` | 200 | 200 | ✅ |
| Esbjerg | Egen kalender | `GET /api/member/calendar` | 200 | 200 | ✅ |
| Esbjerg | HQ-overblik | `GET /api/hq/inquiries` | 403 | 403 | ✅ |
| Aalborg | Esbjergs ticket via ændret ID | `GET …/tickets/{Esbjerg}` | 404 | 404 | ✅ |
| Aalborg | Esbjergs mailhistorik | `GET …/tickets/{Esbjerg}/messages` | 404 | 404 | ✅ |
| Aalborg | Sende Esbjergs mail | `POST …/messages/{id}/send` | 404 | 404 | ✅ |
| Aalborg | Esbjergs ticket i kalenderen | `GET /api/member/calendar?ticket_id={Esbjerg}` | 404 | 404 | ✅ |
| Hovedkontor | Overblik på tværs | `GET /api/hq/inquiries` | 200 | 200 | ✅ |
| Hovedkontor | Detalje | `GET /api/hq/inquiries/{id}` | 200 | 200 | ✅ |
| Hovedkontor | Medlemmets tickets | `GET /api/member/tickets` | 403 | 403 | ✅ |
| Hovedkontor | Mailhistorik/tilbud | `GET …/tickets/{id}/messages` | 403 | 403 | ✅ |
| Hovedkontor | Kalender | `GET /api/member/calendar` | 403 | 403 | ✅ |
| Ikke logget ind | HQ-overblik | `GET /api/hq/inquiries` | 401 | 401 | ✅ |

Feltnavne i HQ-svaret (kontrolleret): `arrival, booking, close_reason, departure, group_type, id, items, member_site_id,
outcome, page, page_size, people, received_at, state, status, ticket_id, tickets, total`.

I brugerfladen har hovedkontoret kun menupunktet »Forespørgsler«. Indtaster HQ en medlemsadresse (fx `#/tickets/…`),
vises HQ-overblikket i stedet, og et direkte API-kald fra browseren til medlemmets endpoints giver 403. Et medlem, der
indtaster `#/hq`, ser sin egen ticketliste, og API'et giver 403.

**Hvorfor 404 og ikke 403 for et andet medlemssteds ticket:** svaret afslører ikke, om ID'et findes hos et andet sted.

## 3. Automatiske tests

| Kørsel | Resultat |
|---|---|
| Fuld suite i Docker-testprofilen | **162 passed** |

| Krav | Test |
|---|---|
| HQ ser status og bookingudfald på tværs af to steder | `test_hq_ser_status_og_udfald_paa_tvaers` |
| HQ-svar har kun tilladte felter og ingen tilbuds-, navne- eller kontakttekst | `test_hq_svar_indeholder_hverken_kontakt_mail_eller_tilbud` |
| HQ har ingen adgang til tickets, mails eller kalender | `test_hq_har_ingen_adgang_til_medlemmernes_mails_tickets_eller_kalender` |
| Medlemmer og ikke-loggede har ingen adgang til HQ | `test_medlemmer_har_ingen_adgang_til_hq` |
| Datofiltre bruger dansk lokal dato (sommertid), gruppetype og sideopdeling | `test_filtre_bruger_dansk_lokal_dato_og_sideopdeling` |
| Browser: HQ ser overblik, men ikke tilbud eller kalender; medlem kan ikke åbne HQ | `tests/browser/test_role_boundaries.py` |
| Anden medlems data via ændret ID | `test_anden_medlems_ticket_giver_404_paa_alle_endpoints` (US2), `test_kun_ticketens_medlem_kan_aendre_udfaldet` (US3) |

## 4. Afvigelser og beslutninger

Ingen godkendte krav er ændret.

- **Stednavne** i HQ-skærmen hentes fra den offentlige liste over medlemssteder (samme som kundeformularen), fordi
  kontraktens HQ-skemaer kun indeholder `member_site_id`.
- **Konvertering** vises ikke i US4, jf. beslutningen om G-HQ-DASHBOARD (konvertering kommer i US5-dashboardet).

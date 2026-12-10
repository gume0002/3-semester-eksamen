# Validering: US3 – booking, søstertickets og udfald (2026-12-09)

**Branch:** `us3-booking-og-udfald` (bygger på `us2-ticketoversigt-og-maildialog`, PR #9)
**Opgaver:** T036–T042. Kun fiktive data.

## 1. Hvad er bygget

| Del | Hvor | Krav |
|---|---|---|
| `Booking`-tabel med én booking pr. forespørgsel og pr. ticket; sammensat reference, så ticket, forespørgsel og sted altid passer sammen | `data/models.py`, migration `0003` | FR-014, SC-004 |
| Afslut uden booking (årsag: ingen booking, afslag, kunden trak sig) | `services/bookings.py`, `api/member_bookings.py` | FR-013 |
| Registrér booking: lukker de andre åbne tickets (`booked_elsewhere`), sætter første konverteringstidspunkt og gemmer én afventende bookingbekræftelse – alt i samme transaktion | `services/bookings.py`, `services/mail.py` | FR-014–015 |
| Datoændring og aflysning med `expected_version`; aflysning genåbner intet og bevarer konverteringen | `services/bookings.py` | FR-016 |
| Bookingbekræftelse sendes af mailworkeren efter commit; en forældet bekræftelse (ændret/aflyst booking) sendes aldrig | `services/mail.py` | FR-015, mailkontrakten |
| Egne bookinger i medlemskalenderen (aflyste vises ikke) | `services/calendar.py` | FR-017 |
| Brugerflade: udfaldssektion på ticketen med krav om bekræftet officiel registrering | `frontend/js/tickets.js`, `messages.js`, `css/app.css` | T041 |

Alle udfaldsændringer låser først forespørgslen og derefter dens tickets i fast rækkefølge. Derfor kan to steder ikke
registrere en booking på samme forespørgsel samtidig.

## 2. Testresultater

| Kørsel | Resultat |
|---|---|
| Fuld suite i Docker-testprofilen, kørt to gange i træk | **154 passed** begge gange |
| `alembic check` efter migration `0003` | Ingen forskel mellem modeller og migrationer |
| `alembic downgrade 0002` → `upgrade head` | OK |
| Demostakken med rigtig mailworker | Booking hos Ribe på en forespørgsel til tre steder → bekræftelsen hentet af workeren inden for 1 s og modtaget i `kunde03@example.org`; Esbjergs ticket lukket |

### SC-004 og T036-kravene

| Krav | Test |
|---|---|
| Én booking lukker søstertickets og gemmer én bekræftelse | `test_booking_lukker_soestertickets_og_gemmer_en_bekraeftelse` |
| Præcis én vinder ved samtidige registreringer (3 tråde) | `test_samtidige_vindere_giver_praecis_en_booking` |
| Gentaget identisk kald: samme booking, ingen ny mail | `test_gentaget_identisk_registrering_giver_samme_booking_uden_ny_mail` |
| Søstersted kan ikke også booke | `test_soestersted_kan_ikke_ogsaa_booke` |
| Forældet version og manglende officiel registrering afvises | `test_forkert_version_og_manglende_officiel_registrering_afvises` |
| Mailfejl ruller ikke bookingen tilbage; manuelt genforsøg med samme indhold | `test_fejlende_bekraeftelse_ruller_ikke_bookingen_tilbage` |
| Datoændring opdaterer kalender; forældet bekræftelse sendes ikke (409 `stale_booking`) | `test_datoaendring_opdaterer_kalender_og_stopper_foraeldet_bekraeftelse` |
| Aflysning genåbner intet og bevarer konvertering | `test_aflysning_genaabner_intet_og_bevarer_konvertering` |
| Alle tickets afsluttet uden booking → forespørgslen er afsluttet uden booking | `test_afslutning_uden_booking_paa_alle_tickets`, `tests/unit/test_booking_rules.py` |
| Kun ticketens medlem; HQ 403; CSRF kræves | `test_kun_ticketens_medlem_kan_aendre_udfaldet` |
| Kunden får præcis én bekræftelse gennem GreenMail fra vinderen | `tests/integration/test_sibling_tickets.py` |
| Browser: officiel registrering skal afkrydses; søsterticket vises lukket; booking i kalenderen | `tests/browser/test_booking_flow.py` |

## 3. Manuel testvejledning (demo)

1. Send en forespørgsel til tre steder (fx Esbjerg, Odense og Ribe).
2. Log ind som `ribe@danhostel.dk`, åbn ticketen og send evt. et tilbud. Ticketen forbliver åben – et tilbud er ikke en booking.
3. Under **Udfald**: afkryds »Ændringen er allerede registreret i vores officielle bookingsystem« og klik **Registrér booking**.
   Kunden får en bookingbekræftelse (se kundens postkasse i Thunderbird).
4. Log ind som `esbjerg@danhostel.dk`: ticketen står som »Afsluttet uden booking«.
5. Som Ribe: ret datoerne eller registrér en aflysning. Kalenderen følger med; Esbjergs og Odenses tickets forbliver lukkede.
6. På en anden forespørgsel: afslut alle tickets med **Afslut uden booking**.

## 4. Afvigelser og beslutninger

Ingen godkendte krav er ændret.

- **Datosnapshot på bekræftelsen:** `MailMessage` har `booking_id`, `booking_arrival` og `booking_departure`, så det kan
  afgøres, om en bekræftelse er forældet (data-model.md: »booking_id/uforanderligt datosnapshot ved bekræftelse«).
- **Forældet bekræftelse:** ændres datoerne eller aflyses bookingen, før bekræftelsen er sendt, markeres den med det samme
  `failed/stale_booking`. Workeren kontrollerer det igen lige før afsendelse. En allerede sendt bekræftelse ændres ikke.
  Der sendes ikke automatisk en ny bekræftelse ved datoændring; medlemmet skriver i stedet en dialogbesked.
- **Gentaget identisk kald** returnerer den eksisterende booking (200), før versionen kontrolleres, som kontrakten beskriver.
  Samme ticket med andre datoer giver 409 `booking_exists` – brug datoændring i stedet.
- **`booked_elsewhere`** kan kun sættes af systemet; medlemmet kan vælge `no_booking`, `declined` eller `customer_withdrew`.
- **Forespørgslens samlede status** udledes (`converted`, `unknown`, `closed_without_booking`, `open`) og lagres ikke
  (`derive_inquiry_status`). Den bruges af hovedkontorets overblik i US4.

## 5. Ikke med endnu

- Hovedkontorets overblik og dashboard, som viser udfaldene (US4–US5).
- Belastningsprøve (T060–T061) og sletning efter opbevaringsperioden (G-RETENTION).

# Datamodel og tilstande

**Grundlag:** [spec](spec.md), [plan](plan.md), [mailkontrakt](contracts/mail.md) og [analysekontrakt](contracts/analytics.md). Dette er det planlagte logiske skema; migrationskode oprettes i Implement.

## Fælles regler

UUID som interne primærnøgler; ticket har desuden en unik læsbar reference. Tidsstempler er UTC `timestamptz`, opholdsdatoer er lokale `date`. Kalenderintervaller er `[ankomst, afrejse)`: afrejsedagen er ikke en overnatning. Rapportmåneder bruger Europe/Copenhagen. Tekstfelter og beskedstørrelser begrænses som i OpenAPI/mailkontrakten.

API-skemaer er adskilt fra ORM-modeller. Ingen automatisk serialisering af hele DB-objekter. HQ-modeller indeholder aldrig tilbud, mailtekster, rå MIME, passwords eller sessioner. Forespørgsler fra samme kundeadresse har ingen fælles identitet, som må bruges til automatisk sammenlægning.

```mermaid
erDiagram
  MEMBER_SITE ||--o{ ACCOUNT : har
  ACCOUNT ||--o{ SESSION : har
  FORM_SUBMISSION ||--|| INQUIRY : starter
  INQUIRY ||--|{ TICKET : fordeles
  MEMBER_SITE ||--o{ TICKET : ejer
  TICKET ||--o{ MAIL_MESSAGE : samler
  MAIL_MESSAGE ||--o{ SEND_ATTEMPT : afsendes
  TICKET ||--o| BOOKING : registrerer
  INQUIRY ||--o| BOOKING : konverterer
  MEMBER_SITE ||--o| DEMO_CALENDAR_CONNECTION : tilslutter
  MEMBER_SITE ||--o{ MAILBOX_RECEIPT : modtager
```

## Entiteter

| Entitet | Centrale felter | Relationer og integritetskrav |
|---|---|---|
| `MemberSite` | `id`, `name`, `active`, `mailbox_address`, reference til demo-mailkonfiguration | 50 seedede steder. Gyldigt medlemsvalg kræver aktivt sted. Mailadresser er ikke login-ID'er. Credentials kommer fra konfiguration, ikke API-svar. |
| `Account` | `id`, `login_normalized`, `password_hash`, `role`, `member_site_id`, `active` | Unikt normaliseret login. Rolle `member` kræver sted; `head_office` kræver null sted. Én HQ-demokonto, én pr. sted. Unicode-login understøttes som tekst; SMTP behøver ikke Unicode-lokalpart. |
| `Session` | `id_hash`, `account_id`, `csrf_token_hash`, `created_at`, `expires_at`, `revoked_at` | Unikt hash af sessions-ID; rå værdi kun i cookie. Absolut udløb otte timer i demo. Ingen passwords/tokens i logs. CSRF-token genberegnes stabilt med serverhemmelighed og sessionscookie; opslag roterer ikke token og ødelægger ikke andre faners adgang. |
| `FormSubmission` | `id`, `idempotency_key`, `payload_hash`, `accepted_at`, originalt valideret formularsnapshot, `customer_email` | Unik indsendelsesnøgle. Gentaget nøgle med samme payload giver samme kvittering; andet payload med samme nøgle giver 409. Ny bevidst indsendelse bruger ny nøgle. Snapshot er persondata trods JSON-format. |
| `Inquiry` | `id`, `submission_id`, `received_at`, `group_type`, strukturerede kontakt-/behovsfelter, `first_confirmed_at`, `outcome_known` | Unik `submission_id`; dato/modtagelsestid ændres ikke ved booking. Nye formularsager har `outcome_known=true`. Kun særskilt fiktiv analysefixture kan have ukendt udfald; historisk Excel indlæses ikke som runtime-tickets. |
| `Ticket` | `id`, `reference`, `inquiry_id`, `member_site_id`, `state`, `close_reason`, `closed_at`, `version` | Unik `(inquiry_id, member_site_id)` og reference. Højst tre tickets pr. ny forespørgsel håndhæves i samme service/transaktion som medlemsvalget. Ejerskab ændres ikke gennem API'et. |
| `MailMessage` | `id`, `ticket_id`, `submission_id` ved formularmail, `booking_id`/uforanderligt datosnapshot ved bekræftelse, `kind`, `direction`, `internet_message_id`, `from_address`, `to_address`, `reply_to`, `subject`, `text_body`, `raw_mime`, `content_hash`, `status`, `created_at`, `accepted_at`, `error_code` | Kundeafsender og teknisk formularafsender bevares særskilt. Egne Message-ID'er er globalt unikke. Indgående identiteter valideres pr. postkasse. Formularmailens præcise bytes er kildebevis for FR-006. HQ får ingen adgang til tabellen gennem API. |
| `SendAttempt` | `id`, `mail_message_id`, `content_hash`, `started_at`, `ended_at`, `result`, `transport_error_code` | Append-only forsøg uden credentials. Ét aktivt forsøg pr. besked. Netværksarbejde sker efter DB-claim/commit. Genforsøg bevarer teksten og historikken. |
| `MailboxReceipt` | `id`, `member_site_id`, `mailbox`, `uidvalidity`, `uid`, `internet_message_id`, `content_hash`, `result`, `mail_message_id?`, `received_at` | Unik `(mailbox, uidvalidity, uid)`. Resultat `linked`, `own_notification`, `unmatched`, `conflict` eller `unsupported`. Ved uafklaret match ligger mailen i egen postkasse; ingen generel ticket-/visiteringsfunktion oprettes. |
| `Booking` | `id`, `inquiry_id`, `ticket_id`, `member_site_id`, `arrival`, `departure`, `status`, `confirmed_at`, `updated_at`, `cancelled_at`, `official_registration_acknowledged` | Unik `inquiry_id` og `ticket_id`: én vinder for den oprindelige forespørgsel. Annullering frigiver ikke denne unikhed. Ticket, sted og inquiry skal stemme sammen via sammensatte referencer/DB-constraints og servicekontrol. |
| `DemoCalendarConnection` | `member_site_id`, `connected`, `snapshot_at`, `valid_until`, fiktive begivenheder og daglige ledige senge med dækningsperiode | Én pr. sted; egne data alene. Kun intern fixturekilde, intet brugerangivet URL/token. Snapshot kan være JSONB; ingen stor generel kalenderdatamodel. |

Der oprettes ingen `CustomerAccount`, betalingsmodel, værelseslager, tilbudsprismotor eller eksternt kalendersynkroniseringssystem. Tilbud er mailindhold med typen `offer`; det kræver ikke en særskilt pris-/produktmodel.

## Formularens strukturerede felter

`group_type` er én af `lejrskole`, `sport`, `gruppe`, `moede_og_kursus`. Påkrævede felter: gruppenavn, adresse, postnummer, by, land, telefon, ledernavn, ledermobil, ledere-mail, antal personer, mænd, kvinder, gruppeledere, primær ankomst/afrejse og forplejning. Valgfri: alternativ ankomst/afrejse, EAN, bemærkninger. `member_site_ids` hører til indsendelsen og bliver til tickets.

Validering både ved indgang og relevante DB-constraints:

- 1–3 forskellige aktive medlems-ID'er, valideret samlet før commit; fejl efterlader ingen delvise sager.
- Personer ≥ 1; andre antal ≥ 0, gruppeledere ≤ personer og mænd + kvinder ≤ personer. Det samlede antal inkluderer lederne. Ingen tvungen lighed mellem kønsantal og total.
- Afrejse > ankomst. Alternative datoer er enten begge tomme eller et gyldigt tilsvarende interval. Ingen opfundet begrænsning til kun fremtidige datoer i denne plan.
- Kontaktmail er syntaktisk valideret. EAN behandles som valgfri tekst, så indledende nuller bevares; ingen uafklaret branchevalidering tilføjes.
- Samme person og samme payload kan sende en ny forespørgsel med en ny indsendelsesnøgle. Idempotens er teknisk beskyttelse mod samme HTTP-handling, ikke kundededuplicering.

## Ticket- og forespørgselstilstande

Tickettilstande: `open`, `booked`, `closed_without_booking`, `cancelled`. Tilbud/afslag er mailtyper og skifter ikke automatisk til en booking. Afslag kan ledsages af en eksplicit »afslut uden booking«-handling. Modtagne svar og ændrede tilbud opdaterer historikken uden automatisk booking/genåbning.

| Handling | Før | Efter | Samlet virkning |
|---|---|---|---|
| Accepter formular | Ingen | 1–3 `open` | Én ny inquiry og konkrete formularmails |
| Gem/send tilbud eller modtag svar | Enhver eksisterende sag med tilladt medlemsadgang | Uændret | Ny mailhistorik; ingen påvirkning af andre steder |
| Afslut uden booking | `open` | `closed_without_booking` | Parent er lukket uden booking, hvis alle tickets er sådan |
| Registrér booking | `open`, ingen eksisterende booking for inquiry | `booked` | Booking, first_confirmed_at, pending bekræftelse; andre åbne tickets lukkes med kode `booked_elsewhere` |
| Ret officielle bookingdatoer | `booked` | `booked` | Kalender/status får nye datoer; oprindelig modtagelsesmåned bevares |
| Registrér officiel aflysning | `booked` | `cancelled` | Ingen gældende kalenderbooking; parent er stadig konverteret; søstertickets forbliver lukkede |

Alle udfaldsændringer låser `Inquiry` først. En booking låser parent og relevante tickets i stabil rækkefølge. Samtidig vinderregistrering fra et andet sted får 409; gentagelse for samme eksisterende aktive booking/datoer returnerer samme booking uden ny mail. Ændringer af datoer bruger version og afviser forældede rettelser med 409. `Ticket.version` øges ved tilstands-/bookingændringer og anvendes som `expected_version` i mutationer. Beskedtilføjelser ændrer ikke dette versionsfelt.

Forespørgslens opgørelsesstatus udledes i prioritet: `converted`, hvis `first_confirmed_at` findes; ellers `unknown`, hvis `outcome_known=false`; ellers `closed_without_booking`, hvis alle tickets er lukkede uden booking; ellers `open`. En aflysning rydder aldrig `first_confirmed_at`. Status lagres ikke som en konkurrerende, manuelt redigerbar sandhed.

## Mailtilstande og atomiske grænser

`draft → sending → sent | failed | unknown`. Systemgenererede formularmails og bookingbekræftelser starter som `pending` og får ét første forsøg fra worker. Kun kendt `failed` eller bevidst kladde kan forsøges af medlemmet; `unknown` bliver ikke ukritisk gensendt. Tekst bevares i alle tilstande. Indgående kundesvar har `received`.

En claim på en afventende mail og en aktiv send-attempt gemmes før SMTP. Nedbrud efter claim giver uafklaret afsendelse, ikke automatisk retry. Historiske forsøg ændres ikke ved nyt forsøg. `sent` betegner SMTP-accept. Formularmails, der genfindes i medlemmets INBOX, er ikke nye indgående kundesvar.

Kun medlemsoprettede `offer`, `rejection` og `dialogue` i `draft`/`failed` må redigeres. Systemmails bevarer oprindeligt indhold. Ved redigering efter kendt fejl dannes nye MIME-bytes/Message-ID; tidligere sendeforsøgs identitet og indholdshash bevares. Uafklarede beskeder kan ikke redigeres som en sikker gensendelse. En systembekræftelse, der før afsendelse er blevet forældet pga. ændrede datoer/aflysning, får `failed/stale_booking` og må ikke genforsøges; brug efterfølgende dialog med korrekte oplysninger.

Bookingtransaktionens samlede skrivegruppe er booking + ticketstatusser + første konverteringsdato + præcis én `booking_confirmation`-besked. En unik constraint på `(ticket_id, kind)` for bookingbekræftelsen forhindrer dubletter ved samme registrering. SMTP sker efter commit. En mailfejl ændrer kun mailstatus, ikke booking eller kalender.

## Kalender og vejledende kapacitet

API'et returnerer separate lag: ønsket/alternativ periode, egne aktuelle gruppebookinger og fiktive kildebegivenheder. En aflyst booking returneres ikke som gældende begivenhed. Egne bookinger er en delmængde af medlemmets samlede bookinger og beviser ikke resterende plads.

Demokilden har eksplicit daglig `free_beds` og dækning samt `snapshot_at`/`valid_until`. Ved gyldig fuld dækning og nok senge hver nat er indikationen `sufficient`; kendt underskud giver `insufficient`; ellers `unknown` med årsagskode. Uden forbindelse, efter udløb eller ved kildefejl er den altid ukendt. Alternativ periode vurderes selvstændigt. Generiske begivenheder indgår ikke som sengetal.

Snapshot gyldigt i fem minutter er en teknisk demoværdi. Genhentning sker ved tilslutning, eksplicit refresh og åbning af tilsluttet kalender; mislykket refresh markeres, og gammel kilde må ikke præsenteres som frisk. Registrering i appen skriver ikke til demokilden eller et rigtigt PMS. Egne bookinger trækkes derfor ikke mekanisk fra kildens ledige senge, hvilket ellers kan dobbeltfratrække. Simulationen er tydeligt mærket som fiktiv og vejledende.

## Indeks, integritet og datalivscyklus

- Indeks på `Ticket(member_site_id, state, created_at, id)`, `Inquiry(received_at, group_type)`, `MailMessage(ticket_id, created_at, id)`, kendte internet-ID'er og `Booking(member_site_id, arrival, departure)`. Ticket skal derfor også have `created_at`. Tilføj kun flere efter måling; ingen partitionering/materialiseret warehouse til denne volumen.
- Fremmednøgler og unikhedsregler beskytter relationer. Kontoens sted og bookingers tværgående relationer får DB-checks, hvor muligt. Services validerer regler, der kræver flere rækker, inden for samme transaktion.
- Slette-/anonymiseringsfunktionen skal efter Danhostels godkendte periode fjerne kontaktfelter, snapshot, rå MIME, mailtekster, emner og eventuelle personfelter i fejlposter. Aggregerede tællere må kun bevares uden personkobling. G-RETENTION blokerer fastsættelse af en virkelig frist; denne plan ændrer ikke FR-024/SC-008.
- Historiske Excel-data er ikke seeddata. Fiktive testkonti og kalender-/mailfixtures kan nulstilles særskilt. Databasebackup kan indeholde samme følsomme data som databasen og omfattes af den senere godkendte drifts-/opbevaringspolitik.

## Implementeringsnoter (2026-12-08)

Noterne beskriver, hvordan den faktiske implementering forholder sig til den planlagte model. De ændrer ingen godkendte beslutninger.

- `MailMessage` og `SendAttempt` er oprettet i US1 (migration `0001`), fordi formularmailen skal gemmes sammen med ticketen (T022). `MailboxReceipt` og `DemoCalendarConnection` er oprettet i US2 (migration `0002`). `Booking` er oprettet i US3 (migration `0003`).
- Indgående kundesvar har mailtypen `customer_reply`, da tabellen ovenfor ikke nævner en type for indgående mails.
- `Session.csrf_token_hash` gemmes, men kontrollen sker ved at genberegne tokenet med HMAC ud fra sessionscookien og serverhemmeligheden, som beskrevet under `Session`.
- Ticketreferencen dannes af databasen som `DH-` + seks cifre fra en sekvens.
- `MailboxReceipt` har desuden `reason_code` (fx `sender_mismatch`, `ambiguous_reference`, `too_large`, `duplicate`) som den tekniske årsagskode, mailkontrakten beskriver. Checkpointet pr. postkasse er højeste behandlede UID for den aktuelle UIDVALIDITY; der er ingen separat checkpointtabel.
- API'et viser indgående kundesvar (`customer_reply`) som `kind: "dialogue"` med `direction: "incoming"`, fordi kontraktens `Message.kind` ikke har en særskilt type for indgående mails. Intern `outbound/inbound` vises som `outgoing/incoming`.
- `DemoCalendarConnection.snapshot` (JSONB) indeholder dækningsperiode, frie senge pr. nat og fiktive begivenheder. `source_error` markerer en mislykket genhentning; det gamle snapshot præsenteres da ikke som friskt.
- `Booking` refererer til `tickets(id, inquiry_id, member_site_id)` med en sammensat fremmednøgle, så ticket, forespørgsel og sted altid stemmer sammen. `MailMessage` har `booking_arrival`/`booking_departure` som bekræftelsens datosnapshot; en unik delindeks sikrer højst én `booking_confirmation` pr. ticket.
- **Visningsstatus »Ny« / »Sendt tilbud« (styling-iterationen, afventer gruppens godkendelse):** medlemmets `TicketSummary`/`TicketDetail` har feltet `offer_sent` (mindst ét `offer` med status `sent`), og ticketlisten kan filtreres med `offer_sent`. Det er kun en visning af åbne tickets; `Ticket.state` er uændret (`open`), tilbud ændrer stadig ikke tilstand, og hovedkontorets svar indeholder ikke feltet (FR-019).

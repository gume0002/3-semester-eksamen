# Analyse- og CSV-kontrakt

**Spor:** FR-019/020/022–024, SC-005/007, KR-005. Én fælles backendfunktion beregner både HQ-dashboard og CSV. Eksport kræver hovedkontorsession; medlemskonti afvises.

## Tælleregler

- Tælleenheden er den oprindelige `Inquiry`. Op til tre tickets må ikke gange efterspørgsel eller konvertering op.
- Periodefilter gælder `received_at`, aldrig bookingdato. API'et modtager inklusive `received_from` og eksklusive `received_to` som lokale datoer i Europe/Copenhagen; backend omsætter til korrekte UTC-grænser, også ved sommertid.
- Gruppér pr. modtagelsesmåned og gruppetype. De fire typer følger formularen uændret.
- `converted`: `first_confirmed_at` findes, også ved senere aflysning.
- `closed_without_booking`: kendt udfald, ingen tidligere booking, alle tickets afsluttet uden booking.
- `open`: kendt datagrundlag, ingen tidligere booking og mindst én åben ticket.
- `unknown`: manglende dokumenteret udfald. Kategorien er ikke det samme som en åben aktuel sag. Nye formularsager starter åbne; ukendt demonstreres i en særskilt fiktiv fixture og bruges ved historisk kildekritik.
- `demand = converted + closed_without_booking + open + unknown`.
- `denominator = converted + closed_without_booking`.
- `conversion_rate = converted / denominator`; null/tomt CSV-felt ved denominator 0. Vis »Kan ikke beregnes« i UI, ikke 0 %.
- `active_bookings` og `cancelled_bookings` kan vises særskilt som bookingstatus. Aflysning ændrer ikke den historiske konvertering.

Alle joins skal deduplikere på inquiry først. Hvis en senere opgørelse filtrerer efter modtagersted, bruges et eksistensfilter; modtagertal pr. sted kan ikke summeres til et globalt total, fordi samme forespørgsel kan være sendt til flere steder. Konvertering er her global pr. forespørgsel og type, ikke en ny definition af vinderrate pr. medlem.

## CSV-format

Endpoint: `GET /api/hq/analytics.csv`, samme datofiltre som dashboard. `Content-Type: text/csv; charset=utf-8`, UTF-8, RFC4180-kompatibel quoting, komma og ISO-datoer. Downloadnavn indeholder genereringstid uden kontaktdata. Én række pr. måned/type, inklusive nulrækker for de fire typer i valgte måneder. Felter:

| Felt | Type og betydning |
|---|---|
| `received_month` | `YYYY-MM-01`, lokal modtagelsesmåned |
| `group_type` | Én af de fire tekniske typekoder |
| `demand` | Heltal ≥ 0 |
| `converted` | Heltal ≥ 0, inkl. senere aflyste |
| `closed_without_booking` | Heltal ≥ 0 |
| `open` | Heltal ≥ 0 |
| `unknown` | Heltal ≥ 0 |
| `denominator` | Heltal ≥ 0 |
| `conversion_rate` | Decimaltal 0–1 med punktum eller tomt ved nulnævner |
| `active_bookings` | Heltal ≥ 0 |
| `cancelled_bookings` | Heltal ≥ 0 |
| `generated_at` | UTC ISO-tidsstempel for snapshot |
| `dataset_kind` | `fictional_operational_demo` |

Ingen fritekst, kundemail, gruppenavn, tilbud, mailhistorik, sessionsoplysninger eller passwords. Et enkelt DB-snapshot/read-only-transaktion holder tællere konsistente under eksport. Dashboardets `generated_at` og sidste vellykkede hentning gør friskhed synlig; CSV opdateres ikke efter download.

## Tableau og datakvalitet

Tableau importerer CSV som tekstfil og bruger SUM af tællere. Konvertering over flere måneder beregnes som `SUM(converted) / SUM(denominator)`, aldrig gennemsnittet af månedsprocenter. Ved nulnævner skal visningen være ukendt/ikke beregnelig. Nyt udtræk + refresh kræves for nye driftsdata. Dashboard i appen genhenter hvert 30. sekund; Tableau gør det ikke automatisk i den valgte løsning.

Historisk Excel er en separat kilde. Dokumentér ark, år/periode, gruppetypefelter, eventuel rensning og kildebegrænsninger. Medlemsnavn i en kolonne beviser ikke booking; uden sikker forespørgsel–booking-kobling må historisk konvertering ikke konstrueres. Historisk analyse og den fiktive CSV får tydelige kildeetiketter og blandes ikke til én tilsyneladende virkelig population.

Eksporterede filer er selvstændige kopier, der ikke tilbagekaldes ved logout. Gruppens analysemappe og rapport skal fortsat overholde Constitution V. Det anonymiserede historiske 2023-datasæt må blive i repoet som aftalt; dette giver ikke tilladelse til at tilføje personhenførbare rådata.

## Kontrolfixture

Seks fiktive inquiries i samme måned/type: to konverterede, to lukkede uden booking, én åben, én ukendt. Én konverteret kan være aflyst. Hver kan have flere modtagere. Resultat: demand 6, converted 2, closed_without 2, open 1, unknown 1, denominator 4, conversion_rate 0.5. Dashboard og CSV skal være identiske. En tom/ukendt gruppe har null-rate, og en booking registreret i april på en martsforespørgsel tæller i marts.

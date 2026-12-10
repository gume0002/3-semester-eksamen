# Validering: fiktiv belastningsfixture (T060, delvist) – 2026-12-10

**Branch:** `us-t060-performancefixture`. Kun fiktive data.

## Hvad er bygget

| Del | Hvor |
|---|---|
| Generator: ca. 3.000 fiktive forespørgsler over 12 måneder (dec. 2025 – nov. 2026) | `backend/app/demo/load_fixture.py` |
| Seed-profil til den almindelige stak | `python -m app.demo seed --profile load [--inquiries N]` |
| Fixture til belastningstesten (T060) | `tests/performance/seed_load.py` |
| Regeltest på 300 sager | `tests/integration/test_load_fixture.py` |

Sagerne oprettes og afgøres gennem de samme services som formularen og medlemmernes handlinger:
`inquiries.submit_inquiry` (forespørgsel, 1–3 tickets og formularmail i én transaktion) og
`bookings.register_booking`, `bookings.close_without_booking` og `bookings.cancel` (én vinder, søstertickets
lukkes med `booked_elsewhere`, én bookingbekræftelse, `first_confirmed_at` bevares ved senere aflysning).
Forretningsreglerne findes derfor kun i servicelaget (Constitution II). Servicerne har et valgfrit tidspunkt
`at`, som kun fixturen bruger til at lægge sagerne tilbage i tiden; API'et sender det aldrig. Mails gemmes som
sendt/modtaget historik i stedet for `pending`, så mailworkeren ikke sender testmails.

Generatoren er deterministisk (fast seed) og idempotent (fast idempotensnøgle pr. sag): en ny kørsel opretter kun
manglende sager og ændrer ingen eksisterende.

## Antagelser (projektgruppens, ikke Danhostels tal)

| Antagelse | Værdi |
|---|---|
| Forespørgsler pr. år | 3.000 (spec'ens dimensionering, KR-004) |
| Steder pr. forespørgsel | 1 / 2 / 3 = 40 / 35 / 25 % |
| Stedstørrelse | 6 store (ca. 250 tickets/år, jf. Esbjergs skøn), 14 mellemstore, 30 små |
| Gruppetyper | lejrskole 45 %, sport 20 %, gruppe 20 %, møde og kursus 15 %, med sæsonprofil pr. type |
| Booket andel af afgjorte | lejrskole 45 %, sport 35 %, gruppe 40 %, møde og kursus 30 % (**opfundet**) |
| Ukendt udfald | 2 % |
| Åbne | 55 % af sager modtaget de sidste 45 dage, ellers 2 % |
| Senere aflysning | 8 % af bookinger |

Konverteringen i dashboard og Tableau gengiver kun disse antagelser og er ikke et resultat om Danhostel (FR-024).

## Resultat af fuld kørsel (Docker-testprofilen, 3.000 sager)

| Mål | Værdi |
|---|---|
| Tid | ca. 20 sekunder |
| Forespørgsler / tickets / mails | 3.000 / 5.529 / 13.486 |
| Tickets pr. stort sted | 218–273 (Esbjerg 253) |
| Tickets pr. lille sted | ned til 53 |
| Efterspørgsel pr. måned | 131 (juli) – 329 (maj) |
| Udfald | booket 1.080, afsluttet uden booking 1.607, åbne 256, ukendt 57 |
| Konvertering i alt | 1.080 / 2.687 = 40,2 % |
| Aktive / aflyste bookinger | 990 / 90 |

## Tests

| Kørsel | Resultat |
|---|---|
| `tests/integration/test_load_fixture.py` (idempotens, 1–3 tickets, tidsrum, ingen `pending`-mails, bookingregler, analyse tæller hver forespørgsel én gang) | 5 passed |
| Fuld suite i Docker-testprofilen | 183 passed |
| Fuld fixture (kontrolfixture + 3.000 sager) i testdatabasen efter skiftet til services, sammenlignet med `analysis/tableau/systemets-csv.csv` | Alle 48 rækker fra fixturerne identiske (kun december 2026 med manuelle demosager adskiller sig) |

## Belastningsprøve

Fixturen bruges af belastningstesten `tests/performance/test_read_endpoints.py` (51 samtidige brugere). Resultatet
(T061) står i [performance.md](performance.md).

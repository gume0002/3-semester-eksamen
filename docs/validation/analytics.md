# Validering: US5 – dashboard, CSV og Tableau (2026-12-09)

**Branch:** `us5-dashboard-og-tableau` (bygger på `us4-hovedkontor-overblik`, PR #11)
**Opgaver:** T048–T055. Kun fiktive data.

## 1. Hvad er bygget

| Del | Hvor | Krav |
|---|---|---|
| Én fælles analysetjeneste på forespørgselsniveau (én SQL-sætning = konsistent snapshot) | `services/analytics.py`, `data/repositories/analytics.py` | FR-022–023, SC-005 |
| HQ-dashboard-endpoint med filtre (dansk lokal dato, gruppetype) | `api/hq_analytics.py` (`GET /api/hq/dashboard`) | T050 |
| CSV-eksport fra samme tjeneste (UTF-8, RFC 4180, kun tællere) | `GET /api/hq/analytics.csv` | T051, FR-024 |
| Dashboard i frontend: nøgletal, tabel pr. måned/type, CSV-knap, opdatering hvert 30. s og tydelig markering af gamle data ved fejl | `frontend/js/hq-dashboard.js` | T052, KR-005 |
| Kontrolfixture (seks fiktive sager) som seed-profil | `demo/analytics_fixture.py`, `python -m app.demo seed --profile analytics` | SC-005 |
| Tableau-vejledning, beregnede felter og kontrol-CSV | `analysis/README.md`, `analysis/tableau/` | T053 |
| Det historiske datasæt: ark, felter, rensning og grænser | `analysis/historical-data.md` | T054 |

## 2. Testresultater

| Kørsel | Resultat |
|---|---|
| Fuld suite i Docker-testprofilen | **175 passed** |
| Kontrolfixture via app (dashboard) | demand 6, converted 2, closed 2, open 1, unknown 1, denominator 4, rate 0,5, aktive 1, aflyste 1 |
| Samme fixture via CSV ([analysis/tableau/kontrolfixture.csv](../../analysis/tableau/kontrolfixture.csv)) | Identiske tal; tom `conversion_rate` for typer/måneder uden afgjorte sager |

| Krav (contracts/analytics.md) | Test |
|---|---|
| Seks-sags-fixture giver kontraktens tal | `test_seks_sags_fixture_giver_kontraktens_tal`, `test_dashboard_viser_kontraktens_tal_med_deduplikering` |
| Flere tickets tæller én gang (12 tickets → 6 forespørgsler) | `test_dashboard_viser_kontraktens_tal_med_deduplikering` |
| Booking i april tæller på martsforespørgslen | samme test (april-filter giver 0) |
| Aflysning fjerner ikke konverteringen | fixture: én aflyst, stadig 2 konverterede |
| Nulnævner → ingen rate (»Kan ikke beregnes«, tom CSV-celle) | `test_nulnaevner_giver_ingen_rate_og_alle_typer_faar_nulraekker`, browsertest |
| Måned i Europe/Copenhagen (sommertid) | `test_maaned_er_dansk_modtagelsesmaaned` |
| Total = sum af tællere, ikke gennemsnit af månedsprocenter | `test_samlet_rate_er_sum_ikke_gennemsnit_af_maaneder` |
| CSV = dashboard, samme filtre, RFC 4180, ingen persondata | `test_csv_og_dashboard_er_identiske`, `test_csv_indeholder_ingen_persondata`, `test_csv_er_rfc4180_og_kun_taellefelter` |
| Kun HQ; medlem 403, ikke logget ind 401 | `test_kun_hovedkontoret_har_adgang` |
| Dashboard viser friskhed og markerer gamle data ved fejl | `tests/browser/test_hq_dashboard.py` |

## 3. Tableau-kontrol (T055) – udført 2026-12-11

Udført i Tableau Public med projektmappen `analysis/tableau/Danhostel-analyse.twb` (PR #16), hvor datakilden var
`kontrolfixture.csv` i stedet for systemets udtræk. Fremgangsmåde:

1. Importér [analysis/tableau/kontrolfixture.csv](../../analysis/tableau/kontrolfixture.csv) som beskrevet i [analysis/README.md](../../analysis/README.md).
2. Opret feltet `Konvertering` fra [calculated-fields.md](../../analysis/tableau/calculated-fields.md).
3. Kontrollér for lejrskole, marts 2026: `SUM(Demand)` = 6, `SUM(Converted)` = 2, `SUM(Denominator)` = 4, `Konvertering` = 50 %.
4. Kontrollér, at alle andre typer og april viser tom konvertering (ikke 0 %), og at kilden vises som »Fiktive demodata«.
5. Udfyld tabellen herunder og vedlæg et skærmbillede.

| Kontrol | Forventet | Faktisk i Tableau |
|---|---|---|
| Efterspørgsel lejrskole, marts 2026 | 6 | 6 ✅ |
| Konvertering lejrskole, marts 2026 | 50 % | 50,0 % (2 af 4 afgjorte) ✅ |
| Konvertering sport, marts 2026 | tom | tom – ingen søjle for sport, gruppe og møde og kursus ✅ |
| Samlet konvertering marts–april | 50 % | 50,0 % (»I alt«) ✅ |
| Åbne / ukendt udfald | 1 / 1 | 1 / 1 ✅ |

![Tableau-dashboard med kontrolfixturen](tableau-kontrol-t055.png)

**Flere modtagere:** Fixturen har 12 tickets fordelt på 6 forespørgsler. Backend tæller pr. forespørgsel, før tallene
lægges i CSV'en, og Tableau lægger kun tællerne sammen. Tableau viser derfor 6 og ikke 12, og konverteringen er
SUM(booket) ÷ SUM(afgjorte) = 2 ÷ 4. Den aflyste booking tæller stadig som konverteret. Kildelinjen viser »Fiktive
demodata«.

## 4. Afvigelser og beslutninger

Ingen godkendte krav er ændret.

- **Måneder i udtrækket:** med datofilter vises alle måneder i perioden; uden filter fra første til sidste måned med data,
  uden huller. Alle fire typer vises altid (nulrækker), medmindre der filtreres på type. Perioden er højst 120 måneder.
- **Konsistent snapshot:** sikres ved at hente alle tællere i én SQL-sætning (PostgreSQL ser ét øjebliksbillede pr. sætning)
  i stedet for en særskilt read-only-transaktion.
- **Kontrolfixturen** sætter modtagelsestid og »ukendt udfald« direkte i databasen, fordi de ikke kan opstå gennem API'et.
  Alt andet (formular, booking, lukning, aflysning) oprettes gennem de almindelige services.
- **Historiske data:** typemapping (T068) og vurdering af navnekolonnen (T067) er **ikke** besluttet; forslag står i
  [analysis/historical-data.md](../../analysis/historical-data.md).

# Analyse og Tableau

Mappen beskriver, hvordan hovedkontorets tal fra systemet bruges i Tableau, og hvordan det historiske datasæt
kan bruges. To kilder holdes adskilt og blandes aldrig til én population:

| Kilde | Hvad | Etiket |
|---|---|---|
| **Systemets CSV-udtræk** (`/api/hq/analytics.csv`) | Fiktive driftsdata fra demoen: efterspørgsel og udfald pr. modtagelsesmåned og gruppetype | `dataset_kind = fictional_operational_demo` |
| **Historisk Excel** (`danhostelbookingdata/`) | Danhostels egne opgørelser 2015–2026 over forespørgsler pr. type og sted | »Historisk, Danhostel« – se [historical-data.md](historical-data.md) |

## 1. Hent udtrækket

1. Log ind som `hovedkontor@danhostel.dk` og åbn **Dashboard**.
2. Vælg evt. gruppetype og periode (datoer er danske lokale datoer; »til« er ikke inklusiv).
3. Klik **Hent CSV til Tableau**. Filen hedder `danhostel-analyse-<UTC-tid>.csv` og indeholder præcis de tal, dashboardet viser.

CSV'en er UTF-8, kommasepareret (RFC 4180) med én række pr. måned og gruppetype – også rækker med 0, så tidsaksen er
sammenhængende. Den indeholder kun tællere: ingen navne, kontaktoplysninger, mails eller tilbud. Felterne er beskrevet i
[contracts/analytics.md](../specs/001-danhostel-gruppeforespoergsler/contracts/analytics.md).

En CSV er et øjebliksbillede. Nye data kræver et nyt udtræk og »Refresh« i Tableau (dashboardet i appen opdaterer selv hvert 30. sekund).

## 2. Projektmappen

[`tableau/Danhostel-analyse.twb`](tableau/Danhostel-analyse.twb) læser den faste fil `tableau/systemets-csv.csv`.
Opdatering: hent CSV'en fra dashboardet, gem den som `analysis/tableau/systemets-csv.csv` (erstat), og vælg
**Data → Systemets CSV (fiktive demodata) → Extract → Refresh**.

Projektmappen bruger relative stier: CSV'en og extractet (`systemets-csv.hyper`) skal ligge i samme mappe som
`Danhostel-analyse.twb`. Så kan alle i gruppen åbne den fra deres egen kopi af repoet. Udgiv aldrig til Tableau
Public. I Tableau Public betyder **Cmd+S / Save to Tableau Public** netop at udgive, så luk login-vinduet, hvis det
dukker op. Er projektmappen ændret og gemt i Tableau, så tjek før commit, at der ikke er kommet en fuld sti ind:
`grep -n "/Users/" analysis/tableau/Danhostel-analyse.twb` skal ikke give noget.

Dashboardet **Gruppeforespørgsler** følger Danhostels designguide: Asul til overskrifter, Readex Pro til tekst,
nøgletal på Svale-sort med etiketter i Varm ler, og baggrund i en lys Varm ler. Hver gruppetype har sin egen
brandfarve, den samme i alle grafer: Lejrskole = Havblå, Gruppe = Lerrød, Sport = Støvgrøn, Møde og kursus =
Himmelblå. Farverne er gjort lidt lysere eller mørkere end i guiden, så de også kan skelnes af farveblinde
(mindste ΔE 11,8 ved protan, deutan og tritan, mindst 15,9 ved normalt syn). Gruppetypen står desuden altid som
tekst, så farven er aldrig eneste kendetegn. Graferne er valgt efter reglerne for datavisualisering:

| Del | Form | Hvorfor |
|---|---|---|
| Nøgletal | Fire tal: forespørgsler, konvertering (x af y afgjorte), åbne, ukendte | Åbne og ukendte vises særskilt (FR-023) |
| Efterspørgsel pr. måned og gruppetype | Små multipler med fælles akse | Fire serier i ét diagram ville overlappe; hver gruppetype får sit eget panel |
| Konvertering pr. gruppetype | Rangerede vandrette søjler, stiplet linje for i alt | Sammenligning af størrelser; i alt = SUM/SUM, ikke gennemsnit af procenter |
| Konvertering pr. modtagelsesmåned | Én linje med stiplet linje for i alt | Udvikling over tid |
| Kontroltabel (eget ark) | Tabel med alle tællere | Tabelvisning og T055-kontrol |

Tidsgraferne viser kun afsluttede måneder (måneden for udtrækket udelades). Nøgletallene dækker hele udtrækket og er
de samme som i hovedkontorets dashboard. Skrifttyperne Asul og Readex Pro (SIL OFL) skal være installeret på
computeren, ellers bruger Tableau en standardskrift. De ligger i `frontend/vendor/fonts/` som web-skrifttyper
(.woff2); hent dem som .ttf fra Google Fonts, installer dem, og genstart Tableau.

## 3. Import af en ny CSV i en tom projektmappe

1. **Connect → To a File → Text file**, vælg CSV'en.
2. Kontrollér datatyper: `received_month` = *Date*, `group_type` og `dataset_kind` = *String*, tællere = *Number (whole)*,
   `conversion_rate` = *Number (decimal)* (tomme celler bliver *Null*), `generated_at` = *String* (felterne
   `Afsluttet måned` og `Udtræk genereret` læser det som tekst).
3. Opret de beregnede felter i [tableau/calculated-fields.md](tableau/calculated-fields.md).
4. Brug altid **SUM** af tællerne. Brug **aldrig** `conversion_rate`-kolonnen direkte på tværs af måneder eller typer.

## 4. Regnereglen, der skal bruges

```
Konvertering = SUM(converted) / SUM(denominator)      (tom, hvis SUM(denominator) = 0)
denominator  = converted + closed_without_booking      (åbne og ukendte indgår ikke)
```

Eksempel: marts 1 af 1 (100 %) og maj 0 af 3 (0 %) giver **25 %** samlet – ikke 50 % (gennemsnittet af procenterne).

Hver forespørgsel tæller én gang, uanset hvor mange steder den er sendt til, og altid i den måned den blev modtaget.
En senere aflysning fjerner ikke konverteringen (`converted` inkluderer aflyste; se `cancelled_bookings`).

## 5. Kontrol

[tableau/kontrolfixture.csv](tableau/kontrolfixture.csv) er et udtræk af analysens fiktive kontrolfixture
(`python -m app.demo seed --profile analytics`). I Tableau skal den give: efterspørgsel 6, booket 2, afsluttet uden
booking 2, åbne 1, ukendt 1, nævner 4 og konvertering 50 % for lejrskole i marts 2026 – og »tom« konvertering for alle
andre typer og for april. Resultatet registreres i [docs/validation/analytics.md](../docs/validation/analytics.md).

## 6. Fiktiv belastningsfixture (mere data i Tableau)

`python -m app.demo seed --profile load` opretter ca. 3.000 fiktive forespørgsler over 12 måneder (december 2025 –
november 2026) på de 50 demo-steder. Så har dashboardet og CSV'en en hel årsprofil med sæsonudsving, alle fire
gruppetyper, flere steder pr. forespørgsel, åbne og ukendte sager og senere aflysninger.

**Alle fordelinger er projektgruppens antagelser**, beskrevet i
[`backend/app/demo/load_fixture.py`](../backend/app/demo/load_fixture.py) og
[docs/validation/load-fixture.md](../docs/validation/load-fixture.md):

| Antagelse | Værdi | Grundlag |
|---|---|---|
| Forespørgsler pr. år | 3.000 | Spec'ens dimensionering (2.000–3.000) og KR-004 |
| Tickets pr. stort sted pr. år | ca. 250 | Esbjergs mundtlige skøn i interview |
| Steder pr. forespørgsel | 1 / 2 / 3 = 40 / 35 / 25 % | Antagelse |
| Andel afgjorte, der bliver booket | lejrskole 45 %, sport 35 %, gruppe 40 %, møde og kursus 30 % | **Opfundet** – ingen kendte tal |

Konverteringen i Tableau viser derfor kun det, vi selv har lagt ind. Den viser, at systemet og beregningen virker
på en realistisk datamængde, **ikke** hvordan Danhostels konvertering faktisk er. Brug ikke tallene som resultat i
rapporten uden dette forbehold.

## 7. Datakildegrænser

- Systemets tal er **fiktive demodata**. De viser, at beregningen virker, ikke Danhostels virkelige konvertering.
- Det historiske datasæt indeholder **ingen bookingudfald og ingen datoer pr. forespørgsel**. Historisk konvertering
  og måneds-trends kan derfor ikke beregnes og må ikke konstrueres. Se [historical-data.md](historical-data.md).

## 6. Alternativ projektmappe med Danhostels egne data

`tableau/historisk/Danhostel-historisk.twb` er en **separat** projektmappe bygget på det historiske Excel-datasæt
(2015–2026) i stedet for systemets fiktive tal. Gruppen kan vælge, hvilken af de to der bruges. De blandes aldrig.

| Fil | Indhold |
|---|---|
| `scripts/rens_historisk.py` | Rensescript: læser Excel, fjerner navnekolonnen, sum- og totalrækker og skriver kun optællinger |
| `tableau/historisk/historisk-forespoergsler.csv` | Forespørgsler pr. år, type og antal steder, forespørgslen er sendt til |
| `tableau/historisk/historisk-steder.csv` | Forespørgsler pr. år, type og vandrerhjem |
| `tableau/historisk/*.hyper` | Tableau-udtræk af de to CSV'er |

Dashboardet viser forespørgsler i alt, andel sendt til flere steder, antal vandrerhjem, forespørgsler pr. år for hver
af de seks typer (små multipler i Havblå), de 10 mest efterspurgte vandrerhjem og hvor mange steder hver forespørgsel
sendes til. Typerne vises med navn og én farve, fordi seks brandfarver ikke kan skelnes sikkert ved farveblindhed, og
fordi mappingen til formularens fire typer ikke er besluttet (T068).

**Personoplysninger:** Skole- og gruppenavne læses kun for at afgøre, om en række er en forespørgsel, og skrives aldrig
ud. Filerne indeholder kun år, type, vandrerhjem og antal. Scriptet afviser output med andre tekstfelter.

**Begrænsninger:** kun årstal (ikke afklaret om kalender- eller skoleår) og intet bookingudfald – konvertering og
måneds-trends kan ikke vises. Kun værdien `1` tolkes som »sendt til stedet«; andre værdier vises som ukendte markeringer.
Rækker med navn, men uden `1`, tæller som forespørgsel med »0« steder.

Genskab filerne: `python analysis/scripts/rens_historisk.py` (kræver `openpyxl`) og åbn derefter `.twb`-filen i
Tableau Public, gem kun lokalt (ikke Cmd+S, som udgiver).

# Beregnede felter og ark i `Danhostel-analyse.twb`

Felterne ligger allerede i projektmappen. Tabellen er til dokumentation og til at genskabe dem i en tom
projektmappe (**Analysis → Create Calculated Field**). De forudsætter CSV'en fra `/api/hq/analytics.csv`
(se [contracts/analytics.md](../../specs/001-danhostel-gruppeforespoergsler/contracts/analytics.md)).

| Navn | Formel | Bemærkning |
|---|---|---|
| `Konvertering` | `IF SUM([denominator]) = 0 THEN NULL ELSE SUM([converted]) / SUM([denominator]) END` | Procent. Null vises som »Kan ikke beregnes«, aldrig 0 %. |
| `Konvertering i alt` | `MIN({FIXED : SUM([converted])}) / MIN({FIXED : SUM([denominator])})` | Samlet konvertering for hele udtrækket. Bruges som stiplet »I alt«-linje. Vægtet (SUM/SUM), ikke gennemsnit af procenter. |
| `Konvertering (tekst)` | `IF SUM([denominator]) = 0 THEN "Kan ikke beregnes" ELSE REPLACE(STR(ROUND(100 * SUM([converted]) / SUM([denominator]), 1)), ".", ",") + " %  (" + STR(SUM([converted])) + " af " + STR(SUM([denominator])) + " afgjorte)" END` | Tooltip, så nævneren altid kan ses. |
| `Gruppetype` | `CASE [group_type] WHEN "lejrskole" THEN "Lejrskole" WHEN "sport" THEN "Sport" WHEN "gruppe" THEN "Gruppe" WHEN "moede_og_kursus" THEN "Møde og kursus" END` | Dansk visningsnavn. Har en fast farve pr. type (se nedenfor). |
| `Afsluttet måned` | `[received_month] < DATETRUNC('month', DATEPARSE('yyyy-MM-dd', LEFT([generated_at], 10)))` | Filter på tidsgraferne. Udtrækkets egen måned er ikke slut og ville ligne et fald. |
| `Kilde` | `IF [dataset_kind] = "fictional_operational_demo" THEN "Fiktive demodata fra systemets CSV-udtræk" ELSE "Ukendt kilde" END` | Vises på dashboardet, så kilden altid er synlig (FR-024). |
| `Udtræk genereret` | `"Udtræk genereret " + REPLACE(LEFT(MAX([generated_at]), 16), "T", " ") + " UTC"` | Viser, hvor frisk udtrækket er. |

Brug aldrig gennemsnittet af `conversion_rate`-kolonnen. Den er kun med til kontrol række for række.

## Ark

| Ark | Indhold |
|---|---|
| KPI Forespørgsler / Konvertering / Åbne / Ukendt | Ét tal hver for hele udtrækket. Konverteringen viser også »x af y afgjorte«. Åbne og ukendte vises særskilt, fordi de ikke indgår i konverteringen (FR-023). |
| Efterspørgsel pr. måned | Små multipler: ét arealdiagram pr. gruppetype med fælles y-akse. Kun afsluttede måneder. |
| Konvertering pr. gruppetype | Vandrette søjler sorteret efter konvertering, akse fra 0 %, stiplet linje for »I alt«. |
| Konvertering pr. måned | Én linje pr. modtagelsesmåned med stiplet linje for »I alt«. Kun afsluttede måneder. |
| Kontroltabel | Alle tællere pr. måned og gruppetype. Bruges til T055-kontrollen mod hovedkontorets dashboard. |
| Datakilde | Kilde og udtrækstidspunkt (øverst på dashboardet). |

Dashboardet **Gruppeforespørgsler** samler nøgletal, de tre grafer, datakilden og en note om regnereglen.

## Farver og skrift (Danhostels designguide)

| Brug | Farve |
|---|---|
| Lejrskole | `#255a6e` (Havblå, mørkere) |
| Gruppe | `#e79475` (Lerrød, lysere) |
| Sport | `#7f7d68` (Støvgrøn, mørkere) |
| Møde og kursus | `#95aecf` (Himmelblå, mere mættet) |
| Linje for konvertering pr. måned | `#497d92` (Havblå) |
| Tekst, »I alt«-linjer og nøgletalsfelter | `#323a38` (Svale-sort) |
| Etiketter på nøgletal / undertekst | `#d1b49e` (Varm ler) / `#b3c7e1` (Himmelblå) |
| Dashboardbaggrund / gitter | `#f7f1ec` / `#efe4da` (lys Varm ler) |

Gruppetypefarverne er gjort lidt lysere eller mørkere end i guiden, fordi Lerrød og Støvgrøn ellers ikke kan
skelnes ved rød-grøn-farveblindhed. Efter justeringen er mindste afstand ΔE 11,8 (OKLab × 100) ved protan,
deutan og tritan og 15,9 ved normalt syn. Gruppetypen står altid også som tekst, så farven er aldrig eneste
kendetegn. Skrift: Asul til overskrifter og Readex Pro til tekst (se [analysis/README.md](../README.md)).

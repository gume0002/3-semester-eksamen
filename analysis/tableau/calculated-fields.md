# Beregnede felter i Tableau

Kopiér felterne ind via **Analysis → Create Calculated Field**. De forudsætter CSV'en fra `/api/hq/analytics.csv`.

| Navn | Formel | Bemærkning |
|---|---|---|
| `Konvertering` | `IF SUM([Denominator]) = 0 THEN NULL ELSE SUM([Converted]) / SUM([Denominator]) END` | Formatér som procent. Null vises som »Kan ikke beregnes« (Format → Special Values → Text). |
| `Afgjorte` | `SUM([Closed Without Booking]) + SUM([Converted])` | Skal være lig `SUM([Denominator])`. |
| `Ikke afgjorte` | `SUM([Open]) + SUM([Unknown])` | Indgår ikke i konverteringen. |
| `Gruppetype (dansk)` | `CASE [Group Type] WHEN "lejrskole" THEN "Lejrskole" WHEN "sport" THEN "Sport" WHEN "gruppe" THEN "Gruppe" WHEN "moede_og_kursus" THEN "Møde og kursus" END` | Visningsnavn. |
| `Kilde` | `IF [Dataset Kind] = "fictional_operational_demo" THEN "Fiktive demodata" ELSE "Ukendt kilde" END` | Vis i titel/filter, så kilden altid er synlig. |

Feltnavnene kan variere en smule efter Tableaus automatiske navngivning (fx `Closed Without Booking`).

## Foreslåede ark

1. **Efterspørgsel pr. måned og type:** `MONTH(Received Month)` på kolonner, `SUM(Demand)` på rækker, `Gruppetype (dansk)` på farve.
2. **Konvertering pr. type:** `Gruppetype (dansk)` på rækker, `Konvertering` på kolonner, `Afgjorte` som label (så små nævnere ses).
3. **Udfaldsfordeling:** stablet søjle med `SUM(Converted)`, `SUM(Closed Without Booking)`, `SUM(Open)` og `SUM(Unknown)` (Measure Values).

Brug aldrig gennemsnittet af `Conversion Rate`-kolonnen; den er kun med til kontrol række for række.

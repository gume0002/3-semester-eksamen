# Det historiske datasæt (2015–2026)

**Fil:** `danhostelbookingdata/Danhostel resultater total 2023.xlsx` (filnavnet siger 2023, men filen dækker flere år).
**Status:** analysegrundlag – indlæses aldrig i systemet og blandes ikke med systemets fiktive driftsdata.
Undersøgt 2026-12-09 uden at udskrive navnekolonnen. Tallene herunder er rækkeantal pr. ark inkl. overskrifts- og
sumrækker og er derfor kun en størrelsesorden, ikke et renset antal forespørgsler.

## Ark og indhold

| Arktype | År | Indhold |
|---|---|---|
| Lejrskole | 2015–2026 | Én række pr. forespørgsel, ét felt pr. vandrerhjem (ca. 200–970 rækker pr. år) |
| Grupper / Gruppe | 2015–2026 | Samme opbygning (ca. 200–490 rækker pr. år) |
| Kursus | 2015–2026 | Samme opbygning (ca. 80–210 rækker pr. år) |
| Træningsophold | 2015–2026 | Samme opbygning (ca. 40–100 rækker pr. år) |
| Udenlandske | 2015–2026 | Samme opbygning (ca. 15–135 rækker pr. år) |
| Lej et vandrerhjem | 2015–2026 | Samme opbygning (ca. 5–30 rækker pr. år) |
| Danhostel.dk 2015–2021 | 2015–2021 | Webstatistik pr. produktkategori – ikke forespørgsler |
| Danhostel, Samlet ark, Omtale, Partnerskaber, Sidevisninger | – | Oversigter, PR, partnerskaber og trafik – ikke forespørgsler |

## Felter i forespørgselsarkene

- **Første kolonne:** skole- eller gruppens navn (fritekst).
- **Én kolonne pr. vandrerhjem** (ca. 50–60): markering af, at forespørgslen er sendt til stedet. Værdien er overvejende
  `1`, men der findes også `0`, andre tal og tekst, hvis betydning ikke er dokumenteret.
- **En sum-/totalrække** pr. ark (markeringer pr. sted), som skal udelades.
- **Ingen dato pr. forespørgsel** – kun årstallet i arknavnet (det er ikke afklaret, om det er kalender- eller skoleår).
- **Intet bookingudfald** og ingen kobling mellem forespørgsel og booking.

## Rensning før brug i Tableau

1. Brug kun de seks forespørgselsark.
2. Fjern overskrifts- og sumrækker samt tomme rækker.
3. **Fjern navnekolonnen** og omform til long-format: `år, arktype, sted, markering` (én række pr. forespørgsel × sted).
   Til efterspørgsel tælles forespørgsler (rækker), ikke markeringer, fordi én forespørgsel kan være sendt til flere steder.
4. Tolk kun `1` som »sendt til stedet«. Andre værdier registreres som »ukendt markering« og udelades eller vises særskilt.
5. Mærk alle rækker med kilden »Historisk, Danhostel«.

**Udført 2026-12-11:** `analysis/scripts/rens_historisk.py` følger trinene ovenfor og skriver aggregerede CSV'er til
`analysis/tableau/historisk/` (16.116 forespørgsler; 70 sumrækker og 3 totalrækker udeladt). Se README afsnit 6.

## Hvad datasættet kan og ikke kan bruges til

| Kan | Kan ikke |
|---|---|
| Efterspørgsel pr. år og type | Måneds- eller sæsontrends (ingen datoer) |
| Fordeling af forespørgsler pr. sted pr. år | Konverteringsrate eller bookingudfald (ingen udfald – må ikke konstrueres) |
| Sammenligning af typer over tid | Direkte sammenligning med systemets fire gruppetyper uden en aftalt mapping |

## Åbne punkter (gruppen)

- **Personoplysninger (T067):** Gruppen har tidligere vurderet datasættet som anonymiseret og godkendt det i repoet.
  Navnekolonnen indeholder skole- og gruppenavne. Gruppen bør bekræfte, at ingen af dem kan henføres til enkeltpersoner,
  og den rensede Tableau-fil må under alle omstændigheder ikke indeholde kolonnen.
- **Typemapping (T068):** Excel har seks typer, formularen fire. Et forslag – **ikke besluttet** – er:
  Lejrskole → `lejrskole`, Træningsophold → `sport`, Grupper → `gruppe`, Kursus → `moede_og_kursus`.
  *Udenlandske* og *Lej et vandrerhjem* har ingen direkte modpart og bør vises særskilt.
- **Markeringer:** betydningen af `0`, andre tal og tekst i stedkolonnerne bør afklares med Danhostel.

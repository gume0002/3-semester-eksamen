# Validering: styling efter Danhostels designguide (2026-12-10)

**Branch:** `styling` (bygger på `us5-dashboard-og-tableau`, PR #12). Kun fiktive data.
Designguiden er Danhostels private materiale. Den ligger kun lokalt (`design/` er gitignored) og citeres ikke her.

## 1. Hvad er lavet

| Område | Ændring |
|---|---|
| Farver | Brandfarverne som CSS-variabler. Varm ler og svalesort bærer udtrykket, himmelblå og støvgrøn bruges moderat, havblå, daggry rosa og lerrød kun som accent. |
| Typografi | Én fast skala: Asul Regular til alle overskrifter og nøgletal (20/26/32/40 px), Readex Pro Light til tekst og Regular til betjening (13/15/16 px). Etiketter i spærrede versaler. Skrifttyperne ligger lokalt (SIL OFL). |
| Logo | Svalesort primærlogo i varm ler-topbar (177 px synligt), hvidt logo på svalesort login-panel, bomærket som favicon. |
| Layout | Svalesorte paneler, pilleformede felter, himmelblå knapper og organiske hjørner som i guidens digitale eksempler. Én h1 pr. side. |
| Medlemmets forside | Velkomst med stedets navn, generisk illustration (egen SVG, ingen fotorettigheder) og nøgletal. Gruppeforespørgsler og kalender side om side. Valgte forespørgsler vises i hver sin farve, så overlap er let at se. |
| Status | Medlemmet ser *Ny*, *Sendt tilbud*, *Afsluttet uden booking*, *Booket* og *Aflyst*. |
| Standardtilbud | »Send standardtilbud« sender med ét klik et tilbud udfyldt fra forespørgslen med faste, markerede **eksempelpriser**. »Skriv til kunden« hopper til beskedfeltet. |
| Sprog | Brugerne ser »gruppeforespørgsel« alle steder (brugerflade, fejlbeskeder, nye mails). »Ticket« bruges kun internt i kode og dokumentation. |
| Driftsrettelser | `Cache-Control: no-cache` på frontendfiler (browsere viste gammel JavaScript efter opdatering). Login-grænsen i Nginx kan konfigureres (`LOGIN_RATE_PER_MINUTE`, demo 10/min, testprofil 600/min); Nginx-konfigurationen er nu en skabelon. |

## 2. Kontrol mod designguiden

| Krav i guiden | Kontrol | Resultat |
|---|---|---|
| Farvekoder og hierarki | Variabler med guidens HEX-koder; accentfarver kun til knapper, fremhævning og fejl | ✅ |
| Asul til overskrifter, Readex Pro til tekst og tabeller | Målt i browseren på alle sider (login, formular, forside, forespørgsel, kalender, HQ-oversigt, dashboard): kun Asul 400 og Readex 300/400 i skalaens størrelser | ✅ |
| Primærlogo mindst 170 px digitalt | Målt synligt logo: 177 px på både computer og mobil | ✅ |
| Lyst logo på mørk baggrund, aldrig svalesort på mørk | Hvidt logo på svalesort login-panel; svalesort logo på varm ler | ✅ |
| Respektafstand | Logoet står alene i topbaren med luft til etiketten | ✅ |
| Svalen alene, ingen mønstre | Svalen bruges kun som logo og favicon | ✅ |
| Tone of voice (varm, jordnær, ikke corporate) | Nye tekster: »Velkommen tilbage«, »Vi glæder os til at høre fra jer«, standardtilbuddet | ✅ |
| Billedstil | Intet foto uden rettigheder; generisk illustration i lyse, nordiske brandfarver | ✅ (pladsholder) |

**Kontrast (WCAG AA, 4,5:1 for normal tekst):** alle tekst/baggrund-kombinationer er målt. Den eneste under kravet var
svalesort på lerrød (4,27) på »Registrér aflysning«; knappen er ændret til lys daggry rosa med lerrød kant (13+:1).

## 3. Kontrol mod Spec Kit

| Krav | Kontrol | Resultat |
|---|---|---|
| Constitution I – branch, PR og fire reviews | Arbejdet ligger på `styling`; PR oprettes til review | ✅ |
| Constitution II – tre lag | `offer_sent` beregnes i data-/servicelaget; frontenden bruger kun REST-API'et | ✅ |
| Constitution IV – adgang efter rolle | Hovedkontorets svar indeholder hverken `offer_sent` eller tilbud (test) | ✅ |
| Constitution V – fiktive data, fortrolighed | Egen illustration, eksempelpriser markeret, designguiden ikke i repoet | ✅ |
| Data-model: tilbud ændrer ikke ticketens tilstand | »Sendt tilbud« er kun en visning; `Ticket.state` forbliver `open` (test) | ✅ |
| Data-model: ingen tilbudsprismotor; capability map: prissætning uden for scope | Standardtilbuddet har faste eksempelpriser i teksten – ingen beregning | ✅ |
| FR-010 – sende tilbud fra sagen | Standardtilbud og egne mails sendes via de eksisterende endpoints | ✅ |
| FR-009 – kapacitet vises som »ukendt« uden data | Uændret; »trafiklys« pr. forespørgsel er **ikke** bygget (afventer gruppen) | ✅ |
| Mailkontrakt – sendte mails uforanderlige | Ældre formularmails med »Ticket:« er ikke ændret | ✅ |
| KR-002 – automatiske tests | 178 tests består (bl.a. standardtilbud, `offer_sent`, rollegrænser) | ✅ |

## 4. Afvigelser, som gruppen skal godkende

1. **Kontraktændring:** `offer_sent` i medlemmets `TicketSummary`/`TicketDetail` og filteret `offer_sent` på
   `GET /api/member/tickets` (`contracts/openapi.json`, note i `data-model.md`).
2. **Standardtilbud med eksempelpriser** sendes med ét klik uden gennemsyn (brugerens valg). Priserne er ens for alle steder.
3. **Logofiler i det offentlige repo:** tre officielle logofiler fra designpakken ligger i `frontend/assets/brand/`.
4. **Login-grænse i testprofilen** er 600/min (demoen er uændret 10/min).

## 5. Ikke med

- »Trafiklys« for vejledende kapacitet pr. forespørgsel (kræver kontraktændring; afventer gruppen).
- Rigtige billeder af de enkelte vandrerhjem (kræver billeder, Danhostel har rettighederne til).

## 6. Hovedkontorets dashboard i samme udtryk som Tableau (2026-12-11)

Dashboardet (`frontend/js/hq-dashboard.js`, `frontend/js/charts.js`) bruger nu samme opbygning, farver og grafer
som Tableau-projektmappen (`analysis/tableau/calculated-fields.md`), så det kan ses, at de hænger sammen:

| Del | Udformning |
|---|---|
| Nøgletal | Svalesorte felter som i Tableau: forespørgsler i alt, konvertering (x booket af y afgjorte), åbne, ukendte. Afsluttet uden booking, aktive og aflyste bookinger står i en lysere række under. |
| Efterspørgsel pr. måned og gruppetype | Små multipler (ét arealdiagram pr. type, fælles y-akse) |
| Konvertering pr. gruppetype | Rangerede vandrette søjler, akse fra 0 %, stiplet »I alt«-linje |
| Konvertering pr. modtagelsesmåned | Én linje i Havblå med stiplet »I alt«-linje |
| Tabel | Alle tal pr. måned og type (tabelvisning) med fast overskriftsrække og rullefelt |

- **Farver pr. gruppetype** som i Tableau: Lejrskole `#255a6e`, Gruppe `#e79475`, Sport `#7f7d68`, Møde og kursus
  `#95aecf`. Typen står altid som tekst ved grafen, så farven er aldrig eneste kendetegn.
- **Graferne er tegnet som SVG i almindelig JavaScript** uden grafbibliotek, fordi research.md R4 kun tillader HTML,
  CSS og JavaScript uden frameworks og CDN. Hver graf har en tekstbeskrivelse (`aria-label`) og tooltip pr. punkt/søjle.
- **Samme regler som Tableau og CSV'en:** tallene kommer fra `/api/hq/dashboard`, graferne lægger kun tællerne
  sammen, og konvertering er SUM(booket) ÷ SUM(afgjorte). Tidsgraferne viser kun afsluttede måneder; nøgletal og
  »I alt« dækker hele den valgte periode.
- **Uændret:** filtre, CSV-link, hentning hvert 30. sekund, tidspunkt for seneste hentning og markering af gamle data
  ved fejl (KR-005). Browsertesten `tests/browser/test_hq_dashboard.py` består uændret.

# Danhostel gruppeforespørgsler Constitution

## Core Principles

### I. Fælles planlægning og fleksibelt ansvar

De fire gruppemedlemmer udarbejder Spec Kit-materialet sammen på én computer.
Udviklingsarbejdet SKAL foregå på branches. Arbejdet fordeles løbende og MÅ udføres
af forskellige gruppemedlemmer inden for samme funktionsområde. Der stilles ikke
krav om, at én person ejer eller implementerer et bestemt område alene.

Dette giver gruppen mulighed for at bidrage til det fælles repository uden en fast
opdeling efter personer, funktioner eller tekniske lag.

### II. Trelagsarkitektur med en modulopdelt backend

Systemet SKAL følge en trelagsarkitektur med tydeligt adskilte ansvarsområder:

- Brugerfladen viser data og håndterer brugerens interaktion med systemet.
- Forretningslaget håndterer systemets forretningsregler og arbejdsgange.
- Dataadgangslaget håndterer lagring og hentning af data.

Backend SKAL være én samlet applikation opdelt i moduler. Afhængigheder mellem
lagene SKAL pege fra brugerfladen mod forretningslaget og fra forretningslaget
mod dataadgangslaget. Brugerfladen MÅ IKKE tilgå databasen direkte, og
forretningsregler MÅ IKKE placeres alene i brugerfladen.

Denne opdeling gør ansvar og grænseflader tydelige og følger eksamensopgavens
udgangspunkt uden at indføre flere selvstændige backendservices.

### III. Dokumenteret kvalitet

Kritiske forretningsregler og relevante integrationer SKAL dækkes af automatiske
tests. Testene SKAL omfatte adgangskontrol, sammenhængen mellem forespørgsel,
tilbud og booking samt relevante fejlscenarier for de integrationer, der indføres.
Ændrede brugerflows SKAL desuden kontrolleres manuelt for de berørte brugerroller.

Testresultater SKAL dokumenteres, så gruppen kan underbygge løsningens kvalitet
og produktionsklarhed i projektets rapport. Der er ikke krav om, at alle tests
skrives før implementeringen.

### IV. Adgang efter rolle og medlemssted

Et medlem MÅ kun tilgå sager, der er knyttet til dets eget medlemssted.
Hovedkontoret MÅ se forespørgsler, status og bookingoplysninger på tværs af
medlemssteder. Tilbud og maildialog SKAL kun være tilgængelige for det relevante
medlem; hovedkontoret og andre medlemssteder MÅ IKKE få adgang til indholdet.

Adgangsbegrænsningerne SKAL håndhæves i backend og gælde for både brugerflade,
API og eventuelle eksportfunktioner. Automatiske tests SKAL kontrollere, at
brugere ikke kan hente tilbud, mails eller sager uden den nødvendige adgang.
Dette begrænser indblik til de oplysninger, der er nødvendige for hver rolle.

### V. Fiktive testdata og fortrolige analysedata

Udvikling, automatiske tests og demonstration SKAL bruge fiktive kunder, mails og
bookinger. Danhostels udleverede virkelige data SKAL bruges som kildemateriale
til projektets særskilte analyse og MÅ IKKE indgå som test- eller demodata.

Virkelige data SKAL behandles fortroligt og inden for det formål, Danhostel har
udleveret dem til. Personhenførbare rådata MÅ IKKE indgå i nye commits, offentlige
demoer eller testlogs. Analyse og rapportering SKAL anvende anonymiserede eller
aggregerede oplysninger, når identificering af personer ikke er nødvendig.
Kilde, bearbejdning og begrænsninger SKAL dokumenteres, så analyser kan forklares
og efterprøves uden at dele fortrolige rådata.

### VI. Ticketbaseret sagsbehandling med selvstændige medlemmer

Systemet SKAL være et fælles internt ticket management-system, som hovedkontoret
og medlemsstederne arbejder i. Kunden indsender den eksterne formular og bruger
sit eget mailprogram til maildialogen. Kunden SKAL IKKE have konto eller adgang
til det interne system. Mails, som kunden sender og modtager, SKAL indgå i
ticketens historik gennem systemets mailintegration.

En indsendt forespørgsel SKAL være fælles udgangspunkt for en separat ticket
hos hvert valgt medlemssted. Hver ticket SKAL samle stedets status, tilbud,
maildialog og registrerede udfald og kunne spores til den oprindelige forespørgsel.
Adgangen til ticketens oplysninger SKAL følge de aftalte rolle- og medlemsgrænser.

Systemet SKAL understøtte medlemmet med en automatisk, vejledende indikation af
kapacitet for det ønskede ophold. Medlemmet har fortsat ansvar for den endelige
kapacitetsvurdering, tilbudsgivning og videre kundedialog. Kapacitetsindikationen
MÅ IKKE i sig selv medføre reservation, accept, afslag eller pligt til at afgive
et tilbud. Kunden vælger det tilbud, vedkommende ønsker at gå videre med.
Et sendt tilbud MÅ IKKE alene registreres som en bekræftet booking. Dialogen
SKAL kunne fortsætte om alternative datoer, ændrede behov, detaljer og betaling.
Den foregår primært via mail, men kunden kan også kontakte medlemmet telefonisk.
Systemet SKAL understøtte registrering af booking eller afslutning uden booking
som udfald af medlemmets sagsbehandling.

## Projektrammer

### Valg af medlemssteder

Kunden SKAL vælge mindst ét og højst tre forskellige, gyldige medlemssteder ved
indsendelse af en gruppeforespørgsel. Backend SKAL validere denne grænse og
medlemsstedernes gyldighed, før forespørgslen accepteres. Forespørgsler uden
valgt medlemssted MÅ IKKE accepteres til efterfølgende manuel stedafklaring.

Forespørgslen SKAL distribueres parallelt til alle valgte medlemssteder på deres
angivne mailadresser og være tilgængelig som en ticket hos hvert sted. Hvert
medlem behandler sin ticket og sender selv tilbud eller afslag til kunden i en
separat mailtråd. Medlemmet kan foreslå alternative datoer eller tilpasninger,
hvis det ønskede ophold ikke kan tilbydes som forespurgt.

Mailhistorikken SKAL samles på den relevante ticket. Kundens valg af tilbud og
den efterfølgende dialog håndteres af det enkelte medlem.

### Mail som kommunikationskanal

Medlemmet SKAL kunne sende tilbud, afslag og efterfølgende mails fra
ticket management-systemet til kundens mailadresse. Kunden læser og besvarer
mailene i sit eget mailprogram. Kundens svar SKAL modtages via mailintegrationen
og knyttes til den relevante ticket og det relevante medlemssted. Både indgående
og udgående mails SKAL automatisk indgå i den samlede mailhistorik på ticketen.
Hovedkontoret bruger systemets overblik inden for de aftalte adgangsgrænser.

### Vejledende kapacitetsvisning

Systemet SKAL kunne vise medlemmet, om der er plads til det ønskede ophold,
ud fra tilgængelige kapacitetsdata. Indikationen er vejledende, og medlemmet
beslutter selv, om der sendes tilbud eller afslag, eller foreslås andre datoer
eller tilpasninger. Ledig kapacitet er ikke en automatisk accept eller booking.

Datakilde, beregningsregler og opdatering af kapacitet SKAL fastlægges i
specifikationen og planen. Hvis datagrundlaget ikke kan afgøre tilgængeligheden,
SKAL systemet vise den som ukendt frem for at angive ledig eller optaget kapacitet
uden grundlag.

### Backend

Backend SKAL implementeres i Python med FastAPI og følge den aftalte
trelagsarkitektur med én modulopdelt backend.

### REST-API og dokumentation

Brugerfladen SKAL kommunikere med backend gennem et REST-API. API-kontrakten
SKAL dokumenteres med OpenAPI og være tilgængelig gennem Swagger UI, så gruppen
og bedømmerne kan undersøge og afprøve endpoints. Dokumentationen SKAL beskrive
input, output, relevante statuskoder og autentificering og stemme overens med
implementeringen. Swagger UI erstatter ikke de krævede automatiske tests.

### Lokal kørsel og infrastruktur

Applikationen SKAL kunne bygges og startes lokalt med Docker og Docker Compose
på gruppens og bedømmernes computere ud fra en dokumenteret opsætning. Nginx
SKAL være fælles indgang, levere frontend og videresende API-kald til backend.
Database skal indgå i opsætningen; databasetype og produkt vælges og begrundes
i planlægningen.

Ekstern hosting er ikke et obligatorisk afleveringskrav. Et forslag til drift
og deployment SKAL dokumenteres. Lokal kørsel fritager ikke løsningen fra
eksamensopgavens krav om dokumenteret kvalitet og produktionsklarhed.

### Leverance og afklaringer til specifikation og plan

Leverancen SKAL understøtte forløbet fra automatisk registrering af forespørgsel
til tilbud, kundedialog og registreret udfald. Ved registrering af en bekræftet
booking SKAL kunden modtage en bekræftelse, og bookingen SKAL vises i en kalender.
Hovedkontoret SKAL have et overblik over status og udfald, herunder afslutninger
uden booking, inden for de aftalte adgangsgrænser.

Procesarbejdet SKAL beskrive AS-IS og BPMN TO-BE med obligatorisk medlemsvalg og
automatisk fordeling, så manuel stedafklaring og videresendelse bortfalder i TO-BE.
Arbejdet med datakilden og Tableau SKAL understøtte analyse af efterspørgsel over
tid og konvertering pr. forespørgselstype. Datagrundlagets begrænsninger SKAL fremgå.

Følgende detaljer SKAL afklares og dokumenteres i specifikationen og planen,
før de berørte funktioner implementeres:

- Hvordan formularer og mails integreres, hvordan mails knyttes til den korrekte
  ticket og medlemsindbakke, og hvordan integrationerne demonstreres i testmiljøet.
- Hvilke kapacitetsdata der er til rådighed, hvordan indikationen beregnes og
  opdateres, og hvordan manglende eller forældede data håndteres.
- Hvor booking registreres, hvilket system der er den autoritative registrering,
  og om kalenderen er intern eller synkroniseres med en ekstern kalender.
- Hvordan status og udfald håndteres på øvrige tickets, når kunden vælger et tilbud.
- Hvordan konvertering tælles og periodeafgrænses, herunder åbne forespørgsler,
  manglende udfald, flere modtagende steder og forskellen på historiske og fiktive data.

Disse afklaringer er åbne og MÅ IKKE behandles som allerede vedtagne løsninger.

### Loginmockup og demokonti

Login SKAL demonstreres med konti, der repræsenterer medlemssteder, og ét fælles
login til hovedkontorets side. Esbjerg bruges som eksempel på et medlemssted med
demooplysningerne `esbjerg@danhostel.dk` og adgangskoden `1234`. Systemets
medlemsbegreb MÅ IKKE begrænses til Esbjerg; der er flere medlemssteder.
Der er ikke vedtaget krav om personlige medarbejderkonti eller kontoadministration.

Demooplysningerne er til mockup og dokumenterer ikke i sig selv produktionssikker
autentificering. De aftalte adgangsgrænser mellem roller og medlemssteder består.

Backend SKAL kontrollere loginoplysninger og etablere en autentificeret session
eller tilsvarende autentificeringsmekanisme. Rolle og medlemssted SKAL knyttes til
den autentificerede konto og håndhæves ved adgang til beskyttede data. Valg af en
side eller et medlemssted i brugerfladen MÅ IKKE alene give adgang til data.
Automatiske tests SKAL kontrollere afvisning af ugyldigt login og uautoriseret
adgang, herunder forsøg på at hente andre medlemssteders beskyttede oplysninger.

## Udviklingsworkflow

Spec Kit udarbejdes i fællesskab, og udviklingsopgaver fordeles løbende på branches.

### Pull requests og review

Ændringer til `main` SKAL indgå via en pull request. Før merge SKAL alle fire
gruppemedlemmer have gennemgået og tilsluttet sig ændringerne. Forfatterens
tilslutning SKAL fremgå af pull requesten, og de tre øvrige gruppemedlemmer
SKAL hver reviewe og godkende den. Forfatterens tilslutning erstatter ikke de
øvriges review og godkendelse. Reglen sikrer fælles indsigt og kontrol med
ændringer i det fælles repository.

### Test før merge

Før en pull request merges til `main`, SKAL relevante automatiske tests bestå,
og manuel kontrol af ændrede brugerflows SKAL være gennemført. Pull requesten
SKAL angive, hvilke kontroller der er udført, og deres resultater. Fejl i de
relevante tests eller brugerflows SKAL rettes før merge.

### Dokumentation og færdigdefinition

Relevante Spec Kit-filer, API-dokumentation og kørevejledning SKAL opdateres i
samme pull request som den ændring, de beskriver. Ved ændrede krav eller design
SKAL de berørte specifikationer, planer og opgaver bringes i overensstemmelse
med implementeringen. Dokumentationskravet gælder de artefakter, ændringen berører.

En opgave er først færdig, når dens acceptkriterier er opfyldt, relevante
automatiske tests består, ændrede brugerflows er kontrolleret manuelt, og kode,
tests og relevant dokumentation stemmer overens. Kontroller og resultater SKAL
fremgå af pull requesten, og det aftalte review SKAL være gennemført før merge.
Ændringer i bygge- og kørselsopsætningen SKAL desuden verificeres med Docker Compose.

Væsentlige arkitekturbeslutninger SKAL dokumenteres med begrundelse og afvejninger.
Et beskrivende udvalg af væsentlige AI-prompts og gruppens vurdering af forslagene
SKAL bevares til rapporten i overensstemmelse med eksamensopgaven. Gruppen har
ansvaret for den leverede løsning og SKAL kunne forklare og efterprøve valgene.

## Governance

Constitutionen er gruppens fælles ramme for specifikationer, planer, opgaver,
kode og review. De underliggende artefakter SKAL følge dens regler.

Fremtidige ændringer i constitutionen SKAL godkendes af alle fire gruppemedlemmer
og indgå via en pull request. Den fælles godkendelse SKAL dokumenteres i pull
requesten, som også SKAL beskrive begrundelsen og konsekvenser for berørte
specifikationer, planer, opgaver og implementering. De samme krav om gennemgang
og godkendelse fra alle fire gruppemedlemmer gælder som for øvrige pull requests.

Constitutionen SKAL versioneres efter semantisk versionering: MAJOR ved ændring
eller fjernelse af grundlæggende regler, der bryder med tidligere krav; MINOR ved
nye eller væsentligt udvidede regler; PATCH ved præciseringer uden ændret betydning.
Reviews SKAL kontrollere overensstemmelse med constitutionen. Afvigelser SKAL
afklares gennem den fælles ændringsprocedure, før de indføres.

**Version**: 1.0.0 | **Ratified**: 2026-12-07 | **Last Amended**: 2026-12-07

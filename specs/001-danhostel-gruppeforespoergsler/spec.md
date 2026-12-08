# Specifikation for Danhostels gruppeforespørgsler

- **Gren** `specify`
- **Oprettet** 2026-12-08
- **Status** Udkast til gruppens godkendelse
- **Grundlag** Constitution v1.0.0, gruppens afklaringer i Specify og Danhostels beskrivelse af den nuværende proces

Danhostels hovedkontor bruger i dag tid på at afklare og videresende forespørgsler uden medlemsvalg og registrerer forespørgsler manuelt til analyse. Medlemsstederne håndterer selv tilbud og booking, mens hovedkontoret mangler en sikker kobling mellem en forespørgsel og dens udfald. Leverancen skal gøre fordelingen automatisk, samle sagsforløbet hos hvert medlemssted og give hovedkontoret overblik over, hvad der fører til booking. [Danhostels beskrivelse af den nuværende proces](../../danhostel-info/Svar%20fra%20danhostel.pdf)

## Clarifications

### Session 2026-12-08

- Q: Hvad skal systemet gøre med et indgående kundesvar, som ikke sikkert kan knyttes til en ticket? → A: Ticketen skal knyttes til den konkrete mail, der indsendes til postkassen; mailen har altid en tilknyttet afsender.
- Q: Skal Excel-filen med Danhostels 2023-data blive liggende i GitHub-repoet? → A: Ja. Datasættet er anonymiseret og må ligge i GitHub. Personhenførbare rådata må fortsat ikke indgå i repoet.
- Q: Hvor længe skal personoplysninger og mailhistorik være tilgængelige efter en ticket er afsluttet? → A: De skal bevares i en fast periode, som Danhostel godkender, og derefter slettes eller anonymiseres. Periodens længde er endnu ikke aftalt.
- Q: Hvornår skal en kapacitetsoplysning regnes som forældet, så systemet viser kapaciteten som »ukendt«? → A: En fælles gyldighedsperiode skal gælde for alle medlemssteder; efter udløb vises kapaciteten som »ukendt«. Periodens længde er endnu ikke aftalt.
- Q: Kan den samme afsender have flere åbne gruppeforespørgsler på én gang? → A: Ja. Hver særskilt indsendelse fra samme afsender skal behandles som sin egen forespørgsel, og hver ticket skal have et unikt ID, der skelner den fra andre tickets.

### Plan-afklaringer 2026-12-08

Følgende senere svar i projektchatten præciserer og, for kalenderens datakilde og hovedkontorets kalender, erstatter de tidligere beskrivelser nedenfor. Tekniske begrundelser findes i [planen](plan.md) og [beslutningsgrundlaget](research.md). Gruppens samlede review er fortsat påkrævet.

- Kalenderen er til medlemmet. Hovedkontoret får dashboard med forespørgsler, bookingudfald og konvertering, ingen medlemskalender.
- Kalenderen viser ønskede og alternative datoer, også uden tilslutning. Medlemmet sammenligner da selv med sit officielle bookingsystem; kapaciteten er ukendt.
- En valgfri, tydeligt markeret demotilslutning viser fiktive kalender- og kapacitetsdata. Ingen adgang til virkelige medlems-API'er, faktisk kalendersynkronisering eller obligatorisk manuel registrering af frie senge indgår i leverancen. Vejledende kapacitetsindikation kræver tilstrækkeligt datagrundlag; almindelige kalenderbegivenheder beviser ikke i sig selv ledighed for hele gruppen.
- Kun formularen starter nye forespørgsler. Kundesvar til eksisterende tickets hentes via mail; generelle direkte mails starter ikke nye sager, og afsenderadressen alene må ikke koble sager sammen.
- Ved kendt afsendelsesfejl bevares teksten, fejlen vises, og medlemmet kan vælge manuelt genforsøg. Uafklaret afsendelse må ikke fremstilles som leveret. Mailstatus er adskilt fra bookingstatus.
- Dimensioneringen tager udgangspunkt i 50 medlemssteder, ét hovedkontor og ca. 2.000–3.000 forespørgsler årligt. Godkendt testgrundlag: 3.000 fiktive forespørgsler, op til 9.000 tickets og 51 samtidige testbrugere. Samtidigheden er en testantagelse.
- Ticketliste, ticketdetaljer og dashboarddata skal svare inden for to sekunder i mindst 95 % af de målte forespørgsler under den dokumenterede belastning. Indgående svar vises inden for ti sekunder efter ankomst i testpostkassen ved normal drift. Dashboardet henter nye data hvert 30. sekund, mens det er åbent.

## Brugerscenarier og test

### 1. Kunden sender en forespørgsel om overnatning (P1)

Som gruppeleder vil jeg indtaste gruppens behov én gang og sende dem til de Danhostels, jeg ønsker tilbud fra. Så kan stederne behandle forespørgslen parallelt.

**Selvstændig test.** Indsend en gyldig fiktiv forespørgsel for hver gruppetype og kontrollér fordelingen ved valg af henholdsvis ét, to og tre medlemssteder.

1. **Givet** en gyldig forespørgsel til tre forskellige medlemssteder, **når** kunden sender formularen, **så** registreres én forespørgsel og én separat ticket hos hvert valgt sted, og hvert af de tre steder modtager forespørgslen på sin angivne mailadresse.
2. **Givet** en indsendelse uden medlemsvalg, med fire steder, med et gentaget sted eller med et ugyldigt sted, **når** kunden forsøger at sende den, **så** afvises den, og der oprettes ingen forespørgsel eller tickets.
3. **Givet** en formular med alle obligatoriske oplysninger og tomme felter for alternative datoer, EAN og bemærkninger, **når** kunden sender den, **så** kan indsendelsen accepteres.
4. **Givet** at samme afsender indsender to forskellige gyldige forespørgsler, **når** begge accepteres, **så** registreres de som to separate forespørgsler med hver deres tickets, og hver ticket får et særskilt unikt ID.

### 2. Medlemsstedet vurderer plads og svarer kunden (P1)

Som medarbejder på et medlemssted vil jeg se forespørgslen, få en vejledende indikation af kapaciteten og føre maildialogen på ticketen. Så kan jeg selv vurdere, hvad stedet kan tilbyde.

**Selvstændig test.** Brug en fiktiv ticket med primære og alternative datoer, prøv kalenderen med og uden demotilslutning og gennemfør en mailudveksling mellem ticketen og en testpostkasse.

1. **Givet** en ticket uden tilsluttet kalenderkilde, **når** medarbejderen åbner kalenderen, **så** vises kundens ønskede datoer og kapaciteten som »ukendt«, så medarbejderen kan sammenligne med sin egen kalender. Med demotilslutning vises tydeligt mærkede fiktive begivenheder og en vejledende indikation ud fra det dokumenterede demogrundlag.
2. **Givet** at kunden har oplyst to perioder, **når** medarbejderen ser på kapaciteten, **så** vises en særskilt indikation for hver periode. Hvis oplysningerne ikke afgør, om der er plads i en periode, vises den som »ukendt«.
3. **Givet** en forespørgsel sendt til flere steder, **når** ét sted sender et tilbud og kunden svarer fra sit mailprogram, **så** vises begge mails automatisk i historikken på dette steds ticket. De øvrige medlemssteder og hovedkontoret får ikke adgang til indholdet.
4. **Givet** en afbrudt forbindelse, manglende datadækning eller forældede kildeoplysninger, **når** medarbejderen vurderer opholdet, **så** vises kapaciteten som »ukendt«. Et tomt kalenderudsnit må ikke i sig selv blive til »ledig«.

### 3. Medlemsstedet registrerer udfald og følger bookingen (P1)

Som medarbejder på et medlemssted vil jeg registrere udfaldet af dialogen og holde bookingoplysningerne opdateret. Så får kunden en bekræftelse, når aftalen er på plads, og hovedkontoret kan følge udfaldet.

**Selvstændig test.** Brug en forespørgsel med tre tickets. Bekræft en booking på én ticket, ret datoerne og aflys den derefter. Afslut alle tickets uden booking på en anden forespørgsel.

1. **Givet** et sendt eller valgt tilbud, **når** opholdets detaljer og vilkår stadig er under afklaring, **så** behandles tilbuddet som led i dialogen. Der oprettes ingen bekræftet booking, og øvrige åbne tickets fortsætter.
2. **Givet** en aftale om opholdets detaljer og vilkår, **når** medlemsstedet har registreret bookingen i sit bookingsystem og markerer sin ticket som booket, **så** modtager kunden en bekræftelse, bookingen vises i kalenderen, og øvrige åbne tickets på samme forespørgsel lukkes automatisk uden booking.
3. **Givet** en bekræftet booking, **når** medlemsstedet registrerer ændrede datoer eller en aflysning, **så** afspejler medlemmets kalender og hovedkontorets dashboard/status ændringen. Ved aflysning forbliver de øvrige tickets lukkede.
4. **Givet** en forespørgsel uden bekræftet booking, **når** sidste åbne ticket afsluttes uden booking, **så** afsluttes den samlede forespørgsel automatisk uden booking. Med mindst én åben ticket forbliver forespørgslen åben.

### 4. Hovedkontoret følger forespørgsler og bookinger (P1)

Som medarbejder på hovedkontoret vil jeg se status og udfald på tværs af medlemssteder, så jeg kan følge gruppesagerne uden at skulle gennemgå medlemmernes tilbud og mails.

**Selvstændig test.** Log ind som hovedkontor og som to forskellige medlemssteder i et testmiljø med sager og bookinger på begge steder. Se dashboardet og medlemskalenderne og prøv både tilladte og afviste opslag.

1. **Givet** bookinger fra gruppeforespørgsler hos to medlemssteder, **når** hovedkontoret åbner dashboardet, **så** vises forespørgsler, bookingudfald og konvertering på tværs af steder. Hovedkontoret har ingen kalender; hvert medlem ser kun sin egen kalender.
2. **Givet** en forespørgsel med flere tickets, **når** hovedkontoret åbner sit overblik, **så** kan det se forespørgslen, sagernes status og bookingudfald. Tilbud og maildialog er kun tilgængelige for det relevante medlemssted.
3. **Givet** ugyldige loginoplysninger eller en bruger uden adgang til en sag, **når** brugeren forsøger at logge ind eller hente beskyttede oplysninger, **så** afvises forsøget.

### 5. Hovedkontoret analyserer efterspørgsel og konvertering (P2)

Som medarbejder på hovedkontoret vil jeg se udviklingen i efterspørgsel og konvertering pr. gruppetype, så jeg kan skelne mellem antallet af henvendelser og hvor mange af de afgjorte sager der førte til booking.

**Selvstændig test.** Brug et kontrolleret fiktivt datasæt med flere medlemssteder pr. forespørgsel, to modtagelsesperioder, en aflysning og sager med både kendte og ukendte udfald.

1. **Givet** to konverterede, to afsluttede uden booking, én åben og én uden kendt udfald i samme gruppe og modtagelsesperiode, **når** konverteringen beregnes, **så** er den 50 % (2 af 4). Efterspørgslen er seks forespørgsler, og de to forespørgsler uden kendt afslutning fremgår særskilt.
2. **Givet** én forespørgsel til tre steder, modtaget i marts og bekræftet i april, **når** hovedkontoret ser konverteringen, **så** tæller forespørgslen én gang i marts. En efterfølgende aflysning fjerner den ikke fra antallet af konverterede forespørgsler.
3. **Givet** historiske oplysninger uden en dokumenteret kobling til bookinger, **når** de bruges i analysen, **så** kan de beskrive efterspørgsel, hvor datagrundlaget rækker. Udfald udledes ikke af data uden en sikker kobling.

### Grænsetilfælde

- En forespørgsel med lige præcis én overnatning eller tre gyldige medlemssteder er inden for leverancen. En afrejsedato uden en overnatning efter ankomsten opfylder ikke opholdskravet.
- Alternative datoer er valgfrie. En særskilt kapacitetsvurdering kræver, at der er angivet en alternativ periode med både ankomst og afrejse. Manglende eller forældede kapacitetsdata giver »ukendt«, hvis de forhindrer en vurdering.
- En mail, der ikke entydigt kan knyttes til en ticket og dens medlemssted, må ikke fremgå på en forkert ticket. En mislykket levering må ikke fremstå som leveret.
- Når et tilbud ændres eller kunden svarer på et tilbud, fortsætter sagen som kundedialog, indtil medlemsstedet registrerer en bekræftet booking efter den aftalte arbejdsgang.
- Ved aflysning kan kunden indsende en ny forespørgsel. Tidligere lukkede tickets forbliver lukkede.
- For en gruppe og periode uden kendte udfald kan der ikke beregnes en konverteringsprocent.

## Krav

### Funktionelle krav

#### Kundeformular og fordeling

- **FR-001.** Kunden skal kunne indsende en forespørgsel via en selvstændig kundeformular baseret på Danhostels eksisterende formular. Kunden anvender formularen og sit eget mailprogram til at deltage i forløbet. Den interne løsning har ingen kundekonti.
- **FR-002.** Formularen skal bruge de samme grundfelter til de fire gruppetyper **Lejrskole**, **Sport**, **Gruppe** og **Møde og kursus**. Kunden skal angive gruppetype, og typen skal følge forespørgslen gennem sagsbehandlingen og videre til analysen. Alle forespørgsler i leverancen skal indeholde overnatning.
- **FR-003.** Kunden skal angive gruppenavn, adresse, postnummer, by, land, telefon, gruppelederens navn, mobilnummer og e-mail, antal personer, antal mænd, antal kvinder, antal gruppeledere, ankomstdato, afrejsedato og forplejning. Alternativ ankomstdato, alternativ afrejsedato, EAN-nummer og øvrige bemærkninger er valgfrie felter.
- **FR-004.** Antal personer skal omfatte gruppelederne. Summen af mænd og kvinder må højst være antal personer. Indsendelsen skal afvises, hvis forholdet mellem de angivne antal ikke er opfyldt.
- **FR-005.** Systemet skal kun acceptere forespørgsler med ét til tre forskellige, gyldige medlemssteder. Valget skal kontrolleres før accept, også hvis forespørgslen sendes uden om formularens egen kontrol.
- **FR-006.** Systemet skal registrere hver særskilt accepteret indsendelse som sin egen forespørgsel med modtagelsesdato og oprette én særskilt ticket hos hvert valgt sted. Dette gælder også, når samme afsender allerede har en åben forespørgsel. Hver ticket skal have et unikt ID, der skelner den fra alle andre tickets. Systemet skal bevare relationen mellem forespørgslen, den konkrete mail, der indsendes til postkassen, og mailens afsender. Forespørgslen skal samtidig fordeles pr. mail til alle valgte medlemssteders angivne adresser uden manuel visitation eller videresendelse fra hovedkontoret.

#### Sagsbehandling, kapacitet og mail

- **FR-007.** Medlemsstedets ticket skal knytte stedets status, tilbud, maildialog og udfald til den oprindelige forespørgsel. Ticketens unikke ID skal kunne bruges til at skelne den fra andre tickets, også når de har samme afsender. Hvert sted skal kunne behandle sin ticket selvstændigt.
- **FR-008.** Medlemsstedet skal kunne åbne en kalender fra ticketen, som fremhæver kundens primære og eventuelle alternative opholdsperiode. Kalenderen skal kunne bruges uden tilsluttet kilde til manuel sammenligning med medlemmets officielle bookingkalender. En valgfri, tydeligt mærket demotilslutning skal vise fiktive kalender- og kapacitetsoplysninger gennem systemet. Virkelig API-integration og obligatorisk manuel registrering af daglig sengekapacitet indgår ikke.
- **FR-009.** Systemet skal vise en automatisk, vejledende kapacitetsindikation for hver oplyst periode, når kilden har tilstrækkelige, gyldige data til at afgøre plads til hele gruppen. Demogrundlagets betydning og dækning skal dokumenteres. Manglende tilslutning, utilstrækkelige data, kildefejl eller forældede oplysninger giver »ukendt«. Et overlap mellem almindelige kalenderbegivenheder er ikke i sig selv bevis for, at hele stedet er optaget. Medlemsstedet træffer selv den endelige vurdering, herunder værelsesfordeling. Visningen må ikke udløse reservation, accept, afslag eller pligt til at give et tilbud.
- **FR-010.** Medlemsstedet skal kunne sende tilbud, afslag og efterfølgende mails fra ticketen. Dialogen skal kunne fortsætte om alternative datoer, ændrede behov, detaljer, priser, forplejning og betaling. Medlemsstedet kan også have dialog med kunden pr. telefon.
- **FR-011.** Systemet skal automatisk samle indgående kundesvar og udgående mails i historikken på den korrekte ticket for det relevante medlemssted. Hvert medlemssted skal føre sin egen mailtråd med kunden, også når kunden har kontakt til flere steder om samme forespørgsel.
- **FR-012.** Demonstrationen skal vise reel afsendelse og modtagelse med testpostkasser, fiktive forespørgsler og fiktivt mailindhold. Testkunden skal kunne læse og svare fra sit eget mailprogram.

#### Udfald, booking og kalender

- **FR-013.** Medlemsstedet skal kunne afslutte sin ticket uden booking. Den samlede forespørgsel skal automatisk afsluttes uden booking, når alle dens tickets er afsluttet uden booking. Så længe der stadig er en åben ticket og ingen bekræftet booking, er forespørgslen åben.
- **FR-014.** Medlemsstedet kan registrere en bekræftet booking, når stedet og kunden har aftalt opholdets detaljer og vilkår. Betaling kan ske senere efter aftalen. Medlemsstedets eksisterende bookingsystem er den officielle registrering. Medlemsstedet markerer derefter ticketen som booket i den nye løsning.
- **FR-015.** Når en bekræftet booking registreres i den nye løsning, skal kunden modtage en bookingbekræftelse, bookingen vises i kalenderen, og øvrige åbne tickets for samme forespørgsel skal lukkes automatisk uden booking. Tilbud og valg af tilbud udløser ikke denne handling.
- **FR-016.** Medlemsstedet skal kunne rette bookingens datoer eller registrere en aflysning, efter at ændringen er registreret i det officielle bookingsystem. Ændringer skal afspejles i medlemmets kalender og hovedkontorets dashboard/status. En aflyst booking må ikke fremstå som gældende, og tidligere lukkede tickets skal forblive lukkede.
- **FR-017.** Medlemmets kalender skal vise egne gruppebookinger registreret via tickets samt kundens ønskede perioder og, ved demotilslutning, særskilt mærkede fiktive kalenderoplysninger. Systemets egne gruppebookinger udgør ikke en komplet kalender over medlemmets officielle bookinger. Hovedkontoret skal følge bookingoplysninger på tværs gennem dashboard og statusoverblik, uden en medlemskalender. Et medlemssted må kun se egne kalenderdata.

#### Brugeradgang og hovedkontorets overblik

- **FR-018.** Login skal demonstreres med konti for flere medlemssteder og én fælles hovedkontorkonto. Esbjerg bruges som eksempel med demokontoen fra Constitutionen. Godkendt login skal knytte brugeren til den rigtige rolle og, for medlemskonti, til det rigtige medlemssted. Ugyldige loginoplysninger skal afvises.
- **FR-019.** Medlemssteder skal kun kunne tilgå egne sager, tilbud, mails og bookinger samt egne kapacitetsoplysninger. Hovedkontoret skal kunne se forespørgsler, status pr. medlemssted og bookingoplysninger på tværs, herunder sager afsluttet uden booking. Tilbudsindhold og maildialog skal være forbeholdt det relevante medlemssted.
- **FR-020.** Samme adgangsgrænser skal gælde i brugerfladen, bagvedliggende dataopslag og eventuelle eksportfunktioner. Brugerens valg af side eller medlemssted i brugerfladen må ikke give adgang til beskyttede data.

#### Proces og analyse

- **FR-021.** Procesarbejdet skal beskrive AS-IS-forløbet baseret på Danhostels beskrivelse og vise TO-BE-forløbet i BPMN. TO-BE skal vise obligatorisk medlemsvalg og automatisk fordeling, så hovedkontorets manuelle stedafklaring og videresendelse bortfalder.
- **FR-022.** Tableau-analysen skal vise efterspørgsel over tid og konvertering pr. gruppetype. Efterspørgsel opgøres efter forespørgslens modtagelsesdato. For konvertering bestemmer modtagelsesdatoen også perioden, uanset hvornår udfaldet er registreret.
- **FR-023.** Hver oprindelig forespørgsel skal tælle højst én gang pr. opgørelse, uanset antal modtagere. Konvertering er antallet af forespørgsler, der har ført til en bekræftet booking, divideret med summen af dette antal og antallet af forespørgsler afsluttet uden booking. Åbne forespørgsler og forespørgsler uden kendt udfald skal vises særskilt og holdes ude af beregningen. En senere aflysning ændrer ikke, at forespørgslen har konverteret.
- **FR-024.** Danhostels historiske data skal behandles fortroligt og bruges i projektets særskilte analyse. Det anonymiserede datasæt for 2023 må opbevares i GitHub-repoet. Personhenførbare rådata må ikke indgå i repoet. Analyse og rapport skal dokumentere kilder, bearbejdning og begrænsninger, herunder hvor data ikke sikkert forbinder en forespørgsel med dens udfald. Historisk analyse og fiktive test- og demodata skal holdes adskilt. Analysen skal bruge anonymiserede eller aggregerede oplysninger, når identificering er unødvendig. Personoplysninger og mailindhold i nye forespørgsler skal bevares i en fast opbevaringsperiode, som Danhostel godkender, og slettes eller anonymiseres, når perioden udløber. Periodens længde skal afklares med Danhostel før implementering.

### Kvalitets- og leverancekrav

- **KR-001.** Udvikling, tests og demonstration skal bruge fiktive kunder, mails og bookinger. Det anonymiserede historiske datasæt for 2023 må ligge i GitHub-repoet til analyse. Personhenførbare rådata må ikke indgå i repoets commits, offentlige demoer eller testlogs.
- **KR-002.** Automatiske tests skal dække adgangskontrol, ugyldigt login, sammenhængen mellem forespørgsel, tilbud og booking samt relevante fejlscenarier for formular- og mailforløb. Eksempler omfatter mislykket maillevering og et kundesvar, som ikke sikkert kan kobles til en ticket. Ændrede brugerflows skal desuden kontrolleres manuelt for de berørte roller, og resultaterne skal dokumenteres.
- **KR-003.** Leverancen skal kunne afprøves lokalt af gruppen og bedømmerne ud fra en dokumenteret vejledning. Planen skal omsætte Constitutionens krav til arkitektur, grænsefladedokumentation, lokal kørsel og et dokumenteret forslag til drift og deployment.
- **KR-004.** Belastningsprøven skal anvende 50 medlemskonti og én hovedkontorkonto, 3.000 fiktive forespørgsler og op til 9.000 tickets med mailhistorik. Ved 51 samtidige testbrugere skal mindst 95 % af de målte kald til ticketliste, ticketdetaljer og dashboarddata svare inden for to sekunder. Hardware, datamængde, belastningsprofil og resultater skal dokumenteres; 51 samtidige brugere er en aftalt testantagelse.
- **KR-005.** Et korrekt koblet kundesvar skal vises i ticketen inden for ti sekunder efter ankomst i testpostkassen ved normal drift. Hovedkontorets åbne dashboard skal hente nye data hvert 30. sekund og vise, hvornår data sidst blev hentet korrekt. Ved fejl må gammel information ikke fremstå som nyopdateret.

### Centrale begreber

- **Gruppeforespørgsel.** Kundens oprindelige indsendelse med modtagelsesdato, gruppetype, kontaktoplysninger, gruppestørrelse, opholdsbehov og valgte medlemssteder. Forespørgslen har ét samlet udfald.
- **Medlemssted.** Et Danhostel med egne sager, sin egen mailadresse, sin egen vurdering af ledig kapacitet og ansvar for booking i sit bookingsystem.
- **Ticket.** Ét medlemssteds sag for en bestemt forespørgsel med status, tilbud, mailhistorik og udfald.
- **Kapacitetsoplysning.** Kildebaseret information, som kun kan begrunde en vejledende vurdering, når betydning, datadækning og gyldighed er kendt. I leverancen bruges tydeligt fiktive data fra en valgfri demokalender; uden tilstrækkeligt grundlag er vurderingen ukendt.
- **Tilbud og maildialog.** Det relevante medlemssteds kommunikation med kunden, inklusive det tilbudte ophold, efterfølgende ændringer og kundens svar.
- **Booking.** En aftale om ophold, som medlemsstedet har registreret officielt og derefter markeret på sin ticket. Datoændringer og aflysning kan følges i den nye løsning.
- **Konto.** Internt login, der repræsenterer enten hovedkontoret eller ét medlemssted.

## Succeskriterier

### Målbare resultater

- **SC-001.** For hver af de fire gruppetyper kan en gyldig forespørgsel gennemføres fra formular til ticket. I testforløb med ét, to og tre valgte steder oprettes præcis én ticket pr. valgt sted og nul hos andre steder. To forskellige accepterede indsendelser fra samme afsender registreres som to forespørgsler, og alle oprettede tickets har særskilte unikke ID'er.
- **SC-002.** Kalenderen viser kundens ønskede datoer både med og uden demotilslutning. De kontrollerede demoscenarier viser vejledende kapacitet ud fra dokumenteret datadækning og »ukendt« ved manglende forbindelse, kildefejl, utilstrækkelige eller forældede oplysninger. Primær og alternativ periode vurderes hver for sig, uden automatisk booking eller afslag.
- **SC-003.** I et mailforløb med to valgte steder fremgår både tilbud og kundesvar i hver sin korrekte tickethistorik. Ingen af de to medlemskonti og hovedkontorkontoen får vist mail- eller tilbudsindhold, som kontoen ikke har adgang til.
- **SC-004.** I et bookingforløb med tre åbne tickets fører én bekræftet booking til én bookingbekræftelse, én booking i medlemmets kalender og lukning af de to andre tickets. Datoændringer og aflysning ses i medlemmets kalender og hovedkontorets dashboard/status. En aflysning fjerner bookingens status som gældende uden at genåbne tickets. Hovedkontoret får ingen kalender.
- **SC-005.** For et kontrolleret sæt på seks forespørgsler med to bookinger, to afsluttet uden booking, én åben og én uden kendt udfald vises efterspørgsel på seks og konvertering på 50 % i den relevante gruppe og periode. Flere modtagere giver ingen ekstra optællinger.
- **SC-006.** BPMN-modellen for TO-BE viser, hvordan indsendelser uden medlemsvalg afvises, og hvordan en gyldig forespørgsel fordeles til hvert valgt sted uden hovedkontorets manuelle indgriben.
- **SC-007.** Det afleverede GitHub-repository må indeholde det anonymiserede historiske datasæt for 2023. Det indeholder ikke personhenførbare rådata.
- **SC-008.** Når en tickets opbevaringsperiode, godkendt af Danhostel, udløber, er personoplysninger og mailindhold slettet eller anonymiseret. Periodens længde skal være aftalt med Danhostel før implementering.
- **SC-009.** Belastningsprøven dokumenterer KR-004. Et normalt mailforløb dokumenterer svarvisning inden for ti sekunder, og hovedkontorets dashboard dokumenterer automatisk hentning hvert 30. sekund samt synlig fejl ved afbrudt forbindelse, jf. KR-005.

## Rammer, afhængigheder og Plan-fasen

- Den kundevendte del i eksamensleverancen er en selvstændig demoformular. Den bruger fiktive data og behøver ingen adgang til Danhostels eksisterende formular. Mailforløbet afhænger af testpostkasser, der kan modtage tilbud og sende svar.
- Medlemsstederne registrerer den officielle booking i deres egne bookingsystemer og afspejler booking, datoændringer og aflysninger på ticketen. Den valgfri demokalender er en simulation, som ikke læser eller skriver i virkelige bookingsystemer.
- Planen skal fastlægge, hvordan mail fordeles til medlemmernes indbakker, hvordan svar kobles sikkert til den rette ticket, og hvordan fejl og testpostkasser håndteres i demoen.
- Den tidligere forudsætning om manuel indtastning af frie senge er erstattet af Plan-afklaringen om valgfri kalenderkilde. En fælles kildegyldighed for en fremtidig virkelig integration skal aftales med Danhostel og medlemsstederne. Demoens tekniske testgyldighed er ikke en godkendt produktionspolitik. Uden tilstrækkeligt grundlag er resultatet »ukendt«.
- Plan og analysearbejde skal dokumentere, hvilke historiske felter der kan bruges pr. gruppetype og periode, og hvor der findes kendte udfald. Demonstration af beregningsregler kan bruge et særskilt fiktivt datasæt.
- Gruppens gennemgang, testdokumentation, tekniske rammer og krav til færdigdefinition følger [Constitution v1.0.0](../../.specify/memory/constitution.md). Rapportens tværfaglige leverancer følger [eksamensopgaven](../../opgavebeskrivelse/ITAR%203.%20semester%20eksamensopgave%20F26%20%281%29.pdf).

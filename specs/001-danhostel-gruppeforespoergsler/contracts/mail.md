# Mailkontrakt

**Spor:** FR-006/007/010–016, KR-002/005, Constitution IV/VI. [Datamodel](../data-model.md). Kontrakten er mål for senere implementering og integrationstests.

## Miljø og parter

GreenMail er en lokal testserver i Compose. API og worker bruger intern SMTP/IMAP; testkundens mailprogram bruger de nødvendige porte bundet til loopback. Postkasser og autentificering konfigureres eksplicit, eksempelvis kunde `kunde01@example.org` og medlem `esbjerg@example.org`. Disse adresser er fiktive og bruges kun i testserveren. Ingen internetlevering til Danhostels eller kunders rigtige postkasser.

Login-ID'er som `esbjerg@danhostel.dk` og `københavn@danhostel.dk` er uafhængige af SMTP-konti. Kundens mailprogram kan være Thunderbird; der bygges ingen kundeportal. GreenMails rå postkasser må ikke bruges af HQ som bagdør til medlemmernes mailhistorik.

## Formularmailens oprindelse

1. POST-formularen valideres server-side. Én DB-transaktion gemmer originalt valideret formularsnapshot, kundeafsender, modtagelsestid, parent og 1–3 tickets.
2. Der gemmes én konkret RFC5322-mail pr. valgt medlem med unik `Message-ID`, `To` = stedets konfigurerede postkasse, `From` = formularsystemets testafsender og `Reply-To` = formularens kundeadresse. Snapshot, afsenderrelation og de præcise MIME-bytes bevares. Systemet udgiver sig ikke for at være autentificeret som kunden.
3. Hver mail er knyttet til sin ticket og samme oprindelige indsendelse. Efter commit foretager worker første afsendelse. Alle valgte steder får deres mail uafhængigt; fejl ét sted forhindrer ikke andre afsendelser. Ingen manuel HQ-videresendelse.
4. HTTP-kvitteringen lover varig registrering, ikke SMTP-levering. Ticketen er allerede synlig for det rette medlem. En fejlet formularnotifikation har synlig separat status og kan forsøges igen manuelt fra egen ticket.

Den faktiske formularmail er dermed dokumenteret sammen med dens postkasse og kundeadresse. Der kræves ingen ekstra central mailindbakke eller parser, som genskaber nye sager fra vilkårlige mails. Worker genkender egne formularmails i indbakken og opretter ikke endnu en ticket/mailhistorikpost for dem.

## Udgående tilbud og dialog

- API'et modtager kun beskedtype, emne og tekst fra medlemmet. Modtageren hentes fra ticketens validerede formularmail, og `From`/`Reply-To` fra stedets konfiguration. Medlemmet kan ikke vælge et andet steds afsender eller frit angive mailheaders.
- Typer: `offer`, `rejection`, `dialogue`; systemtyper: `form_notification`, `booking_confirmation`. Tilbud/afslag er dialog, ikke automatisk udfald. Tekst gemmes før sendeforsøg, og genindlæsning viser samme tekst ved fejl.
- `Message-ID` skabes server-side. Kundevendte mails har en læsbar ticketreference i emnet. `In-Reply-To` og `References` videreføres i tråden, når der svares på kendte mails. Der anvendes ingen udokumenteret plus-address/catch-all-mekanisme i GreenMail.
- Kun medlemsoprettede udgående `offer`, `rejection` og `dialogue` i `draft`/`failed` må redigeres. Systemgenererede formularmails og bookingbekræftelser er uforanderlige; kendt fejlede systemmails kan kun genforsøges med bevaret indhold. Dermed ændrer en rettelse ikke formularens originale kildebevis.
- Ingen vedhæftningsfunktion. Udgående tekst højst 32.000 tegn og emne højst 200. Indgående mails må have længere emne/tekst; historikkens response-skema tillader op til 1.048.576 tegn pr. felt, mens den faktiske rå MIME-totalgrænse er 1 MiB i demoen. Ingen lydløs afkortning. For stor/ikke understøttet mail bliver ikke til korrekt behandlet svar; status og begrænsning dokumenteres, indholdet ligger fortsat i testpostkassen.

## Afsendelsesstatus

| Status | Betydning / handling |
|---|---|
| `draft` | Gemte ord, intet forsøg |
| `pending` | Systemgenereret mail afventer første forsøg |
| `sending` | Ét forsøg er claimet; teksten er allerede gemt |
| `sent` | SMTP-serveren accepterede mailen. Det betyder ikke læst, leveret til virkelig internetkunde eller accepteret tilbud. |
| `failed` | Kendt afvisning/fejl før accepteret overdragelse. Vis fejl og »Prøv at sende igen«; ingen automatisk retry. |
| `unknown` | Resultatet kan ikke fastslås, fx timeout efter mulig overdragelse eller nedbrud under afsendelse. Vis »Afsendelse uafklaret«; ingen blind genforsøgsknap/automatisk gensendelse. Undersøg testpostkasse og log-ID ved demonstrationen. |

Én mail kan have flere dokumenterede forsøg, men højst ét aktivt ad gangen. Teksten bevares. En fejlet kladde kan rettes før nyt forsøg; tidligere forsøg bevarer afsendelsens indholdshash. Uafklarede forsøg fremstilles ikke som kendt fejl, og der loves ingen exactly-once-levering over SMTP.

Booking og søsterticketlukning gemmes sammen med én afventende bekræftelse før transport. Hvis bekræftelsen fejler, vises den fejlede mail ved den registrerede booking. Bookingen forbliver gældende, og medlemmet kan genforsøge den kendt fejlede bekræftelse manuelt. Gentaget bookingkald skaber ikke en ny bekræftelse.

Før første afsendelse eller manuelt genforsøg af en systembekræftelse kontrolleres, at bookingen stadig er aktiv med de datoer, beskeden vedrører. En endnu ikke sendt bekræftelse til en aflyst eller ændret booking markeres `failed` med `stale_booking` og kan ikke genforsøges (409). Medlemmet kan skrive korrekt efterfølgende dialog fra ticketen. Der genereres ikke automatisk nye bekræftelser ved enhver datoændring. Kontrollen fjerner ikke SMTP's generelle race-/usikkerhedsbegrænsninger, men forhindrer kendt forældet afsendelse.

## Indgående svar og sammenhæng

Worker henter fra hver medlemsindbakke uden at afhænge af en åben browser. Den åbne tickethistorik opdateres automatisk via API. Under normal drift skal hele forløbet fra ankomst i testpostkasse til synlig historik holde ti-sekundersmålet.

Et kundesvar må kun knyttes automatisk, når følgende er opfyldt:

1. Den konkrete modtagerpostkasse tilhører ticketens medlem.
2. Afsenderen stemmer med den forventede kundeadresse fra forespørgslen. Domæne normaliseres; der antages ingen Gmail-lignende aliasregler eller universel casefolding af alle SMTP-lokalparter.
3. `In-Reply-To`/`References` peger på kendt(e) udgående mail(s) fra netop én ticket. Kendte referencer, der peger på flere tickets, eller en modstridende ticketreference giver konflikt. Emne og afsender alene er ikke sikkert match.

Manglende/usikkert match efterlader mailen som uafklaret i den relevante testpostkasse med teknisk kvittering og årsagskode. Ingen forkert historikpost, intet nyt ticketobjekt, ingen sammenlægning med andre sager. Der bygges ikke en generel kø til manuel mailvisitation. Kunden kan fortsat svare direkte på medlemmets kendte ticketmail for et sikkert match. Telefonopkald må ikke automatisk udlægges som booking.

## IMAP-behandling og reset

- Identitet er `(mailbox, UIDVALIDITY, UID)`, ikke sekvensnummer eller alene læst/ulæst. En mailklient, der markerer et svar som læst, må ikke forhindre indlæsning.
- Kvittering og korrekt tilknyttet mail gemmes atomisk; checkpoint flyttes først efter commit. Nedbrud før commit kan genbehandles sikkert.
- Ved ændret UIDVALIDITY genindlæses postkassen. Samme Message-ID med samme indholdshash og postkasse er dublet; samme Message-ID med ændret indhold er konflikt og overskriver ikke historikken. Manglende Message-ID deduplikeres kun sikkert via den konkrete IMAP-identitet; ved reset uden sikker identitet må der ikke opfindes et sikkert match.
- GreenMail kan nulstille testpostkasser. Permanente mails, statusser og bookinger ligger i PostgreSQL og forsvinder ikke af den grund. Nye testpostkasser oprettes igen eksplicit; der loves ikke varig GreenMail-mailboxlagring.
- Én aktiv worker ejer postkasseindlæsningen. Kort pollpause, begrænsede timeouts og begrænset intern I/O-parallelitet for 50 postkasser skal verificeres med måling. Genstart må ikke gensende allerede afsendte systemmails.

## Acceptbevis

Mindst: formular til tre medlemsindbakker; tilbud og kundesvar i adskilte tråde; to samtidige forespørgsler fra samme adresse; læst svar bliver stadig indlæst; tvetydig reference bliver ikke placeret; SMTP-fejl og manuelt retry; timeout/ukendt; processtop midt i send; IMAP-dublet/reset; bookingbekræftelsesfejl uden tilbagerulning; intet mailindhold hos HQ/andre steder. Logs bruger ressource-ID og fejlkode uden mailtekst eller tokens.

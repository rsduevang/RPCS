# Versionshistorik

Her er de vigtigste ændringer i RPCS. Udgivelserne findes også på GitHub. Versionshistorikken kan læses lokalt på bandets netværk uden internet.

## [0.8.4] - Unreleased

### Nyt
- Et lokalt Python-script åbner skrivebordsappens bibliotek i en browser. På Mac registrerer loggen hvert trin i opstarten. Automatiske test åbner både nye og eksisterende biblioteker i den byggede app og kopien fra DMG-filen.

## [0.8.3] - 2026-12-21

### Rettet
- Området Spiller nu i Live bevarer sin højde ved sangskift. Forrige og Næste har samme bredde i venstre kolonne, og den aktive sætliste samt sanglisten bevarer deres placering, også når kunstner eller toneart mangler.

## [0.8.2] - 2026-12-21

### Rettet
- BeatBuddy er valgfri. Afkrydsningsfeltet Brug BeatBuddy under Forbind viser forbindelsesindstillingerne og husker dit valg. Når funktionen slås fra, afbrydes MIDI, og opsætning samt afspilningsknapper skjules. Live og Øve viser kun afspilningsknapper, når MIDI er tilsluttet.

## [0.8.1] - 2026-12-21

### Ændret
- Live og Øve samler nu sangnavigation, afspilning, transponering, fodpedal og BeatBuddy-styring i venstre kolonne. Højre kolonne giver mere plads til sangen med BPM og afspillet tid over akkordarket.

## [0.8.0] - 2026-12-21

### Nyt
- Min profil giver musikeren sit eget lokale arbejdsområde. Deltag hos en anden vært fra Forbind, behold dine private noter, og gennemgå sessionens akkordark og noter, før du tilføjer dem til dit bibliotek.
- Del valgte sange, arrangementer og sætlister via fil eller et tidsbegrænset lokalt Wi-Fi-link. Vælg, om dine egne private noter skal medfølge, og gennemgå konflikter på modtagerens computer.
- BeatBuddy MIDI-styring via kabel og Bluetooth LE MIDI. Vælg mappe og sangnummer under Spilleanvisninger, vælg MIDI-interface under Forbind, og styr pedalen i Live og Øve. Se sendte kommandoer og faktisk MIDI-feedback, når den er tilgængelig, og send en kommando igen efter behov. Afprøvning på den fysiske pedal og Yamaha MD-BT01 afventer.
- Indtællingen tæller nu som standard op. Nedtælling og en justérbar forberedelsestid kan vælges i Indstillinger.

## [0.7.0] - 2026-12-21

### Nyt
- Importér Moises-akkordark i PDF-format direkte fra menuen Importér fil. RPCS bevarer sangtekst, akkorder, afsnitsoverskrifter og toneart i en redigerbar ChordPro-kladde og markerer usikre akkordplaceringer.
- Importér MusicXML-akkordark med den registrerede toneart, BPM, taktart og akkordtakter. Begge filformater fungerer offline og kan gennemgås samlet, før sangene gemmes.

## [0.6.3] - 2026-12-21

### Rettet
- Halvtonetrin og nulstilling i Øve anvendes på den valgte øvesang og opdaterer akkordarket med det samme. Toneart og transponering vises for den korrekte arbejdsvisning, og tilsluttede musikerskærme følger den midlertidige transponering.

## [0.6.2] - 2026-12-20

### Rettet
- Opdateringsknappen og andre skjulte handlingsknapper følger nu deres synlighedsindstilling. Opdatering tilgængelig vises kun, når en nyere offentlig udgivelse er fundet.
- Sangredigering har nu et særskilt BPM-felt, der opdaterer ChordPro-kladden. Tempoet i Øve har et synligt redigeringsfelt og gemmes på sangen.

### Nyt
- En numerisk indtælling viser store nedtællingstal på masteren og tilsluttede musikerskærme i sangens tempo, før automatisk rulning begynder.

## [0.6.1] - 2026-12-20

### Nyt
- Valgfri automatisk søgning efter nye offentlige udgivelser ved opstart, med godkendelse i forberedelsesvisninger og en gemt indstilling under Programopdateringer.
- Godkendelse, status for hentning, annullering og kontrol med SHA-256 før installation via Windows, macOS eller Linux. Manuel hentning er fortsat tilgængelig, hvor automatisk installation ikke understøttes.
- Engelske og danske versionsnoter i opdateringsdialogen for tosprogede udgivelser.

## [0.6.0] - 2026-12-20

### Nyt
- Automatisk rulning med timer i Live og Øve. Grundhastigheden er som standard 0,2 i Indstillinger og ganges med sangens BPM for at beregne pixels pr. sekund.
- Automatisk grønt taktslag, redigerbart sangtempo, tid og afspilningsknapper på masteren. Musikerskærmene følger afspilningen og kan selv vælge rullehastighed, automatisk rulning og BPM-indikator.
- Tastaturgenveje i Live og Øve. Enter starter eller stopper, Mellemrum sætter på pause eller fortsætter, hold Enter for at nulstille, og pil op/ned skifter sang.

### Ændret
- Toplinjen i Live er fjernet for at give mere plads til sangen. Esc går tilbage til den forrige arbejdsvisning.
- MIDI-import bevarer starttempoet i ChordPro-kilden.

## [0.5.7] - 2026-12-19

### Rettet
- Sikkerhedskopiering og USB-overførsel findes nu under Programopdateringer. Indstillinger viser kun den valgte side.

## [0.5.6] - 2026-12-19

### Nyt
- Søg blandt alle dokumenterede ChordPro-tags i sangkildens højrekliksmenu med afsnitstags, forkortelser og brugerdefinerede tags.
- En ny importmenu med én filvælger til alle understøttede formater, gennemgang af flere filtyper og én LRCLIB-indgang til både enkeltsange og sanglister.
- Indsæt akkordark i en redigerbar ChordPro-kladde med afsnit, akkordplacering og advarsler ved usikkerhed. Åbn Ultimate Guitar i browseren for at finde akkordark, du har tilladelse til at bruge.

### Rettet
- Programopdatering og andre eksplicitte HTTPS-forespørgsler indlæser de medfølgende offentlige CA-certifikater sammen med systemets betroede rodcertifikater. Certifikat- og kontrol af værtsnavn er fortsat aktiveret.
- Sikkerhedskopiering i desktopprogrammet åbner en Gem-dialog til fulde kopier, hjemmekopier og ændringsarkiver.
- Nashville-numre kan vises ved siden af alle akkorder eller grundtoner, med uafhængige valg på masteren og musikerskærme.

## [0.5.5] - 2026-12-18

### Rettet
- Windows-programopdatering indlæser systemets betroede rodcertifikater. Offentlige RPCS-udgivelser kan søges uden en GitHub-konto eller et adgangstoken.

## [0.5.4] - 2026-12-18

### Nyt
- Søg efter titel eller kunstner i Chordie, vælg en version, og gennemgå akkordarket i ChordPro. Importér en eller flere OpenSong-XML-filer eller samlinger eksporteret fra OpenChords.
- Vælg Nashville-numre for masteren, roller eller musikernes profiler. Hver musikerskærm kan følge sin profil eller vælge en lokal visning. Moltonearter bruger paralleltonearten i dur.

### Ændret
- Brug navigationslinjen til at åbne Live og de øvrige områder. Live har en knap til at forlade koncertvisningen, og opdateringer og sikkerhedskopiering har ensartede felter og knapper.

## [0.5.3] - 2026-12-18

### Ændret
- Import af akkordark understøtter GitHub Raw og indsat tekst. Søgning og download fra Open Filk er fjernet.

## [0.5.2] - 2026-12-16

### Nyt
- Importér akkordark, du har tilladelse til at bruge, fra Open Filk, GitHub Raw eller indsat tekst. Gennemgå kladden, og behold det angivne tempo eller bank et nyt, før du gemmer.

### Ændret
- Skift visning med ét klik under forberedelsen. Sange, Sætlister og Øve har større knapper og tilpasser sig skærmens bredde.
- Live viser sætlisten ved siden af sangarket og samler de øvrige spilleværktøjer. Søg i det lokale sangbibliotek, og sæt et ønske i kø lige efter den aktuelle sang.

## [0.5.1] - 2026-12-16

### Rettet
- Dansk dækker arbejdsområder, musikernes betjening, dialoger og statusmeddelelser. Sangkilder og personlige noter beholder deres oprindelige ordlyd.
- Nyheder viser hele versionshistorikken på dansk, når Dansk er valgt.
- Opdateringspanelet linker til GitHubs udgivelsesside, hvor du kan logge ind. Du kan også bruge et token med læseadgang til at søge efter opdateringer i det private depot. Skrivebordsappen linker til den passende installationsfil, når den findes.

## [0.5.0] - 2026-12-15

### Nyt
- Under Indstillinger kan du gemme en fuld sikkerhedskopi, oprette en hjemmekopi til én musiker eller eksportere ændringer i forhold til et tidligere arkiv. Gennemgå konflikterne og vælg, hvilke ændringer du vil importere fra USB.
- Hjemmecomputeren kan uploade og hente arkiver manuelt via et privat GitHub-depot. Live og Øve fungerer fortsat på det lokale netværk.
- Tilsluttede skærme beholder det aktuelle sangark og den aktive sangliste i hukommelsen ved afbrudt Wi-Fi. Musikeren kan bladre i de gemte sangark. Skærmen følger igen bandlederen, når forbindelsen vender tilbage.
- Mørk scene og Lyst lokale ændrer farverne på masterens kontroller, forhåndsvisninger og musikskærme. Hver musiker kan vælge en anden belysning på sin egen skærm.
- Demosangen viser spillenoter, sektionshop og visning efter rolle. Åbn en ny kladde under Importer → Demosang, og brug den danske eller engelske vejledning til at prøve visningsindstillinger og noter.

### Rettet
- Forhåndsvisningen viser straks den valgte rolle ud fra kladden. Grundtone beholder m for mol, fjerner udvidelser og viser bastonen i skråstregsakkorder.
- Knappen Nyheder bruger det valgte sprog på masteren, i forhåndsvisningen og på musikskærmen.

## [0.4.1] - 2026-12-14

### Ændret
- Masterens skrivebordsapp starter maksimeret første gang. Derefter husker den vinduets placering, størrelse og maksimerede tilstand.
- Tryk F11 for at skifte til fuld skærm eller Esc for at afslutte fuld skærm. Lukker du appen i fuld skærm, åbner den med det foregående vindueslayout næste gang.

## [0.4.0] - 2026-12-14

### Ændret
- Live og Øve viser sangens placering på listen. Du kan flytte en sang op eller ned uden at skifte sang på musikskærmene. Knapperne er slået fra, når sangen ikke kan flyttes længere.

### Nyt
- Hop til en markeret sektion eller sangens start i Live og Øve. Tilsluttede skærme følger bandlederen.
- Tilføj indtælling, tempo, stemning, capo, hvem der starter, og en afslutning i sangkilden. Gem kladden for at dele oplysningerne.
- Sæt en pedal, der fungerer som tastatur, op under Tilslut → Fodpedal. Aktivér den derefter i Live eller Øve. Pedalen stopper ved enderne af listen og ignorerer lange eller hurtige tryk.
- Nye installationer får den originale demosang The Last Bus Home med tekst, akkorder og spillenoter. Eksisterende biblioteker beholder deres sange.
- Importer i Sange og Øve giver adgang til filimport og søgning i LRCLIB efter enkelte sange eller en hel sangliste. Gennemgå hver indspilning og gem kladden enkeltvis, med toneart og spillenoter efter behov.
- Søg i LRCLIB fra Sange på masteren efter kunstner, titel eller begge dele. Gennemgå indspilningen og åbn teksten som en kladde. Importér eventuelt MIDI først for at kombinere teksten med forslag til akkorder. Gem sang gemmer den færdige kladde.

## [0.3.0] - 2026-12-13

### Nyt
- Tilslut telefoner og computere med en QR-kode eller pinkode. De følger Live, Øve, Sange og Sætlister. Hold markøren over Tilsluttet for at se, hvem der er med.
- Find masteren via det lokale Wi-Fi, og tildel skærme med en kode under Tilslut. Her kan du også fjerne eller ændre tildelingerne.
- Åbn Indstillinger i menuen Tilstand for at styre musikere, roller, bandnavn, sprog, skærmbelysning og opdateringer. Gennemgå fulde akkorder, grundtoner og instrumenttransponering under Sange.
- Markér tekst under Sange, og højreklik for at gennemgå ændringer, der gælder for flere ens linjer i ChordPro-kladden.
- Forbered sangark hjemme med prepare.py. Brug et godkendt ChordPro-katalog via HTTPS eller sangtekster fra LRCLIB, eventuelt med akkordforslag fra MIDI. Eksportér den gennemgåede .cho-fil til den offline master.
- Tilføj fælles noter eller noter til en enkelt musiker fra forhåndsvisningen af en gemt sang. Højreklik på en linje, en overskrift eller mellemrummet mellem to sektioner for at placere noten.
- Transponér den aktive sang i halvtoner fra masteren i Live eller Øve. Musikskærmene får sangarket i den nye toneart. Den gemte sangkilde bevares.
- Transponér kilden under Sange. Ændringerne gælder kladden, indtil du trykker Gem sang.
- Højreklik på en tekstlinje eller en sektionsoverskrift på øvearket, og vælg i dialogen, om noten skal deles med alle eller med én musiker.
- Tilføjede en skrivebordsapp til masteren med en fast datamappe for hvert styresystem og installationspakker til Windows, macOS og Linux via GitHub Actions.
- Musikere kan redigere private noter direkte på musikskærmen. Noterne gemmes med det samme. RPCS kontrollerer musikerens adgang, før private noter vises. Bandlederens fælles noter vises på alle skærme.
- Opret, redigér og slet private noter for hele sangen eller en enkelt tekstlinje. Noterne gemmes separat fra bandets fælles ChordPro-kilde.

## [0.2.0] - 2026-12-13

### Nyt
- Import af OnSong-filer åbner en redigerbar ChordPro-kladde til gennemgang. Importen konverterer sangoverskrifter, metadata, sektioner, akkorder i tekstlinjer og genkendelige akkorder over tekstlinjerne.
- Import af MIDI og ChordPro åbner en kladde til gennemgang. MIDI bruger indlejret tekst og akkorder, hvor de findes, og viser ellers tydeligt markerede akkordforslag og korte oplysninger om filen.
- Gem sætlister, vælg sang og rækkefølge fra masteren, og gå til forrige eller næste sang. Musikskærmene opdateres med det samme.
- Musikskærmen kan vises i fuld skærm. Den viser forbindelsesstatus, installeret version og versionshistorik uden internet.
- Find sange i store biblioteker med søgning, sortering efter titel eller kunstner og navigation fra A til Z.
- Styr belysning med en lyssensor på masteren og brug Mørk scene som standard, når sensoren ikke har et resultat. Hver musikskærm har egne valg for lys og sangformat.
- Den senest valgte sang og kladder, der ikke er gemt, kan gendannes lokalt efter genindlæsning.
- Opsætningsscripts til Raspberry Pi understøtter masterens offline hotspot, automatisk tilslutning og start direkte i fuld skærm.
- Masteren viser, hvilke musikskærme der er tilsluttet.
- Tilføjede et blåt musiklogo og layouts, der tilpasser sig skærmstørrelsen.
- Private musikernoter og bandlederens fælles noter vises med det samme i Øve og på musikskærmene. Kun den pågældende musiker ser sine private noter.
- Slet sange fra Sange. RPCS fjerner samtidig sangen fra sætlister og øvelister og sletter de tilknyttede noter.
- Højreklik på markerede sanglinjer for at indsætte mærker til omkvæd, vers, bro, intro, afslutning eller instrumentale sektioner.

### Ændret
- Den blå markering langs omkvædet fortsætter uden huller mellem tekstlinjerne i masterens forhåndsvisning og på musikskærmene.
- Noter for en hel sektion vises lige under sektionens overskrift på musikskærmen.
- Programmet fik navnet RPCS - Rehearsal, Performance & Chord System. Raspberry Pi er fortsat understøttet.
- Tekstlinjerne vises som standard med 10 px mellemrum på masteren og musikskærmene. Sangens kildetekst bevares.
- Masterens forhåndsvisning bruger en mørk baggrund som standard. Du kan vælge Lyst lokale.
- Sangtitler og kunstnernavne er centreret, og sektionsoverskrifterne er gjort lettere at læse.
- Akkorder står lige over sangteksten med ca. 10 px mellem tekstlinjerne.
- Import af MIDI, OnSong og ChordPro bruger ensartede linjeskift. OnSong fjerner overflødige blanklinjer mellem tekstlinjer og bevarer afsnitsskift. Hver musiker kan gemme egen skriftstørrelse og linjeafstand, mens sangkilden bevares.
- Master og musikskærme fungerer uden internet. Søgning efter nye sange på nettet er planlagt til en senere version på hjemmecomputeren.

# Een D-HYDRO-model inspecteren vanuit GIS

Uitvoerbaar · 2 december 2026 · bronrevisie `a360fadc75070767da3265a177179b3e81205d04` · schone werkboom bij aanvang van het onderzoek

Een modelleur wil een aangeleverd model in GIS kunnen inspecteren, zien met welke bronnen de kaart is gemaakt en de kaart opnieuw kunnen maken na een modelwijziging. De oorspronkelijke modelbestanden blijven leidend. Een geldige schematisatie is ook vóór de eerste simulatie een volledige oplevering.

## Begrippen

**Modelonderdeel.** Eén benoemde instantie in de gekoppelde berekening, bijvoorbeeld het stromingsmodel of de regeling. Twee instanties van hetzelfde type kunnen elk hun eigen invoer en objecten hebben.

**GIS-uitgave.** De bij elkaar horende schematisatiekaarten, beschikbare resultaatkaarten en hun inventaris voor één gekozen vertrekpunt. Een opgeslagen grafiek is een op aanvraag gemaakt product bij die uitgave.

**Entrypoint (vertrekpunt).** Het bestand dat de modelleur kiest om de export te starten, bijvoorbeeld `fm/DFM.mdu` of `dimr_config.xml`.

**Exportscope.** Het modelonderdeel of de verzameling modelonderdelen, resultaten en koppelingen die in één uitgave thuishoren.

**Modelroot.** De modelmap waaronder de standaarduitgave `gis` valt. De modelleur kan een andere exportlocatie opgeven.

## Gebruikssituaties en acceptatiecriteria

- **GIS-01 · Model kiezen.** Voor één FM-onderdeel kiest de gebruiker het MDU-bestand. Voor het hele gekoppelde model kiest de gebruiker de DIMR-configuratie. De eerste versie toont de bestaande FM-kaartlagen, een overzicht van de modelonderdelen voor waterbeweging (FM), neerslag-afvoer (RR) en regeling (RTC) en hun gedeclareerde uitwisselingen. Twee gelijknamige kunstwerken in verschillende modelonderdelen moeten apart herkenbaar blijven.
- **GIS-02 · Kaarten openen.** De gebruiker kan de map `gis` met kaarten, tabellen, opgeslagen grafieken en standaardstijlen in een andere werkdirectory openen, ook wanneer de modelbestanden niet zijn meegestuurd. Schematisatie en berekende resultaten zijn afzonderlijk herkenbaar. Ruimtelijke gegevens behouden hun oorspronkelijke coördinatenstelsel.
- **GIS-03 · Van kaart naar bron.** Bij een maximum van een stuw kan de gebruiker achterhalen uit welk modelonderdeel, resultaatbestand en welke kunstwerkreeks het komt. Als de vijfde cel in het modelbestand een andere cel is dan de vijfde in de simulatie-uitvoer, mag hun gelijke volgnummer geen koppeling opleveren.
- **GIS-04 · Actualiteit controleren.** Een vervangen ruwheidskaart, een nieuw beschikbaar resultaat of een vervallen verwijzing naar een randvoorwaarde wordt bij controle herkenbaar gemeld. Een andere versie of Git-revisie van het exportgereedschap maakt de export eveneens verouderd.
- **GIS-05 · Opnieuw opbouwen.** De uitgave houdt vaste bestandsnamen. Als één van de bestaande GeoPackages nog open is, stopt herbouw en vermeldt de melding welk bestand moet worden gesloten. Na sluiten en opnieuw starten worden model en resultaten gezamenlijk vervangen. Na een mislukte herbouw moet de vorige complete uitgave inclusief grafieken terug te krijgen zijn.
- **GIS-06 · Dezelfde uitkomst voor afnemers.** Een modelleur, een script en een toekomstige QGIS-plugin kunnen vaststellen welke kaarten er zijn, welke bronnen veranderd zijn en welke gegevens ontbreken. Het overzicht verwijst ook naar eventuele aanvullende producten, zoals grafieken en profielen.
- **GIS-07 · Model zonder resultaten.** Heeft een model nog geen run, dan kan de gebruiker de volledige ondersteunde schematisatie importeren en inspecteren. Het overzicht meldt dat er geen resultaten beschikbaar zijn. Een model mét resultaten levert de beschikbare ondersteunde afleidingen, waaronder snelheidsmaxima waar de uitvoer dat toelaat. Een pas later beschikbaar resultaat wordt bij de volgende controle herkend.
- **GIS-08 · Grafieken kiezen.** De gebruiker kan één of meerdere objecten selecteren om grafieken van de oorspronkelijke tijdreeksen te maken. Hiervoor moet het bijbehorende resultaatbestand beschikbaar zijn. Bij vijf objecten waarvan één geen reeks heeft, krijgt de gebruiker vier afzonderlijke grafieken en een melding met de identiteit van het vijfde object.
- **GIS-09 · Herkomst van het gereedschap.** Een export uit een gewijzigde ontwikkelversie is toegestaan. De volledige commit en de afwijkende werkboom zijn herkenbaar. De export krijgt dan geen bevestiging van reproduceerbaarheid vanuit die commit. Ook een geïnstalleerde officiële uitgave vermeldt haar bouwcommit.

- **GIS-10 · Onvolledig controleerbare bronnen.** Een onbegrepen bronverwijzing blijft met de reden zichtbaar. De bruikbare lagen blijven beschikbaar. Loopt een controle tegen een onbereikbare bron aan, bijvoorbeeld bij een los aangeleverde GIS-map, dan kan zij de actualiteit voor die bron niet bevestigen. De gebruiker kan de opgeslagen kaarten direct openen. Volledige broncontrole is een afzonderlijke handeling die voortgang toont.

- **GIS-11 · Grafieken vervallen bij herbouw.** De map `gis/plots/` is gereserveerd voor tijdelijke grafieken. Staan er vijf grafieken, dan zijn er na een geslaagde herbouw nul. Ook de grafiekvermeldingen verdwijnen uit de inventaris. Dit geldt eveneens bij ongewijzigde modelinvoer. De gebruiker kan daarna opnieuw grafieken aanvragen. Eigen bestanden buiten de beheerde producten, bijvoorbeeld `gis/inspectie.qgz`, blijven behouden.

## Aanvulling centrale GIS-map

Uitvoerbaar · 2 december 2026 · bronrevisie `0ade1804936dedd750df175d9bf98b929e94cb65`.

- **GIS-12 · Plaats van de uitgave.** Als `beek/dimr_config.xml` verwijst naar `beek/fm/DFM.mdu`, leveren beide vertrekpunten standaard een uitgave in `beek/gis` op. Voor een zelfstandige `beek/fm/DFM.mdu` is dat `beek/fm/gis`. Kiest de modelleur `inspectie/kaarten` als bestemming, dan verschijnt de uitgave rechtstreeks in die map.
- **GIS-13 · Meerdere configuraties.** Twee configuraties naast elkaar die dezelfde MDU als FM-invoer gebruiken wijzen één modelroot aan. Liggen de verwijzende configuraties op verschillende niveaus, dan toont de export hun paden en kiest de modelleur een bestemming. Een configuratie met een gelijknamige MDU in een andere componentmap telt niet mee.
- **GIS-14 · Inhoud en herbouw.** Met de MDU als vertrekpunt krijgt de modelleur één FM-onderdeel en zijn beschikbare resultaten. Met DIMR krijgt de modelleur ook de gedeclareerde componenten en koppelingen. Bij een bezette bestemming identificeert de export de bestaande uitgave. Herbouw hoort bij het vastgelegde vertrekpunt. Een poging om van FM naar DIMR te wisselen of omgekeerd laat alle kaarten en grafieken intact. De modelleur kan de vorige uitgave verplaatsen of een andere bestemming kiezen.

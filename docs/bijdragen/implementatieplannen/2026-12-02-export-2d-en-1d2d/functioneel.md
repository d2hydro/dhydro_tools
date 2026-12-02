# 2D-rekencellen en 1D–2D-koppelingen exporteren

Uitvoerbaar · 2 december 2026 · bronrevisie `e0f67c128cd4c253b02024147d09ac2f75d81ec1`

Gebruik het modelbestand (MDU) om in QGIS te zien hoe het 2D-rooster en het 1D-netwerk van een D-Flow FM-model op elkaar aansluiten. De uitvoer is één GeoPackage met het model en de standaardstijlen.

## Begrippen

**2D-rekencel**

Een vlak van het rekenrooster, begrensd door de hoekpunten die het model bij die cel opslaat.

**Bodemhoogte van een rekencel**

De opgeslagen hoogte van de bodem op de locatie van de rekencel, ten opzichte van het verticale referentievlak van het model. Hoekpunthoogtes zijn hoogtes op de hoeken van de cel.

**1D–2D-koppeling**

De in het model vastgelegde verbinding tussen één 1D-rekenknoop en één 2D-rekencel.

## Functionele acceptatiecriteria

- **MODEL-2D-01 · Rekencellen.** Een rooster van twee driehoekige cellen en één vierhoek levert drie vlakken op. Elk vlak volgt zijn eigen modelhoekpunten. Dit geldt ook voor een model met uitsluitend een 2D-rooster. Een 1D-model levert de bestaande 1D-lagen op.
- **MODEL-2D-02 · Bodemhoogtes.** De vlakkenlaag bevat een numerieke bodemhoogte per cel en geeft de broneenheid weer als die bekend is. Een celwaarde van `-1,25 m` komt als `-1,25` met eenheid `m` in de tabel. Een cel met ontbrekende celhoogte blijft zichtbaar met een leeg hoogteveld, ook als de hoekpunthoogtes bekend zijn. Een opgeslagen nul blijft nul.
- **MODEL-2D-03 · Koppelingen.** Twee verbindingen van dezelfde rekenknoop naar twee verschillende cellen leveren twee regels op. De koppelingen blijven herleidbaar naar de rekenknoop en cel en behouden hun bron-ID als die bestaat. Een knoop op `(0, 0)` en een opgeslagen celcentrum op `(3, 2)` krijgen een lijn tussen die coördinaten. Bij afwezigheid van een opgeslagen celcentrum ligt het eindpunt binnen de cel. Bij samenvallende eindpunten blijft de koppeling in de tabel staan zonder kaartlijn. Elke getekende verbinding is gestippeld, lichtgrijs en licht transparant, met een naar buiten gerichte pijlpunt aan beide uiteinden. De weergave blijft gelijk als de stroming omkeert.
- **MODEL-2D-04 · Afwezigheid en fouten.** Een model zonder koppelingen krijgt geen koppelingenlaag. Een koppeling naar een onbestaande knoop of cel geeft een melding met de betrokken koppeling en levert geen GeoPackage op. De export houdt rekening met de horizontale bron-CRS en meldt tegenstrijdige CRS-declaraties. Als het model de CRS niet opgeeft, kan de gebruiker die opgeven met de bestaande exportoptie.
- **MODEL-2D-05 · GeoPackage.** Het bestaande exportcommando schrijft de toepasselijke lagen en hun standaardstijlen naar één nieuw bestand. QGIS toont daarin de celgrenzen en de koppelingen. Bestaande modelbestanden en een al bestaand uitvoerbestand blijven intact.

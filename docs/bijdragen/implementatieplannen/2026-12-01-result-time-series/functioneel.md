# Een tijdreeks op een modellocatie

**Uitvoerbaar · 1 december 2026 · bronrevisie `aa1dabf`.** Onderdeel van het [implementatieplan](technisch.md).

Een modelleur kiest een locatie in één berekening en krijgt een tabel en een grafiek van de opgeslagen uitvoermomenten. Een station is een opgegeven uitvoerlocatie. Een kunstwerk kan aparte waterstanden aan weerszijden hebben. In het 1D-rooster ligt de waterstand op een rekenknoop en de langsstroomsnelheid op de verbinding tussen twee knopen. In 2D kan de modelleur op een celvlak de grootte van de horizontale snelheidsvector bekijken. Een normaalsnelheid op een celrand heeft een eigen richting en locatie.

| ID | Controleerbare uitkomst |
| --- | --- |
| T01 | De modelleur opent de MDU. Een gekozen station of kunstwerk gebruikt de geschiedenisuitvoer (HIS). Een rekenelement gebruikt de kaartuitvoer (MAP). Ook een afzonderlijk bestand met tijdreeksen is bruikbaar. Met alleen een opgeslagen FOUR-maximum krijgt de gebruiker een melding dat de oorspronkelijke meetreeks nodig is. |
| T02 | De tabel en grafiek benoemen de gekozen locatie. Selectie op station-ID, kunstwerk-ID, oorspronkelijke element-ID of bronindex levert hetzelfde resultaat als het om hetzelfde object gaat. Een bronindex begint bij nul en hoort bij een concrete MAP- of HIS-resultaatlaag en berekening. Een FOUR-laag levert een melding met de ondersteunde lagen. Bij meerdere kunstwerktypen met dezelfde bronindex geeft de gebruiker ook het type op. |
| T03 | Een XY-coördinaat kiest de 2D-rekencel die het punt bevat. Op een gedeelde celrand geeft de toepassing de kandidaatcellen. Buiten het rooster of in een zuiver 1D-model volgt een melding. Voor een 1D-knoop kiest de modelleur het oorspronkelijke knoop-ID. |
| T04 | Een geselecteerde 1D-verbinding toont bodem en waterstand op beide eindknopen afzonderlijk, met de oorspronkelijke eindknoop-ID’s waar beschikbaar. De snelheid of het debiet hoort bij de verbinding. Bij waterstanden van 10 en 12 m verschijnen twee lijnen op 10 en 12 m. Een geselecteerde 1D-knoop gebruikt zijn eigen reeksen. Voor een gericht verbindingsdebiet kan de modelleur de gewenste verbinding kiezen. |
| T05 | Een langsstroomsnelheid van −0,927 m/s verschijnt standaard als 0,927 m/s en op verzoek als −0,927 m/s. Horizontale componenten (3, 4) m/s op hetzelfde tijdstip leveren 5 m/s. Een getekende vectorlengte heeft geen gedefinieerde richting. De modelleur kan het debiet in m³/s op de rechteras zetten. De legenda onderscheidt een opgeslagen debietgrootte van een getekend doorstromingsdebiet. |
| T06 | De grafiek toont de opgeslagen bodemhoogte en waterstand in meter op de linkeras en de geselecteerde stromingsgrootheid rechts. Bij kunstwerken verschijnen de boven- en benedenwaterstand als afzonderlijke lijnen. Elke zijde of eindknoop krijgt lichtblauwe vulling tussen haar eigen geldige bodem en waterstand. Een ontbrekende bodem laat die waterstand zichtbaar en die zijde ongekleurd. Een kruinhoogte of waterdiepte vervangt geen van de hoogten. Een onbekend verticaal referentievlak krijgt geen NAP-label. |
| T07 | De tabel en de grafiek gebruiken de oorspronkelijke tijdstippen en kalender. Een ontbrekend monster onderbreekt de lijn. Een geldig nuldebiet blijft nul. Een enkele uitvoerstap verschijnt als een zichtbaar punt met zijn tijdstip. Een onbruikbare tijdas krijgt een melding. |
| T08 | Dezelfde locatiekeuze via Python en de opdrachtregel levert dezelfde reeksen, eenheden en herkomst. De gebruiker kan een zelfstandig leesbare PNG of SVG opslaan en de tabel in een notebook gebruiken. Bronbestanden blijven intact. |

## Controle met de Geleenbeek

In de ontvangen juli-uitvoer toont station `M_999999` op 10 juli 2021 om 00.30 UTC een waterstand van circa 23,869 m. Alle opgeslagen bodemwaarden voor dit station ontbreken. De waterstand en de snelheid blijven zichtbaar, de bodemlijn en de blauwe vulling vervallen. Bij duiker `D_13770` zijn op hetzelfde tijdstip de snelheid 0,927 m/s en het getekende debiet −0,590 m³/s. Met getekende snelheid wordt de waarde −0,927 m/s.

In de T100-uitvoer geeft verbinding 5 op 10 november 2023 om 08.00 UTC twee waterstanden, circa 66,313 en 66,089 m. De bijbehorende bodemhoogten zijn 65,260 en 64,966 m. De rechteras toont op dat tijdstip de snelheid van de verbinding, circa 0,935 m/s, of op verzoek het debiet van 2,903 m³/s.

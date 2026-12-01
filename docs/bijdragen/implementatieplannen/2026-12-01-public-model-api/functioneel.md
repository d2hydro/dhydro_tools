# Een D-HYDRO-model inspecteren

**Uitvoerbaar · 1 december 2026 · bronrevisie `7855e74`.** De modelleur heeft het ontwerp bevestigd. De werkboom was schoon bij aanvang.

## Gebruik en afbakening

Een modelleur opent de MDU van één D-Flow FM-schematisatie. Vanuit hetzelfde model kan diegene de 1D-takken, rekenknopen en kunstwerken bekijken, een selectie in een notebook onderzoeken of een zelfstandig GeoPackage voor een collega maken. Een gekoppeld 2D-rooster mag aanwezig zijn. Voor deze inspectie zijn een simulatie en resultaatbestanden overbodig.

Een **tak** heeft een hartlijn, een modellengte en twee eindknopen in het netwerk. Een **rekenknoop** heeft een eigen identificatie en ligt op een tak. Een **kunstwerk** kan op één locatie liggen, een lijn volgen of als samengesteld kunstwerk naar andere kunstwerken verwijzen. Een **simulatieresultaat** hoort bij een bepaalde berekening. Een opgelegde afvoerreeks bij een modelrand is daarentegen invoer voor die berekening.

## Functionele acceptatiecriteria

| ID | Wat de modelleur kan controleren |
| --- | --- |
| F01 | Open een schematisatie met twee takken en drie rekenknopen. Het takkenoverzicht bevat twee hartlijnen met de oorspronkelijke tak- en eindknoopidentificaties. Het knopenoverzicht bevat drie punten met hun eigen identificatie, tak en afstand langs die tak. Beide overzichten kunnen afzonderlijk worden opgevraagd. |
| F02 | Een tak loopt in meters van (0, 0) via (0, 40) naar (60, 40) en heeft een modellengte van 200 m. Een stuw op 100 m ligt halverwege de hartlijn op (10, 40). Voor een rekenknoop op dezelfde afstand met expliciete broncoördinaten (9, 41) verschijnt (9, 41). Een opgeslagen knoopafstand van 0,1 km blijft zichtbaar als 0,1 km. |
| F03 | Alle ruimtelijke overzichten en de kaart behouden het oorspronkelijke coördinatenstelsel. Bij een onbekend stelsel moet de modelleur dit bij openen opgeven. Een opgave die strijdig is met een bekend bronstelsel geeft een fout. De oorspronkelijke coördinaten blijven behouden. |
| F04 | Onder kunstwerken vindt de modelleur een eigen tabel voor elk aanwezig type. Twee stuwen en één pomp leveren een stuwentabel met twee rijen en een pompentabel met één rij. Pompinstellingen staan uitsluitend bij pompen. Lijnvormige kunstwerken behouden hun lijn. Een samengesteld kunstwerk met leden op verschillende locaties staat bij de samengestelde kunstwerken met een lege geometrie en de leden in bronvolgorde. |
| F05 | Per kunstwerk zijn het oorspronkelijke ID, type, toepasselijke ingestelde parameters en relaties terug te vinden. Een stuw met kruinhoogte 1,25 houdt de waarde 1,25. Een pomp met twee ingestelde trapcapaciteiten houdt beide waarden in volgorde. Ook een extra broninstelling die de lezer niet herkent, blijft raadpleegbaar met de oorspronkelijke spelling en waarde. |
| F06 | Een modelleur voegt in een notebook een kolom `controle` toe en verwijdert een van twee takken uit de eigen werktabel. Bij opnieuw opvragen ziet de modelleur beide brontakken. Een daaropvolgende standaardexport bevat beide takken met de modelvelden. De bronbestanden blijven bij alle inspecties en exports intact. |
| F07 | Bij openen is een netwerk verplicht. Een gedeclareerd maar ontbrekend kunstwerkbestand geeft direct een fout met de bestandsnaam. Ook een aanwezige stuw die naar een onbekende tak verwijst geeft bij openen een fout met het stuw-ID en de tak. Een MDU zonder gedeclareerde kunstwerken is geldig en levert een lege verzameling kunstwerktypen. |
| F08 | Vanuit de bibliotheek en vanaf de opdrachtregel ontstaat bij gelijke invoer dezelfde zelfstandig leesbare kaart. Die bevat takken, rekenknopen en afzonderlijk gestileerde lagen voor de aanwezige kunstwerktypen. Puntvormige stuwen heten `structures_weir` en pompen `structures_pump`. Lijnvormige objecten krijgen per type een laag met de toevoeging `_lines`. Deze lagen vervangen de oude verzamellagen bij nieuwe exports. In een eigen QGIS-project kan de modelleur de lagen in een uitklapbare groep plaatsen. |
| F09 | De modelleur kiest een nieuw bestand met de extensie `.gpkg`. Een bestaande bestemming blijft intact. Bij een fout verschijnt geen gedeeltelijk resultaat. |
| F10 | De inspectie van takken, rekenknopen en kunstwerken werkt ook bij een gekoppeld model met ruim een miljoen 2D-cellen. De 2D-cellen en uitkomsten van berekeningen hoeven daarvoor niet te worden ingelezen. Na de controle bij openen kan de modelleur de ondersteunde 1D-gegevens herhaaldelijk opvragen zonder de bronbestanden opnieuw te lezen. |

## Later gebruik

Dezelfde schematisatie kan later rekenverbindingen, profiellocaties met gedeelde profieldefinities, randvoorwaarden, laterale toestromingen en een selectie van 2D-cellen aanbieden. Een modelleur moet twee berekeningen van dezelfde schematisatie naast elkaar kunnen onderzoeken zonder dat het openen van het model één berekening selecteert. Deze onderdelen vallen in een volgende opdracht.

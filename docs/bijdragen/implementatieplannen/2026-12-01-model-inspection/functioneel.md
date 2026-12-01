# GeoPackage voor modelinspectie

Uitvoerbaar, 1 december 2026, basisrevisie `0e5cae6454a91b9bfcaa88e325245dcd3b1a7974`. De werkmap bevatte het lokale `AGENTS.md`.

Een modelleur kiest een bestaand D-HYDRO-model en maakt daarvan één GeoPackage dat zelfstandig in QGIS opent. De uitvoer is bedoeld om invoerobjecten op de kaart te vinden en hun parameters en onderlinge relaties op te zoeken.

- **F1 — Branches.** Elke 1D-branch volgt de volledige oorspronkelijke lijn en behoudt zijn ID, eindknoop-ID's en modellengte. Een branch met een bocht behoudt die bocht.
- **F2 — Rekenknopen.** Iedere 1D-rekenknoop staat eenmaal op zijn oorspronkelijke XY-positie, met ID, branch-ID en afstand langs die branch. Een gedeelde rekenknoop behoudt de branchverwijzing uit het meshbestand. Waar alleen de branch en afstand bekend zijn, volgt de positie uit de branchlijn.
- **F3 — Kunstwerken.** Ieder kunstwerk behoudt ID, type en ingevoerde parameters in hun oorspronkelijke eenheden. Een stuw op 25 m van de start van een rechte branch van 100 m staat op een kwart van de lijn. De positie volgt de lijn ook na een bocht. Een coördinaat- of polylijndefinitie levert de opgegeven lijn. Ontbrekende of onbruikbare locatieverwijzingen geven een foutmelding met het betrokken object.
- **F4 — Samengestelde kunstwerken.** De leden behouden hun eigen kenmerken en de volgorde van hun ID's blijft bij de groep beschikbaar. Wanneer alle leden dezelfde positie hebben, gebruikt de groep die positie. Wanneer de posities verschillen, blijft de groep met zijn relaties raadpleegbaar in de attributentabel.
- **F5 — Coördinatenstelsel.** Een bekend oorspronkelijk CRS wordt aan de uitvoer toegekend zonder de oorspronkelijke punten te verplaatsen. Bij onbekende broninformatie geeft de gebruiker het CRS op. Een strijdige opgave geeft een foutmelding.
- **F6 — Zelfstandig GeoPackage.** QGIS toont branches, rekenknopen en kunstwerktypen met herkenbare ingebouwde standaardstijlen. Het bestand is kopieerbaar en de geometrieën en attributen blijven leesbaar met een andere GeoPackage-lezer. Een model zonder kunstwerken levert een lege kunstwerklaag op.
- **F7 — Invoer en uitvoer.** Dezelfde export is beschikbaar vanuit Python en de opdrachtregel. Een bestaande uitvoer of mislukte export beschadigt geen bestand. Alle invoerbestanden worden alleen gelezen.

De referentieproef levert 507 branches, 10.186 rekenknopen en 1.146 kunstwerken. Het netwerk vermeldt een onbekend geprojecteerd CRS. De modelbegrenzing uit de projectgegevens gebruikt EPSG:28992, die voor die proef expliciet wordt opgegeven.

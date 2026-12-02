# Een D-HYDRO-model inspecteren in QGIS

Uitvoerbaar · bevestigd op 2 december 2026 · bronrevisie `b45ede814d60d29440fe61212dd11e04e900a9b3` · bij aanvang waren de lokale stijlen van de rekenknopen en 1D–2D-koppelingen gewijzigd.

Een modelleur kan de schematisatie van een aangeleverd D-HYDRO-model op de kaart zetten, ook vóór de eerste berekening. Vanuit dezelfde modelgroep kan de modelleur de GIS-uitgave controleren, resultaatkaarten toevoegen en tijdreeksen bekijken. Een collega die alleen de GIS-uitgave ontvangt kan de kaarten zelfstandig openen.

## Begrippen

**GIS-uitgave.** De bij elkaar horende kaarten, tabellen en inventaris voor één vertrekpunt en exportscope. Een MDU vertegenwoordigt één FM-onderdeel. De DIMR-configuratie vertegenwoordigt het gekoppelde model, ook als beide bestanden tot dezelfde modelmap behoren.

**Modelgroep.** De plek in één QGIS-project waar de gebruiker een GIS-uitgave terugvindt. Twee modellen mogen allebei een onderdeel ‘DFM’ en een meetpunt ‘OBS_001’ hebben.

**Runtime.** De installatie van D-HYDRO Tools waarmee de modelleur een uitgave maakt of controleert en grafieken genereert. Bij het bekijken van bestaande kaarten volstaan de bestanden uit de uitgave.

## Eerste opening en herbouw

Met de [meegeleverde indeling](../../../../dhydro_qgis/layer_tree.toml) heet de hoofdgroep bij `Geleenbeek/gis` bijvoorbeeld `Geleenbeek`. De map rond de geopende uitgave bepaalt de standaardnaam, ook bij een kopie of een zelfgekozen exportlocatie. Voor elk FM-onderdeel staat er een eigen groep. `DFM.mdu` levert `fm-dfm` op. Onderstaande boom toont de volgorde van boven naar beneden. Alle groepen zijn bij de eerste opening uitgeklapt. Het vinkje hoort bij het item zelf.

```text
Geleenbeek                         [aan]
└── fm-dfm                         [aan]
    ├── observation points         [aan]
    ├── structures                 [uit]
    │   ├── compound               [aan]
    │   ├── pump                   [aan]
    │   ├── weir                   [aan]
    │   ├── bridge                 [aan]
    │   ├── orifice                [aan]
    │   └── culvert                [aan]
    ├── 1d mesh                    [uit]
    │   └── computational nodes    [aan]
    ├── branches                   [aan]
    └── 2d mesh                    [uit]
        ├── 1d2d links             [aan]
        └── faces                  [aan]
```

Met één klik op `2d mesh` zet de modelleur beide lagen aan. De schaalregels van de meegeleverde stijlen blijven gelden. Een puur 2D-model met alleen cellen toont uitsluitend de hoofdgroep, de FM-groep en `2d mesh → faces`. Andere aanwezige kunstwerktypen volgen alfabetisch na de genoemde typen. Heeft één type zowel punten als lijnen, dan blijven beide kaartlagen afzonderlijk bedienbaar, bijvoorbeeld `bridge` en `bridge lines`.

Bij een gekoppeld model staan de DIMR-tabellen samen onderaan de hoofdgroep in `components and exchanges`. De eerste opening toont de schematisatie. Met ‘Import results’ komen de resultaatlagen bovenaan hun eigen FM-groep in `results`. Beide groepen staan bij toevoegen aan en zijn uitgeklapt. Een opgeslagen QGIS-project bewaart de eigen laagkeuze.

Een eerder toegevoegde uitgave opnieuw openen selecteert de bestaande modelgroep. Een collega die alleen de map `gis` heeft, kan ‘Open GIS export’ gebruiken en al geleverde resultaatkaarten toevoegen. Voor het vinden van een uitgave vanuit een nieuw MDU- of DIMR-bestand, valideren, herbouwen of nieuwe grafieken is een werkende runtime nodig.

## Zelf de lagen indelen

De GIS-uitgave bepaalt welke gegevens beschikbaar zijn. In ‘Settings’ kan de modelleur een eigen `layer_tree.toml` kiezen en met ‘Edit configuration…’ direct in een teksteditor openen. Wie begint met de meegeleverde indeling krijgt bij bewerken een eigen kopie. Verplaats bijvoorbeeld `branches` naar de eerste plek in de FM-groep of zet bij `2d mesh` de standaardzichtbaarheid aan. Na opslaan geldt de indeling ook voor eerder gemaakte uitgaven die opnieuw als groep worden toegevoegd.

Een regel voor `structures_weir` boven `structures_*` plaatst de stuwen op de gekozen plek. De wildcard plaatst de overige aanwezige kunstwerklagen, elk één keer. Een ontbrekende laag vervalt. Een groep zonder passende lagen verschijnt niet. Lagen zonder regel blijven beschikbaar in het GeoPackage. Een fout in een gekozen bestand geeft een melding met de bestandsnaam; de gebruiker kan het bestand herstellen of teruggaan naar de standaardinstelling.

## Acceptatiecriteria

| ID | Wat de modelleur kan controleren |
| --- | --- |
| QP-01 | ‘Open D-HYDRO model’ en slepen van hetzelfde modelbestand geven dezelfde uitkomst. Is er voor dit vertrekpunt al een passende uitgave, dan opent die direct. Anders krijgt de gebruiker een aanbod om een schematisatie te maken. Bij een bezette bestemming of meerdere mogelijke modelmappen kan de gebruiker een andere bestemming kiezen. |
| QP-02 | Met ‘Open GIS export’ kan een collega de uitgave openen wanneer het oorspronkelijke model en de runtime ontbreken. De schematisatie, eventuele DIMR-tabellen en de meegeleverde stijlen zijn in QGIS herkenbaar. Openen start geen broncontrole. |
| QP-03 | De aangeklikte modelgroep, subgroep of laag in het lagenpaneel bepaalt voor welke uitgave een opdracht geldt. Bij een losse achtergrondlaag zijn modelacties grijs. Een actie voor de Geleenbeek verandert geen lagen, kaarten of grafieken van de Roer. |
| QP-04 | ‘Import results’ laadt al gepubliceerde resultaatkaarten direct. Bij ontbrekende kaarten biedt het herbouw met resultaten aan en meldt het vooraf welke lagen tijdelijk sluiten en dat de opgeslagen grafieken na succes vervallen. Levert deze actie geen enkele resultaatkaart op, dan blijven de vorige uitgave en grafieken behouden en krijgt de modelleur de reden per onderdeel. |
| QP-05 | ‘Validate GIS export’ onderscheidt actueel, verouderd, ongeldig en onzeker en toont de oorzaken. Tijdens een langlopende controle kan de modelleur de kaart blijven gebruiken. |
| QP-06 | Herbouw sluit en heropent alleen de beheerde lagen van de gekozen uitgave. Een tweede, los geopende laag uit hetzelfde bestand, een onopgeslagen bewerking of een externe bestandsblokkade stopt de herbouw. De melding benoemt de laag of het bestand en de vorige uitgave blijft bruikbaar. Bij geslaagde herbouw vervallen alle grafieken in `gis/plots`. |
| QP-07 | Twee geselecteerde meetpunten met beschikbare tijdreeksen in de actieve laag leveren één grafiek per meetpunt op, ook als in een andere laag nog iets geselecteerd staat. Het verslag vermeldt welke selectie geen grafiek opleverde en waarom. Een grafiek hoort bij het gekozen model en de juiste berekening. |
| QP-08 | Er is één compacte Engelstalige uitklapknop ‘D-HYDRO Tools’ met het Waterlagen-icoon. Het groene vinkje of oranje uitroepteken is ook als tekst te begrijpen. ‘Runtime’ toont pad, versie, revisie, status en eventuele fout, en laat de gebruiker het pad instellen en opnieuw controleren. |
| QP-09 | De ontwikkelaar koppelt de plugin op Windows x64 aan een gekozen bestaand QGIS 3.44 LTR-profiel. Het profiel gebruikt standaard de bestaande globale Pixi-launcher. De ontwikkelaar kan een wijziging in beide delen testen en de koppeling weer verwijderen. ‘About D-HYDRO Tools’ vermeldt D2Hydro als onafhankelijke ontwikkelaar, geeft Deltares credits voor D-HYDRO en Ribasim en verwijst naar repository en meldpunt. |
| QP-10 | Bij eerste opening komt de boom overeen met bovenstaand voorbeeld voor de aanwezige lagen. De laagnamen zijn Engels, in kleine letters met spaties. Groepen met geen enkele laag ontbreken. Elk uitgeschakeld onderdeel kan met één klik al zijn aangevinkte lagen tonen. |
| QP-11 | Twee DIMR-onderdelen die beide `DFM.mdu` gebruiken krijgen herkenbare, unieke namen in dezelfde hoofdgroep. Ook als beide naar hetzelfde bestand verwijzen blijven hun lagen, resultaten en selecties bij het juiste onderdeel. |
| QP-12 | Verplaatst de modelleur `branches` naar boven, zet die `faces` uit en klapt die `structures` in, dan zijn alle drie de keuzes na herbouw behouden. Ook het eigen vinkje van een kind onder een uitgeschakelde groep blijft bewaard. Nieuwe lagen krijgen hun voorgestelde instelling, verdwenen lagen verdwijnen en andere modellen in het project behouden hun inrichting. |
| QP-13 | De modelleur kiest of bewerkt in ‘Settings’ een eigen indeling en opent dezelfde GIS-uitgave opnieuw als nieuwe groep. De nieuwe volgorde, namen, vinkjes en uitklapstand zijn zichtbaar, ook zonder runtime of herexport. Een bestaande projectgroep behoudt de handmatige inrichting. Nieuwe lagen bij herbouw volgen de actuele indeling. |
| QP-14 | Bij een exacte regel en een overlappende wildcard verschijnt de laag op de eerste passende plek. Ook met twee FM-componenten krijgt elk zijn eigen aanwezige lagen precies waar de regels ze plaatsen. Alleen groepen met geplaatste lagen verschijnen. |

De eerste versie ontsluit bestaande kaarten en tijdreeksen. Objectformulieren, afbeeldingen in tooltips, profielen, interactieve resultaatweergave en nieuwe RR- of RTC-producten behoren tot een vervolg. De gebruikersinterface en de gebruikshandleiding zijn Engelstalig.

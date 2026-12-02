# Onafhankelijkheid van het Python-package

2 december 2026 · HEAD en merge-base met `origin/main` `4953ceb4ae91441e1bc7a5f3effd4abaac195c00`.

Binnen deze architectuurgrens zijn geen blokkerende bevindingen. De review omvat de lokale wijzigingen in de kern en configuratie, de nieuwe QGIS-plugin en profieltaak, de packaging en de gescheiden testsuites. De SHA-256 van de gesorteerde bestandspaden en inhoudshashes van deze werkstand is `68c6b20f94d5ccf17da2d0dda0d1f200ff8981195dcb86154d219cc3c89c60b4`.

## Imports, dependencies en bestanden

- De 30 Python-modules onder `src/dhydro_tools` hebben geen imports van QGIS, Qt of de plugindirectory. Voor PNG-export en de runtimecontrole wordt de Agg-backend van Matplotlib rechtstreeks geladen. De QGIS-plugin gebruikt zijn eigen Qt-imports en start `dhydro-gis.exe` via een subprocess. [Plotten](../src/dhydro_tools/_plot.py#L49) · [Runtimecontrole](../src/dhydro_tools/_gis_cli.py#L67) · [QGIS-subprocess](../dhydro_qgis/runtime.py#L52)
- De Python-metadata, beide Conda-recepten en de geselecteerde pakketten in de Pixi-lock voegen geen QGIS- of Qt-dependency toe. `pyqt5` en `qtpy` staan in de lock als optionele constraints van pandas. Ook de bestaande globale Pixi-runtime bevat geen geïnstalleerde QGIS- of Qt-pakketten. Pixi bevat twee profielkoppeltaken voor QGIS. [Python-metadata](../pyproject.toml) · [Pixi-configuratie](../pixi.toml) · [Pixi-lock](../pixi.lock#L1534) · [Conda-recepten](../conda)
- De export leest stijlen via `importlib.resources` uit het eigen package. De wheelbuild bevat alle 34 QML-bestanden en de ingebedde buildrevisie. De plugindirectory, de profieltaak en het presentatiebestand `layer_tree.toml` vallen buiten die wheel. Een editable checkout kan Git gebruiken voor de revisie. De geïnstalleerde wheel leest daarvoor het meegeleverde revisiebestand. Modelinvoer en exportuitvoer gebruiken de paden die de aanroeper opgeeft. [Stijlbestanden](../src/dhydro_tools/_styles.py#L60) · [Wheelbuild](../setup.py#L15) · [Revisie](../src/dhydro_tools/_revision.py#L37)

## Controle en regressietest

- De nieuwe unittest kopieert het Python-package zonder plugindirectory en draait de vijf geregistreerde CLI-entrypoints in een geïsoleerd Python-proces. De proef blokkeert GUI-imports en controleert de package-dependencies, de gestylede GeoPackages, de PNG en de status van de GIS-opdrachten. In tijdelijke kopieën leidde een toegevoegde import van `qgis.core`, `PyQt5.QtCore` of `dhydro_qgis` telkens tot de verwachte testfout. [Regressietest](../tests/test_package_independence.py)
- Tijdens de review is ook lokaal een echte wheel gebouwd met de bestaande Pixi-omgeving. Alle vijf entrypoints zijn vanuit de uitgepakte wheel aangeroepen. De build en CLI-proef zijn geslaagd. [Buildlog](../.pixi/review-wheel-48t4ap36/build.log) · [CLI-log](../.pixi/review-wheel-48t4ap36/commands.log)
- `pixi run --locked test` slaagt met 97 tests en ontdekt uitsluitend tests onder `tests/`. De twee TOML-tests onder `dhydro_qgis/tests/` zijn afzonderlijk uitgevoerd met de QGIS 3.44.15 Python-launcher en slagen. De desktopintegratietest draait apart via QGIS en viel buiten deze review van het Python-package. Ruff en `git diff --check` gaven geen fouten. [Testtaken](../pixi.toml#L46) · [QGIS-test](../dhydro_qgis/tests/gui_smoke.py)

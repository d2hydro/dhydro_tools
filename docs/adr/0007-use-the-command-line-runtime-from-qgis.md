# Use the command-line runtime from QGIS

The QGIS plugin opens models from an MDU or DIMR file. The external `dhydro-gis` runtime locates, validates and prepares the derived GIS files. QGIS reads the resulting manifest and GeoPackages for presentation and closes managed layers as needed during a rebuild. The same runtime generates plots. This keeps D-HYDRO and plotting dependencies out of the QGIS Python installation.

The plugin checks the CLI protocol and capabilities by running the configured launcher asynchronously in its own process environment. A profile can select an existing editable runtime during development. An official release pairs the plugin ZIP with a separately provisioned, revision-identified runtime shared by the plugin and the command-line tools.

The QGIS status bar indicates ongoing export operations while the asynchronous CLI runs. The toolbar indicator reports runtime availability independently.

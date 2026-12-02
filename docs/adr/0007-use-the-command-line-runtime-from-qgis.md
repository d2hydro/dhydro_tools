# Use the command-line runtime from QGIS

The QGIS plugin opens published GIS exports directly from their manifests and GeoPackages. For model discovery, export, validation and plotting it starts the same external `dhydro-gis` runtime used on the command line. This keeps D-HYDRO, GDAL and plotting dependencies out of the QGIS Python installation and allows offline inspection of a delivered export.

The plugin checks the CLI protocol and capabilities by running the configured launcher asynchronously in its own process environment. A profile can select an existing editable runtime during development. An official release pairs the plugin ZIP with a separately provisioned, revision-identified runtime shared by the plugin and the command-line tools.

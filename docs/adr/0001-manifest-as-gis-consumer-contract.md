# Use the manifest as the GIS consumer contract

The D-HYDRO source files are authoritative. An export publishes a versioned `gis/manifest.json` that identifies component instances, exchanges, products, layers, field roles, object references and suggested layer groups. Relative product paths and embedded GeoPackage styles let recipients open the exported maps without the original model. Generating new time series plots requires access to the relevant source results.

Consumers use this contract instead of inferring a project from filenames, Python internals or QGIS layer order. The export library and its CLI run independently of PyQGIS. The QGIS plugin will live in this repository, use its own runtime and ship as a separate installable release artifact. Its presentation of groups, forms, tooltips and charts can evolve independently of the exporter.

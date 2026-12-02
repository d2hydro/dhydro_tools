# Rebuild the fixed GIS export after closing its layers

Keep stable paths for model and result GeoPackages beneath a single GIS directory. Rebuild checks that the current packages are closed before replacing them. This preserves project layer paths and avoids keeping parallel published editions. A blocked or failed publication must preserve or restore the complete previous export.

Schematisation, derived result maps and on-demand plots have distinct lifecycles. A model can be exported before its first run. The core package uses the manifest as the cache for SVG and PNG plots in `gis/plots/`. Reuse requires the same selection, plot parameters, result source checksum and generator revision, plus verification of the saved file checksum.

A successful rebuild retains only plots that can be verified against the rebuilt export. A schematisation-only rebuild checks result files used by eligible plots. This preserves current plots while preventing stale ones from appearing with new maps. Plot requests render missing or stale products. User-owned files outside the managed products are preserved.

An explicit request to import result maps can enable results for an existing export through the same rebuild procedure. Publish this change only if it yields at least one supported result map. If it yields none, return the source diagnostics and retain the previous export, its recorded options and its figures. An ordinary rebuild continues to follow the option already recorded in the manifest.

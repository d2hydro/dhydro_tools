# Rebuild the fixed GIS export after closing its layers

Keep stable paths for model and result GeoPackages beneath a single GIS directory. Rebuild checks that the current packages are closed before replacing them. This preserves project layer paths and avoids keeping parallel published editions. A blocked or failed publication must preserve or restore the complete previous export.

Schematisation, derived result maps and on-demand figures have distinct lifecycles. A model can be exported before its first run. The export reserves `gis/plots/` for disposable figures. A successful rebuild clears the entire plot collection and its manifest entries, so a figure from an earlier run cannot be mistaken for a current result. The user generates new figures explicitly. User-owned files outside the managed products are preserved.

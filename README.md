# dhydro_tools

Export the 1D network and hydraulic structures of an existing D-HYDRO model
to a GeoPackage for model inspection.

## Export a model

Install the project environment with `pixi install`. Pass the model's MDU and a
new GeoPackage path.

```sh
pixi run export path/to/model.mdu path/to/inspection.gpkg --crs EPSG:28992
```

In the Pixi Python environment, call the same export directly.

```python
from dhydro_tools import export_fm_model

output = export_fm_model("path/to/model.mdu", "path/to/inspection.gpkg", crs="EPSG:28992")
```

Supply the model's source CRS when the network CRS is unknown. A known source
CRS is used automatically, and the export retains the original coordinates.
The model files are read-only and the destination must be a new file.

## Inspect the GeoPackage

Open the GeoPackage in QGIS to use the embedded default styles. The
`branches` layer includes the full branch lines, endpoint IDs and model
lengths. The `computational_nodes` layer includes node IDs, branch IDs and
offsets.

The `structures` layer contains branch-based structures, and
`structure_lines` is added for structures defined by coordinates or
polylines. Filter either layer by `type`. Configured parameters recognized by
HYDROLIB appear in columns, and `source_parameters` holds the original
configured keys and values as JSON. List values are stored as JSON arrays.
Columns that mix numeric values with lists or file references use text.
Compound structures include their ordered member IDs. A compound with members
at different locations appears in the
`structures` attribute table with a null geometry.

The layers and attributes are also readable with other GeoPackage tools.

## Edit the default QGIS styles

The [styles folder](src/dhydro_tools/styles) contains one QML file per layer.
To update a style, edit the layer in QGIS and save it as a QML file with the
same name in that folder, for example `structures.qml`. Use the
`Other structures` category for types without their own symbol.
Run a new export to embed the updated styles in its GeoPackage.

## Run the tests

```sh
pixi run test
```

# dhydro_tools

Inspect the 1D network and hydraulic structures of an existing D-Flow FM model
in Python or export them to a styled GeoPackage.

## Inspect a model in Python

Install the project environment with `pixi install`. In that Python environment,
open the model's MDU.

```python
from dhydro_tools import Model

model = Model.read("path/to/DFM_model.mdu", crs="EPSG:28992")
branches = model.branches
nodes = model.computational_nodes
types = list(model.structures)
if "weir" in model.structures:
    weirs = model.structures["weir"]
output = model.to_geopackage("DFM_model.gpkg")
```

Supply the source CRS if the network does not declare it. `Model.read` checks
the 1D network, declared structure files and their inspected relationships.
An MDU without declared structures gives an empty mapping. Structure type keys
are case-folded, and each row retains its original `type`. The library reads the
supported 1D data once and builds the requested GeoDataFrames on access. 2D
mesh data and simulation results are outside this inspection.

Edit the returned GeoDataFrames as working tables. A fresh lookup and the
standard export both use the validated source data. Source files are read-only.

## Export from the command line

Pass the MDU and a new GeoPackage path. The Python functions
`export_fm_model(mdu_path, output_path, crs=...)` and `export_model` use the
same export.

```sh
pixi run export_fm_model path/to/DFM.mdu inspection.gpkg --crs EPSG:28992
```

## Inspect the GeoPackage

Open the GeoPackage in QGIS to use the embedded default styles. The
`branches` layer includes the full branch lines, endpoint IDs and model
lengths. The `computational_nodes` layer includes node IDs, branch IDs and offsets.

Each present structure type gets its own populated layers. Point and null
geometries use `structures_<type>`, and lines use `structures_<type>_lines`.
For example, `structures_weir` contains point weirs and
`structures_longculvert_lines` contains long culverts defined by lines.
The type part uses the case-folded token. Each UTF-8 byte outside `a-z` and
`0-9` is escaped as an underscore followed by two lowercase hex digits.
Group the layers under **Structures** in your QGIS project if desired.

Configured parameters recognized by HYDROLIB appear in columns.
`source_parameters` contains the original configured keys and values as a
dictionary in Python and as JSON in the GeoPackage. The export stores list
values as JSON arrays and uses text for columns mixing numbers with lists or
references. A compound with members at different locations keeps its ordered
member IDs and appears in the attribute table with null geometry.

New exports use the type layers in place of `structures` and `structure_lines`.
When switching a QGIS project or script to a new export, update its layer
references. The GeoPackage also works with other GeoPackage readers.

## Edit the default QGIS styles

Edit a layer in QGIS and save its style as `<layer>.qml` in the
[styles folder](src/dhydro_tools/styles), for example `structures_weir.qml`.
New exports embed that file. Layers without a matching QML use
`structures.qml` for points and `structure_lines.qml` for lines.

## Run the tests

```sh
pixi run test
```

# dhydro_tools

Inspect D-Flow FM models and simulation results in Python or export them to
styled GeoPackages.

## Inspect a model in Python

Install the project environment with `pixi install`. In that Python environment,
open the model's MDU.

```python
from dhydro_tools import Model

model = Model.read("path/to/DFM_model.mdu", crs="EPSG:28992")
branches = model.branches
nodes = model.computational_nodes
observations = model.observation_points
types = list(model.structures)
if "weir" in model.structures:
    weirs = model.structures["weir"]
output = model.to_geopackage("DFM_model.gpkg")
```

Supply the source CRS if the network does not declare it. `Model.read` checks
the 1D network, structures and observation points declared in the MDU.
An MDU without declared structures gives an empty mapping. Structure type keys
are case-folded, and each row retains its original `type`. The library reads the
supported 1D data once and builds the requested GeoDataFrames on access. 2D
mesh data and simulation results are outside this inspection.

Edit the returned GeoDataFrames as working tables. A fresh lookup and the
standard export both use the validated source data. Source files are read-only.

## Export from the command line

Pass the MDU and a new GeoPackage path. In Python, call
`export_fm_model(mdu_path, output_path, crs=...)`.

```sh
pixi run export_fm_model path/to/DFM.mdu inspection.gpkg --crs EPSG:28992
```

## Inspect the GeoPackage

Open the GeoPackage in QGIS to use the embedded default styles. The
`branches` layer includes the full branch lines, endpoint IDs and model
lengths. The `computational_nodes` layer includes node IDs, branch IDs and offsets.

The `observation_points` layer contains the named stations declared in
`obsFile`. Branch-relative stations use the configured branch and chainage
in metres. Stations with XY coordinates use their configured position.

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

## Export maximum velocities

Pass a completed D-Flow FM MDU and a new GeoPackage path. Use merged
NetCDF files for a parallel run. Supply the source CRS if the files lack
a usable declaration.

```sh
pixi run export_fm_results "path/to/DFM.mdu" maximum_velocity.gpkg --crs EPSG:28992
```

In Python, call `export_fm_results("path/to/DFM.mdu", "maximum_velocity.gpkg", crs="EPSG:28992")`
from `dhydro_tools`. The export includes all available MAP, FOUR and HIS
speed results. It looks in `[Output] OutputDir`, which defaults to
`DFM_OUTPUT_<modelname>`, and respects configured `MapFile` and `HisFile` names.

| Layer | Result |
| --- | --- |
| `map_maximum_velocity_1d_edges` | Absolute longitudinal speed on 1D connections over saved MAP times. |
| `map_maximum_velocity_1d_nodes` | Horizontal vector magnitude at 1D water-level points over saved MAP times, when available. |
| `map_maximum_velocity_2d_faces` | Horizontal depth-averaged speed on 2D cells over saved MAP times. |
| `fou_maximum_velocity_1d_nodes`, `fou_maximum_velocity_2d_faces` | Solver maxima on 1D water-level points and 2D cells over the FOUR analysis window. |
| `his_maximum_velocity_structures`, `his_maximum_velocity_structure_points` | Absolute structure speed over saved HIS times. Point geometries appear in the latter layer. Structures with a speed series and no geometry keep their attribute rows. |
| `his_maximum_velocity_observation_points` | Horizontal speed over saved HIS times, on the original station locations. |

MAP and HIS record the earliest saved time of each peak in `time_of_max`.
FOUR leaves peak time and sample count empty. `result_summary` records the
source filename, variables, units, output times or analysis window, and
any missing products. If model-time windows do not overlap, the export
keeps both layers and records a warning. A source may contribute a single
saved time. The GeoPackage can be shared on its own.

Use `--domain 1d` to limit mesh output to the 1D network. HIS object layers
are independent of this mesh filter. Use `--source map` or `--source fou`
on an MDU to select one mesh source alongside HIS, or `--source his` for
HIS alone. Use `--his DFM_his.nc` to choose a different history file.
Regenerated GeoPackages use the new source-prefixed names. Update saved
QGIS layer references when switching to a new export.

### Export a standalone NetCDF file

MAP is the default for standalone NetCDF. Select `--source fou` for FOUR
or `--source his` for HIS. A MAP or FOUR export can include an explicit
companion history file.

```sh
pixi run export_fm_results DFM_fou.nc maximum_velocity.gpkg --source fou --his DFM_his.nc --crs EPSG:28992
```

### Analyse results in Python

```python
from dhydro_tools import Results

peaks = Results.read("DFM_map.nc", crs="EPSG:28992").maximum_velocity(domain="1d")
layers = peaks.layers
edges = peaks.to_geodataframe("map_maximum_velocity_1d_edges")
peaks.to_geopackage("velocity_check.gpkg")
```

`Results.read(..., source="fou")` and `Results.read(..., source="his")` open
the other sources. Each frame keeps the zero-based `source_index` and
available model or station IDs. Keep the source files available while
creating frames or exporting.

The default classification is green through 5 m/s, yellow through 10,
orange through 20, and red above 20. A valid zero is green. An element
with no valid sample is grey. Pass the same `Classification` to
`to_geodataframe`, `to_geopackage` or `export_fm_results` to customize
thresholds, labels and colors.

```python
from dhydro_tools import Classification

legend = Classification(
    upper_bounds=(4,),
    labels=("Up to 4 m/s", "Over 4 m/s"),
    colors=("#008000", "#FF0000"),
)
peaks.to_geopackage("custom_velocity_check.gpkg", classification=legend)
```

The packaged `maximum_velocity_1d.qml`, `maximum_velocity_1d_nodes.qml`
and `maximum_velocity_2d.qml` supply the line, point and polygon symbols.
The export embeds styles with the selected legend.

## Run the tests

```sh
pixi run test
```

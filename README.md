# dhydro_tools

Inspect D-HYDRO models and simulation results.

- [Export a GIS directory](#export-a-gis-directory)
- [Inspect models in QGIS](#inspect-models-in-qgis)
- [Export and inspect a model](#export-and-inspect-a-model)
- [Export maximum velocities](#export-maximum-velocities)
- [Plot time series](#plot-time-series)

## Install for command-line use

Install [Pixi](https://pixi.prefix.dev/latest/installation/) on 64-bit Windows.
These steps were tested with Pixi 0.85.0. Open a terminal in the repository
directory to install the commands.

```sh
pixi global install --path .
```

Pixi creates one `dhydro-tools` environment with Python and Matplotlib and
exposes `dhydro-gis`, the three FM commands and `dhydro-export`.
Keep the local checkout at its installation path. Pixi uses its source files and
QGIS styles directly. With Pixi's global bin directory on your user `PATH`
(`%USERPROFILE%\.pixi\bin` by default), the commands work from any directory.
Relative file paths resolve from the command's working directory. Callers such
as QGIS subprocesses can also pass absolute file paths.

For a new local installation that copies the code and styles into the
environment, set `$env:BUILD_EDITABLE_PYTHON = 'false'` in PowerShell before
running the install command. Use the same setting when updating this installation.

Refresh the global environment after updating the checkout.

```sh
pixi global update dhydro-tools
```

Run this command from the repository directory to reinstall the CLI tools.

```sh
pixi global install --path . --force-reinstall
```

Remove the environment and its commands together.

```sh
pixi global uninstall dhydro-tools
```

## Development

From the repository directory, install the editable package using `pixi.lock`
and run the test suite.

```sh
pixi install
pixi run test
```

Prefix the export examples with `pixi run` to use the development environment.
For global installs, Pixi builds HYDROLIB-core and MeshKernel from the recipes
in [conda](conda) and resolves the remaining runtime dependencies from conda-forge.

## Inspect models in QGIS

Use the **D-HYDRO Tools** toolbar in QGIS 3.44 LTR on Windows.

- **Open D-HYDRO model** opens an MDU or DIMR configuration. You can also drag
  the file into QGIS. If there is no GIS export, the plugin offers to create one.
- **Open GIS export** opens `manifest.json` and the styled GeoPackages. You can
  share the GIS directory for offline inspection.
- Select the model group or one of its layers to validate, rebuild or import
  results. **Import results** loads published maps or offers to rebuild with
  results. Successful rebuilds clear the saved figures in `gis/plots`.
- Select features in the active layer and choose **Plot selected objects** to
  open the available time series. Rebuild an older export to add plot selectors
  to its model layers.
- **Runtime** shows the launcher, version, Git revision and status. Set the
  path there if you use a custom location for the existing Pixi launcher.

In **Settings**, choose a TOML file or use **Edit configuration…** to open a
profile copy of the bundled [layer tree](dhydro_qgis/layer_tree.toml) in Notepad.
The order in each `items` list controls the layer order. The first matching rule
places a layer, so put exact names before patterns such as `structures_*`.
Save the file and add the model again to apply the complete new layout. An
already loaded or saved project keeps its own arrangement.

### Develop the QGIS plugin

Use **Settings → User Profiles → Open Active Profile Folder** in QGIS to find
your profile. From this checkout, link the plugin to that profile and enable
**D-HYDRO Tools** in the QGIS Plugin Manager.

```powershell
$profileDir = "$env:APPDATA\QGIS\QGIS3\profiles\default"
pixi run --locked qgis-link "$profileDir"
```

Edits to the plugin are available after disabling and enabling it again or
restarting QGIS. The plugin uses your global `dhydro-gis.exe` by default.
When that runtime was installed editable from this checkout, Python package
edits take effect on the next CLI call.

Disable the plugin before removing the editable link.

```powershell
pixi run --locked qgis-unlink "$profileDir"
```

Run `pixi run --locked test` for the CLI and exporter. Use the QGIS Python
launcher for the layout tests.

```powershell
& 'C:/Program Files/QGIS 3.44.15/bin/python-qgis-ltr.bat' -B -m unittest discover -s dhydro_qgis/tests
```

## Export a GIS directory

Export the model schematisation from an MDU or DIMR configuration. Add
`--results` to include available simulation result maps. Supply
`--crs EPSG:28992` if that is the source CRS and the network omits it.

```sh
dhydro-gis export fm/DFM.mdu
dhydro-gis export dimr_config.xml
dhydro-gis export dimr_config.xml gis-with-results --results
```

| Entrypoint | Export scope | Default destination |
| --- | --- | --- |
| `dimr_config.xml` | Declared components, exchanges and supported FM schematisations | `gis/` beside the XML |
| `fm/DFM.mdu` declared in a DIMR configuration above it | This FM model | `gis/` beside that configuration |
| Standalone `fm/DFM.mdu` | This FM model | `fm/gis/` |

The exporter checks FM input paths in readable DIMR configurations in the MDU directory
and its parents. Several configurations in one directory can identify the same
model root. If matches occur in different directories, supply a destination,
for example `dhydro-gis export fm/DFM.mdu inspection/fm`. An explicit destination
always wins. Each directory holds one export. To keep both scopes, give them
different destinations.

Open the styled GeoPackages in `model/`. A DIMR export lists components and
exchanges in `model/dimr.gpkg`. The default export records the paths and
availability of MAP, FOUR and HIS files from filesystem metadata alone. It
works before the first run. With `--results`, the exporter also reads and
hashes the result files and writes available FM speed maxima in `results/`.

`manifest.json` identifies the exporter version and Git commit, source hashes,
components, product paths, layer groups, fields and object references. Product
paths are relative to the manifest. The `entrypoint` and `model_root` locators
are relative to the manifest where possible. If several model roots match an
MDU exported to an explicit destination, `model_root` is null. `export_scope`
is `fm` or `dimr`. Source paths are relative to the entrypoint directory where possible.

### Interpret result diagnostics

`no_velocity_product` names the source, component and requested layer and
explains which velocity field is missing or unsupported. A MAP file can contain
water levels while a FOUR file supplies stored speed maxima for the same run.

In 2D result layers, `source_index` identifies the result face.
`model_face_index` identifies its verified counterpart in `mesh2d_faces`.
The exporter checks native and global cell IDs. Where needed, it compares
complete polygons in the same CRS, allowing different cell and vertex order.
The polygon match requires exact XY coordinates and uniqueness on both grids.
Conflicting evidence or an ambiguous match leaves `model_face_index` empty.
The layer's `face_matching` report in `manifest.json` counts missing,
unmatched and non-unique IDs and records how many links each method established.

### Validate or rebuild the maps

```sh
dhydro-gis validate gis --json
dhydro-gis rebuild gis
```

Validation and rebuild use `options.results` from the manifest. Older exports
without this option keep their original result-inclusive behaviour. Validation
hashes model inputs in both modes. With `--results` it also hashes simulation
outputs. New, changed or removed outputs leave a schematisation-only export
current. The JSON report lists the causes. Exit codes
are 0 for current, 1 for stale, 2 for invalid and 3 for unverified. Local
uncommitted generator changes give an unverified result. Use `--entrypoint PATH`
to locate a moved source model with the same entrypoint path within the model.
Rebuild updates the existing export in place, including older exports in `fm/gis/`.
To switch scope at the central location, move the existing `gis/` first and
create a new export there.

Close the export's GeoPackages in QGIS before rebuilding. A successful rebuild
replaces the maps and **clears all files in the reserved `gis/plots/` directory**.
Keep figures you want to retain elsewhere.

### Plot selected objects

Put the component IDs from the manifest and the native object IDs in
`selection.json`. This example selects a station from component `DFM`.

```json
[{"component": "DFM", "station": "OBS_001"}]
```

```sh
dhydro-gis plot gis --objects selection.json --json
```

Select multiple objects by adding entries to the array. Each available series
produces one PNG in `plots/`. The report identifies failed selections. For a
row-index selection, copy the component, layer name and source digest from the
result layer's `plot_selector` and fill the listed fields from the selected row.

Plots work in both export modes. For a schematisation-only export, an object
ID uses the current HIS or MAP file, including one created after export. A row
index always requires the SHA-256 of the file from which the index was taken.
Plotting verifies the selected source before and after rendering and records
its SHA-256 with the PNG in the manifest. If earlier plots used a different
revision, the plot report says so. For an export made with `--results`, the
source must still match the exported result maps. Rebuild after a new run.

```python
from dhydro_tools import gis

manifest = gis.export("DFM.mdu")
with_results = gis.export("DFM.mdu", "gis-with-results", results=True)
report = gis.validate("gis")
plots = gis.plot("gis", [{"component": "DFM", "station": "OBS_001"}])
```

## Export and inspect a model

**Command line**

```sh
export_fm_model DFM.mdu inspection.gpkg --crs EPSG:28992
```

**Python**

```python
from dhydro_tools import Model

model = Model.read("DFM.mdu", crs="EPSG:28992")
branches = model.branches
nodes = model.computational_nodes
faces = model.mesh2d_faces
links = model.links_1d2d
stations = model.observation_points
model.to_geopackage("inspection_python.gpkg")
```

Open the GeoPackage in QGIS to use the embedded styles. It contains the available
1D network, 2D cells, 1D–2D links, observation points and structures. Structure layers are named
`structures_<type>` for points and `structures_<type>_lines` for lines.
Structures without a location still appear in the attribute table. In Python,
access a present type with `model.structures["weir"]`.

`mesh2d_faces` colors cells by their stored `bed_level`, from blue (lowest)
to red (highest) on the Spectral ramp. Each export uses ten quantile classes
between the model minimum and maximum. Tied class boundaries are merged.
`bed_level_units` gives the elevation unit. Cells without a stored cell
elevation, including grids with only corner elevations, have no fill.

QGIS draws cell outlines at 1:1000 and closer. At 1:5000 and closer,
`links_1d2d` shows translucent dashed lines with an arrowhead at each end.
The arrows mark the connection and stay fixed as flow changes.

Use `--crs` or `crs=` if the source lacks a CRS. The examples use
`EPSG:28992`. To change the default style for a model layer, save its QGIS
style as `<layer>.qml` in the [styles folder](src/dhydro_tools/styles)
and export again.

## Export maximum velocities

**Command line**

```sh
export_fm_results DFM.mdu maximum_velocity.gpkg --crs EPSG:28992
```

**Python**

```python
from dhydro_tools import Results, export_fm_results

export_fm_results("DFM.mdu", "maximum_velocity_python.gpkg", crs="EPSG:28992")

peaks = Results.read("DFM_map.nc", crs="EPSG:28992").maximum_velocity(domain="1d")
edges = peaks.to_geodataframe("map_maximum_velocity_1d_edges")
```

An MDU export includes available MAP, FOUR and HIS results. Use merged
NetCDF files for a parallel run. Use `--domain 1d` to restrict mesh layers
to 1D. A standalone NetCDF defaults to MAP. Select `--source fou` or
`--source his` for the other file types.

| Layer | Result |
| --- | --- |
| `map_maximum_velocity_1d_edges` | Absolute velocity along each 1D connection |
| `map_maximum_velocity_1d_nodes` | Speed at each 1D water-level point |
| `map_maximum_velocity_2d_faces` | Depth-averaged speed in each 2D cell |
| `fou_maximum_velocity_1d_nodes`, `fou_maximum_velocity_2d_faces` | Solver maxima over the FOUR analysis window |
| `his_maximum_velocity_structures`, `his_maximum_velocity_structure_points` | Absolute speed through each structure |
| `his_maximum_velocity_observation_points` | Speed at each observation station |

MAP and HIS record the first saved time of each peak in `time_of_max`.
FOUR leaves that field empty. Check `result_summary` for source files,
periods and warnings. Default colors are green through 5 m/s, yellow
through 10, orange through 20, red above 20 and grey for missing data.
Pass a `Classification` to customize these bands in Python.

## Plot time series

**Command line**

```sh
export_fm_plot DFM.mdu station.png --station OBS_001
export_fm_plot DFM.mdu cell.svg --xy 195000 325000
export_fm_plot DFM.mdu discharge.png --station OBS_001 --right-axis discharge
```

**Python**

```python
from dhydro_tools import export_fm_plot, read_fm_timeseries

series = read_fm_timeseries("DFM.mdu", station="OBS_001")
export_fm_plot("DFM.mdu", "station_python.svg", station="OBS_001")
```

Replace `OBS_001` with a station ID from your run. The plot uses HIS for
stations and structures and MAP for mesh locations. You can also pass a
MAP or HIS NetCDF directly. Use `--structure`, `--node-id`, `--edge-id`,
`--face-id` or `--layer NAME --source-index N` to select another object.
The source index is zero-based and belongs to a MAP or HIS layer. Use
`--structure-type` to disambiguate a HIS structure selection. XY uses the
grid's projected coordinates and selects the containing 2D cell.

The DataFrame keeps the original simulation times. The plot shows stored
bed level and water level on the left and speed or discharge on the right.
Both endpoints of a 1D connection and both sides of a structure are shown
separately. Blue shading marks water above a known bed. Missing data appear
as gaps or a message. Use `--signed-velocity` where the source stores a
directional velocity.

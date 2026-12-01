# dhydro_tools

Inspect D-HYDRO models and simulation results. Install [Pixi](https://pixi.prefix.dev/latest/installation/) and run `pixi install` from this repository.

- [Export and inspect a model](#export-and-inspect-a-model)
- [Export maximum velocities](#export-maximum-velocities)
- [Plot time series](#plot-time-series)

## Export and inspect a model

**Command line**

```sh
pixi run export_fm_model DFM.mdu inspection.gpkg --crs EPSG:28992
```

**Python**

```python
from dhydro_tools import Model

model = Model.read("DFM.mdu", crs="EPSG:28992")
branches = model.branches
nodes = model.computational_nodes
stations = model.observation_points
model.to_geopackage("inspection_python.gpkg")
```

Open the GeoPackage in QGIS to use the embedded styles. It contains the 1D
network, observation points and structures. Structure layers are named
`structures_<type>` for points and `structures_<type>_lines` for lines.
Structures without a location still appear in the attribute table. In Python,
access a present type with `model.structures["weir"]`.

Use `--crs` or `crs=` if the source lacks a CRS. The examples use
`EPSG:28992`. To change the default style for a model layer, save its QGIS
style as `<layer>.qml` in the [styles folder](src/dhydro_tools/styles)
and export again.

## Export maximum velocities

**Command line**

```sh
pixi run export_fm_results DFM.mdu maximum_velocity.gpkg --crs EPSG:28992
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
pixi run export_fm_plot DFM.mdu station.png --station OBS_001
pixi run export_fm_plot DFM.mdu cell.svg --xy 195000 325000
pixi run export_fm_plot DFM.mdu discharge.png --station OBS_001 --right-axis discharge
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

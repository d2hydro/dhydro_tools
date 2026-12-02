# Python API

Use the editable Pixi environment to run the examples from a Python script or
an IDE. The API works independently of QGIS. [Set up the Python environment](development.md#set-up-the-python-environment)

## Read and export a flow model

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

The network properties return GeoDataFrames. Look up a present structure type
with `model.structures["weir"]`. Use `export_fm_model(mdu_path, output_path)`
to write a styled GeoPackage directly. Pass `crs=` when the source omits its
CRS. The examples assume the model uses EPSG:28992.
[Model layers and styles](qgis.md#read-the-map)

## Export and validate a GIS directory

```python
from dhydro_tools import gis

location = gis.locate("DFM.mdu")
manifest = gis.export("DFM.mdu")
with_results = gis.export("DFM.mdu", "gis-with-results", results=True)
report = gis.validate("gis")
plots = gis.plot("gis", [{"component": "DFM", "station": "OBS_001"}])
```

`gis.export()` returns the manifest as a dictionary. The example uses a
standalone MDU and creates two new destinations. Pass the export directory
to `gis.rebuild()` to rebuild it in place. Pass `results=True` to add
result maps. Pass `format="png"` to `gis.plot()` to save PNGs. Validation and
plotting return reports with a status and diagnostics.
[Export modes, source checks and plot selectors](cli.md#export-a-gis-directory)

Use `gis.prepare("DFM.mdu")` to create or refresh the default export, as QGIS
does when opening a model. Its report gives the status, diagnostics and the
GIS directory when the model root is known.

## Work with maximum velocities

```python
from dhydro_tools import Classification, Results, export_fm_results

run = Results.read("DFM_map.nc", crs="EPSG:28992")
peaks = run.maximum_velocity(domain="1d")
edges = peaks.to_geodataframe("map_maximum_velocity_1d_edges")

bands = Classification(
    upper_bounds=(2, 5),
    labels=("0–2 m/s", ">2–5 m/s", ">5 m/s"),
    colors=("#008000", "#FFAA00", "#FF0000"),
)
export_fm_results("DFM.mdu", "maximum_velocity_python.gpkg", crs="EPSG:28992", classification=bands)
```

Use `peaks.layers` to find available layers and `peaks.to_geopackage()` to
save them. Pass `source="fou"` or `source="his"` when reading those formats
directly. A classification uses inclusive upper bounds and one label and
color per class. [Result layers and interpretation](cli.md#export-a-stand-alone-model-or-result-file)

## Read and plot time series

```python
from dhydro_tools import export_fm_plot, read_fm_timeseries

series = read_fm_timeseries("DFM.mdu", station="OBS_001")
export_fm_plot("DFM.mdu", "station_python.svg", station="OBS_001")
```

The pandas DataFrame keeps the original simulation times. Use a selector that
matches your result source, such as `structure=`, `node_id=`, `edge_id=`,
`face_id=`, `xy=(x, y)`, or `layer=` with `source_index=`. When working
with a file opened by `Results.read()`, use `run.time_series()` with the
same selectors. Select discharge with `right_axis="discharge"` or request a
stored directional velocity with `signed_velocity=True`. Choose a `.png`
or `.svg` output filename. [Result sources and chart contents](cli.md#plot-a-single-time-series)

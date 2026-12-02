# dhydro_tools

Inspect D-HYDRO models and simulation results. Open a model in QGIS, export
styled GeoPackages, or read time series directly in Python.

## Quickstart

Install the tools on 64-bit Windows. In QGIS, choose **Open D-HYDRO model**
and select an MDU or DIMR configuration. The plugin prepares the GIS layers
from the model files. [QGIS guide](docs/qgis.md)

To prepare the same GIS export from a terminal, run the following command.
[CLI installation](docs/cli.md#install-the-commands)

```sh
dhydro-gis prepare DFM.mdu
```

## Guides

- [QGIS](docs/qgis.md) for model layers, result maps and time series.
- [Command line](docs/cli.md) for installation, exports and validation.
- [Python API](docs/python.md) for working with models and results in code.
- [Development](docs/development.md) for editable setup, tests, builds and releases.

## Credits

Developed by D2Hydro as an independent project. Thanks to Deltares for
D-HYDRO and Ribasim, and to Waterlagen for the plugin icon.
[MIT license](LICENSE)

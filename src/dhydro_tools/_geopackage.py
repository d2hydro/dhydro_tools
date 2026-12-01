import os
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

import geopandas as gpd
import pandas as pd
from pyogrio import write_dataframe
from shapely.geometry import MultiLineString

from ._styles import write_styles


def write_geopackage(path, branches, nodes, structure_points, structure_lines, crs):
    """Write all layers and publish the complete GeoPackage to a new path."""
    branch_columns = {
        "branch_id": "string", "start_node_id": "string", "end_node_id": "string",
        "length": "float64", "length_units": "string", "long_name": "string",
    }
    node_columns = {
        "node_id": "string", "branch_id": "string", "offset": "float64",
        "offset_units": "string", "long_name": "string",
    }
    layers = {
        "branches": (_frame([asdict(branch) for branch in branches.values()],
                            branch_columns, crs), "LineString"),
        "computational_nodes": (_frame(nodes, node_columns, crs), "Point"),
        "structures": (_structure_frame(structure_points, crs), "Point"),
    }
    if structure_lines:
        geometry_type = (
            "MultiLineString" if any(isinstance(row["geometry"], MultiLineString)
                                     for row in structure_lines) else "LineString"
        )
        layers["structure_lines"] = (_structure_frame(structure_lines, crs), geometry_type)

    with TemporaryDirectory(prefix=".dhydro-", dir=path.parent) as directory:
        temporary = Path(directory) / "model.gpkg"
        for name, (frame, geometry_type) in layers.items():
            write_dataframe(
                frame, temporary, layer=name, driver="GPKG", geometry_type=geometry_type,
                promote_to_multi=geometry_type == "MultiLineString",
            )
        write_styles(temporary, layers.keys())
        # Windows rename is exclusive. On POSIX, linking creates the target
        # atomically and fails if another writer already published that path.
        if os.name == "nt":
            temporary.rename(path)
        else:
            os.link(temporary, path)


def _frame(rows, columns, crs):
    data = {
        key: pd.Series([row.get(key) for row in rows], dtype=dtype)
        for key, dtype in columns.items()
    }
    geometry = [row["geometry"] for row in rows]
    return gpd.GeoDataFrame(data, geometry=geometry, crs=crs)


def _structure_frame(rows, crs):
    # GeoPackage field names are case insensitive. Some typed structure
    # classes spell the alias of the same parameter with different casing.
    field_names = {name.casefold(): name for name in
                   ("id", "type", "name", "branchId", "chainage", "source_parameters")}
    normalized_rows = [
        {field_names.setdefault(key.casefold(), key): value for key, value in row.items()}
        for row in rows
    ]
    columns = {}
    for name in field_names.values():
        if name == "geometry":
            continue
        values = {type(row[name]) for row in normalized_rows
                  if name in row and row[name] is not None}
        if name == "chainage" or (float in values and values <= {float, int, bool}):
            columns[name] = "float64"
        elif values == {bool}:
            columns[name] = "boolean"
        elif values and values <= {int, bool}:
            columns[name] = "Int64"
        else:
            columns[name] = "string"
    return _frame(normalized_rows, columns, crs)

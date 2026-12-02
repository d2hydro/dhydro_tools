from copy import deepcopy

import geopandas as gpd
import pandas as pd


def branch_frame(branches, crs):
    columns = {
        "branch_id": "string", "start_node_id": "string", "end_node_id": "string",
        "length": "float64", "length_units": "string", "long_name": "string",
    }
    return _frame([vars(branch) for branch in branches.values()], columns, crs)


def node_frame(nodes, crs):
    columns = {
        "node_id": "string", "branch_id": "string", "offset": "float64",
        "offset_units": "string", "long_name": "string",
    }
    return _frame(nodes, columns, crs)


def observation_frame(observation_points, crs):
    columns = {
        "name": "string", "location_type": "string", "branch_id": "string",
        "chainage": "float64", "chainage_units": "string", "x": "float64", "y": "float64",
    }
    return _frame(observation_points, columns, crs)


def empty_mesh2d_faces(crs):
    columns = {
        "source_index": "int64", "element_id": "string", "global_id": "string",
        "bed_level": "float64", "bed_level_units": "string",
    }
    return _frame((), columns, crs)


def empty_links_1d2d(crs):
    columns = {
        "source_index": "int64", "link_id": "string", "long_name": "string",
        "contact_type": "Int64", "node_id": "string", "face_source_index": "int64",
        "face_id": "string",
    }
    return _frame((), columns, crs)


def structure_frame(rows, crs, *, mixed_dtype="object"):
    """Build a frame with the common fields and the fields present in these rows."""
    field_names = {name.casefold(): name for name in
                   ("id", "type", "name", "branchId", "chainage", "source_parameters")}
    # HYDROLIB aliases can differ in casing. GeoPackage fields are case insensitive.
    normalized_rows = [
        {field_names.setdefault(key.casefold(), key): value for key, value in row.items()}
        for row in rows
    ]
    columns = {}
    for name in field_names.values():
        if name != "geometry":
            types = {type(row[name]) for row in normalized_rows
                     if name in row and row[name] is not None}
            columns[name] = _structure_dtype(name, types, mixed_dtype)
    return _frame(normalized_rows, columns, crs)


def _structure_dtype(name, types, mixed_dtype):
    numeric = {float, int, bool} if mixed_dtype == "string" else {float, int}
    if name == "chainage" or (float in types and types <= numeric):
        return "float64"
    if types == {bool}:
        return "boolean"
    if types and types <= numeric - {float}:
        return "Int64"
    if types <= {str}:
        return "string"
    return mixed_dtype


def _frame(rows, columns, crs):
    data = {}
    for name, dtype in columns.items():
        values = [row.get(name) for row in rows]
        if dtype == "object":
            values = [deepcopy(value) if isinstance(value, (list, dict)) else value
                      for value in values]
        data[name] = pd.Series(values, dtype=dtype)
    return gpd.GeoDataFrame(data, geometry=[row["geometry"] for row in rows], crs=crs)

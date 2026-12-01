import json
import os
from contextlib import contextmanager
from os.path import lexists
from pathlib import Path
from tempfile import TemporaryDirectory

from pyogrio import write_dataframe
from shapely.geometry import LineString, MultiLineString

from ._frames import branch_frame, node_frame, observation_frame, structure_frame
from ._styles import write_styles


def geopackage_destination(output_path):
    """Resolve and check the destination before reading model data."""
    path = Path(output_path).absolute()
    if path.suffix.lower() != ".gpkg":
        raise ValueError(f"Output path must end in .gpkg: {path}")
    if lexists(path):
        raise FileExistsError(f"Output already exists: {path}")
    return path


def write_geopackage(path, branches, nodes, structures, crs, *, observation_points=()):
    """Write all layers and publish the complete GeoPackage to a new path."""
    layers = {
        "branches": (branch_frame(branches, crs), "LineString", "branches.qml"),
        "computational_nodes": (node_frame(nodes, crs), "Point", "computational_nodes.qml"),
    }
    if observation_points:
        layers["observation_points"] = (
            observation_frame(observation_points, crs), "Point", "observation_points.qml",
        )
    for structure_type, rows in structures.items():
        name = "structures_" + _layer_token(structure_type)
        points = []
        lines = []
        for row in rows:
            if isinstance(row["geometry"], (LineString, MultiLineString)):
                lines.append(row)
            else:
                points.append(row)
        if points:
            layers[name] = (_encode_structures(points, crs), "Point", "structures.qml")
        if lines:
            multiline = any(isinstance(row["geometry"], MultiLineString) for row in lines)
            geometry_type = "MultiLineString" if multiline else "LineString"
            layers[f"{name}_lines"] = (
                _encode_structures(lines, crs), geometry_type, "structure_lines.qml"
            )

    with geopackage_writer(path) as temporary:
        for name, (frame, geometry_type, _) in layers.items():
            write_dataframe(
                frame, temporary, layer=name, driver="GPKG", geometry_type=geometry_type,
                promote_to_multi=geometry_type == "MultiLineString",
            )
        write_styles(temporary, {name: fallback for name, (_, _, fallback) in layers.items()})


@contextmanager
def geopackage_writer(path):
    """Stage a GeoPackage beside the destination and publish it exclusively."""
    with TemporaryDirectory(prefix=".dhydro-", dir=path.parent) as directory:
        temporary = Path(directory) / "output.gpkg"
        yield temporary
        # Windows rename is exclusive. On POSIX, linking creates the target
        # atomically and fails if another writer already published that path.
        if os.name == "nt":
            temporary.rename(path)
        else:
            os.link(temporary, path)


def _encode_structures(rows, crs):
    encoded = [
        {key: json.dumps(value, ensure_ascii=False, allow_nan=False)
         if isinstance(value, (dict, list)) else value for key, value in row.items()}
        for row in rows
    ]
    return structure_frame(encoded, crs, mixed_dtype="string")


def _layer_token(structure_type):
    # Escape underscores too so a type ending in "_lines" cannot claim the suffix.
    return "".join(
        chr(byte) if byte in b"abcdefghijklmnopqrstuvwxyz0123456789" else f"_{byte:02x}"
        for byte in structure_type.encode("utf-8")
    )

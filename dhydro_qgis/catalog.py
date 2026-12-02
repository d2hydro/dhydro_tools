"""Read a published GIS export without loading the CLI runtime."""

import json
import re
from pathlib import PurePosixPath

from .layer_tree import layer_key, product_role


def read_catalog(directory, *, require_files=True):
    """Return the available GeoPackage layers and their manifest metadata."""
    manifest_path = directory / "manifest.json"
    try:
        if (directory / ".dhydro-previous").exists():
            raise ValueError("Publication was interrupted. Run dhydro-gis rebuild to recover.")
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if type(data["schema_version"]) is not int or data["schema_version"] != 1:
            raise ValueError("Unsupported GIS manifest version")
        _check_catalog(directory, data, require_files)
        return data
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"{manifest_path}: {error}") from error


def _check_catalog(directory, data, require_files):
    components = {component["id"] for component in data["components"]}
    if len(components) != len(data["components"]):
        raise ValueError("Duplicate component IDs")
    products = {}
    for product in data["products"]:
        if product["kind"] != "geopackage":
            continue
        location = product["path"]
        path = PurePosixPath(location)
        if (len(path.parts) != 2 or path.parts[0] not in {"model", "results"}
                or path.suffix != ".gpkg" or any(char in location for char in "\\:|")
                or path.as_posix() != location or location in products):
            raise ValueError(f"Invalid or duplicate GeoPackage path: {location}")
        local = directory / location
        if local.resolve() != local:
            raise ValueError(f"Linked GeoPackage: {local}")
        if require_files and not local.is_file():
            raise ValueError(f"Missing GeoPackage: {local}")
        products[location] = product["component"]
    keys, ids = set(), set()
    for layer in data["layers"]:
        name, layer_id, component = layer["name"], layer["id"], layer["component"]
        if (not isinstance(name, str) or not name or not isinstance(layer_id, str) or not layer_id
                or component is not None and component not in components
                or products[layer["product"]] != component):
            raise ValueError(f"Invalid layer: {layer_id}")
        key = layer_key(layer)
        if key in keys or layer_id in ids:
            raise ValueError(f"Duplicate layer: {layer_id}")
        keys.add(key)
        ids.add(layer_id)


def has_result_maps(manifest):
    return any(product_role(layer) == "results" and layer["geometry"] not in (None, "None", "")
               for layer in manifest["layers"])


def plot_selection(selector, values):
    """Map available row attributes to a CLI selection."""
    obj = {"component": selector["component"]}
    if "id_fields" in selector:
        obj.update({argument: values[field] for argument, field in selector["id_fields"].items()})
        if any(value is None or value == "" for value in obj.values()):
            raise ValueError("The object has no usable source identifier")
        if selector.get("native_id_only"):
            obj["native_id_only"] = True
    else:
        checksum = selector["source_sha256"]
        index = values["source_index"]
        if not re.fullmatch("[a-f0-9]{64}", checksum) or type(index) is not int or index < 0:
            raise ValueError("The object has no usable result index and source revision")
        obj.update(layer=selector["layer"], source_sha256=checksum)
        obj.update({field: values[field] for field in selector["row_fields"]})
    return obj

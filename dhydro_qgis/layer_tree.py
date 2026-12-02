"""Resolve the QGIS layer layout from a profile configuration and an export catalog."""

import tomllib
from collections import Counter
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath, PureWindowsPath

DEFAULT_TREE = Path(__file__).with_name("layer_tree.toml")


@dataclass
class Item:
    key: tuple
    name: str
    visible: bool
    expanded: bool
    layer: dict | None = None
    children: list = field(default_factory=list)


def layer_key(layer):
    return "layer", layer["component"], product_role(layer), layer["name"]


def product_role(layer):
    return PurePosixPath(layer["product"]).parts[0]


def read_layout(path):
    """Read and validate the TOML before changing the project."""
    try:
        config = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        _validate(config)
    except (OSError, ValueError, RecursionError) as error:
        raise ValueError(f"{path}: {error}") from error
    return config


def _validate(config):
    model, groups = config.get("model"), config.get("groups", {})
    if set(config) - {"model", "groups"} or not isinstance(model, dict) or not isinstance(groups, dict):
        raise ValueError("Expected a [model] table and optional [groups] definitions")
    seen = set()

    def validate_group(group, section, in_component):
        keys = {"name": str, "visible": bool, "expanded": bool, "items": list,
                "product": str, "strip_prefix": str}
        if section != "model" and not in_component:
            keys["per_component"] = str
        _fields(group, keys, section)
        if "items" not in group or group.get("product", "model") not in {"model", "results"}:
            raise ValueError(f"{section}: expected items and a valid product")
        repeated = group.get("per_component")
        if repeated not in (None, "fm"):
            raise ValueError(f"{section}: per_component must be 'fm'")
        for item in group["items"]:
            if isinstance(item, str) and item.strip():
                continue
            if not isinstance(item, dict):
                raise ValueError(f"{section}: expected a layer name or an item table")
            if "group" in item:
                _fields(item, {"group": str}, section)
                name = item["group"]
                if name in seen or name not in groups:
                    raise ValueError(f"{section}: unknown, repeated or cyclic group {name!r}")
                seen.add(name)
                validate_group(groups[name], f"groups.{name}", in_component or bool(repeated))
            else:
                _fields(item, {"layer": str, "name": str, "visible": bool, "expanded": bool}, section)
                if "layer" not in item:
                    raise ValueError(f"{section}: missing layer selector")
                if "name" in item and any(char in item["layer"] for char in "*?["):
                    raise ValueError(f"{section}: a custom layer name requires an exact layer selector")
    validate_group(model, "model", False)
    for name in set(groups) - seen:
        if name not in seen:
            seen.add(name)
            validate_group(groups[name], f"groups.{name}", False)


def _fields(table, types, section):
    if not isinstance(table, dict):
        raise ValueError(f"{section}: expected a table")
    for key, value in table.items():
        if key not in types or type(value) is not types[key] or isinstance(value, str) and not value.strip():
            raise ValueError(f"{section}: invalid option {key!r}")


def build_tree(config, manifest, directory, *, results=False):
    """Place available layers in order, claiming each layer on its first match."""
    groups = config.get("groups", {})
    placed = set()
    layers = sorted(manifest["layers"], key=lambda layer: (layer["name"], layer["id"]))
    components = [component for component in manifest["components"] if component["type"] == "fm"]

    def build(key, name, spec, component, role):
        role = spec.get("product", role)
        node = Item(("group", component, key), name,
                    spec.get("visible", True), spec.get("expanded", True))
        if role == "results" and not results:
            return node
        for item in spec["items"]:
            if isinstance(item, dict) and "group" in item:
                group_key = item["group"]
                group = groups[group_key]
                if group.get("per_component") == "fm":
                    labels = _component_labels(components, group.get("name"))
                    children = [build(group_key, labels[c["id"]], group, c["id"], role) for c in components]
                else:
                    children = [build(group_key, group.get("name", group_key), group, component, role)]
                node.children.extend(child for child in children if child.children)
                continue
            rule = {"layer": item} if isinstance(item, str) else item
            for layer in layers:
                if (layer["id"] in placed or layer["component"] != component or product_role(layer) != role
                        or not fnmatchcase(layer["name"], rule["layer"])):
                    continue
                placed.add(layer["id"])
                label = layer["name"].removeprefix(spec.get("strip_prefix", "")).lower().replace("_", " ")
                node.children.append(Item(layer_key(layer), rule.get("name", label),
                                          rule.get("visible", True), rule.get("expanded", False), layer))
        return node

    model = config["model"]
    return build("", model.get("name", directory.parent.name or directory.name), model, None, "model")


def _component_labels(components, override):
    names = {c["id"]: override or f"fm-{PureWindowsPath(c['input']).stem.lower()}" for c in components}
    counts = Counter(name.casefold() for name in names.values())
    used = {name.casefold() for name in names.values() if counts[name.casefold()] == 1}
    for component, name in sorted(names.items()):
        if counts[name.casefold()] == 1:
            continue
        base = name + f" ({component.lower()})"
        label, number = base, 2
        while label.casefold() in used:
            label = f"{base} {number}"
            number += 1
        names[component] = label
        used.add(label.casefold())
    return names

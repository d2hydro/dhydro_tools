"""Load catalogued layers into QGIS and preserve their project state on rebuild."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from qgis.PyQt import sip
from qgis.PyQt.QtXml import QDomDocument
from qgis.core import (
    QgsLayerTreeGroup,
    QgsMapLayerStyle,
    QgsProviderRegistry,
    QgsRelation,
    QgsVectorLayer,
)

from .layer_tree import layer_key

EXPORT = "dhydro_tools/manifest"
KEY = "dhydro_tools/item"
LAYER = "dhydro_tools/layer"


def _key(node):
    value = node.customProperty(KEY)
    return tuple(json.loads(value)) if value else None


def export_directory(project, group):
    filename = group.customProperty(EXPORT)
    return Path(project.pathResolver().readPath(filename)).resolve().parent


def save_manifest_paths(project):
    """Keep manifest links portable when the project is saved to a new path."""
    registry = QgsProviderRegistry.instance()
    resolver = project.pathResolver()
    for group in project.layerTreeRoot().findGroups():
        location = group.customProperty(EXPORT)
        if not location:
            continue
        # A loaded provider has already resolved its data path against the
        # previous project location. Use it when that relative base changes.
        for node in managed_layers(group):
            layer = node.layer()
            if layer is not None and layer.isValid():
                path = registry.decodeUri(layer.providerType(), layer.source()).get("path")
                if path:
                    location = str(Path(path).parent.parent / "manifest.json")
                    break
        if Path(location).is_absolute():
            group.setCustomProperty(EXPORT, resolver.writePath(location))


def model_group(node):
    while node is not None:
        if node.customProperty(EXPORT):
            return node
        node = node.parent()
    return None


def find_model(project, directory):
    for group in project.layerTreeRoot().findGroups():
        if group.customProperty(EXPORT) and export_directory(project, group) == directory:
            return group
    return None


def managed_layers(group):
    return [node for node in group.findLayers()
            if node.customProperty(LAYER) and model_group(node) == group]


def open_layer(directory, record, name):
    registry = QgsProviderRegistry.instance()
    path = directory / record["product"]
    uri = registry.encodeUri("ogr", {"path": str(path), "layerName": record["name"]})
    layer = QgsVectorLayer(uri, name, "ogr")
    if not layer.isValid():
        raise ValueError(f"{path}: cannot open layer {record['name']!r}")
    layer.setReadOnly(True)
    return layer


def _position(parent, following):
    for index, sibling in enumerate(parent.children()):
        if _key(sibling) in following:
            return index
    return len(parent.children())


def _set_node(node, key, visible, expanded):
    node.setCustomProperty(KEY, json.dumps(key))
    node.setItemVisibilityChecked(visible)
    node.setExpanded(expanded)


def add_layers(project, directory, tree, group=None, *, include=lambda record: True):
    """Prepare providers, then add matching layers and groups as one operation."""
    known = {_key(node) for node in managed_layers(group)} if group is not None else set()
    pending = {}

    def prepare(item):
        if item.layer is not None:
            if item.key not in known and include(item.layer):
                pending[item.key] = open_layer(directory, item.layer, item.name)
            return
        for child in item.children:
            prepare(child)

    prepare(tree)
    if group is None:
        if not pending:
            raise ValueError("No available layers match the configured layout.")
        group = project.layerTreeRoot().addGroup(tree.name)
        group.setCustomProperty(EXPORT, project.pathResolver().writePath(str(directory / "manifest.json")))
        _set_node(group, tree.key, tree.visible, tree.expanded)
    groups = {_key(node): node for node in group.findGroups() if model_group(node) == group}

    def insert(parent, item, following=()):
        if item.layer is not None:
            layer = pending.get(item.key)
            if layer is not None:
                _insert_layer(project, parent, layer, item.layer, _position(parent, following),
                              item.visible, item.expanded)
            return
        if not any(key in pending for key in _leaves(item)):
            return
        child_group = groups.get(item.key)
        if child_group is None:
            child_group = parent.insertGroup(_position(parent, following), item.name)
            _set_node(child_group, item.key, item.visible, item.expanded)
        for index, child in enumerate(item.children):
            insert(child_group, child, {next_item.key for next_item in item.children[index+1:]})

    for index, item in enumerate(tree.children):
        insert(group, item, {next_item.key for next_item in tree.children[index+1:]})
    return group


def _leaves(item):
    if item.layer is not None:
        yield item.key
    for child in item.children:
        yield from _leaves(child)


def _insert_layer(project, parent, layer, record, index, visible, expanded):
    project.addMapLayer(layer, False)
    node = parent.insertLayer(index, layer)
    _set_node(node, layer_key(record), visible, expanded)
    node.setCustomProperty(LAYER, record["id"])
    return node


def add_relations(project, directory, group, manifest):
    nodes = {node.customProperty(LAYER): node.layer() for node in managed_layers(group)}
    for record in manifest["layers"]:
        for target in record.get("relations", []):
            source_id, target_id = record["id"], target["layer"]
            if source_id not in nodes or target_id not in nodes or target.get("casefold_fields"):
                continue
            relation = QgsRelation()
            token = hashlib.sha256(json.dumps([str(directory), source_id, target_id]).encode()).hexdigest()
            relation.setId("dhydro-" + token)
            relation.setName(f"{nodes[source_id].name()} → {nodes[target_id].name()}")
            relation.setReferencingLayer(nodes[source_id].id())
            relation.setReferencedLayer(nodes[target_id].id())
            for source, dest in zip(target["from_fields"], target["to_fields"]):
                relation.addFieldPair(source, dest)
            if relation.isValid():
                project.relationManager().addRelation(relation)


@dataclass
class LayerState:
    key: tuple
    parent: QgsLayerTreeGroup
    position: int
    name: str
    checked: bool
    expanded: bool
    style: QgsMapLayerStyle
    subset: str


def rebuild_blocker(project, group, directory, manifest):
    managed = {node.layerId() for node in managed_layers(group)} if group is not None else set()
    products = {(directory / product["path"]).resolve() for product in manifest["products"]
                if product["kind"] == "geopackage"}
    registry = QgsProviderRegistry.instance()
    for layer in project.mapLayers().values():
        uri = registry.decodeUri(layer.providerType(), layer.source())
        path = uri.get("path") or uri.get("dbname") or uri.get("database")
        if not path or Path(path).resolve() not in products:
            continue
        if isinstance(layer, QgsVectorLayer) and layer.isEditable():
            return f"Finish editing {layer.name()} before rebuilding {path}."
        if layer.id() not in managed:
            return f"Close the separately opened layer {layer.name()} before rebuilding {path}."
    return None


def detach_layers(project, group):
    """Capture settings without retaining a provider, then close the managed layers."""
    states, ids = [], []
    for node in managed_layers(group):
        layer = node.layer()
        if layer is None:
            continue
        style = QgsMapLayerStyle()
        style.readFromLayer(layer)
        states.append(LayerState(_key(node), node.parent(), node.parent().children().index(node),
                                 node.name(), node.itemVisibilityChecked(), node.isExpanded(),
                                 style, layer.subsetString()))
        ids.append(node.layerId())
    for relation in project.relationManager().relations().values():
        if relation.id().startswith("dhydro-") and (
                relation.referencingLayerId() in ids or relation.referencedLayerId() in ids):
            project.relationManager().removeRelation(relation.id())
    project.removeMapLayers(ids)
    return states


def restore_layers(project, group, directory, manifest, states):
    """Restore surviving layers and report missing layers or style failures."""
    records = {layer_key(layer): layer for layer in manifest["layers"]}
    notices = []
    for state in states:
        record = records.get(state.key)
        if record is None:
            notices.append(f"Layer was removed: {state.name}")
            continue
        try:
            layer = open_layer(directory, record, state.name)
        except ValueError as error:
            notices.append(str(error))
            continue
        if state.style.isValid():
            style = QDomDocument()
            if not style.setContent(state.style.xmlData())[0] or not layer.importNamedStyle(style)[0]:
                layer = open_layer(directory, record, state.name)
                notices.append(f"Loaded the embedded style for {state.name}.")
        if state.subset and not layer.setSubsetString(state.subset):
            notices.append(f"Could not restore the filter for {state.name}.")
        parent = state.parent
        if sip.isdeleted(parent) or model_group(parent) != group:
            parent = group
        _insert_layer(project, parent, layer, record, state.position, state.checked, state.expanded)
    return notices


def remove_empty_groups(group):
    for child in reversed(group.findGroups()):
        if _key(child) and not child.children():
            child.parent().removeChildNode(child)


def results_loaded(group):
    return any(_key(node)[2] == "results" for node in managed_layers(group))

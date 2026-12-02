"""Export, validate and rebuild a self-contained GIS view of a D-HYDRO model."""

import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from netCDF4 import Dataset
from pyogrio import write_dataframe

from . import _gis_manifest as catalog
from . import Model, export_fm_plot
from ._gis_faces import match_faces
from ._gis_publish import check_packages, locked, publish, recover
from ._gis_sources import (
    Inventory, MultipleModelRoots, components, diagnostic, digest, export_scope, identity, locator, model_root,
)
from ._locations import HIS_LAYERS
from ._model import result_files
from ._revision import generator
from .results import Results, _missing, _write_velocity


def _component_names(components):
    names = {}
    for component in components:
        if component["type"] != "fm":
            continue
        name = component["id"]
        slug = re.sub("[^a-z0-9_-]+", "-", name.casefold()).strip("-")[:64] or "component"
        names[name] = "fm-" + slug
    duplicates = {slug for slug in names.values() if list(names.values()).count(slug) > 1}
    return {name: slug + "-" + hashlib.sha256(name.encode()).hexdigest() if slug in duplicates else slug
            for name, slug in names.items()}


def _dimr_tables(path, inventory):
    def write(name, rows, fields):
        frame = pd.DataFrame([{k: row[k] for k in fields} for row in rows], columns=fields)
        write_dataframe(frame, path, layer=name, driver="GPKG")
    write("components", inventory.components, ["id", "type", "library", "working_dir", "input", "active"])
    write("couplings", inventory.couplings, ["id", "source", "target"])
    items = [dict(coupling=c["id"], **v) for c in inventory.couplings for v in c["items"]]
    write("exchanges", items, ["coupling", "source", "target"])


def _results(manifest, directory, entry, component, name, crs, model_faces):
    available = []
    missing = []
    component["time_series"] = {}
    for kind, source in component["results"].items():
        path = entry.parent / source
        if not manifest["sources"][source]["sha256"]:
            missing.append(_missing(path, kind, "result file unavailable"))
            continue
        try:
            run = Results.read(path, crs=crs, source=kind)
            if kind in ("map", "his"):
                with Dataset(path, mode="r") as header:
                    clocks = {v.dimensions[0] for v in header.variables.values()
                              if v.ndim == 1 and " since " in str(getattr(v, "units", ""))}
                    component["time_series"][kind] = {
                        "source": source, "variables": [v.name for v in header.variables.values()
                                                      if v.ndim >= 2 and clocks.intersection(v.dimensions)]}
            peaks = run._maximum_velocity("auto")
        except (ValueError, OSError, RuntimeError) as error:
            manifest["diagnostics"].append(diagnostic("unsupported_result", error, source=source,
                                                      component=component["id"], category="result_read_error"))
            continue
        available.append(peaks)
        if not peaks.layers:
            for row in peaks._rows:
                reason = row["message"].removeprefix(path.name + ": ")
                manifest["diagnostics"].append(diagnostic(
                    "no_velocity_product", reason, source=source, component=component["id"],
                    layer=row["layer_name"], category="source_limitation",
                ))
    if any(p.layers for p in available):
        relative = f"results/{name}.gpkg"
        (directory / "results").mkdir(exist_ok=True)
        face_reports = {}

        def link_faces(layer, geometry):
            indices, face_reports[layer] = match_faces(model_faces, geometry)
            return indices

        _write_velocity(directory / relative, available, missing, None, link_faces=link_faces)
        catalog.describe(manifest, directory, relative, component["id"], "Results")
        catalog.describe_relations(manifest, directory, component["id"], face_reports)
    elif not available and len(missing) == len(component["results"]):
        manifest["diagnostics"].append(diagnostic("no_results", "No result files available", component=component["id"]))


def _build(entry, directory, output, crs, model_directory, *, results):
    inventory = Inventory(entry, results=results)
    manifest = dict(schema_version=1, generator=generator(), entrypoint=locator(entry, output),
                    export_scope=export_scope(entry),
                    model_root=locator(model_directory, output) if model_directory else None,
                    options={"crs": str(crs) if crs else None, "results": results}, components=inventory.components,
                    sources=inventory.sources, references=inventory.references, products=[], layers=[],
                    groups=[], diagnostics=inventory.diagnostics,
                    couplings=[dict(id=c["id"], source=c["source"], target=c["target"],
                                    exchanges="model/dimr.gpkg/exchanges") for c in inventory.couplings])
    (directory / "model").mkdir()
    if manifest["export_scope"] == "dimr":
        relative = "model/dimr.gpkg"
        _dimr_tables(directory / relative, inventory)
        catalog.describe(manifest, directory, relative, None, "Components and exchanges")
    names = _component_names(inventory.components)
    for component in inventory.components:
        if component["type"] != "fm":
            continue
        name = names[component["id"]]
        relative = f"model/{name}.gpkg"
        model = Model.read(entry.parent / component["source"], crs=crs)
        model.to_geopackage(directory / relative)
        faces = model.mesh2d_faces if results else None
        del model
        catalog.describe(manifest, directory, relative, component["id"], "Model")
        if results:
            _results(manifest, directory, entry, component, name, crs, faces)
        del faces
    inventory.check_unchanged()
    catalog.write(directory, manifest)
    return manifest


def _paths(manifest):
    return [p["path"] for p in manifest["products"] if p["kind"] == "geopackage"]


def locate(entrypoint, output=None):
    """Find a matching export or its destination without reading or hashing results."""
    entry = Path(entrypoint).resolve(strict=True)
    if not entry.is_file():
        raise ValueError(f"Expected a model file: {entry}")
    scope = export_scope(entry)
    if scope == "dimr":
        components(entry)
    try:
        model_directory = model_root(entry, explicit_output=output is not None)
    except MultipleModelRoots as error:
        return dict(status="ambiguous", entrypoint=str(entry), conflicts=list(map(str, error.matches)),
                    diagnostics=[diagnostic("multiple_model_roots", error)])
    root = Path(output).absolute() if output is not None else model_directory / "gis"
    manifest_path = root / "manifest.json"
    report = dict(status="available", entrypoint=str(entry), directory=str(root),
                  manifest=str(manifest_path), diagnostics=[])
    if not os.path.lexists(root):
        return report
    try:
        old = catalog.read(root)
        recorded = (root / old["entrypoint"]).resolve()
        if recorded == entry:
            report["status"] = "existing"
            return report
        message = f"{root} already contains a {export_scope(recorded).upper()} export from {recorded}."
        report["conflicts"] = [str(recorded)]
    except (OSError, ValueError, TypeError, KeyError) as error:
        message = f"Cannot use the existing destination {root}: {error}"
    report.update(status="occupied", diagnostics=[diagnostic("occupied_destination", message)])
    return report


def export(entrypoint, output=None, *, crs=None, results=False):
    """Export the schematisation. Set results=True to include available result maps."""
    if not isinstance(results, bool):
        raise TypeError("results must be a boolean")
    entry = Path(entrypoint).resolve(strict=True)
    model_directory = model_root(entry, explicit_output=output is not None)
    root = Path(output).absolute() if output is not None else model_directory / "gis"
    with locked(root):
        if os.path.lexists(root):
            if (root / "manifest.json").is_file():
                try:
                    existing = catalog.read(root)
                except (OSError, ValueError, TypeError, KeyError) as error:
                    raise FileExistsError(f"Output already exists: {root}. {error}") from error
                raise FileExistsError(
                    f"{root} already contains a {export_scope(existing['entrypoint']).upper()} export "
                    f"from {existing['entrypoint']}. Rebuild that export, move it or choose another output directory."
                )
            raise FileExistsError(f"Output already exists: {root}")
        with TemporaryDirectory(dir=root.parent, prefix=".dhydro-gis-") as work:
            stage = Path(work) / "gis"
            stage.mkdir()
            manifest = _build(entry, stage, root, crs, model_directory, results=results)
            stage.rename(root)
    return manifest


def _entry(root, manifest, override):
    recorded = (root / manifest["entrypoint"]).resolve()
    if override is None:
        return recorded
    entry = Path(override).resolve()
    if entry == recorded:
        return entry
    # Relocation preserves the entrypoint's path within its model. Older manifests
    # only recorded the source name relative to its own directory.
    relative = Path(recorded.name)
    candidate = Path(entry.name)
    if candidate == relative and manifest.get("model_root"):
        relative = recorded.relative_to((root / manifest["model_root"]).resolve())
        new_base = model_root(entry, explicit_output=True)
        if new_base is not None and new_base != entry.parent:
            candidate = entry.relative_to(new_base)
        else:
            # A relocated FM source can be supplied without its enclosing DIMR.
            candidate = Path(*entry.parts[-len(relative.parts):])
    if candidate != relative:
        raise ValueError(f"Expected the recorded {export_scope(recorded).upper()} entrypoint {relative}, got {entry}. "
                         "Choose another output directory for a different export.")
    return entry


def rebuild(directory, *, entrypoint=None, results=None):
    """Rebuild the fixed map products and clear all saved plots after closing the GeoPackages."""
    if results is not None and type(results) is not bool:
        raise TypeError("results must be a boolean")
    root = Path(directory).absolute()
    with locked(root):
        recover(root)
        old = catalog.read(root)
        check_packages(root, old)
        entry = _entry(root, old, entrypoint)
        with TemporaryDirectory(dir=root.parent, prefix=".dhydro-gis-") as work:
            stage = Path(work)
            new = _build(entry, stage, root, old["options"]["crs"], model_root(entry, explicit_output=True),
                         results=old["options"]["results"] if results is None else results)
            if results and not any(layer["product"].startswith("results/") and layer["geometry"]
                                   and layer["geometry"] != "None" for layer in new["layers"]):
                return {"status": "no_result_maps", "diagnostics": [
                    diagnostic("no_result_maps", "No supported spatial result maps were produced."),
                    *new["diagnostics"],
                ]}
            old_paths = [*_paths(old), "manifest.json", "plots"]
            new_paths = [*_paths(new), "manifest.json"]
            # Never replace a model input with an export product.
            inputs = {(entry.parent / source).resolve() for source in new["sources"]}
            for name in set(old_paths + new_paths):
                managed = (root / name).resolve()
                if any(p == managed or managed in p.parents for p in inputs):
                    raise ValueError(f"GIS product overlaps a model source: {name}")
            check_packages(root, old)
            publish(root, stage, new_paths, old_paths)
    return new


def _compare_sources(old, new):
    old = {key: record for key, record in old.items() if not record.get("inventory_only")}
    new = {key: record for key, record in new.items() if not record.get("inventory_only")}
    changes = []
    for key in sorted(old.keys() | new.keys()):
        before, after = old.get(key), new.get(key)
        if before == after:
            continue
        if after is None:
            code = "removed"
        elif before is None or before["sha256"] is None and after["sha256"]:
            code = "added"
        elif after["sha256"] is None:
            code = "removed" if after["state"] == "missing" else "unavailable_source"
        else:
            code = "changed"
        changes.append(diagnostic(code, key, source=key))
    return changes


def _compare_references(old, new, *, results):
    def dependencies(rows):
        return {json.dumps(row, sort_keys=True) for row in rows
                if results or row["role"] not in ("map", "fou", "his")}
    previous = dependencies(old)
    actual = dependencies(new)
    changes = []
    for code, diff in (("reference_added", actual - previous), ("reference_removed", previous - actual)):
        for encoded in sorted(diff):
            row = json.loads(encoded)
            changes.append(diagnostic(code, row["reference"], reference=row))
    return changes


def validate(directory, *, entrypoint=None, progress=None):
    """Verify products, generator and source hashes and return all findings."""
    root = Path(directory).absolute()
    findings = []
    status = "current"
    try:
        if not root.is_dir():
            raise ValueError(f"Missing GIS directory: {root}")
        with locked(root, read_only=True):
            manifest = catalog.read(root)
            findings.extend(catalog.product_errors(root, manifest))
            invalid = bool(findings)
            built, current = manifest["generator"], generator()
            changes = [diagnostic("generator_changed", key) for key in ("version", "commit")
                       if built[key] != current[key]]
            uncertain = []
            if current["dirty"] or built["dirty"]:
                uncertain.append(diagnostic("dirty_checkout", "Uncommitted generator changes"))
            entry = _entry(root, manifest, entrypoint)
            try:
                results = manifest["options"]["results"]
                inventory = Inventory(entry, results=results, progress=progress)
                changes.extend(_compare_sources(manifest["sources"], inventory.sources))
                changes.extend(_compare_references(manifest["references"], inventory.references, results=results))
                uncertain.extend(inventory.diagnostics)
                inventory.check_unchanged()
            except (OSError, ValueError, KeyError, SyntaxError) as error:
                uncertain.append(diagnostic("unverifiable_source", error))
                # Even an unparseable replacement can be proven different.
                source = Path(manifest["entrypoint"]).name
                try:
                    replacement = digest(entry, progress)
                except (OSError, ValueError):
                    replacement = None
                if replacement and replacement != manifest["sources"][source]["sha256"]:
                    changes.append(diagnostic("changed", source, source=source))
            findings.extend(changes + uncertain)
            if invalid:
                status = "invalid"
            elif any(d["code"] != "unavailable_source" for d in changes):
                status = "stale"
            elif changes or uncertain:
                status = "unverified"
    except (OSError, ValueError, KeyError, TypeError, SyntaxError, sqlite3.Error, RuntimeError) as error:
        status = "invalid"
        findings.append(diagnostic("invalid_export", error))
    return {"status": status, "diagnostics": findings}


def _verify_plot_source(path, expected, verified):
    if path in verified:
        signature, actual = verified[path]
    else:
        signature, actual = identity(path), digest(path)
    if expected is not None and actual != expected:
        raise ValueError(f"Source changed from the expected revision: {path}")
    verified[path] = signature, actual
    return actual


def _plot_source(entry, manifest, component, obj, verified):
    """Verify the selected result against any export or selection checksum."""
    mdu = entry if entry.suffix.lower() == ".mdu" else (entry.parent / component["source"]).resolve()
    entry_source = Path(manifest["entrypoint"]).name
    _verify_plot_source(entry, manifest["sources"][entry_source]["sha256"], verified)
    _verify_plot_source(mdu, manifest["sources"][component["source"]]["sha256"], verified)
    is_history = "station" in obj or "structure" in obj or obj.get("layer") in HIS_LAYERS
    kind = "his" if is_history else "map"
    source = component["results"][kind]
    path = (entry.parent / source).resolve()
    record = manifest["sources"][source]
    selection_hash = obj.get("source_sha256")
    if "source_index" in obj and not selection_hash:
        raise ValueError("Index selection requires source_sha256")
    if "source_sha256" in obj and not re.fullmatch("[a-f0-9]{64}", str(selection_hash)):
        raise ValueError("Invalid source_sha256 in plot selection")
    export_hash = record["sha256"]
    if not export_hash and not record.get("inventory_only"):
        raise ValueError("Result unavailable at export time; rebuild the GIS export")
    if selection_hash and export_hash and selection_hash != export_hash:
        raise ValueError(f"Selection belongs to a different result revision: {path}")
    if result_files(mdu)[kind].resolve() != path:
        raise ValueError("Configured result path has changed; rebuild the GIS export")
    actual = _verify_plot_source(path, export_hash or selection_hash, verified)
    return path, source, actual


def plot(directory, objects, *, entrypoint=None):
    """Create plots and record the SHA-256 of each result file used."""
    root = Path(directory).absolute()
    if not isinstance(objects, (tuple, list)):
        raise ValueError("Expected a list of GIS object selections")
    with locked(root):
        manifest = catalog.read(root)
        entry = _entry(root, manifest, entrypoint)
        components = {c["id"]: c for c in manifest["components"] if c["type"] == "fm"}
        created, issues, verified = [], [], {}
        notices = []
        with TemporaryDirectory(dir=root.parent, prefix=".dhydro-plots-") as work:
            stage = Path(work)
            (stage / "plots").mkdir()
            for index, obj in enumerate(objects):
                try:
                    if not isinstance(obj, dict):
                        raise ValueError("Expected an object selection")
                    component = components[obj["component"]]
                    options = {k: v for k, v in obj.items() if k not in ("component", "source_sha256")}
                    path, source, expected = _plot_source(entry, manifest, component, obj, verified)
                    token = hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:24]
                    relative = f"plots/{token}.png"
                    if any(p["path"] == relative for p in created):
                        continue
                    export_fm_plot(path, stage / relative, crs=manifest["options"]["crs"], **options)
                    created.append(dict(kind="plot", path=relative, component=component["id"],
                                        source=source, source_sha256=expected, object=obj))
                except (KeyError, OSError, TypeError, ValueError, RuntimeError) as error:
                    issues.append(diagnostic("plot_unavailable", error, index=index, object=obj))
            # Discard the whole batch if a result was replaced during rendering.
            for path, (signature, expected) in verified.items():
                if signature != identity(path) or digest(path) != expected:
                    raise ValueError(f"Result changed during plotting: {path}")
            if created:
                # With no exported result maps, an ID selection can use a newer run.
                # Make a revision change visible even if it replaces the previous PNG.
                old_revisions = {(p["source"], p["source_sha256"]) for p in manifest["products"] if p["kind"] == "plot"}
                for source, revision in sorted({(p["source"], p["source_sha256"]) for p in created}):
                    if any(previous == source and old_hash != revision for previous, old_hash in old_revisions):
                        notices.append(diagnostic("plot_source_changed", "Previous plots used a different result revision",
                                                  source=source, source_sha256=revision))
                names = {p["path"] for p in created}
                old = [p for p in manifest["products"] if p["path"] in names]
                manifest["products"] = [p for p in manifest["products"] if p["path"] not in names] + created
                catalog.write(stage, manifest)
                publish(root, stage, [*names, "manifest.json"], [*(p["path"] for p in old), "manifest.json"])
    return {"status": "partial" if issues else "complete", "products": created, "diagnostics": issues + notices}

"""Match result faces to model cells within one FM component."""

import numpy as np
import pandas as pd
import shapely

from ._mesh_geometry import _identifier


def _unique_matches(model, result):
    """Return model row positions only for keys occurring once on each side."""
    model = pd.Index(model, dtype=object)
    result = pd.Index(result, dtype=object)
    model_present = model.notna()
    result_present = result.notna()
    model_duplicates = model_present & model.duplicated(keep=False)
    result_duplicates = result_present & result.duplicated(keep=False)
    unique = np.flatnonzero(model_present & ~model_duplicates)
    positions = model.take(unique).get_indexer(result)
    found = (positions >= 0) & ~result_duplicates
    positions[found] = unique[positions[found]]
    positions[~found] = -1
    stats = {
        "model_missing": int((~model_present).sum()), "result_missing": int((~result_present).sum()),
        "model_non_unique": int(model_duplicates.sum()), "result_non_unique": int(result_duplicates.sum()),
        "result_without_counterpart": int((result_present & ~result.isin(model)).sum()) if model_present.any() else 0,
    }
    return positions, stats


def _polygon_keys(batches):
    # Compare the complete exterior and interior rings. Normalization removes
    # ring orientation and starting-vertex differences without rounding XY.
    return np.concatenate([shapely.to_wkb(shapely.normalize(shapes), byte_order=1, output_dimension=2)
                           for shapes in batches])


def match_faces(model, geometry):
    """Resolve each result face to a unique model source index, retaining the evidence."""
    count = geometry.mesh.size
    section = slice(0, count)
    candidates = {}
    audits = {}
    fields = ("element_id", "global_id")
    result_ids = {}
    for field in fields:
        result_ids[field] = _identifier(getattr(geometry, field), geometry.mesh.dimension, section)
        candidates[field], audits[field] = _unique_matches(model[field], result_ids[field])

    native, global_ids = (candidates[field] for field in fields)
    rows = np.where(native >= 0, native, global_ids)
    conflict = (native >= 0) & (global_ids >= 0) & (native != global_ids)
    methods = np.where(native >= 0, 1, np.where(global_ids >= 0, 2, 0))
    comparable_crs = model.crs is not None and model.crs == geometry.crs
    if len(model) and (rows < 0).any() and comparable_crs:
        batch = 25_000
        model_keys = _polygon_keys(model.geometry.array[i:i + batch] for i in range(0, len(model), batch))
        result_keys = _polygon_keys(geometry.batch(slice(i, min(i + batch, count)))[0]
                                    for i in range(0, count, batch))
        polygons, audits["polygon"] = _unique_matches(model_keys, result_keys)
        use = (rows < 0) & (polygons >= 0)
        rows[use] = polygons[use]
        methods[use] = 3

    # A fallback must not override contradictory identifiers on the proposed pair.
    paired = np.flatnonzero(rows >= 0)
    for field in fields:
        left = model[field].to_numpy(dtype=object)[rows[paired]]
        right = result_ids[field].to_numpy(dtype=object)[paired]
        both = pd.notna(left) & pd.notna(right)
        conflict[paired[both]] |= left[both] != right[both]
    # Two distinct result rows may reach one model cell by different methods.
    conflict[paired] |= pd.Index(rows[paired]).duplicated(keep=False)
    rows[conflict] = -1
    methods[conflict] = 0
    unmatched = rows < 0
    indices = np.zeros(count, dtype="int64")
    indices[~unmatched] = model["source_index"].to_numpy()[rows[~unmatched]]
    report = {
        "keys": audits, "model_faces": len(model), "result_faces": count,
        "matched_by": {key: int((methods == i).sum()) for i, key in enumerate((*fields, "polygon"), 1)},
        "conflicting": int(conflict.sum()), "unresolved": int(unmatched.sum()),
        "same_crs": bool(comparable_crs),
    }
    return pd.arrays.IntegerArray(indices, unmatched), report

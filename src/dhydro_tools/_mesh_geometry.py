import numpy as np
import pandas as pd
import shapely
from pyproj.exceptions import CRSError

from ._map import index_origin, mesh_variable, variable
from ._network import _read_crs


class MeshGeometry:
    """Read native geometry and model references for consecutive mesh batches."""

    def __init__(self, dataset, mesh, source, requested_crs, *, additional_spatial=()):
        self.mesh = mesh
        topology = dataset[mesh.topology]
        self.connectivity = None if mesh.location == "node" else mesh_variable(
            dataset, topology, f"{mesh.location}_node_connectivity", f"{mesh.location}_nodes"
        )
        self.node_xy = _axes(dataset, topology, "node")
        self.centre_xy = () if mesh.location == "node" else _axes(dataset, topology, mesh.location)
        velocity = [] if source is None else [dataset[name] for name in source.names]
        self.geometry, self.vertices = self._layout(dataset, topology, velocity)
        self.bounds = None
        self.nodes = None
        geometry_xy = ()
        if self.geometry is not None:
            geometry_xy = _axes(dataset, self.geometry, "node")
            self.nodes = _read_xy(geometry_xy)
            if self.vertices[-1] != len(self.nodes):
                raise ValueError(f"{self.geometry.name}: incorrect total geometry node count")
        elif self.connectivity is None and mesh.location != "node":
            self.bounds = _coordinate_bounds(dataset, self.centre_xy)
            if self.bounds is None or self.mesh.domain == "1d":
                raise ValueError(f"{mesh.topology}: missing {mesh.location} geometry")
        else:
            self.node_xy = self.node_xy or _axes(dataset, topology, "node", required=True)
            self.nodes = _read_xy(self.node_xy)
            if mesh.location == "node" and self.node_xy[0].dimensions != (mesh.dimension,):
                raise ValueError(f"{mesh.topology}: node coordinates must use {mesh.dimension}")

        spatial = [
            *additional_spatial, topology, self.geometry, *velocity,
            *self.node_xy, *self.centre_xy, *geometry_xy,
        ]
        try:
            self.crs = _read_crs(dataset, spatial, requested_crs)
        except CRSError as error:
            raise ValueError(f"{mesh.topology}: invalid source CRS: {error}") from error
        _check_coordinate_semantics(self.crs, (*self.node_xy, *self.centre_xy, *geometry_xy))
        self.element_id = mesh_variable(dataset, topology, f"{mesh.location}_id",
                                        f"{mesh.location}_id", f"{mesh.location}_ids")
        self.global_id = mesh_variable(dataset, topology, f"{mesh.location}_global_id",
                                       f"{mesh.location}_global_id", f"global_{mesh.location}_id")
        if mesh.domain == "1d":
            self._branch_references(dataset, topology)

    def _layout(self, dataset, topology, velocity):
        if self.mesh.location != "edge":
            return None, None
        names = {getattr(var, "geometry", "") for var in velocity} - {""}
        name = getattr(topology, "edge_geometry", "")
        if name:
            names.add(name)
        if len(names) > 1:
            raise ValueError(f"{topology.name}: conflicting declared edge geometries")
        if not names:
            return None, None
        geometry = variable(dataset, names.pop())
        if getattr(geometry, "geometry_type", "line").lower() != "line":
            raise ValueError(f"{geometry.name}: expected line geometry")
        if getattr(geometry, "part_node_count", ""):
            raise ValueError(f"{geometry.name}: multipart edge geometry is unsupported")
        counts = mesh_variable(dataset, geometry, "node_count", "node_count")
        if counts is None or counts.dimensions != (self.mesh.dimension,):
            raise ValueError(f"{geometry.name}: missing node counts on {self.mesh.dimension}")
        values = np.ma.asarray(counts[:])
        if values.dtype.kind not in "iu" or np.ma.getmaskarray(values).any() or np.any(values < 2):
            raise ValueError(f"{counts.name}: expected at least two nodes per edge")
        return geometry, np.concatenate(([0], np.cumsum(values, dtype="int64")))

    def _branch_references(self, dataset, topology):
        location = self.mesh.location
        self.node_ids = None
        node_id = mesh_variable(dataset, topology, "node_id", "node_id", "node_ids") if location == "edge" else None
        if node_id is not None and self.connectivity is not None:
            node_dimension = (
                self.node_xy[0].dimensions[0] if self.node_xy
                else getattr(topology, "node_dimension", "")
            )
            if not node_dimension:
                raise ValueError(f"{topology.name}: missing node dimension for IDs")
            self.node_ids = _identifier(node_id, node_dimension, slice(None))
        self.branch_reference = mesh_variable(
            dataset, topology, f"{location}_branch", f"{location}_branch", f"{location}_branch_id",
        )
        self.branch_reference_kind = (
            np.dtype(self.branch_reference.dtype).kind if self.branch_reference is not None else ""
        )
        self.branch_ids = None
        network = getattr(topology, "coordinate_space", "")
        if network and self.branch_reference_kind in ("i", "u"):
            branch_network = variable(dataset, network)
            branch_id = mesh_variable(dataset, branch_network, "branch_id", "branch_id", "branch_ids")
            if branch_id is not None:
                self.branch_ids = _identifier(branch_id, branch_id.dimensions[0], slice(None))
        self.offset = mesh_variable(
            dataset, topology, f"{location}_offset", f"{location}_offset", f"{location}_branch_offset",
        )

    def batch(self, section):
        """Return shapes and attribute columns using zero-based source positions."""
        size = section.stop - section.start
        endpoints = None
        if self.connectivity is not None:
            if self.connectivity.ndim != 2:
                raise ValueError(f"{self.connectivity.name}: expected a two-dimensional node index array")
            endpoint_count = None
            if self.geometry is None:
                endpoint_count = len(self.nodes)
            elif self.node_ids is not None:
                endpoint_count = len(self.node_ids)
            endpoints = _connectivity(self.connectivity, self.mesh.dimension, section, endpoint_count)
        if self.mesh.location == "node":
            xy = self.nodes[section]
            finite = np.isfinite(xy).all(axis=1)
            if not finite.all():
                index = section.start + np.flatnonzero(~finite)[0]
                raise ValueError(f"{self.mesh.topology}: nonfinite XY at source index {index}")
            shapes = shapely.points(xy)
        elif self.geometry is not None:
            shapes = np.array([
                shapely.LineString(self.nodes[self.vertices[index]:self.vertices[index + 1]])
                for index in range(section.start, section.stop)
            ], dtype=object)
        elif self.bounds is not None:
            x, y = [_rows(var, self.mesh.dimension, section) for var in self.bounds]
            if x.ndim != 2 or x.shape != y.shape or not np.array_equal(
                np.ma.getmaskarray(x), np.ma.getmaskarray(y)
            ):
                raise ValueError(f"{self.mesh.topology}: inconsistent coordinate bounds")
            xy = np.stack((np.asarray(x), np.asarray(y)), axis=-1)
            shapes = _polygons(xy, ~np.ma.getmaskarray(x), section)
        elif self.mesh.domain == "2d":
            shapes = _polygons(self.nodes[np.maximum(endpoints, 0)], endpoints >= 0, section)
        else:
            _check_endpoints(self.connectivity, endpoints, section)
            finite = np.isfinite(self.nodes[endpoints]).all(axis=(1, 2))
            if not finite.all():
                index = section.start + np.flatnonzero(~finite)[0]
                raise ValueError(f"{self.mesh.topology}: nonfinite XY at source index {index}")
            shapes = shapely.linestrings(self.nodes[endpoints])

        invalid = ~shapely.is_valid(shapes)
        if self.mesh.location != "node":
            invalid |= shapely.length(shapes) == 0
        if invalid.any():
            index = section.start + np.flatnonzero(invalid)[0]
            raise ValueError(f"{self.mesh.topology}: invalid geometry at source index {index}")

        columns = {
            "element_id": _identifier(self.element_id, self.mesh.dimension, section),
            "global_id": _identifier(self.global_id, self.mesh.dimension, section),
        }
        if self.mesh.domain == "1d":
            columns.update(self._branch_attributes(section, size, endpoints))
        return shapes, columns

    def _branch_attributes(self, section, size, endpoints):
        dimension = self.mesh.dimension
        location = self.mesh.location
        branches = pd.array([None] * size, dtype="string")
        if self.branch_ids is not None:
            refs = _connectivity(self.branch_reference, dimension, section, len(self.branch_ids))
            if refs.ndim != 1:
                raise ValueError(f"{self.branch_reference.name}: expected one branch reference per {location}")
            branches = self.branch_ids.take(refs, allow_fill=True)
        elif self.branch_reference_kind in ("O", "S", "U"):
            branches = _identifier(self.branch_reference, dimension, section)
        columns = {"branch_id": branches}
        if location == "edge":
            starts = ends = pd.array([None] * size, dtype="string")
            if self.node_ids is not None:
                _check_endpoints(self.connectivity, endpoints, section)
                starts = self.node_ids.take(endpoints[:, 0], allow_fill=True)
                ends = self.node_ids.take(endpoints[:, 1], allow_fill=True)
            columns.update(start_node_id=starts, end_node_id=ends)
        offsets = np.full(size, np.nan)
        units = None
        if self.offset is not None:
            values = _rows(self.offset, dimension, section)
            if values.ndim != 1:
                raise ValueError(f"{self.offset.name}: expected one offset per {location}")
            offsets = np.ma.asarray(values, dtype=float).filled(np.nan)
            units = getattr(self.offset, "units", None)
        columns.update({
            f"{location}_offset": offsets,
            f"{location}_offset_units": pd.array([units] * size, dtype="string"),
        })
        return columns


def _axes(dataset, owner, location, *, required=False):
    attribute = f"{location}_coordinates" if location else "coordinates"
    names = getattr(owner, attribute, "").split()
    declared = [variable(dataset, name) for name in names]
    axes = {}
    for var in declared:
        standard = getattr(var, "standard_name", "").lower()
        axis = getattr(var, "axis", "").lower()
        if not axis:
            axis = {
                "longitude": "x", "projection_x_coordinate": "x", "grid_longitude": "x",
                "latitude": "y", "projection_y_coordinate": "y", "grid_latitude": "y",
            }.get(standard, var.name.lower().rsplit("_", 1)[-1])
        if axis not in ("x", "y"):
            units = getattr(var, "units", "").lower()
            axis = {"degrees_east": "x", "degrees_north": "y"}.get(units, axis)
        if axis in ("x", "y"):
            if axis in axes:
                raise ValueError(f"{owner.name}: ambiguous {location} {axis} coordinates")
            axes[axis] = var
    if not axes and len(declared) == 2:
        axes.update(zip("xy", declared))
    for axis in "xy":
        if axis not in axes:
            var = mesh_variable(dataset, owner, f"{location}_{axis}", f"{location}_{axis}")
            if var is not None:
                axes[axis] = var
    if len(axes) == 2:
        return axes["x"], axes["y"]
    if required:
        raise ValueError(f"{owner.name}: missing {location} XY coordinates")
    return ()


def _read_xy(axes, section=slice(None)):
    if not axes:
        raise ValueError("Missing geometry XY coordinates")
    x, y = axes
    if x.ndim != 1 or x.dimensions != y.dimensions:
        raise ValueError(f"{x.name}, {y.name}: XY coordinates must share a single dimension")
    return np.column_stack([np.ma.asarray(var[section], dtype=float).filled(np.nan) for var in axes])


def _coordinate_bounds(dataset, axes):
    names = [getattr(var, "bounds", "") for var in axes]
    if len(names) != 2 or not all(names):
        return None
    return tuple(variable(dataset, name) for name in names)


def _check_coordinate_semantics(crs, variables):
    for var in variables:
        standard = getattr(var, "standard_name", "").lower()
        units = getattr(var, "units", "").lower()
        geographic = standard in {"longitude", "latitude", "grid_longitude", "grid_latitude"}
        geographic |= units.startswith("degree")
        projected = standard in {"projection_x_coordinate", "projection_y_coordinate"}
        projected |= units in {"m", "km", "metre", "meter", "metres", "meters", "ft"}
        if geographic and (projected or crs.is_projected) or projected and crs.is_geographic:
            raise ValueError(f"{var.name}: coordinate semantics conflict with CRS {crs.to_string()}")


def _rows(var, dimension, section):
    if var.dimensions.count(dimension) != 1:
        raise ValueError(f"{var.name}: missing unique {dimension} axis")
    axis = var.dimensions.index(dimension)
    window = tuple(section if i == axis else slice(None) for i in range(var.ndim))
    # netCDF4 may turn a trailing fixed-width char dimension into strings.
    return np.moveaxis(np.ma.asarray(var[window]), axis, 0)


def _connectivity(var, dimension, section, node_count):
    values = _rows(var, dimension, section)
    if values.dtype.kind not in "iu":
        raise ValueError(f"{var.name}: expected integer connectivity")
    valid = ~np.ma.getmaskarray(values)
    indices = np.asarray(values, dtype="int64") - index_origin(var)
    invalid = indices < 0
    if node_count is not None:
        invalid |= indices >= node_count
    if (valid & invalid).any():
        row = np.argwhere(valid & invalid)[0, 0]
        raise ValueError(f"{var.name}: out-of-range reference at source index {section.start + row}")
    return np.where(valid, indices, -1)


def _polygons(xy, selected, section):
    counts = selected.sum(axis=1)
    invalid = (counts < 3) | np.any(selected[:, 1:] & ~selected[:, :-1], axis=1)
    invalid |= np.any(selected & ~np.isfinite(xy).all(axis=2), axis=1)
    if invalid.any():
        raise ValueError(f"Invalid polygon corners at source index {section.start + np.flatnonzero(invalid)[0]}")
    polygons = np.empty(len(counts), dtype=object)
    for count in np.unique(counts):
        group = counts == count
        polygons[group] = shapely.polygons(xy[group, :count])
    return polygons


def _identifier(var, dimension, section):
    size = section.stop - section.start if section.stop is not None else None
    if var is None:
        return pd.array([None] * size, dtype="string")
    values = _rows(var, dimension, section)
    if values.ndim == 1 and values.dtype.kind in "iu":
        if values.dtype.kind == "u" and np.any(values.compressed() > np.iinfo("int64").max):
            raise ValueError(f"{var.name}: IDs exceed the supported integer range")
        return pd.arrays.IntegerArray(np.asarray(values, dtype="int64"), np.ma.getmaskarray(values))
    if values.dtype.kind not in "OSU" or values.ndim > 2:
        raise ValueError(f"{var.name}: expected integer or string identifiers")
    if values.ndim == 2:
        values = [b"".join(row) for row in values.filled(b"")]
    else:
        values = values.filled("")
    texts = [
        (value.decode("utf-8") if isinstance(value, bytes) else str(value)).rstrip("\x00 ") or None
        for value in values
    ]
    return pd.array(texts, dtype="string")


def _check_endpoints(connectivity, endpoints, section):
    if endpoints.shape[1] != 2:
        raise ValueError(f"{connectivity.name}: expected two nodes per edge")
    missing = (endpoints < 0).any(axis=1)
    if missing.any():
        index = section.start + np.flatnonzero(missing)[0]
        raise ValueError(f"{connectivity.name}: missing endpoint at source index {index}")

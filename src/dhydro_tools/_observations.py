from math import isfinite

from hydrolib.core.dflowfm.obs.models import ObservationPoint, ObservationPointModel
from hydrolib.core.dflowfm.xyn.models import XYNModel
from shapely.geometry import Point


def read_observation_points(paths, branches, crs):
    """Read configured stations and locate branch-relative points in the source CRS."""
    rows = []
    for path in paths:
        if path.suffix.casefold() == ".xyn":
            stations = XYNModel(filepath=path, recurse=False).points
            points = (ObservationPoint(name=station.n, x=station.x, y=station.y) for station in stations)
        else:
            points = ObservationPointModel(filepath=path, recurse=False).observationpoint
        for point in points:
            branch_id = point.branchid or None
            try:
                if "name" not in point.__fields_set__ or not point.name.strip():
                    raise ValueError("name is required")
                if branch_id is not None:
                    if branch_id not in branches:
                        raise ValueError(f"unknown branch {branch_id!r}")
                    geometry = branches[branch_id].position(point.chainage, "m", crs)
                else:
                    if not (isfinite(point.x) and isfinite(point.y)):
                        raise ValueError("finite XY coordinates are required")
                    geometry = Point(point.x, point.y)
            except ValueError as error:
                raise ValueError(f"Observation point {point.name!r} in {path}: {error}") from error
            rows.append({
                "name": point.name,
                "location_type": point.locationtype,
                "branch_id": branch_id,
                "chainage": point.chainage,
                "chainage_units": "m" if point.chainage is not None else None,
                "x": point.x,
                "y": point.y,
                "geometry": geometry,
            })
    return rows

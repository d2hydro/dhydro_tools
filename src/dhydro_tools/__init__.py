from pathlib import Path

from ._geopackage import geopackage_destination
from .model import Model

__all__ = ["Model", "export_fm_model", "export_model"]


def export_fm_model(mdu_path, output_path, *, crs=None) -> Path:
    """Export a D-Flow FM model's 1D network and structures to a styled GeoPackage.

    Supply the source CRS if the network does not declare it. Return the path
    to the GeoPackage.
    """
    output = geopackage_destination(output_path)
    return Model.read(mdu_path, crs=crs).to_geopackage(output)


export_model = export_fm_model

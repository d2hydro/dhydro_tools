from pathlib import Path

from ._classification import Classification
from ._geopackage import geopackage_destination
from ._plot import export_fm_plot
from ._timeseries import read_fm_timeseries
from .model import Model
from .results import Results, _export_mdu_results

__all__ = ["Classification", "Model", "Results", "export_fm_model", "export_fm_plot",
           "export_fm_results", "read_fm_timeseries"]


def export_fm_model(mdu_path, output_path, *, crs=None) -> Path:
    """Export the model network, structures and observation points to a styled GeoPackage.

    Supply the source CRS if the network does not declare it. Return the path
    to the GeoPackage.
    """
    output = geopackage_destination(output_path)
    return Model.read(mdu_path, crs=crs).to_geopackage(output)


def export_fm_results(
    map_path, output_path, *, crs=None, domain="auto", classification=None, source=None, his_path=None,
) -> Path:
    """Export D-Flow FM speed maxima to a styled GeoPackage.

    Pass an MDU to include available MAP, FOUR and HIS products. For standalone
    NetCDF, select `source="fou"` or `source="his"` for those formats. Pass
    `his_path` to choose a companion history file explicitly.
    """
    output = geopackage_destination(output_path)
    input_path = Path(map_path)
    if input_path.suffix.casefold() == ".mdu":
        return _export_mdu_results(
            input_path, output, crs=crs, domain=domain, classification=classification,
            source=source, his_path=his_path,
        )
    peaks = Results.read(input_path, crs=crs, source="map" if source is None else source).maximum_velocity(domain=domain)
    return peaks.to_geopackage(output, classification=classification, his_path=his_path)

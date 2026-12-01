from os.path import lexists
from pathlib import Path

from ._geopackage import write_geopackage
from ._model import model_files
from ._network import read_network
from ._structures import read_structures

__all__ = ["export_model"]


def export_model(mdu_path, output_path, *, crs=None) -> Path:
    """Export a model's 1D network and structures to a new styled GeoPackage.

    Supply the source CRS if the network does not declare it. Return the path
    to the GeoPackage.
    """
    output = Path(output_path).absolute()
    if output.suffix.lower() != ".gpkg":
        raise ValueError(f"Output path must end in .gpkg: {output}")
    if lexists(output):
        raise FileExistsError(f"Output already exists: {output}")

    network, structure_files, mdu_directory, paths_relative_to_parent = model_files(mdu_path)
    branches, nodes, source_crs = read_network(network, crs)
    points, lines = read_structures(
        structure_files, branches, source_crs, mdu_directory, paths_relative_to_parent
    )
    write_geopackage(output, branches, nodes, points, lines, source_crs)
    return output

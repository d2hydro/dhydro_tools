from pathlib import Path

from hydrolib.core.dflowfm.mdu.models import FMModel


def model_files(mdu_path):
    """Resolve the network, structure and observation point files in an MDU."""
    mdu_path = Path(mdu_path).absolute()
    model = FMModel(filepath=mdu_path, recurse=False)
    if model.geometry.netfile is None or model.geometry.netfile.filepath is None:
        raise ValueError(f"MDU {mdu_path} does not declare a network file")
    network = resolve_input(mdu_path.parent, model.geometry.netfile.filepath)
    structures = [
        resolve_input(mdu_path.parent, entry.filepath)
        for entry in model.geometry.structurefile or []
        if entry.filepath is not None
    ]
    observation_files = [
        resolve_input(mdu_path.parent, entry.filepath)
        for entry in model.output.obsfile or []
        if entry.filepath is not None
    ]
    return network, structures, observation_files, mdu_path.parent, model.general.pathsrelativetoparent


def result_files(mdu_path):
    """Resolve the MAP, FOUR and HIS output paths for an MDU."""
    mdu_path = Path(mdu_path).absolute()
    output = FMModel(filepath=mdu_path, recurse=False).output
    directory = resolve_input(mdu_path.parent, output.outputdir or f"DFM_OUTPUT_{mdu_path.stem}")
    return {
        "map": resolve_input(directory, output.mapfile.filepath or f"{mdu_path.stem}_map.nc"),
        "fou": directory / f"{mdu_path.stem}_fou.nc",
        "his": resolve_input(directory, output.hisfile.filepath or f"{mdu_path.stem}_his.nc"),
    }


def resolve_input(directory, reference):
    # Model file paths can use either separator.
    return directory / Path(str(reference).replace("\\", "/"))

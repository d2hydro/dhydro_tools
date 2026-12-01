from pathlib import Path

from hydrolib.core.dflowfm.mdu.models import FMModel


def model_files(mdu_path):
    """Resolve the 1D network and structure files declared by an MDU."""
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
    return network, structures, mdu_path.parent, model.general.pathsrelativetoparent


def resolve_input(directory, reference):
    # Model file paths can use either separator.
    return directory / Path(str(reference).replace("\\", "/"))

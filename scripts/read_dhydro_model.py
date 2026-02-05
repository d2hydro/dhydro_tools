# %%
from pathlib import Path
from hydrolib.core.dflowfm.mdu.models import FMModel
from hydrolib.core.dflowfm.structure.models import StructureModel
from hydrolib.core.dflowfm.net.models import NetworkModel
import geopandas as gpd
from shapely.geometry import Point, LineString
from hydrolib.core.dflowfm.net.models import Branch

BASISGEGEVENS_DIR = Path(r"d:\projecten\D2604.Tauw_Bitswijkse_Loop\01.Basisgegevens")
BEWERKTE_GEGEVENS_DIR = Path(
    r"d:\projecten\D2604.Tauw_Bitswijkse_Loop\02.Bewerkte_gegevens"
)


def structuremodel_to_gpkg(structures: StructureModel, branches_gdf: gpd.GeoDataFrame):
    """
    Schrijf een hydrolib-core StructureModel naar GeoPackage (puntenlaag).
    - crs: zet hier je gewenste CRS, vaak EPSG:28992 in NL
    """
    branches = branches_gdf.set_index("branch_id")["geometry"]
    rows = []

    for structure in structures.structure:
        # get geometry from branchId and chainage
        branch_id = structure.branchid
        chainage = structure.chainage
        branch_geometry = branches[branch_id]
        geometry = branch_geometry.interpolate(chainage)
        struct_dict = dict(structure)

        rows.append(
            {
                "id": struct_dict.get("id", None),
                "name": struct_dict.get("name", None),
                "type": struct_dict.get("type", None),
                "crest_level": struct_dict.get("crestlevel", float("nan")),
                "crest_width": struct_dict.get("crestwidth", float("nan")),
                "branch_id": branch_id,
                "chainage": chainage,
                "geometry": geometry,
            }
        )

    return gpd.GeoDataFrame(rows, crs=branches_gdf.crs)


def branches_to_gdf(
    branches: dict[str, Branch],
    crs: str | int = "EPSG:28992",
) -> gpd.GeoDataFrame:
    """Converts your typlical NetworkModel.network._mesh1d.branches to a GeoDataFrame"""
    data = [[k, LineString(v.geometry)] for k, v in branches.items()]
    return gpd.GeoDataFrame(data, columns=["branch_id", "geometry"], crs=crs)


for model_dir in ["GLG30_ref", "GLG30_Annabos_Geenstuw"]:
    net_file = BASISGEGEVENS_DIR.joinpath(
        rf"DHydro-RHDHV\{model_dir}\dflowfm\network.nc"
    )
    network = NetworkModel(filepath=net_file)

    branches = network.network._mesh1d.branches
    branches_gdf = branches_to_gdf(branches)

    structures_path = BASISGEGEVENS_DIR.joinpath(
        rf"DHydro-RHDHV\{model_dir}\dflowfm\structures.ini"
    )

    structures = StructureModel(filepath=structures_path)
    structures_gdf = structuremodel_to_gpkg(structures, branches_gdf)

    export_gpkg = BEWERKTE_GEGEVENS_DIR.joinpath(
        rf"DHydroExport\dhydro_export_{model_dir}.gpkg"
    )
    structures_gdf.to_file(export_gpkg, layer="structures")
    branches_gdf.to_file(export_gpkg, layer="branches")

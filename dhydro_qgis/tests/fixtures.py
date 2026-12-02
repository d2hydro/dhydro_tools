"""Prepare small model sources with the existing CLI development environment."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))

from test_export import write_mesh2d, write_network  # noqa: E402
from test_time_series import _hydraulic_history  # noqa: E402


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    root.mkdir(exist_ok=True, parents=True)
    for model in ("River Model", "Other Model"):
        source = root / model / "fm"
        source.mkdir(parents=True)
        (source / "DFM.mdu").write_text(
            "[Geometry]\nnetFile=network.nc\n[Output]\nObsFile=stations.xyn\nOutputDir=out\n", encoding="utf-8"
        )
        (source / "stations.xyn").write_text("12 41 OBS_001\n8 42 B\n13 41 missing\n", encoding="utf-8")
        write_network(source / "network.nc", explicit_xy=True)
        write_mesh2d(source / "network.nc", contacts=[(0, 0), (1, 1)])
        (source / "out").mkdir()
    dimr = root / "Other Model" / "dimr_config.xml"
    parts = "".join(f'<component name="{name}"><library>dflowfm</library><workingDir>fm</workingDir>'
                    '<inputFile>DFM.mdu</inputFile></component>' for name in ("RIVER", "River"))
    dimr.write_text(f'<dimrConfig xmlns="http://schemas.deltares.nl/dimr">{parts}</dimrConfig>', encoding="utf-8")
    (root / "unrelated.xml").write_text("<unrelated/>", encoding="utf-8")
    _hydraulic_history(root / "completed_his.nc")

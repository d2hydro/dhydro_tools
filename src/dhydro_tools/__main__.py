from argparse import ArgumentParser

from . import export_fm_model


def main(argv=None):
    """Export a model selected on the command line."""
    parser = ArgumentParser(description="Export a D-HYDRO model to a styled GeoPackage.")
    parser.add_argument("mdu_path", metavar="MODEL.mdu", help="D-Flow FM model file")
    parser.add_argument("output_path", metavar="OUTPUT.gpkg", help="new GeoPackage path")
    parser.add_argument("--crs", help="source CRS, for example EPSG:28992")
    arguments = parser.parse_args(argv)
    try:
        output = export_fm_model(arguments.mdu_path, arguments.output_path, crs=arguments.crs)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(output)


if __name__ == "__main__":
    main()

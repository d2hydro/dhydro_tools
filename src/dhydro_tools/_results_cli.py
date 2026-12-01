from argparse import ArgumentParser

from . import export_fm_results


def main(argv=None):
    parser = ArgumentParser(description="Export D-Flow FM maximum velocities to a styled GeoPackage.")
    parser.add_argument("results_path", metavar="INPUT", help="D-Flow FM MDU, MAP, FOUR or HIS file")
    parser.add_argument("output_path", metavar="OUTPUT.gpkg", help="new GeoPackage path")
    parser.add_argument("--crs", help="source CRS, for example EPSG:28992")
    parser.add_argument(
        "--domain", choices=("auto", "1d", "2d"), default="auto", help="mesh domains to export (default: auto)",
    )
    parser.add_argument(
        "--source", choices=("map", "fou", "his"),
        help="select one mesh source or HIS only (MDU defaults to all sources, NetCDF to MAP)",
    )
    parser.add_argument("--his", metavar="HISTORY.nc", help="use this HIS file for structure and station maxima")
    arguments = parser.parse_args(argv)
    try:
        output = export_fm_results(
            arguments.results_path, arguments.output_path, crs=arguments.crs,
            domain=arguments.domain, source=arguments.source, his_path=arguments.his,
        )
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(output)


if __name__ == "__main__":
    main()

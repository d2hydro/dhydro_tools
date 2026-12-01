import sys
from argparse import ArgumentParser

from ._plot import _plot_data, _save_plot


def main(argv=None):
    parser = ArgumentParser(description="Export a D-Flow FM time-series plot to PNG or SVG.")
    parser.add_argument("input_path", metavar="INPUT", help="D-Flow FM MDU or MAP/HIS NetCDF file")
    parser.add_argument("output_path", metavar="PLOT", help="new .png or .svg path")
    selectors = parser.add_mutually_exclusive_group(required=True)
    selectors.add_argument("--station", metavar="ID")
    selectors.add_argument("--structure", metavar="ID")
    selectors.add_argument("--node-id", metavar="ID", help="native 1D node ID")
    selectors.add_argument("--edge-id", metavar="ID", help="native computational edge ID")
    selectors.add_argument("--face-id", metavar="ID", help="native 2D face ID")
    selectors.add_argument("--layer", metavar="NAME", help="MAP or HIS result layer for --source-index")
    selectors.add_argument("--xy", nargs=2, type=float, metavar=("X", "Y"), help="point inside a 2D MAP face")
    parser.add_argument("--source-index", type=int, metavar="N", help="zero-based source index for --layer")
    parser.add_argument("--structure-type", help="HIS structure type for an ambiguous ID or index")
    parser.add_argument("--domain", choices=("1d", "2d"), help="mesh domain for --edge-id")
    parser.add_argument("--right-axis", choices=("velocity", "discharge"), default="velocity")
    parser.add_argument("--signed-velocity", action="store_true", help="use the native oriented velocity")
    parser.add_argument("--crs", help="validate or declare the source CRS")
    options = vars(parser.parse_args(argv))
    input_path = options.pop("input_path")
    output_path = options.pop("output_path")
    try:
        frame = _plot_data(input_path, output_path, **options)
        path = _save_plot(frame, output_path)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    for message in frame.attrs["messages"]:
        print(message, file=sys.stderr)
    print(path)


if __name__ == "__main__":
    main()

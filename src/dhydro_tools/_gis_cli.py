import argparse
import json
import sys
from pathlib import Path

from . import gis


def _progress(path, read, total):
    if read == total or read % (128 * 1024 * 1024) == 0:
        print(f"{path}: {read}/{total} bytes", file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="dhydro-gis", description="Inspect D-HYDRO models in GIS.")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="Export the model schematisation")
    export.add_argument("entrypoint", help="MDU for one FM component or DIMR XML for the coupled model")
    export.add_argument("output", nargs="?", help="New output directory (default: gis in the model root)")
    export.add_argument("--crs")
    export.add_argument("--results", action="store_true", help="Include available simulation result maps")
    locate = commands.add_parser("locate", help="Find an existing export or its default destination")
    locate.add_argument("entrypoint")
    locate.add_argument("output", nargs="?")
    prepare = commands.add_parser("prepare", help="Create or refresh the default GIS export for a model")
    prepare.add_argument("entrypoint")
    prepare.add_argument("--crs")
    prepare.add_argument("--defer-rebuild", action="store_true", help=argparse.SUPPRESS)
    commands.add_parser("runtime", help="Check GIS and plotting support")
    for command in ("validate", "rebuild", "plot"):
        sub = commands.add_parser(command)
        sub.add_argument("directory")
        sub.add_argument("--entrypoint", help="Locate the same entrypoint in a relocated model")
        if command == "plot":
            sub.add_argument("--objects", type=Path, required=True, help="JSON array of object selections")
            sub.add_argument("--format", choices=("svg", "png"), default="svg", help="Plot format (default: svg)")
        if command == "rebuild":
            sub.add_argument("--results", action="store_true", default=None, help="Rebuild with result maps")
    for sub in commands.choices.values():
        sub.add_argument("--json", action="store_true", help="Write the machine-readable report")
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            report = gis.export(args.entrypoint, args.output, crs=args.crs, results=args.results)
        elif args.command == "locate":
            report = gis.locate(args.entrypoint, args.output)
        elif args.command == "prepare":
            report = gis.prepare(args.entrypoint, crs=args.crs, defer_rebuild=args.defer_rebuild, progress=_progress)
        elif args.command == "runtime":
            report = _runtime()
        elif args.command == "validate":
            report = gis.validate(args.directory, entrypoint=args.entrypoint, progress=_progress)
        elif args.command == "rebuild":
            report = gis.rebuild(args.directory, entrypoint=args.entrypoint, results=args.results)
        else:
            objects = json.loads(args.objects.read_text(encoding="utf-8-sig"))
            report = gis.plot(args.directory, objects, entrypoint=args.entrypoint, format=args.format)
    except (OSError, ValueError, KeyError, TypeError, SyntaxError, RuntimeError, ImportError) as error:
        report = {"status": "invalid", "diagnostics": [{"code": "command_failed", "message": str(error)}]}
    if args.json:
        print(json.dumps(report, ensure_ascii=True, allow_nan=False))
    else:
        print(f"{args.command}: {report.get('status', 'complete')}")
        for item in report.get("products", []):
            print(item["path"])
        for issue in report["diagnostics"]:
            fields = ("category", "component", "source", "layer", "model_source", "model_layer")
            context = ", ".join(f"{key}={issue[key]}" for key in fields
                                if issue.get(key) is not None)
            label = f"{issue['code']} [{context}]" if context else issue["code"]
            print(f"{label}: {issue['message']}", file=sys.stderr)
    return {"stale": 1, "partial": 1, "invalid": 2, "unverified": 3, "no_result_maps": 1,
            "occupied": 1, "ambiguous": 1, "unavailable": 1}.get(report.get("status"), 0)


def _runtime():
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from netCDF4 import Dataset
    from pyogrio import list_drivers

    if not all(mode in list_drivers().get("GPKG", "") for mode in "rw"):
        raise RuntimeError("The GeoPackage driver must support reading and writing")
    with Dataset("runtime-probe", "w", diskless=True) as dataset:
        dataset.createDimension("test", 1)
    FigureCanvasAgg(Figure(figsize=(1, 1))).draw()
    return dict(status="ready", protocol=1,
                capabilities=["locate", "export", "validate", "rebuild", "results", "plot", "prepare"],
                **gis.generator(), diagnostics=[])


if __name__ == "__main__":
    sys.exit(main())

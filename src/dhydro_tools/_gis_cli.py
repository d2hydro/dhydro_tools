import argparse
import json
import sys
from pathlib import Path

from . import gis


def main(argv=None):
    parser = argparse.ArgumentParser(prog="dhydro-gis", description="Inspect D-HYDRO models in GIS.")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="Export the model schematisation")
    export.add_argument("entrypoint", help="MDU for one FM component or DIMR XML for the coupled model")
    export.add_argument("output", nargs="?", help="New output directory (default: gis in the model root)")
    export.add_argument("--crs")
    export.add_argument("--results", action="store_true", help="Include available simulation result maps")
    for command in ("validate", "rebuild", "plot"):
        sub = commands.add_parser(command)
        sub.add_argument("directory")
        sub.add_argument("--entrypoint", help="Locate the same entrypoint in a relocated model")
        if command == "plot":
            sub.add_argument("--objects", type=Path, required=True, help="JSON array of object selections")
    for sub in commands.choices.values():
        sub.add_argument("--json", action="store_true", help="Write the machine-readable report")
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            report = gis.export(args.entrypoint, args.output, crs=args.crs, results=args.results)
        elif args.command == "validate":
            def progress(path, read, total):
                if read == total or read % (128 * 1024 * 1024) == 0:
                    print(f"{path}: {read}/{total} bytes", file=sys.stderr)
            report = gis.validate(args.directory, entrypoint=args.entrypoint, progress=progress)
        elif args.command == "rebuild":
            report = gis.rebuild(args.directory, entrypoint=args.entrypoint)
        else:
            objects = json.loads(args.objects.read_text(encoding="utf-8-sig"))
            report = gis.plot(args.directory, objects, entrypoint=args.entrypoint)
    except (OSError, ValueError, KeyError, TypeError, SyntaxError, RuntimeError) as error:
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
    return {"stale": 1, "partial": 1, "invalid": 2, "unverified": 3}.get(report.get("status"), 0)


if __name__ == "__main__":
    sys.exit(main())

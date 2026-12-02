"""Publish one fixed GIS directory while preserving the previous complete export."""

import ctypes
import json
import os
import shutil
import stat
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


def _check_path(path):
    if path.is_symlink() or (os.path.lexists(path) and
            getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f"Refusing a linked GIS product path: {path}")


def product_path(root, relative):
    parts = Path(relative).parts
    if not parts or Path(relative).anchor or any(p in (".", "..") or ":" in p for p in parts):
        raise ValueError(f"Invalid GIS product path: {relative}")
    if parts[0] not in ("model", "results", "plots", "profiles"):
        raise ValueError(f"Unknown GIS product directory: {relative}")
    current = root
    for part in parts:
        current = current / part
        _check_path(current)
    return current


def _managed(root, name):
    if name == "manifest.json":
        path = root / name
        _check_path(path)
        return path
    path = product_path(root, name)
    if name == "plots":
        return path
    if path.parent in (root / "model", root / "results") and path.suffix == ".gpkg":
        return path
    if path.parent == root / "plots" and path.suffix in (".png", ".svg"):
        return path
    raise ValueError(f"Unexpected managed GIS product: {name}")


def check_packages(root, manifest):
    for item in manifest["products"]:
        if item["kind"] != "geopackage":
            continue
        path = product_path(root, item["path"])
        if os.name == "nt" and path.exists():
            from ctypes import wintypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            create = kernel.CreateFileW
            create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                               wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
            create.restype = wintypes.HANDLE
            handle = create(str(path), 0x80000000, 0, None, 3, 0, None)
            if handle == wintypes.HANDLE(-1).value:
                code = ctypes.get_last_error()
                if code in (32, 33):
                    raise PermissionError(f"Close the open GeoPackage before rebuilding: {path}")
                raise OSError(f"{path}: {ctypes.WinError(code)}")
            kernel.CloseHandle(wintypes.HANDLE(handle))


@contextmanager
def locked(root, *, read_only=False):
    if not read_only:
        root.parent.mkdir(parents=True, exist_ok=True)
    _check_path(root)
    lock = root.parent / ("." + root.name + ".dhydro.lock")
    _check_path(lock)
    if read_only and not lock.exists():
        # A detached copy may be mounted read-only and has no sibling writer lock.
        yield
        if lock.exists():
            raise OSError(f"GIS directory acquired a writer during validation: {root}")
        return
    with lock.open("rb" if read_only else "a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt
                stream.seek(0)
                mode = msvcrt.LK_NBRLCK if read_only else msvcrt.LK_NBLCK
                msvcrt.locking(stream.fileno(), mode, 1)
            else:
                import fcntl
                mode = fcntl.LOCK_SH if read_only else fcntl.LOCK_EX
                fcntl.flock(stream, mode | fcntl.LOCK_NB)
        except OSError as error:
            raise OSError(f"GIS directory is in use: {root}") from error
        yield


def _discard(path):
    _check_path(path)
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _rollback(root, backup):
    # Existing paths only need restoration if their move into backup succeeded.
    record = json.loads((backup / "files.json").read_text(encoding="utf-8"))
    if not isinstance(record, dict) or record.get("format") != "dhydro-gis-backup-1":
        raise ValueError(f"Unrecognized GIS recovery directory: {backup}")
    journal = record["files"]
    for name, existed in journal:
        _managed(root, name)
        if type(existed) is not bool:
            raise ValueError(f"Invalid GIS recovery record: {name}")
    for name, existed in reversed(journal):
        target = _managed(root, name)
        saved = _managed(backup, name)
        if saved.exists():
            _discard(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            saved.rename(target)
        elif not existed:
            _discard(target)


def recover(root):
    backup = root / ".dhydro-previous"
    _check_path(backup)
    if backup.exists():
        _rollback(root, backup)
        _retire(backup)


def _retire(backup):
    # Rename before cleanup: a crash during cleanup must never replay a partial backup.
    with TemporaryDirectory(dir=backup.parent.parent, prefix=".dhydro-done-") as work:
        backup.rename(Path(work) / "retired")


def publish(root, stage, names, previous):
    """Replace the listed products and publish the manifest last under the writer lock."""
    names = sorted((set(names) | set(previous)) - {"manifest.json"}) + ["manifest.json"]
    journal = []
    for name in names:
        target = _managed(root, name)
        if target.exists() and name not in previous:
            raise FileExistsError(f"Existing unmanaged file: {target}")
        journal.append((name, target.exists()))

    backup = root / ".dhydro-previous"
    with TemporaryDirectory(dir=root.parent, prefix=".dhydro-prepare-") as work:
        prepared = Path(work) / "backup"
        prepared.mkdir()
        record = {"format": "dhydro-gis-backup-1", "files": journal}
        (prepared / "files.json").write_text(json.dumps(record), encoding="utf-8")
        prepared.rename(backup)
    try:
        for name, existed in journal:
            target = _managed(root, name)
            saved = _managed(backup, name)
            if existed:
                saved.parent.mkdir(parents=True, exist_ok=True)
                target.rename(saved)
            new = _managed(stage, name)
            if new.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                new.rename(target)
    except BaseException:
        recover(root)
        raise
    _retire(backup)

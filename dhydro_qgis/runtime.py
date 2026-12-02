"""Run the configured CLI asynchronously with its own process environment."""

import json
import os
from pathlib import Path

from qgis.PyQt.QtCore import QProcess, QProcessEnvironment, QTimer
from qgis.PyQt.QtWidgets import QApplication
from qgis.core import QgsSettings

SETTING = "dhydro_tools/runtime"
CAPABILITIES = {"locate", "export", "validate", "rebuild", "results", "plot"}


def executable():
    configured = QgsSettings().value(SETTING, "", type=str)
    if configured:
        return Path(configured)
    pixi_home = Path(os.environ.get("PIXI_HOME") or Path.home() / ".pixi")
    return pixi_home / "bin" / "dhydro-gis.exe"


def _process_environment():
    env = QProcessEnvironment.systemEnvironment()
    for name in env.keys():
        if name.upper().startswith(("PYTHON", "QGIS_", "QT_", "GDAL_", "PROJ_", "OSGEO4W_", "CONDA_")):
            env.remove(name)
    # OSGeo4W replaces PATH at launch. Restore the normal Windows search path
    # so the editable CLI can find Git and Pixi can activate its own prefix.
    if os.name == "nt":
        import winreg

        paths = []
        for hive, key in [
            (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
            (winreg.HKEY_CURRENT_USER, "Environment"),
        ]:
            try:
                with winreg.OpenKey(hive, key) as settings:
                    value, _ = winreg.QueryValueEx(settings, "Path")
                    paths.append(os.path.expandvars(value))
            except FileNotFoundError:
                continue
        if paths:
            env.insert("PATH", os.pathsep.join(paths))
    env.insert("PYTHONDONTWRITEBYTECODE", "1")
    env.insert("PYTHONIOENCODING", "utf-8")
    env.insert("PYTHONUNBUFFERED", "1")
    return env


def start(arguments, done, *, progress=None, timeout=None):
    """Start the CLI and deliver its JSON, exit code and transport error."""
    process = QProcess(QApplication.instance())
    program = executable()
    process.setProgram(str(program))
    process.setArguments([*map(str, arguments), "--json"])
    process.setProcessEnvironment(_process_environment())
    stderr = ""
    complete = False
    timed_out = False

    def read_errors():
        nonlocal stderr
        chunk = bytes(process.readAllStandardError()).decode("utf-8", errors="replace").strip()
        if chunk:
            stderr = (stderr + "\n" + chunk)[-8192:]
            if progress:
                progress(chunk.splitlines()[-1])

    def finish(code, exit_status):
        nonlocal complete
        if complete:
            return
        complete = True
        read_errors()
        raw = bytes(process.readAllStandardOutput())
        report, error = None, None
        if timed_out:
            error = "Runtime check timed out."
        elif exit_status != QProcess.NormalExit:
            error = stderr.strip() or process.errorString()
        else:
            try:
                report = json.loads(raw)
                if not isinstance(report, dict):
                    raise ValueError("Expected a JSON object")
            except (UnicodeError, ValueError) as exc:
                error = stderr.strip() or f"Invalid runtime response: {exc}"
        try:
            done(report, code, error)
        finally:
            process.deleteLater()

    def expire():
        nonlocal timed_out
        if not complete:
            timed_out = True
            process.kill()

    process.readyReadStandardError.connect(read_errors)
    process.finished.connect(finish)
    process.errorOccurred.connect(
        lambda error: finish(-1, QProcess.CrashExit) if error == QProcess.FailedToStart else None)
    if timeout:
        timer = QTimer(process)
        timer.setSingleShot(True)
        timer.timeout.connect(expire)
        timer.start(timeout)
    process.start()
    return process

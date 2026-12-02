# Development

Run the commands from the repository root in PowerShell. Use Git and the
locked Pixi environment on 64-bit Windows. The desktop tests use QGIS 3.44 LTR.

## Set up the Python environment

```powershell
pixi install --locked
pixi run --locked test
```

Pixi installs the Python package in editable mode. Run scripts with
`pixi run --locked python`, or point your IDE to
`.pixi/envs/default/python.exe`. Prefix the CLI examples with
`pixi run --locked` to use this environment.

The global installation builds HYDROLIB-core and MeshKernel with the local
Conda recipes and resolves the remaining runtime dependencies from conda-forge.
[CLI installation](cli.md#install-the-commands) · [Conda recipes](../conda)

## Link the QGIS plugin

In QGIS, open **Settings → User Profiles → Open Active Profile Folder** to
find the profile path. Use that path in the following commands. The example
uses the `default` profile.

```powershell
$profileDir = "$env:APPDATA\QGIS\QGIS3\profiles\default"
pixi run --locked qgis-link "$profileDir"
```

Enable **D-HYDRO Tools** under **Plugins → Manage and Install Plugins…**.
The profile junction points to the plugin source in this checkout. By default
QGIS uses the global Pixi launcher for `dhydro-gis.exe`. Install that runtime
from this checkout in editable mode to pick up core Python changes on the next
CLI call. [CLI installation](cli.md#install-the-commands)

### Reload the plugin

Install **Plugin Reloader** from the QGIS Plugin Manager. Configure it to reload
**D-HYDRO Tools** (`dhydro_qgis`) and use its reload action after changing the
plugin code. You can also disable and re-enable **D-HYDRO Tools** or restart
QGIS. [Plugin Reloader](https://plugins.qgis.org/plugins/plugin_reloader/)

To remove the editable link, disable **D-HYDRO Tools** and run the unlink task
with the same profile path.

```powershell
pixi run --locked qgis-unlink "$profileDir"
```

## Run QGIS tests

The regular suite above covers the core package and CLI, including an
independence test that blocks Qt, QGIS and plugin imports. The QGIS tests use
the Python launcher from the QGIS installation. Adjust the path to your copy.

```powershell
$qgisBin = 'C:/Program Files/QGIS 3.44.15/bin'
& "$qgisBin/python-qgis-ltr.bat" -B -m unittest discover -s dhydro_qgis/tests
```

To test the toolbar, model import and SVG time series in the desktop app,
create a fresh profile and generate the small test models. Use the existing
global CLI runtime for this test.

```powershell
$testRoot = Join-Path $PWD (".pixi/qgis-smoke-" + [guid]::NewGuid())
$testProfile = Join-Path $testRoot 'profiles/Smoke'
New-Item -ItemType Directory -Path "$testProfile/QGIS" -Force | Out-Null
@('[PythonPlugins]', 'dhydro_qgis=true') |
    Set-Content -LiteralPath "$testProfile/QGIS/QGIS3.ini" -Encoding ascii
pixi run --locked qgis-link "$testProfile"
$env:DHYDRO_QGIS_SMOKE = Join-Path $testRoot 'fixtures'
$env:DHYDRO_QGIS_EXPECT_STARTUP = '1'
pixi run --locked python -B dhydro_qgis/tests/fixtures.py $env:DHYDRO_QGIS_SMOKE
& "$qgisBin/qgis-ltr.bat" --profiles-path "$testRoot" --profile Smoke --code "$PWD/dhydro_qgis/tests/gui_smoke.py"
```

Read `gui.log` in the fixture directory. A successful run ends with `PASS`.

## Update embedded map styles

Save a style from QGIS as `<layer>.qml` in the package's styles directory,
then export the model again. The exporter embeds these styles in the
GeoPackage. Edit the layer layout TOML to change group names, order or
visibility in the plugin. [QML files](../src/dhydro_tools/styles) · [Layer layout](qgis.md#configure-the-runtime-and-layer-layout)

## Build and prepare a release

Build the local Conda artifact with Pixi 0.85.0. The project's local source
dependencies are resolved by Pixi during a checkout install. The artifact
still needs its Conda runtime dependencies.

```powershell
New-Item -ItemType Directory -Path dist -Force | Out-Null
pixi build --output-dir dist
```

Pixi 0.85.0 reports that `pixi build` is deprecated. Keep this command for the
current local recipe. Pixi's single-package publish mode requires packaged
runtime dependencies. [Pixi publish reference](https://pixi.prefix.dev/latest/reference/cli/pixi/publish/)

For release preparation, check that the versions in `pyproject.toml` and
`dhydro_qgis/metadata.txt` match. Run the core and desktop tests from the
release checkout. Build from the clean commit used for the tag. A packaged
runtime records its build commit in `_build_revision.json`. Check the
installed runtime's commit with `dhydro-gis runtime --json`.
[Package version](../pyproject.toml) · [Plugin version](../dhydro_qgis/metadata.txt) · [Build provenance](../setup.py)

Package the plugin from the same commit. Set `$waterlagenLicense` to a
local copy of the license for the bundled icon. The ZIP contains a single
`dhydro_qgis/` directory with both licenses. [Waterlagen icon license](https://github.com/d2hydro/waterlagen/blob/db75674e972a6ae8a37a482641bb5a93fac0966a/LICENSE)

```powershell
$waterlagenLicense = '../waterlagen/LICENSE'
$pluginStage = Join-Path $PWD (".pixi/plugin-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $pluginStage | Out-Null
$pluginSources = Join-Path $pluginStage 'sources.zip'
git archive --format=zip --output="$pluginSources" HEAD LICENSE dhydro_qgis ':(exclude)dhydro_qgis/tests/**'
Expand-Archive -LiteralPath $pluginSources -DestinationPath $pluginStage
Copy-Item -LiteralPath "$pluginStage/LICENSE" -Destination "$pluginStage/dhydro_qgis/LICENSE"
Copy-Item -LiteralPath $waterlagenLicense -Destination "$pluginStage/dhydro_qgis/Waterlagen-LICENSE.txt"
Compress-Archive -LiteralPath "$pluginStage/dhydro_qgis" -DestinationPath dist/dhydro_qgis.zip
```

Test the ZIP with **Install from ZIP** in a temporary QGIS profile. It uses
a separately installed CLI runtime. The release design uses separate runtime
and plugin artifacts. Automated publication and runtime provisioning are
future work.
[Release design](adr/0007-use-the-command-line-runtime-from-qgis.md) · [Implementation plans](bijdragen/implementatieplannen)

# Review 0e5cae6

**PASS.** I found no relevant defects in the reviewed implementation. The feature is ready to merge against the stated criteria. This review covers the frozen worktree at `0e5cae6454a91b9bfcaa88e325245dcd3b1a7974`, compared with `main` at merge-base `0e5cae6454a91b9bfcaa88e325245dcd3b1a7974`, including the staged/unstaged changes and relevant untracked files. The pre-existing untracked `AGENTS.md` was retained as task context.

Review date: 2026-12-01. The SHA-256 values for both plan documents match `execution.md`. The frozen worktree manifest at `.pixi/artifacts/worktree-before-review.json` has SHA-256 `CA86872A7DBE5705997501A87566BBE84A85105276E146C0737CDC38342570F9`; I checked every listed untracked-file hash against the current files and they all match. No production or plan files changed during this review.

## Criteria

- **F1 — Branches: PASS.** The branch reader preserves the complete vertex sequence, IDs, endpoint references and declared model lengths ([`_network.py`](../src/dhydro_tools/_network.py), lines 82–145). The synthetic test checks a bent branch and the independent Geleenbeek comparison checked all 507 branch geometries, connected endpoint IDs, lengths and units against the source network.
- **F2 — Computational nodes: PASS.** Mesh IDs, branch references, offsets and explicit coordinates are read from the 1D mesh; missing coordinates are derived along the referenced branch ([`_network.py`](../src/dhydro_tools/_network.py), lines 147–179). Synthetic coverage checks explicit coordinates, projected and geographic interpolation, and units. The Geleenbeek comparison checked all 10,186 node coordinates, IDs, offsets and branch references against the source mesh.
- **F3 — Structures: PASS.** Typed structure attributes and original configured parameters are retained, and branch, coordinate and PLI locations are handled with contextual errors ([`_structures.py`](../src/dhydro_tools/_structures.py), lines 17–73 and 138–189). Tests exercise typed and unknown parameters, point/line locations, and invalid references. The independent source comparison checked all 1,146 structures, their typed parameters and locations.
- **F4 — Compound structures: PASS.** Ordered member IDs are retained, forward references are resolved, shared locations produce a group geometry, and differing locations leave the group in the attribute table with null geometry ([`_structures.py`](../src/dhydro_tools/_structures.py), lines 191–217). Synthetic cases cover ordered members, shared and differing locations, missing members and cycles; reference structures also passed the source comparison.
- **F5 — CRS: PASS.** Source declarations are read and conflicts rejected; a user CRS is accepted when source metadata is unknown without moving coordinates ([`_network.py`](../src/dhydro_tools/_network.py), lines 305–344). Tests cover explicit assignment and conflict rejection. The reference export uses EPSG:28992 and retains source coordinates.
- **F6 — Portable GeoPackage and styles: PASS.** The writer builds the output in a temporary sibling path, includes the required layers, and stores default QGIS styles in the GeoPackage ([`_geopackage.py`](../src/dhydro_tools/_geopackage.py), lines 14–52; [`_styles.py`](../src/dhydro_tools/_styles.py), lines 24–89). Tests check integrity, embedded style rows and the empty structures layer. Headless QGIS 3.44.15 loaded the reference layers with the expected renderers, CRS and distinct structure colors; the independent check reported no warnings. Reference artifact SHA-256: `2B5E076C67F854523E03FBA0AD6CB25F0AEBA76B43C6B412C762724DE8F1CD3B`.
- **F7 — Python, CLI and safe export: PASS.** `export_model` is the shared Python entry point ([`__init__.py`](../src/dhydro_tools/__init__.py), lines 12–29); the module CLI delegates to it ([`__main__.py`](../src/dhydro_tools/__main__.py)). Tests cover both, refusal to overwrite existing files, and cleanup after failed writes. Before/after SHA-256 checks confirmed the reference MDU, NetCDF and INI inputs were unchanged.
- **D1–D3 — Technical design, tests and documentation: PASS.** Reading, structure handling, GeoPackage output, styling and CLI are separated into small modules without a QGIS runtime dependency. The synthetic suite covers the specified edge cases. [`README.md`](../README.md) documents user-facing Python and CLI usage in English. The technical plan and its criteria remain consistent with the implementation.

## Checks

I ran the 10 project tests using the pinned interpreter and its GIS DLL paths:

```powershell
$env:PATH="$PWD\.pixi\envs\default\Library\bin;$PWD\.pixi\envs\default\Scripts;$env:PATH"; & '.pixi/envs/default/python.exe' -u -m unittest discover -s tests -v
```

All 10 tests passed. GDAL emitted non-fatal warnings that `GDAL_DATA` was not set in this direct interpreter invocation. `git diff --check` passed; Git printed only a line-ending notice for `pixi.lock`.

The prescribed `pixi run --manifest-path pixi.toml --locked test` command could not start in my isolated reviewer context because Pixi could not determine the home directory for its authentication storage. The regisseur independently ran that exact locked Pixi command successfully on the frozen worktree and reported 10 passing tests. The regisseur also ran the independent Geleenbeek source comparison and headless QGIS style check described above. I used those results as execution evidence; the reviewer-context Pixi startup issue was environmental, not a test failure.

No separate regression testcase was needed because I found no reproducible defect. No implementation or plan changes were made.

## Final worktree verification — 2026-12-01

The regisseur supplied a final manifest with SHA-256 `3B22C80DB967A68EF362EC429183B0F78540FB3C9482F96AF47AC0E9481768FA`. Its HEAD, merge-base and staged/working-tree diff fingerprints match the reviewed revision. The listed file hashes match the current worktree; the only plan hash change is `technisch.md`, now `FFAC377B5EE8D6AD0E1268A903ED166E05FC3C840B7189ED8559C6298F4216C1`. The corrected relative link resolves to `scripts/read_dhydro_model.py`. Product source, tests and GeoPackage hashes are unchanged, so the existing test evidence still applies and was not rerun. **Final verdict: PASS.**

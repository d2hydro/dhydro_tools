# Keep the export scope independent of the model root

The entrypoint selects the export scope. An MDU exports its FM component. A DIMR configuration exports the declared model and exchanges. Including simulation results is a separate export option for either scope. Looking up an enclosing DIMR configuration for an MDU only determines where to put the GIS directory.

Use `gis` in the directory of a DIMR configuration that declares the exact MDU as an FM input. Multiple matching configurations in one directory identify one model root. With no match, use the MDU directory. With matches in different directories, report the matching paths and require an explicit destination. An explicit destination always takes precedence.

Each destination holds one export. A rebuild preserves its recorded scope and entrypoint identity, including when locating a relocated model. To publish another scope, choose another destination or move the existing export first. This protects layer paths, exchanges and saved figures.

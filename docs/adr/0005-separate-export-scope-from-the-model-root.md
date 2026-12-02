# Keep the export scope independent of the model root

The entrypoint selects the scope of a new export. An MDU exports its FM component. A DIMR configuration exports the declared model and exchanges. Including simulation results is a separate option for either scope.

Use `gis` in the directory of a DIMR configuration that declares the exact MDU as an FM input. Multiple matching configurations in one directory identify one model root. With no match, use the MDU directory. If an MDU has matches in different directories, opening requires the intended DIMR configuration. Explicit export commands can specify a destination.

Opening reuses one export per model root. An MDU can open a DIMR export if the recorded configuration declares that MDU. Opening a DIMR configuration can expand an FM export when it declares the recorded MDU. The runtime checks these relationships against the current source files. A destination with a different or unknown owner is protected. An explicit rebuild follows its recorded scope and entrypoint identity, including when locating a relocated model.

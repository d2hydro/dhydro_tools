# Validate the source set and the generator revision

Validation rediscovers relevant inputs and available result sources from the entrypoint, follows indirect references and compares the resulting relationships and SHA-256 digests with the manifest. This detects a new result as well as a changed forcing file shared by several objects. Explicit validation reads the full contents, including large NetCDF files. Opening an exported map needs no source scan.

The manifest records the exporter version and full Git commit. A change to either makes the export stale. Release artifacts carry their build revision. An editable installation can export local work with the checkout revision and a dirty flag. Validation reports uncertainty for local changes and unresolved dependencies. Consumers can distinguish a proven difference from incomplete verification.

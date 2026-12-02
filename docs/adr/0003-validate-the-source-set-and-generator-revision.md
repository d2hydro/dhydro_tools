# Validate the source set and the generator revision

Validation rediscovers dependencies from the entrypoint, follows indirect references and compares their relationships and SHA-256 digests with the manifest. The default export inventories simulation outputs by path and availability. They become dependencies of the maps when result export is enabled. Both validation and rebuild follow the recorded option. A file used as model input always remains a dependency, including a NetCDF shared with another component.

On-demand figures record the checksum of the result source actually used. Result-inclusive exports bind figures to the recorded result revision. A schematisation-only export can generate a figure from a later run. A position-based selection always carries the source revision in which that position was identified.

The manifest records the exporter version and full Git commit. A change to either makes the export stale. Release artifacts carry their build revision. An editable installation can export local work with the checkout revision and a dirty flag. Validation reports uncertainty for local changes and unresolved dependencies. Consumers can distinguish a proven difference from incomplete verification.

Opening a model invokes validation of its existing export. A stale export or damaged map products with a known owner trigger an in-place rebuild. If validation can inventory the sources and only reports uncertainty, the existing export can be opened with diagnostics. A source that cannot be inventoried prevents unverified reuse.

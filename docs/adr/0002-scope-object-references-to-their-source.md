# Scope object references to their source

Keep original identifiers and describe each layer's reference fields in the manifest. Model references include the component instance and object type. Result references include their source and group or mesh location. A positional index is meaningful only within that source revision and dimension. Store individual features and attributes in GeoPackages so the manifest remains small for large meshes.

An exported result may refer to a model object when the source provides an unambiguous relationship. A reordered mesh, repeated identifier or missing key leaves that relationship unresolved. The result retains its own geometry, identity and diagnostic. This also keeps selecting a time series possible without identifying a corresponding model feature.

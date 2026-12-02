# Scope object references to their source

Keep original identifiers and describe each layer's reference fields in the manifest. Model references include the component instance and object type. Result references include their source and group or mesh location. A positional index is meaningful only within that source revision and dimension. Store individual features and attributes in GeoPackages so the manifest remains small for large meshes.

An exported result may refer to a model object when the source provides an unambiguous relationship. For 2D faces, accept a unique native ID, a unique global ID, or an exact one-to-one match of cell polygons in the same CRS. This also works for reordered grids. Contradictory identifiers or ambiguous assignments leave the relationship unresolved. The result retains its own geometry and source index for time series selection.

# pipeline/typings

Type stubs basedpyright reads in place of a package's own types. rasterio ships none, so `rasterio/` declares only the calls `src/pipeline/satellite_files.py` and its tests make, checked against rasterio 1.5.2. Values the pipeline only hands back to rasterio (a CRS, an affine transform) are `object`. When the code calls something new in rasterio, declare it here first.

jsonschema ships none either, so `jsonschema/` declares only the validator and errors `src/pipeline/contract_check.py` and its tests use, checked against jsonschema 4.26.0.

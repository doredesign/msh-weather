# Type information for the parts of jsonschema the pipeline uses. jsonschema
# ships none, so without this every value it returns is unknown to
# basedpyright. Only what src/pipeline/contract_check.py and its tests call is
# declared; extend it when they call something new. Checked against
# jsonschema 4.26.0.

from collections.abc import Iterator, Mapping

from jsonschema.exceptions import SchemaError as SchemaError
from jsonschema.exceptions import ValidationError as ValidationError

class Draft202012Validator:
    def __init__(self, schema: Mapping[str, object]) -> None: ...
    @classmethod
    def check_schema(cls, schema: Mapping[str, object]) -> None: ...
    def iter_errors(self, instance: object) -> Iterator[ValidationError]: ...

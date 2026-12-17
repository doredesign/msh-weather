# The two errors jsonschema raises or yields (see __init__.pyi).

from collections import deque

class ValidationError(Exception):
    message: str
    # The keyword that failed, such as "required" or "type".
    validator: str
    validator_value: object
    instance: object
    absolute_path: deque[str | int]
    @property
    def json_path(self) -> str: ...

class SchemaError(Exception):
    message: str

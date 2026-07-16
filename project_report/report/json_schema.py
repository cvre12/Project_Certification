from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError as JSONSchemaLibraryError


class JSONSchemaValidationError(ValueError):
    """Raised when a model response violates the supported JSON Schema subset."""


_SUPPORTED_KEYWORDS = frozenset(
    {
        "$anchor",
        "$comment",
        "$defs",
        "$id",
        "$ref",
        "$schema",
        "additionalProperties",
        "allOf",
        "anyOf",
        "const",
        "contains",
        "default",
        "dependentRequired",
        "dependentSchemas",
        "deprecated",
        "description",
        "else",
        "enum",
        "examples",
        "exclusiveMaximum",
        "exclusiveMinimum",
        "format",
        "if",
        "items",
        "maxContains",
        "maxItems",
        "maxLength",
        "maxProperties",
        "maximum",
        "minContains",
        "minItems",
        "minLength",
        "minProperties",
        "minimum",
        "multipleOf",
        "not",
        "oneOf",
        "pattern",
        "patternProperties",
        "prefixItems",
        "properties",
        "propertyNames",
        "readOnly",
        "required",
        "then",
        "title",
        "type",
        "uniqueItems",
        "writeOnly",
    }
)
_SCHEMA_MAP_KEYWORDS = (
    "$defs",
    "properties",
    "patternProperties",
    "dependentSchemas",
)
_SCHEMA_VALUE_KEYWORDS = (
    "additionalProperties",
    "propertyNames",
    "items",
    "contains",
    "not",
    "if",
    "then",
    "else",
)
_SCHEMA_ARRAY_KEYWORDS = (
    "allOf",
    "anyOf",
    "oneOf",
    "prefixItems",
)


def validate_json_schema(value: object, schema: Mapping[str, Any] | bool) -> None:
    """Validate the fail-closed project subset with Draft 2020-12 semantics."""

    _prevalidate_schema(schema, path="#", root=schema, seen=set())
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        schema_path = _json_path("#", exc.path)
        raise JSONSchemaValidationError(
            f"$ schema is invalid: {exc.message} (schema {schema_path})"
        ) from exc

    try:
        Draft202012Validator(schema).validate(value)
    except JSONSchemaLibraryError as exc:
        instance_path = _json_path("$", exc.path)
        schema_path = _json_path("#", exc.schema_path)
        raise JSONSchemaValidationError(
            f"{instance_path} {_validation_error_message(exc)} "
            f"(schema {schema_path})"
        ) from exc


def _prevalidate_schema(
    schema: Mapping[str, Any] | bool,
    *,
    path: str,
    root: Mapping[str, Any] | bool,
    seen: set[int],
) -> None:
    if isinstance(schema, bool):
        return
    if not isinstance(schema, Mapping):
        _fail(path, "schema must be an object or boolean")

    identity = id(schema)
    if identity in seen:
        return
    seen.add(identity)

    unknown = sorted(set(schema) - _SUPPORTED_KEYWORDS)
    if unknown:
        _fail(path, f"unsupported schema keyword(s): {unknown}")

    reference = schema.get("$ref")
    if reference is not None:
        if not isinstance(reference, str) or not reference.startswith("#/"):
            _fail(path, "only local JSON Pointer references are supported")
        _prevalidate_schema(
            _resolve_reference(reference, root, path),
            path=reference,
            root=root,
            seen=seen,
        )

    for keyword in _SCHEMA_MAP_KEYWORDS:
        nested_by_name = schema.get(keyword)
        if nested_by_name is None:
            continue
        if not isinstance(nested_by_name, Mapping):
            continue
        if keyword == "patternProperties":
            for pattern in nested_by_name:
                if not isinstance(pattern, str):
                    _fail(path, "patternProperties keys must be strings")
                try:
                    re.compile(pattern)
                except re.error as exc:
                    _fail(
                        f"{path}/patternProperties/{pattern}",
                        f"patternProperties regex is invalid: {exc}",
                    )
        for name, nested_schema in nested_by_name.items():
            if not isinstance(name, str):
                _fail(path, f"{keyword} keys must be strings")
            _prevalidate_schema(
                nested_schema,
                path=f"{path}/{keyword}/{name}",
                root=root,
                seen=seen,
            )

    for keyword in _SCHEMA_VALUE_KEYWORDS:
        if keyword not in schema:
            continue
        _prevalidate_schema(
            schema[keyword],
            path=f"{path}/{keyword}",
            root=root,
            seen=seen,
        )

    for keyword in _SCHEMA_ARRAY_KEYWORDS:
        alternatives = schema.get(keyword)
        if alternatives is None or not isinstance(alternatives, list):
            continue
        for index, alternative in enumerate(alternatives):
            _prevalidate_schema(
                alternative,
                path=f"{path}/{keyword}/{index}",
                root=root,
                seen=seen,
            )


def _resolve_reference(
    reference: str,
    root: Mapping[str, Any] | bool,
    schema_path: str,
) -> Mapping[str, Any] | bool:
    if not isinstance(root, Mapping):
        _fail(schema_path, "a boolean root schema cannot contain references")
    target: object = root
    for encoded_part in reference[2:].split("/"):
        part = encoded_part.replace("~1", "/").replace("~0", "~")
        if not isinstance(target, Mapping) or part not in target:
            _fail(schema_path, f"unresolvable schema reference {reference!r}")
        target = target[part]
    if not isinstance(target, (Mapping, bool)):
        _fail(schema_path, f"schema reference is not a schema: {reference!r}")
    return target


def _json_path(root: str, parts: Sequence[object]) -> str:
    path = root
    for part in parts:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            escaped = str(part).replace("~", "~0").replace("/", "~1")
            path += f"/{escaped}"
    return path


def _validation_error_message(error: JSONSchemaLibraryError) -> str:
    if (
        error.validator == "required"
        and isinstance(error.instance, Mapping)
        and isinstance(error.validator_value, list)
    ):
        missing = sorted(
            key
            for key in error.validator_value
            if isinstance(key, str) and key not in error.instance
        )
        return f"is missing required fields {missing}"
    limit_messages = {
        "maxLength": "must contain at most {limit} characters",
        "minLength": "must contain at least {limit} characters",
        "maxItems": "must contain at most {limit} items",
        "minItems": "must contain at least {limit} items",
        "maxProperties": "must contain at most {limit} properties",
        "minProperties": "must contain at least {limit} properties",
    }
    template = limit_messages.get(error.validator)
    if template is not None:
        return template.format(limit=error.validator_value)
    return error.message


def _fail(schema_path: str, message: str) -> None:
    raise JSONSchemaValidationError(f"$ {message} (schema {schema_path})")


__all__ = ["JSONSchemaValidationError", "validate_json_schema"]

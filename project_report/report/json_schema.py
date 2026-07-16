from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any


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


def validate_json_schema(value: object, schema: Mapping[str, Any] | bool) -> None:
    """Validate Draft 2020-12 keywords used by the project's response schemas."""

    _prevalidate_schema(schema, path="#", root=schema, seen=set())
    _validate(value, schema, root=schema, path="$", schema_path="#")


def _validate(
    value: object,
    schema: Mapping[str, Any] | bool,
    *,
    root: Mapping[str, Any] | bool,
    path: str,
    schema_path: str,
) -> None:
    if schema is True:
        return
    if schema is False:
        _fail(path, schema_path, "is rejected by the boolean false schema")
    if not isinstance(schema, Mapping):
        _fail(path, schema_path, "schema must be an object or boolean")
    if not isinstance(root, Mapping):
        _fail(path, schema_path, "a boolean root schema cannot contain references")
    unknown = sorted(set(schema) - _SUPPORTED_KEYWORDS)
    if unknown:
        _fail(path, schema_path, f"unsupported schema keyword(s): {unknown}")

    reference = schema.get("$ref")
    if reference is not None:
        if not isinstance(reference, str) or not reference.startswith("#/"):
            _fail(path, schema_path, "only local JSON Pointer references are supported")
        target: object = root
        for encoded_part in reference[2:].split("/"):
            part = encoded_part.replace("~1", "/").replace("~0", "~")
            if not isinstance(target, Mapping) or part not in target:
                _fail(path, schema_path, f"unresolvable schema reference {reference!r}")
            target = target[part]
        if not isinstance(target, (Mapping, bool)):
            _fail(path, schema_path, f"schema reference is not a schema: {reference!r}")
        _validate(value, target, root=root, path=path, schema_path=reference)

    _validate_schema_array_keyword(
        "allOf", value, schema, root=root, path=path, schema_path=schema_path
    )

    if "anyOf" in schema:
        alternatives = schema["anyOf"]
        if not isinstance(alternatives, list):
            _fail(path, schema_path, "anyOf must be an array")
        failures: list[str] = []
        for index, alternative in enumerate(alternatives):
            if not isinstance(alternative, (Mapping, bool)):
                _fail(path, schema_path, "anyOf entries must be schemas")
            try:
                _validate(
                    value,
                    alternative,
                    root=root,
                    path=path,
                    schema_path=f"{schema_path}/anyOf/{index}",
                )
                break
            except JSONSchemaValidationError as exc:
                failures.append(str(exc))
        else:
            _fail(path, schema_path, f"does not satisfy anyOf: {failures}")

    if "oneOf" in schema:
        alternatives = schema["oneOf"]
        if not isinstance(alternatives, list):
            _fail(path, schema_path, "oneOf must be an array")
        matches = 0
        for index, alternative in enumerate(alternatives):
            if not isinstance(alternative, (Mapping, bool)):
                _fail(path, schema_path, "oneOf entries must be schema objects or booleans")
            try:
                _validate(
                    value,
                    alternative,
                    root=root,
                    path=path,
                    schema_path=f"{schema_path}/oneOf/{index}",
                )
                matches += 1
            except JSONSchemaValidationError:
                pass
        if matches != 1:
            _fail(path, schema_path, f"must satisfy exactly one oneOf branch; matched {matches}")

    if "not" in schema:
        negated = schema["not"]
        if not isinstance(negated, (Mapping, bool)):
            _fail(path, schema_path, "not must contain a schema")
        try:
            _validate(
                value,
                negated,
                root=root,
                path=path,
                schema_path=f"{schema_path}/not",
            )
        except JSONSchemaValidationError:
            pass
        else:
            _fail(path, schema_path, "must not satisfy the negated schema")

    if "if" in schema:
        condition = schema["if"]
        if not isinstance(condition, (Mapping, bool)):
            _fail(path, schema_path, "if must contain a schema")
        try:
            _validate(
                value,
                condition,
                root=root,
                path=path,
                schema_path=f"{schema_path}/if",
            )
            branch_name = "then"
        except JSONSchemaValidationError:
            branch_name = "else"
        branch = schema.get(branch_name)
        if branch is not None:
            if not isinstance(branch, (Mapping, bool)):
                _fail(path, schema_path, f"{branch_name} must contain a schema")
            _validate(
                value,
                branch,
                root=root,
                path=path,
                schema_path=f"{schema_path}/{branch_name}",
            )

    if "const" in schema and value != schema["const"]:
        _fail(path, schema_path, f"must equal const value {schema['const']!r}")
    if "enum" in schema:
        choices = schema["enum"]
        if not isinstance(choices, list) or value not in choices:
            _fail(path, schema_path, f"must be one of {choices!r}")

    expected_type = schema.get("type")
    if expected_type is not None:
        allowed_types = [expected_type] if isinstance(expected_type, str) else expected_type
        if not isinstance(allowed_types, list) or not all(
            isinstance(item, str) for item in allowed_types
        ):
            _fail(path, schema_path, "type must be a string or array of strings")
        if not any(_matches_type(value, item) for item in allowed_types):
            _fail(path, schema_path, f"must have JSON type {allowed_types!r}")

    if isinstance(value, Mapping):
        _validate_object(value, schema, root=root, path=path, schema_path=schema_path)
    elif isinstance(value, Sequence) and not isinstance(
        value, (str, bytes, bytearray)
    ):
        _validate_array(value, schema, root=root, path=path, schema_path=schema_path)
    elif isinstance(value, str):
        _validate_string(value, schema, path=path, schema_path=schema_path)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        _validate_number(value, schema, path=path, schema_path=schema_path)


def _validate_object(
    value: Mapping[object, object],
    schema: Mapping[str, Any],
    *,
    root: Mapping[str, Any],
    path: str,
    schema_path: str,
) -> None:
    properties = schema.get("properties", {})
    if not isinstance(properties, Mapping):
        _fail(path, schema_path, "properties must be an object")
    required = schema.get("required", [])
    if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
        _fail(path, schema_path, "required must be an array of strings")
    missing = sorted(set(required) - {key for key in value if isinstance(key, str)})
    if missing:
        _fail(path, schema_path, f"is missing required fields {missing}")

    patterns = schema.get("patternProperties", {})
    if not isinstance(patterns, Mapping):
        _fail(path, schema_path, "patternProperties must be an object")
    property_names = schema.get("propertyNames")
    if property_names is not None and not isinstance(property_names, (Mapping, bool)):
        _fail(path, schema_path, "propertyNames must contain a schema")
    additional = schema.get("additionalProperties", True)
    for key, nested_value in value.items():
        if not isinstance(key, str):
            _fail(path, schema_path, "object property names must be strings")
        if property_names is not None:
            _validate(
                key,
                property_names,
                root=root,
                path=f"{path}.<property-name>",
                schema_path=f"{schema_path}/propertyNames",
            )
        applicable: list[tuple[Mapping[str, Any] | bool, str]] = []
        nested_schema = properties.get(key)
        if nested_schema is not None:
            applicable.append((nested_schema, f"{schema_path}/properties/{key}"))
        for pattern, pattern_schema in patterns.items():
            if not isinstance(pattern, str) or not isinstance(pattern_schema, (Mapping, bool)):
                _fail(path, schema_path, "patternProperties entries must be schemas")
            if re.search(pattern, key):
                applicable.append(
                    (pattern_schema, f"{schema_path}/patternProperties/{pattern}")
                )
        if not applicable:
            if additional is False:
                _fail(path, schema_path, f"has undeclared field {key!r}")
            if isinstance(additional, (Mapping, bool)):
                applicable.append((additional, f"{schema_path}/additionalProperties"))
            else:
                continue
        for applicable_schema, applicable_path in applicable:
            if not isinstance(applicable_schema, (Mapping, bool)):
                _fail(path, schema_path, f"property schema for {key!r} is invalid")
            _validate(
                nested_value,
                applicable_schema,
                root=root,
                path=f"{path}.{key}",
                schema_path=applicable_path,
            )

    dependent_required = schema.get("dependentRequired", {})
    if not isinstance(dependent_required, Mapping):
        _fail(path, schema_path, "dependentRequired must be an object")
    for key, dependencies in dependent_required.items():
        if key not in value:
            continue
        if not isinstance(dependencies, list) or not all(
            isinstance(item, str) for item in dependencies
        ):
            _fail(path, schema_path, "dependentRequired values must be string arrays")
        missing_dependencies = sorted(set(dependencies) - set(value))
        if missing_dependencies:
            _fail(path, schema_path, f"field {key!r} requires {missing_dependencies}")

    dependent_schemas = schema.get("dependentSchemas", {})
    if not isinstance(dependent_schemas, Mapping):
        _fail(path, schema_path, "dependentSchemas must be an object")
    for key, dependent_schema in dependent_schemas.items():
        if key in value:
            if not isinstance(dependent_schema, (Mapping, bool)):
                _fail(path, schema_path, "dependentSchemas entries must be schemas")
            _validate(
                value,
                dependent_schema,
                root=root,
                path=path,
                schema_path=f"{schema_path}/dependentSchemas/{key}",
            )

    _validate_size(len(value), schema, "Properties", path, schema_path)


def _validate_array(
    value: Sequence[object],
    schema: Mapping[str, Any],
    *,
    root: Mapping[str, Any],
    path: str,
    schema_path: str,
) -> None:
    _validate_size(len(value), schema, "Items", path, schema_path)
    if schema.get("uniqueItems") is True:
        encoded = [
            json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            for item in value
        ]
        if len(encoded) != len(set(encoded)):
            _fail(path, schema_path, "must contain unique items")
    prefix_items = schema.get("prefixItems", [])
    if not isinstance(prefix_items, list):
        _fail(path, schema_path, "prefixItems must be an array")
    for index, prefix_schema in enumerate(prefix_items[: len(value)]):
        if not isinstance(prefix_schema, (Mapping, bool)):
            _fail(path, schema_path, "prefixItems entries must be schemas")
        _validate(
            value[index],
            prefix_schema,
            root=root,
            path=f"{path}[{index}]",
            schema_path=f"{schema_path}/prefixItems/{index}",
        )

    item_schema = schema.get("items")
    if item_schema is not None:
        if not isinstance(item_schema, (Mapping, bool)):
            _fail(path, schema_path, "items must be a schema")
        for index, item in enumerate(value[len(prefix_items) :], start=len(prefix_items)):
            _validate(
                item,
                item_schema,
                root=root,
                path=f"{path}[{index}]",
                schema_path=f"{schema_path}/items",
            )

    contains_schema = schema.get("contains")
    if contains_schema is not None:
        if not isinstance(contains_schema, (Mapping, bool)):
            _fail(path, schema_path, "contains must be a schema")
        matches = 0
        for index, item in enumerate(value):
            try:
                _validate(
                    item,
                    contains_schema,
                    root=root,
                    path=f"{path}[{index}]",
                    schema_path=f"{schema_path}/contains",
                )
                matches += 1
            except JSONSchemaValidationError:
                pass
        minimum_contains = schema.get("minContains", 1)
        maximum_contains = schema.get("maxContains")
        if matches < minimum_contains:
            _fail(path, schema_path, f"contains matched {matches}; minimum is {minimum_contains}")
        if maximum_contains is not None and matches > maximum_contains:
            _fail(path, schema_path, f"contains matched {matches}; maximum is {maximum_contains}")


def _validate_string(
    value: str,
    schema: Mapping[str, Any],
    *,
    path: str,
    schema_path: str,
) -> None:
    minimum = schema.get("minLength")
    maximum = schema.get("maxLength")
    if isinstance(minimum, int) and len(value) < minimum:
        _fail(path, schema_path, f"must contain at least {minimum} characters")
    if isinstance(maximum, int) and len(value) > maximum:
        _fail(path, schema_path, f"must contain at most {maximum} characters")
    pattern = schema.get("pattern")
    if pattern is not None:
        if not isinstance(pattern, str):
            _fail(path, schema_path, "pattern must be a string")
        if re.search(pattern, value) is None:
            _fail(path, schema_path, f"must match pattern {pattern!r}")


def _validate_number(
    value: int | float,
    schema: Mapping[str, Any],
    *,
    path: str,
    schema_path: str,
) -> None:
    comparisons = (
        ("minimum", lambda actual, bound: actual >= bound),
        ("maximum", lambda actual, bound: actual <= bound),
        ("exclusiveMinimum", lambda actual, bound: actual > bound),
        ("exclusiveMaximum", lambda actual, bound: actual < bound),
    )
    for keyword, predicate in comparisons:
        if keyword in schema and not predicate(value, schema[keyword]):
            _fail(path, schema_path, f"violates {keyword}={schema[keyword]!r}")
    multiple = schema.get("multipleOf")
    if multiple is not None:
        if isinstance(multiple, bool) or not isinstance(multiple, (int, float)) or multiple <= 0:
            _fail(path, schema_path, "multipleOf must be a positive number")
        quotient = Decimal(str(value)) / Decimal(str(multiple))
        if quotient != quotient.to_integral_value():
            _fail(path, schema_path, f"must be a multiple of {multiple!r}")


def _validate_schema_array_keyword(
    keyword: str,
    value: object,
    schema: Mapping[str, Any],
    *,
    root: Mapping[str, Any],
    path: str,
    schema_path: str,
) -> None:
    alternatives = schema.get(keyword)
    if alternatives is None:
        return
    if not isinstance(alternatives, list):
        _fail(path, schema_path, f"{keyword} must be an array")
    for index, alternative in enumerate(alternatives):
        if not isinstance(alternative, (Mapping, bool)):
            _fail(path, schema_path, f"{keyword} entries must be schemas")
        _validate(
            value,
            alternative,
            root=root,
            path=path,
            schema_path=f"{schema_path}/{keyword}/{index}",
        )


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
        _fail("$", path, "schema must be an object or boolean")
    identity = id(schema)
    if identity in seen:
        return
    seen.add(identity)

    unknown = sorted(set(schema) - _SUPPORTED_KEYWORDS)
    if unknown:
        _fail("$", path, f"unsupported schema keyword(s): {unknown}")

    reference = schema.get("$ref")
    if reference is not None:
        if not isinstance(reference, str) or not reference.startswith("#/"):
            _fail("$", path, "only local JSON Pointer references are supported")
        target = _resolve_reference(reference, root, path)
        _prevalidate_schema(
            target,
            path=reference,
            root=root,
            seen=seen,
        )

    for keyword in ("$defs", "properties", "patternProperties", "dependentSchemas"):
        schemas = schema.get(keyword, {})
        if not isinstance(schemas, Mapping):
            _fail("$", path, f"{keyword} must be an object")
        for key, nested_schema in schemas.items():
            if not isinstance(key, str):
                _fail("$", path, f"{keyword} keys must be strings")
            _prevalidate_schema(
                nested_schema,
                path=f"{path}/{keyword}/{key}",
                root=root,
                seen=seen,
            )

    for keyword in (
        "additionalProperties",
        "propertyNames",
        "items",
        "contains",
        "not",
        "if",
        "then",
        "else",
    ):
        if keyword in schema:
            _prevalidate_schema(
                schema[keyword],
                path=f"{path}/{keyword}",
                root=root,
                seen=seen,
            )

    for keyword in ("allOf", "anyOf", "oneOf", "prefixItems"):
        alternatives = schema.get(keyword, [])
        if not isinstance(alternatives, list):
            _fail("$", path, f"{keyword} must be an array")
        for index, alternative in enumerate(alternatives):
            _prevalidate_schema(
                alternative,
                path=f"{path}/{keyword}/{index}",
                root=root,
                seen=seen,
            )

    expected_type = schema.get("type")
    if expected_type is not None:
        types = [expected_type] if isinstance(expected_type, str) else expected_type
        valid_types = {"null", "boolean", "integer", "number", "string", "array", "object"}
        if not isinstance(types, list) or not types or not all(
            isinstance(item, str) and item in valid_types for item in types
        ):
            _fail("$", path, "type must contain recognized JSON type names")

    for keyword in ("required",):
        values = schema.get(keyword, [])
        if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
            _fail("$", path, f"{keyword} must be an array of strings")
    if "enum" in schema and not isinstance(schema["enum"], list):
        _fail("$", path, "enum must be an array")
    if "uniqueItems" in schema and not isinstance(schema["uniqueItems"], bool):
        _fail("$", path, "uniqueItems must be a boolean")
    if "pattern" in schema:
        pattern = schema["pattern"]
        if not isinstance(pattern, str):
            _fail("$", path, "pattern must be a string")
        try:
            re.compile(pattern)
        except re.error as exc:
            _fail("$", path, f"pattern is invalid: {exc}")

    for keyword in (
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "minContains",
        "maxContains",
        "minProperties",
        "maxProperties",
    ):
        if keyword in schema and (
            isinstance(schema[keyword], bool)
            or not isinstance(schema[keyword], int)
            or schema[keyword] < 0
        ):
            _fail("$", path, f"{keyword} must be a non-negative integer")

    for keyword in (
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "multipleOf",
    ):
        if keyword in schema and (
            isinstance(schema[keyword], bool)
            or not isinstance(schema[keyword], (int, float))
        ):
            _fail("$", path, f"{keyword} must be a number")
    if "multipleOf" in schema and schema["multipleOf"] <= 0:
        _fail("$", path, "multipleOf must be positive")

    dependent_required = schema.get("dependentRequired", {})
    if not isinstance(dependent_required, Mapping):
        _fail("$", path, "dependentRequired must be an object")
    for key, dependencies in dependent_required.items():
        if not isinstance(key, str) or not isinstance(dependencies, list) or not all(
            isinstance(item, str) for item in dependencies
        ):
            _fail("$", path, "dependentRequired values must be string arrays")


def _resolve_reference(
    reference: str,
    root: Mapping[str, Any] | bool,
    schema_path: str,
) -> Mapping[str, Any] | bool:
    if not isinstance(root, Mapping):
        _fail("$", schema_path, "a boolean root schema cannot contain references")
    target: object = root
    for encoded_part in reference[2:].split("/"):
        part = encoded_part.replace("~1", "/").replace("~0", "~")
        if not isinstance(target, Mapping) or part not in target:
            _fail("$", schema_path, f"unresolvable schema reference {reference!r}")
        target = target[part]
    if not isinstance(target, (Mapping, bool)):
        _fail("$", schema_path, f"schema reference is not a schema: {reference!r}")
    return target


def _validate_size(
    size: int,
    schema: Mapping[str, Any],
    suffix: str,
    path: str,
    schema_path: str,
) -> None:
    minimum = schema.get(f"min{suffix}")
    maximum = schema.get(f"max{suffix}")
    if isinstance(minimum, int) and size < minimum:
        _fail(path, schema_path, f"must contain at least {minimum} {suffix.lower()}")
    if isinstance(maximum, int) and size > maximum:
        _fail(path, schema_path, f"must contain at most {maximum} {suffix.lower()}")


def _matches_type(value: object, expected: str) -> bool:
    return {
        "null": value is None,
        "boolean": isinstance(value, bool),
        "integer": isinstance(value, int) and not isinstance(value, bool),
        "number": isinstance(value, (int, float)) and not isinstance(value, bool),
        "string": isinstance(value, str),
        "array": isinstance(value, Sequence)
        and not isinstance(value, (str, bytes, bytearray)),
        "object": isinstance(value, Mapping),
    }.get(expected, False)


def _fail(path: str, schema_path: str, message: str) -> None:
    raise JSONSchemaValidationError(f"{path} {message} (schema {schema_path})")


__all__ = ["JSONSchemaValidationError", "validate_json_schema"]

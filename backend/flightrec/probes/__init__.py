"""Bounded declarative input. No resolver, regex, executable tags or YAML aliases."""

import json
import math
from collections.abc import Hashable
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError

from flightrec.domain import Suite

LIMIT = 65536


def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for k, v in items:
        if type(k) is not str or k in result:
            raise ValueError("duplicate or invalid key")
        result[k] = v
    return result


def check(x: Any, depth: int = 0) -> None:
    if depth > 18 or (type(x) is float and not math.isfinite(x)):
        raise ValueError("depth or number")
    if isinstance(x, dict):
        for k, v in x.items():
            if not isinstance(k, str):
                raise ValueError("invalid key")
            check(k, depth + 1)
            check(v, depth + 1)
    elif isinstance(x, list):
        for v in x:
            check(v, depth + 1)
    elif isinstance(x, str):
        x.encode("utf8")
    elif type(x) not in (bool, int, float, type(None)):
        raise ValueError("non-JSON value")


def strict(text: str) -> Any:
    if len(text.encode("utf8")) > LIMIT:
        raise ValueError("oversized JSON")
    try:
        value = json.loads(text, object_pairs_hook=pairs)
        check(value)
        return value
    except RecursionError:
        raise ValueError("nested JSON") from None


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(
        self, node: yaml.nodes.MappingNode, deep: bool = False
    ) -> dict[Hashable, Any]:
        return {
            k: v
            for k, v in (
                pairs(
                    [
                        (
                            self.construct_object(k, deep=True),
                            self.construct_object(v, deep=True),
                        )
                        for k, v in node.value
                    ]
                ).items()
            )
        }


def yaml_value(text: str) -> Any:
    depth = 0
    for event in yaml.parse(text, Loader=yaml.SafeLoader):
        if isinstance(event, yaml.events.NodeEvent) and (
            event.anchor or getattr(event, "tag", None)
        ):
            raise ValueError("anchors or tags forbidden")
        if isinstance(event, yaml.events.CollectionStartEvent):
            depth += 1
        if isinstance(event, yaml.events.CollectionEndEvent):
            depth -= 1
        if depth > 18:
            raise ValueError("nested YAML")
    return yaml.load(text, Loader=UniqueLoader)  # noqa: S506 - SafeLoader with duplicate rejection


def subset(node: Any, depth: int = 0) -> None:
    if (
        depth > 6
        or not isinstance(node, dict)
        or node.keys()
        - {
            "type",
            "properties",
            "required",
            "additionalProperties",
            "enum",
            "format",
            "minimum",
            "maximum",
            "maxLength",
            "minLength",
            "items",
        }
    ):
        raise ValueError("unsupported schema")
    if (
        node.get("format", "date") != "date"
        or type(node.get("additionalProperties", False)) is not bool
    ):
        raise ValueError("unsupported schema option")
    props = node.get("properties", {})
    if not isinstance(props, dict) or len(props) > 64:
        raise ValueError("properties")
    for child in props.values():
        subset(child, depth + 1)
    if "items" in node:
        subset(node["items"], depth + 1)
    enum = node.get("enum", [])
    if (
        not isinstance(enum, list)
        or len(enum) > 64
        or any(isinstance(x, (list, dict)) for x in enum)
    ):
        raise ValueError("invalid enum")


@lru_cache(maxsize=128)
def validator(definition: str) -> Draft202012Validator:
    schema = strict(definition)
    subset(schema)
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError:
        raise ValueError("invalid schema") from None
    return Draft202012Validator(schema, format_checker=FormatChecker(formats=["date"]))


def load(path: Path) -> Suite:
    with path.open("rb") as f:
        data = f.read(LIMIT + 1)
    return parse(data, yaml_input=path.suffix in (".yaml", ".yml"))


def parse(data: bytes, *, yaml_input: bool = False) -> Suite:
    if len(data) > LIMIT:
        raise ValueError("oversized suite")
    try:
        text = data.decode("utf8")
        raw = yaml_value(text) if yaml_input else strict(text)
        check(raw)
        if (
            not isinstance(raw, dict)
            or type(raw.get("schema_version")) is not int
            or raw["schema_version"] != 1
        ):
            raise ValueError("version")
        for probe in raw["probes"]:
            for c in probe["contracts"]:
                if "definition" in c:
                    c["definition"] = json.dumps(
                        c["definition"], sort_keys=True, allow_nan=False
                    )
                    validator(c["definition"])
        return Suite.model_validate_json(json.dumps(raw, allow_nan=False))
    except (ValueError, TypeError, KeyError, RecursionError, yaml.YAMLError, OverflowError):
        raise ValueError("invalid or unsupported suite") from None

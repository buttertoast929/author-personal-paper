"""Offline validation for BIC-0.1-DRAFT documents (no Echo app/DB imports).

Requires optional dev tools: pyyaml, jsonschema, openapi-spec-validator.
Usage (from echo-mechanism): python contracts/scripts/validate_contracts.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    try:
        import jsonschema
        import yaml
        from openapi_spec_validator import validate
        from referencing import Registry, Resource
        from referencing.jsonschema import DRAFT202012
    except ImportError as error:
        print("缺少契约验证工具，请先按 contracts/README.md 安装:", error)
        return 2
    schema_files = {
        p.name: json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((ROOT / "schemas").glob("*.schema.json"))
    }
    if len(schema_files) != 9 or "common.schema.json" not in schema_files:
        raise AssertionError("expected 9 JSON schemas including common")
    registry = Registry()
    for name, schema in schema_files.items():
        jsonschema.Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(
            schema["$id"],
            Resource.from_contents(schema, default_specification=DRAFT202012),
        )
        print("JSON_SCHEMA_OK", name)
    spec = yaml.safe_load(
        (ROOT / "openapi" / "echo-api-v1-draft.yaml").read_text(encoding="utf-8")
    )
    validate(spec)
    operations = [op for methods in spec["paths"].values() for op in methods.values()]
    status = {op.get("x-bic-status") for op in operations}
    if status != {"existing", "proposed"}:
        raise AssertionError("OpenAPI must distinguish existing/proposed operations")
    if spec["openapi"] != "3.1.0":
        raise AssertionError("OpenAPI 3.1 expected")
    print("OPENAPI_31_OK", len(spec["paths"]), "paths", len(operations), "operations")
    for example, schema_name in {
        "agent-task.example.json": "agent-task.schema.json",
        "agent-result.example.json": "agent-result.schema.json",
        "letter.example.json": "letter.schema.json",
    }.items():
        value = json.loads((ROOT / "examples" / example).read_text(encoding="utf-8"))
        errors = list(
            jsonschema.Draft202012Validator(
                schema_files[schema_name], registry=registry
            ).iter_errors(value)
        )
        if errors:
            raise AssertionError(f"{example}: {errors[0].message}")
        print("EXAMPLE_OK", example)
    for p in sorted((ROOT / "examples").glob("*.json")):
        json.loads(p.read_text(encoding="utf-8"))
    print("BIC_0_1_DRAFT_VALIDATION_OK")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as error:
        print("CONTRACT_VALIDATION_FAILED", error)
        sys.exit(1)

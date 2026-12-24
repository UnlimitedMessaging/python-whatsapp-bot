"""Check that the Unlimited Messaging API still offers everything this example uses.

    python scripts/check_api_contract.py [path-or-url-of-openapi.yaml]

Reads api-contract.json (the endpoints, parameters, body and response fields
this project relies on) and fails if the public openapi.yaml no longer has one
of them. CI runs it on every push and every week, so an API change that would
break the example shows up here first.

Field paths: "a.b" goes into an object, "a[]" into the items of an array,
"name=VALUE" also checks that VALUE is one of the allowed enum values.
"""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

import yaml

DEFAULT_SPEC = "https://raw.githubusercontent.com/UnlimitedMessaging/unlimited-messaging-sdk/main/openapi.yaml"
ROOT = Path(__file__).resolve().parent.parent


def load_spec(source: str) -> dict:
    if source.startswith(("http://", "https://")):
        with urllib.request.urlopen(source, timeout=30) as response:  # noqa: S310 (fixed public URL)
            return yaml.safe_load(response.read())
    return yaml.safe_load(Path(source).read_text(encoding="utf-8"))


class Spec:
    def __init__(self, spec: dict) -> None:
        self.spec = spec

    def resolve(self, node):
        """Follow $ref and merge allOf / oneOf / anyOf into one object schema."""
        while isinstance(node, dict) and "$ref" in node:
            target = self.spec
            for part in node["$ref"].lstrip("#/").split("/"):
                target = target[part]
            node = target
        if not isinstance(node, dict):
            return {}
        variants = [self.resolve(v) for key in ("allOf", "oneOf", "anyOf") for v in node.get(key, [])]
        if not variants:
            return node
        merged = {k: v for k, v in node.items() if k not in ("allOf", "oneOf", "anyOf")}
        properties = dict(merged.get("properties", {}))
        enum = list(merged.get("enum", []))
        for variant in variants:
            properties.update(variant.get("properties", {}))
            enum.extend(variant.get("enum", []))
            if "items" in variant and "items" not in merged:
                merged["items"] = variant["items"]
        if properties:
            merged["properties"] = properties
        if enum:
            merged["enum"] = enum
        return merged

    def field(self, schema, path: str) -> str | None:
        """Return an error message, or None when the field exists."""
        expected = None
        if "=" in path:
            path, expected = path.split("=", 1)
        node = self.resolve(schema)
        for part in path.split("."):
            is_array = part.endswith("[]")
            name = part[:-2] if is_array else part
            properties = node.get("properties", {})
            if name not in properties:
                return f"field '{path}' is gone (no '{name}')"
            node = self.resolve(properties[name])
            if is_array:
                node = self.resolve(node.get("items", {}))
        if expected is not None and expected not in node.get("enum", []):
            return f"'{path}' no longer accepts '{expected}' (allowed: {node.get('enum')})"
        return None


def check(spec_doc: dict, contract: dict) -> list[str]:
    spec = Spec(spec_doc)
    errors: list[str] = []

    servers = [s.get("url") for s in spec_doc.get("servers", [])]
    if contract.get("server") and contract["server"] not in servers:
        errors.append(f"server {contract['server']} is no longer listed (servers: {servers})")

    for op in contract.get("operations", []):
        label = f"{op['method'].upper()} {op['path']}"
        operation = spec_doc.get("paths", {}).get(op["path"], {}).get(op["method"])
        if operation is None:
            errors.append(f"{label}: endpoint is gone")
            continue
        if operation.get("deprecated"):
            errors.append(f"{label}: endpoint is deprecated")

        params = {p["name"]: p for p in (spec.resolve(p) for p in operation.get("parameters", []))}
        for query in op.get("query", []):
            name, _, value = query.partition("=")
            if name not in params:
                errors.append(f"{label}: query parameter '{name}' is gone")
            elif value:
                allowed = spec.resolve(params[name].get("schema", {})).get("enum", [])
                if value not in allowed:
                    errors.append(f"{label}: query '{name}' no longer accepts '{value}' (allowed: {allowed})")

        body_schema = operation.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema", {})
        for path in op.get("body", []):
            error = spec.field(body_schema, path)
            if error:
                errors.append(f"{label} request body: {error}")
            else:
                prop = spec.resolve(body_schema).get("properties", {}).get(path.split(".")[0].removesuffix("[]"))
                if prop and spec.resolve(prop).get("deprecated"):
                    errors.append(f"{label} request body: '{path}' is deprecated")

        if op.get("response"):
            responses = operation.get("responses", {})
            ok = next((responses[c] for c in sorted(responses) if str(c).startswith("2")), {})
            response_schema = ok.get("content", {}).get("application/json", {}).get("schema", {})
            for path in op["response"]:
                error = spec.field(response_schema, path)
                if error:
                    errors.append(f"{label} response: {error}")

    schemas = spec_doc.get("components", {}).get("schemas", {})
    for item in contract.get("schemas", []):
        if item["name"] not in schemas:
            errors.append(f"schema {item['name']} is gone")
            continue
        for path in item.get("fields", []):
            error = spec.field(schemas[item["name"]], path)
            if error:
                errors.append(f"{item['name']}: {error}")

    return errors


def main() -> None:
    source = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SPEC
    contract = json.loads((ROOT / "api-contract.json").read_text(encoding="utf-8"))
    errors = check(load_spec(source), contract)
    if errors:
        print(f"The API in {source} no longer matches what this example uses:")
        for error in errors:
            print(f"  - {error}")
        sys.exit(1)
    count = sum(
        len(op.get("query", [])) + len(op.get("body", [])) + len(op.get("response", []))
        for op in contract.get("operations", [])
    ) + sum(len(s.get("fields", [])) for s in contract.get("schemas", []))
    print(f"OK: {len(contract.get('operations', []))} endpoints and {count} fields still offered by {source}")


if __name__ == "__main__":
    main()

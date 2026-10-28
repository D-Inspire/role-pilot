"""Generate Dart model classes for the Flutter app from openapi.json (PRD §D.1.1).

Usage:  python packages/openapi/generate_dart.py          # write
        python packages/openapi/generate_dart.py --check  # CI: fail if the committed file drifted

Dependency-free on purpose (no Java/openapi-generator toolchain needed in CI). Every component
schema becomes an immutable class with ``fromJson``/``toJson``. The TypeScript client is generated
from the same openapi.json with openapi-typescript, so both clients share one contract.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "packages" / "openapi" / "openapi.json"
OUT = ROOT / "mobile" / "lib" / "core" / "network" / "api_models.g.dart"
KEYWORDS = {"in", "is", "class", "default", "new", "switch", "case", "enum", "this", "var", "final", "const", "type"}


def camel(name: str) -> str:
    parts = re.split(r"[_\-\s]+", name)
    out = parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])
    out = re.sub(r"[^A-Za-z0-9_]", "", out)
    return f"{out}_" if out in KEYWORDS else out


def ref_name(ref: str) -> str:
    return ref.rsplit("/", 1)[-1]


def strip_null(schema: dict) -> tuple[dict, bool]:
    for key in ("anyOf", "oneOf"):
        if key in schema:
            options = [s for s in schema[key] if s.get("type") != "null"]
            nullable = len(options) != len(schema[key])
            if len(options) == 1:
                return options[0], nullable
            return {"type": "dynamic"}, nullable
    return schema, False


def dart_type(schema: dict, classes: set[str]) -> str:
    if "$ref" in schema:
        name = ref_name(schema["$ref"])
        return name if name in classes else "Map<String, dynamic>"
    t = schema.get("type")
    if t == "string":
        return "String"
    if t == "integer":
        return "int"
    if t == "number":
        return "double"
    if t == "boolean":
        return "bool"
    if t == "array":
        return f"List<{dart_type(schema.get('items', {}), classes)}>"
    if t == "object":
        return "Map<String, dynamic>"
    return "dynamic"


def decode(expr: str, schema: dict, classes: set[str]) -> str:
    if "$ref" in schema and ref_name(schema["$ref"]) in classes:
        return f"{ref_name(schema['$ref'])}.fromJson(({expr}) as Map<String, dynamic>)"
    t = schema.get("type")
    if t == "integer":
        return f"(({expr}) as num).toInt()"
    if t == "number":
        return f"(({expr}) as num).toDouble()"
    if t == "array":
        item = schema.get("items", {})
        return f"(({expr}) as List<dynamic>).map((e) => {decode('e', item, classes)}).toList()"
    if t == "object" or "$ref" in schema:
        return f"Map<String, dynamic>.from(({expr}) as Map)"
    if t in ("string", "boolean"):
        return f"({expr}) as {dart_type(schema, classes)}"
    return expr


def encode(expr: str, schema: dict, classes: set[str], nullable: bool) -> str:
    q = "?" if nullable else ""
    if "$ref" in schema and ref_name(schema["$ref"]) in classes:
        return f"{expr}{q}.toJson()"
    if schema.get("type") == "array":
        item = schema.get("items", {})
        if "$ref" in item and ref_name(item["$ref"]) in classes:
            return f"{expr}{q}.map((e) => e.toJson()).toList()"
    return expr


def render(spec: dict) -> str:
    schemas = {k: v for k, v in spec["components"]["schemas"].items() if v.get("type") == "object"}
    classes = set(schemas)
    lines = ["// GENERATED FROM packages/openapi/openapi.json — DO NOT EDIT.",
             "// Run: python packages/openapi/generate_dart.py",
             "// ignore_for_file: type=lint", ""]
    for name in sorted(schemas):
        props = schemas[name].get("properties", {})
        required = set(schemas[name].get("required", []))
        fields = []
        for pname, pschema in props.items():
            inner, nullable = strip_null(pschema)
            nullable = nullable or pname not in required
            fields.append((pname, camel(pname), inner, nullable, dart_type(inner, classes)))
        lines.append(f"class {name} {{")
        if fields:
            args = ", ".join(f"{'required ' if not n else ''}this.{f}" for _, f, _, n, _ in fields)
            lines.append(f"  const {name}({{{args}}});")
        else:
            lines.append(f"  const {name}();")
        lines.append("")
        for _, f, _, n, t in fields:
            lines.append(f"  final {t}{'?' if n and t != 'dynamic' else ''} {f};")
        lines.append("")
        lines.append(f"  factory {name}.fromJson(Map<String, dynamic> json) => {name}(")
        for p, f, inner, n, _ in fields:
            value = decode(f"json['{p}']", inner, classes)
            lines.append(f"        {f}: json['{p}'] == null ? null : {value}," if n else f"        {f}: {value},")
        lines.append("      );")
        lines.append("")
        lines.append("  Map<String, dynamic> toJson() => {")
        for p, f, inner, n, _ in fields:
            lines.append(f"        '{p}': {encode(f, inner, classes, n)},")
        lines.append("      };")
        lines.append("}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    text = render(json.loads(SPEC.read_text(encoding="utf-8")))
    if "--check" in sys.argv:
        current = OUT.read_text(encoding="utf-8").replace("\r\n", "\n") if OUT.exists() else ""
        if current != text:
            print("Dart API models drifted from openapi.json — run packages/openapi/generate_dart.py")
            return 1
        print("Dart API models up to date")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

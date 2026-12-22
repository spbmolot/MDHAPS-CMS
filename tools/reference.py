"""Refresh the RU/EN HTTP and settings reference from the installed API."""
import argparse
import ast
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "core/api"
sys.path.insert(0, str(API))


def routes():
    # Use a fresh Settings instance in a separate CLI process. Never serialize
    # settings values, example tokens, application data or schema defaults.
    os.environ.update(
        ENVIRONMENT="development",
        DEBUG="false",
        SECRET_KEY="docs-reference-isolated-process-" + os.urandom(20).hex(),
        JWT_SECRET_KEY="docs-reference-isolated-jwt-" + os.urandom(20).hex(),
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        CLICKHOUSE_HOST="",
        PLUGIN_HOST_URL="",
        FLEET_DIR="",
    )
    from app.main import app

    spec = app.openapi()
    result = []
    seen = set()
    for path, methods in sorted(spec["paths"].items()):
        for method, op in sorted(methods.items()):
            if method not in {
                "get",
                "post",
                "patch",
                "put",
                "delete",
                "head",
                "options",
            }:
                continue
            identifier = op["operationId"]
            if identifier in seen:
                raise SystemExit(f"Duplicate operation id {identifier}")
            seen.add(identifier)
            params = [
                p["name"] + ("*" if p.get("required") else "")
                for p in op.get("parameters", [])
                if p.get("in") == "query"
            ]
            result.append((method.upper(), path, ", ".join(params) or "—"))
    return result


def settings():
    # Field names and Python annotations only. No environment access.
    code = (API / "app/config.py").read_text(encoding="utf-8")
    model = next(
        node
        for node in ast.parse(code).body
        if isinstance(node, ast.ClassDef) and node.name == "Settings"
    )
    for node in model.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            yield (
                node.target.id.upper(),
                ast.unparse(node.annotation).replace(" | ", " / "),
            )


def render(locale, ops):
    ru = locale == "ru"
    lines = [
        "# Справочник HTTP" if ru else "# HTTP reference",
        "Методы из OpenAPI. Звёздочкой отмечены обязательные параметры строки запроса."
        if ru
        else "Operations from OpenAPI. An asterisk marks required query parameters.",
        (
            "В режиме разработки откройте `/docs` для проверки тела запроса, ответов и ошибок. "
            "Правила доступа описаны в [руководстве API](api.md)."
        )
        if ru
        else (
            "In development, open `/docs` to inspect request bodies, responses and errors. "
            "See the [API guide](api.md) for access rules."
        ),
        "## Методы и параметры" if ru else "## Operations and parameters",
    ]
    rows = [
        "| Метод | Путь | Параметры |" if ru else "| Method | Path | Query |",
        "| --- | --- | --- |",
    ]
    rows.extend(f"| `{m}` | `{p}` | `{q}` |" for m, p, q in ops)
    lines.append("\n".join(rows))
    lines.append("## Переменные API" if ru else "## API environment variables")
    lines.append(
        "Примеры и назначение групп описаны в [настройках](configuration.md)."
        if ru
        else "See [configuration](configuration.md) for examples and service groups."
    )
    rows = ["| Имя | Тип |" if ru else "| Name | Type |", "| --- | --- |"]
    rows.extend(f"| `{name}` | `{kind}` |" for name, kind in settings())
    return "\n\n".join(lines + ["\n".join(rows)]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    ops = routes()
    if not ops:
        raise SystemExit("Empty OpenAPI schema")
    for locale in ("en", "ru"):
        path = ROOT / "docs" / locale / "routes.md"
        expected = render(locale, ops)
        if args.check:
            if not path.exists() or expected != path.read_text(encoding="utf-8"):
                raise SystemExit(f"Regenerate {path} with python tools/reference.py")
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(expected, encoding="utf-8", newline="\n")
    print(f"{len(ops)} HTTP operations, {len(list(settings()))} settings")


if __name__ == "__main__":
    main()

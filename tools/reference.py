"""Refresh the multilingual HTTP and settings reference from the installed API."""
import argparse
import ast
import json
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


# Localize the prose here. Tables come from a single OpenAPI snapshot.
LABELS = {
    "en": (
        "HTTP reference",
        "Operations from OpenAPI. An asterisk marks required query parameters.",
        "In development, open `/docs` to inspect request bodies, responses and errors. "
        "See the [API guide](api.md) for access rules.",
        "Operations and parameters", "Method | Path | Query",
        "API environment variables",
        "See [configuration](configuration.md) for examples and service groups.",
        "Name | Type",
    ),
    "ru": (
        "Справочник HTTP",
        "Методы из OpenAPI. Звёздочкой отмечены обязательные параметры строки запроса.",
        "В режиме разработки откройте `/docs` для проверки тела запроса, ответов и ошибок. "
        "Правила доступа описаны в [руководстве API](api.md).",
        "Методы и параметры", "Метод | Путь | Параметры",
        "Переменные API",
        "Примеры и назначение групп описаны в [настройках](configuration.md).",
        "Имя | Тип",
    ),
    "ar": (
        "مرجع HTTP",
        "العمليات الواردة في OpenAPI. تشير النجمة إلى معلمات الاستعلام الإلزامية.",
        "في بيئة التطوير، افتح `/docs` لفحص محتوى الطلبات والردود والأخطاء. "
        "راجع [دليل API](api.md) لمعرفة قواعد الوصول.",
        "العمليات والمعلمات", "الطريقة | المسار | معلمات الاستعلام",
        "متغيرات بيئة API",
        "راجع [الإعدادات](configuration.md) للاطلاع على الأمثلة ومجموعات الخدمات.",
        "الاسم | النوع",
    ),
    "de": (
        "HTTP-Referenz",
        "Operationen aus OpenAPI. Ein Sternchen kennzeichnet erforderliche Abfrageparameter.",
        "Öffnen Sie in der Entwicklungsumgebung `/docs`, um Anfrageinhalte, Antworten "
        "und Fehler zu prüfen. Die Zugriffsregeln stehen im [API-Leitfaden](api.md).",
        "Operationen und Parameter", "Methode | Pfad | Abfrageparameter",
        "Umgebungsvariablen der API",
        "Beispiele und Dienstgruppen finden Sie unter [Konfiguration](configuration.md).",
        "Name | Typ",
    ),
    "es": (
        "Referencia HTTP",
        "Operaciones de OpenAPI. Un asterisco indica los parámetros de consulta obligatorios.",
        "En desarrollo, abre `/docs` para revisar el cuerpo de las solicitudes, las respuestas "
        "y los errores. Consulta las reglas de acceso en la [guía de la API](api.md).",
        "Operaciones y parámetros", "Método | Ruta | Parámetros de consulta",
        "Variables de entorno de la API",
        "Consulta los ejemplos y grupos de servicios en [Configuración](configuration.md).",
        "Nombre | Tipo",
    ),
    "fr": (
        "Référence HTTP",
        "Opérations issues d’OpenAPI. Un astérisque indique les paramètres de requête obligatoires.",
        "En développement, ouvrez `/docs` pour examiner le corps des requêtes, les réponses "
        "et les erreurs. Consultez le [guide de l’API](api.md) pour les règles d’accès.",
        "Opérations et paramètres", "Méthode | Chemin | Paramètres de requête",
        "Variables d’environnement de l’API",
        "La [configuration](configuration.md) présente des exemples et les groupes de services.",
        "Nom | Type",
    ),
    "hi": (
        "HTTP संदर्भ",
        "OpenAPI की कार्रवाइयाँ। तारांकन चिह्न अनिवार्य क्वेरी पैरामीटर दिखाता है।",
        "विकास के दौरान अनुरोध की सामग्री, जवाब और त्रुटियाँ जाँचने के लिए `/docs` खोलें। "
        "पहुँच के नियम [API मार्गदर्शिका](api.md) में देखें।",
        "कार्रवाइयाँ और पैरामीटर", "विधि | पथ | क्वेरी पैरामीटर",
        "API के एनवायरनमेंट वेरिएबल",
        "उदाहरण और सेवा समूह [कॉन्फ़िगरेशन](configuration.md) में देखें।",
        "नाम | प्रकार",
    ),
    "ja": (
        "HTTP リファレンス",
        "OpenAPI に定義された操作の一覧です。アスタリスクは必須のクエリパラメーターを示します。",
        "開発環境では `/docs` を開くと、リクエスト本文、レスポンス、エラーを確認できます。"
        "アクセス規則は [API ガイド](api.md) を参照してください。",
        "操作とパラメーター", "メソッド | パス | クエリパラメーター",
        "API の環境変数",
        "例とサービスの分類は[設定](configuration.md)を参照してください。",
        "名前 | 型",
    ),
    "pt": (
        "Referência HTTP",
        "Operações do OpenAPI. Um asterisco indica os parâmetros de consulta obrigatórios.",
        "No ambiente de desenvolvimento, abra `/docs` para conferir o corpo das solicitações, "
        "as respostas e os erros. Consulte as regras de acesso no [guia da API](api.md).",
        "Operações e parâmetros", "Método | Caminho | Parâmetros de consulta",
        "Variáveis de ambiente da API",
        "Veja exemplos e grupos de serviços em [Configuração](configuration.md).",
        "Nome | Tipo",
    ),
    "zh": (
        "HTTP 参考",
        "以下操作来自 OpenAPI。星号表示必填的查询参数。",
        "在开发环境中打开 `/docs`，查看请求体、响应和错误。访问规则见 [API 指南](api.md)。",
        "操作和参数", "方法 | 路径 | 查询参数",
        "API 环境变量",
        "示例和服务分组见[配置](configuration.md)。",
        "名称 | 类型",
    ),
}


def render(locale, ops):
    title, legend, help_text, methods, headers, env, config, fields = LABELS[locale]
    lines = [f"# {title}", legend, help_text, f"## {methods}"]
    rows = [f"| {headers} |", "| --- | --- | --- |"]
    rows.extend(f"| `{m}` | `{p}` | `{q}` |" for m, p, q in ops)
    lines.extend(["\n".join(rows), f"## {env}", config])
    rows = [f"| {fields} |", "| --- | --- |"]
    rows.extend(f"| `{name}` | `{kind}` |" for name, kind in settings())
    return "\n\n".join(lines + ["\n".join(rows)]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    ops = routes()
    if not ops:
        raise SystemExit("Empty OpenAPI schema")
    spec = json.loads((ROOT / "docs/manual.json").read_text(encoding="utf-8"))
    missing = set(spec["published"]) - LABELS.keys()
    if missing:
        raise SystemExit(f"Missing reference translations for {sorted(missing)}")
    for locale in spec["published"]:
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

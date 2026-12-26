"""Read-only checks for the current translation draft."""

import re
import unicodedata
from collections import Counter

TOKEN = re.compile(
    r"\{\{[^\W\d][\w.-]*\}\}|\{[^\W\d][\w.-]*\}|(?:(?<!\d)[-−])?\d+(?:[.,٫]\d+)?"
)


def tokens(text):
    for token in TOKEN.findall(text):
        if token.startswith("{"):
            yield token
        else:
            number = token.replace(",", ".").replace("٫", ".").replace("−", "-")
            yield "".join(str(unicodedata.decimal(c, c)) for c in number)


def check(request, ctx):
    body = request.get("body")
    if not isinstance(body, dict):
        return {"status": 400, "body": {"detail": "Expected field maps"}}
    source, draft = body.get("source"), body.get("draft")
    for fields in (source, draft):
        if not isinstance(fields, dict) or not all(isinstance(v, str) for v in fields.values()):
            return {"status": 400, "body": {"detail": "Expected text fields"}}
        if len(fields) > 1000 or sum(map(len, fields.values())) > 200_000:
            return {"status": 413, "body": {"detail": "Too many fields or characters"}}

    missing = {}
    for path, text in source.items():
        lost = Counter(tokens(text)) - Counter(tokens(draft.get(path, "")))
        if lost:
            missing[path] = list(lost.elements())
    return {"body": {"missing": missing}}


routes = [{"method": "POST", "path": "/check", "auth": "editor", "handler": check}]

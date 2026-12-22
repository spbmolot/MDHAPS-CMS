"""A Python MDHAPS plugin. Requires only the standard library."""

from html.parser import HTMLParser
from math import ceil


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def estimate(body, ctx):
    text = Text()
    text.feed(body)
    text.close()
    count = len(" ".join(text.parts).split())
    return {"words": count, "minutes": ceil(count / max(1, ctx.settings["wordsPerMinute"]))}


def before_save(draft, ctx):
    if draft["contentType"] != "post":
        return
    result = estimate(draft["fields"].get("body") or "", ctx)
    limit = ctx.settings["maxWords"]
    if limit and result["words"] > limit:
        ctx.reject(f"This post exceeds the limit of {limit} words.")
    return {"meta": {**(draft.get("meta") or {}), "reading_minutes": result["minutes"]}}


async def preview(request, ctx):
    body = request.get("body")
    if not isinstance(body, dict) or not isinstance(body.get("text"), str):
        return {"status": 400, "body": {"detail": "Provide text"}}
    return {"body": estimate(body["text"], ctx)}


hooks = {"content.beforeSave": before_save}
routes = [{"method": "POST", "path": "/estimate", "auth": "editor", "handler": preview}]

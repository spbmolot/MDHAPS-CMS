"""Export the editor's HTML subset without fetching linked resources."""

import re
from html.parser import HTMLParser
from textwrap import indent
from urllib.parse import quote


MARKS = {"strong": "**", "b": "**", "em": "*", "i": "*", "s": "~~"}
HEADINGS = {f"h{level}": "#" * level for level in range(1, 7)}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}


def escape(text):
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"([\\`*_\[\]<>#~])", r"\\\1", text)
    text = re.sub(r"^( *\d{1,9})([.)])(?= |$)", r"\1\\\2", text)
    return re.sub(r"^( *)([-+])(?= |$|--+ *$)", r"\1\\\2", text)


def destination(value):
    url = (value or "").strip()
    if not url or (re.match(r"^[^/?#]*:", url) and
                   not re.match(r"^(https?|mailto|tel):", url, re.I)):
        return ""
    return quote(url, safe="/:?#@!$&'*+,;=%-._~")


class Markdown(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = [("root", {}, [])]

    def handle_data(self, data):
        tag, _, parts = self.stack[-1]
        if tag in {"ul", "ol", "root"} and not data.strip():
            return
        parts.append(data if tag in {"pre", "code"} else escape(data))

    def handle_starttag(self, tag, attrs):
        if len(self.stack) > 64:
            raise ValueError("Too deeply nested")
        attributes = dict(attrs)
        parts = self.stack[-1][2]
        if tag == "br":
            parts.append("  \n")
        elif tag == "hr":
            parts.append("\n\n---\n\n")
        elif tag == "img":
            alt = escape(attributes.get("alt") or "")
            src = destination(attributes.get("src"))
            image = f"![{alt}]({src})" if src else alt
            if image and self.stack[-1][0] in {"root", "blockquote", "li", "div", "section"}:
                image += "\n\n"
            parts.append(image)
        elif tag not in VOID:
            self.stack.append((tag, attributes, []))

    def handle_endtag(self, tag):
        if len(self.stack) == 1 or self.stack[-1][0] != tag:
            return
        _, attrs, parts = self.stack.pop()
        parent, _, output = self.stack[-1]
        text = "".join(parts)
        content = text.strip()
        if tag in {"script", "style", "noscript", "template"}:
            return
        if tag in HEADINGS:
            text = f"{HEADINGS[tag]} {content}\n\n" if content else ""
        elif tag in {"p", "div", "section"}:
            text = content + "\n\n"
        elif tag in MARKS and content:
            text = MARKS[tag] + text + MARKS[tag]
        elif tag == "a":
            url = destination(attrs.get("href"))
            if url:
                text = f"[{text or escape(url)}]({url})"
        elif tag == "blockquote":
            text = indent(content, "> ", lambda _: True) + "\n\n"
        elif tag in {"ul", "ol"}:
            start = attrs.get("start") or "1"
            number = int(start) if re.fullmatch(r"[0-9]{1,9}", start) else 1
            lines = []
            for item in parts:
                marker = "- " if tag == "ul" else f"{number}. "
                lines.append(marker + indent(item.strip(), " " * len(marker)).lstrip())
                number += 1
            if parent == "li" and output:
                # Only a list starting at 1 can interrupt a Markdown paragraph.
                separator = "\n\n" if tag == "ol" else "\n"
                output[-1] = output[-1].rstrip() + separator
            text = "\n".join(lines) + "\n\n"
        elif tag == "li":
            text = content
        elif tag == "pre" or (tag == "code" and parent != "pre"):
            size = max((len(run) for run in re.findall(r"`+", text)), default=0) + 1
            if tag == "pre":
                fence = "`" * max(size, 3)
                text = f"{fence}\n{text}\n{fence}\n\n"
            else:
                fence = "`" * size
                text = f"{fence} {text} {fence}"
        output.append(text)

    def render(self, html):
        self.feed(html)
        self.close()
        while len(self.stack) > 1:
            self.handle_endtag(self.stack[-1][0])
        return "".join(self.stack[0][2]).strip()


def export(request, ctx):
    payload = request.get("body")
    if not isinstance(payload, dict):
        return {"status": 400, "body": {"detail": "Expected an article"}}
    title, body = payload.get("title", ""), payload.get("body")
    if not isinstance(title, str) or not isinstance(body, str) or len(title) + len(body) > 500_000:
        return {"status": 400, "body": {"detail": "Expected up to 500000 characters of text"}}
    try:
        article = Markdown().render(body)
    except ValueError:
        return {"status": 400, "body": {"detail": "Invalid article HTML"}}
    if not article:
        return {"status": 400, "body": {"detail": "Article body is empty"}}
    heading = f"# {escape(title.strip())}\n\n" if title.strip() else ""
    return {"body": {"markdown": heading + article + "\n"}}


routes = [{"method": "POST", "path": "/export", "auth": "editor", "handler": export}]

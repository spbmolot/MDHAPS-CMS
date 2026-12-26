"""Preview punctuation in prose without serializing the editor's HTML."""

import re
from html.parser import HTMLParser


PROTECTED = {"a", "code", "pre", "kbd", "samp", "script", "style", "textarea"}
BLOCKS = {"p", "div", "br", "li", "blockquote", "pre", "td", "th", "hr", "section",
          "h1", "h2", "h3", "h4", "h5", "h6"}
MARKDOWN = re.compile(
    r"(?m)^ {0,3}(```++|~~~++)[^\n]*\n(?s:.*?)(?:^ {0,3}\1[ \t]*\r?$|\Z)"
    r"|^[ \t]*(?:>[ \t]*)*(?:-(?:[ \t]*-){2,}[ \t]*\r?$|-(?=[ \t]))"
    r"|(?<!`)(`++)(?!`)(?s:.*?)(?<!`)\2(?!`)"
    r"|^ {0,3}\[[^\]\n]+\]:[^\n]*"
    r"|\[(?:[^\[\]]++|\[[^\[\]]*+\])*+\](?:\((?:[^()]++|\([^()]*+\))*+\)|\[[^\]]*+\])"
    r"|(?:https?://|www\.)[^\s<>\"«»]+",
    re.IGNORECASE,
)
QUOTES = re.compile(r'(?<![\w\\])"([^\s"](?:[^"\r\n]*?[^\s"\\])?)"(?!\w)')
DASH = re.compile(r"(?<=[ \t\u00a0])--?(?=[ \t\u00a0])")


def mask(text):
    return re.sub(r"[^\n]", "\ufffc", text)


class Prose(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.lines = [0] + [m.end() for m in re.finditer("\n", source)]
        self.skip = []
        self.in_paragraph = False
        # Keep HTML and entities opaque but preserve offsets across inline formatting.
        self.visible = list(mask(source))

    def source_index(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.in_paragraph = True
        if tag in BLOCKS:
            self.visible[self.source_index()] = "\n"
        if tag in PROTECTED:
            self.skip.append(tag)

    def handle_endtag(self, tag):
        if tag == "p":
            self.in_paragraph = False
        if tag in BLOCKS:
            self.visible[self.source_index()] = "\n"
        if self.skip and self.skip[-1] == tag:
            self.skip.pop()

    def handle_data(self, data):
        if self.skip:
            return
        start = self.source_index()
        self.visible[start:start + len(data)] = data


def preview(request, ctx):
    body = request.get("body")
    text = body.get("text") if isinstance(body, dict) else None
    if not isinstance(text, str) or len(text) > 100_000 or not text.strip():
        return {"status": 400, "body": {"detail": "Expected 1–100000 characters of text"}}

    parser = Prose(text)
    # Parse even indented tags: a <pre> may protect subsequent unindented lines.
    start = 0
    for line in text.splitlines(keepends=True):
        indented = not parser.in_paragraph and line.startswith(("    ", "\t"))
        parser.feed(line)
        if indented:
            parser.visible[start:start + len(line)] = mask(line)
        start += len(line)
    parser.close()
    prose = MARKDOWN.sub(lambda m: mask(m.group()), "".join(parser.visible))
    result = list(text)
    for match in QUOTES.finditer(prose):
        result[match.start()] = "«"
        result[match.end() - 1] = "»"
    for match in DASH.finditer(prose):
        result[match.start()] = "—"
        if match.group() == "--":
            result[match.start() + 1] = ""
    return {"body": {"text": "".join(result)}}


routes = [{"method": "POST", "path": "/preview", "auth": "editor", "handler": preview}]

"""Preview punctuation in prose without serializing the editor's HTML."""

import re
from html.parser import HTMLParser


PROTECTED = {"a", "code", "pre", "kbd", "samp", "script", "style", "textarea"}
MARKDOWN = re.compile(
    r"(?m)^ {0,3}(```++|~~~++)[^\n]*\n(?s:.*?)(?:^ {0,3}\1[ \t]*\r?$|\Z)"
    r"|^(?:    |\t)(?![ \t]*<)[^\n]*"
    r"|^[ \t]*(?:>[ \t]*)*(?:-(?:[ \t]*-){2,}[ \t]*\r?$|-(?=[ \t]))"
    r"|(?<!`)(`++)(?!`)(?s:.*?)(?<!`)\2(?!`)"
    r"|^ {0,3}\[[^\]\n]+\]:[^\n]*"
    r"|\[(?:[^\[\]]++|\[[^\[\]]*+\])*+\](?:\((?:[^()]++|\([^()]*+\))*+\)|\[[^\]]*+\])"
    r"|(?:https?://|www\.)[^\s<>\"«»]+",
    re.IGNORECASE,
)
QUOTES = re.compile(r'(?<![\w\\])"([^\s"](?:[^"\r\n]*?[^\s"\\])?)"(?!\w)')
DASH = re.compile(r"(?<=[ \t\u00a0])--?(?=[ \t\u00a0])")


class Prose(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.lines = [0] + [m.end() for m in re.finditer("\n", source)]
        self.skip = []
        self.result = list(source)

    def handle_starttag(self, tag, attrs):
        if tag in PROTECTED:
            self.skip.append(tag)

    def handle_endtag(self, tag):
        if self.skip and self.skip[-1] == tag:
            self.skip.pop()

    def handle_data(self, data):
        if self.skip:
            return
        line, column = self.getpos()
        start = self.lines[line - 1] + column
        for match in QUOTES.finditer(data):
            self.result[start + match.start()] = "«"
            self.result[start + match.end() - 1] = "»"
        for match in DASH.finditer(data):
            self.result[start + match.start()] = "—"
            if match.group() == "--":
                self.result[start + match.start() + 1] = ""


def preview(request, ctx):
    body = request.get("body")
    text = body.get("text") if isinstance(body, dict) else None
    if not isinstance(text, str) or len(text) > 100_000 or not text.strip():
        return {"status": 400, "body": {"detail": "Expected 1–100000 characters of text"}}

    # Hide Markdown from HTMLParser but retain exact offsets, even across lines.
    masked = MARKDOWN.sub(lambda m: re.sub(r"[^\n]", "\ufffc", m.group()), text)
    parser = Prose(text)
    parser.feed(masked)
    parser.close()
    return {"body": {"text": "".join(parser.result)}}


routes = [{"method": "POST", "path": "/preview", "auth": "editor", "handler": preview}]

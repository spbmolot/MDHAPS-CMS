"""Local HTML exports share one static picker. Only fixed code is trusted by CSP."""

import base64
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def accent_script() -> str:
    # read_text normalizes CRLF to the same LF text the HTML parser will hash.
    script = (HERE.parents[3] / "packages/appearance/accent.js").read_text("utf-8")
    if "</script" in script.lower():
        raise ValueError("The appearance script must be safe to embed inline")
    return script


def script_policy(*scripts: str) -> str:
    return " ".join(
        "'sha256-" + base64.b64encode(hashlib.sha256(source.encode()).digest()).decode() + "'"
        for source in scripts
    )


def trial_template() -> str:
    template = (HERE / "trial.html").read_text("utf-8")
    # Compute both hashes before inserting any data from the corpus.
    ui = template.split("<script>", 1)[1].split("</script>", 1)[0]
    picker = accent_script()
    return template.replace("PILOT_HASHES", script_policy(ui, picker)).replace(
        "<!-- ACCENT_PICKER -->", f"<script>{picker}</script>"
    )

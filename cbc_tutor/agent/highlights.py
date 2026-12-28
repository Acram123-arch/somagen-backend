import hashlib
import json
import os
import re
import subprocess
import tempfile

import pypandoc
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import RGBColor

# code -> (label shown in brackets, fill hex, font hex)
# To support a new subject, add its codes here. Code names must be unique.
HIGHLIGHTS: dict[str, tuple[str, str, str]] = {
    "intro": ("INTRO",  "F3E8FF", "581C87"),
    "ck":    ("CK",     "DBEAFE", "1E3A8A"),
    "cu":    ("CU",     "DCFCE7", "14532D"),
    "ap":    ("AP",     "FEF3C7", "78350F"),
    "negck": ("NEG-CK", "FEE2E2", "7F1D1D"),
    "score": ("SCORE",  "CFFAFE", "164E63"),
}

# :::code text on one line :::
TOKEN = re.compile(r":::([a-z][a-z0-9_-]*)[ \t]+(.+?)[ \t]*:::")


def has_highlights(md: str) -> bool:
    """True only if the text contains at least one REGISTERED code."""
    return any(m.group(1) in HIGHLIGHTS for m in TOKEN.finditer(md))


def _style_name(code: str) -> str:
    return f"HL {code}"


def get_reference_doc() -> str:
    """Build (once) a pandoc reference.docx with a shaded character style per code.
    The hash in the filename rebuilds it automatically when HIGHLIGHTS changes."""
    h = hashlib.md5(json.dumps(HIGHLIGHTS, sort_keys=True).encode()).hexdigest()[:8]
    path = os.path.join(tempfile.gettempdir(), f"highlight_ref_{h}.docx")
    if os.path.exists(path):
        return path

    base = subprocess.run(
        [pypandoc.get_pandoc_path(), "--print-default-data-file", "reference.docx"],
        capture_output=True,
        check=True,
    ).stdout
    with open(path, "wb") as f:
        f.write(base)

    doc = Document(path)
    for code, (_, fill, color) in HIGHLIGHTS.items():
        style = doc.styles.add_style(_style_name(code), WD_STYLE_TYPE.CHARACTER)
        style.font.color.rgb = RGBColor.from_string(color)
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill)
        style.element.get_or_add_rPr().append(shd)
    doc.save(path)
    return path


def tokens_to_spans(md: str) -> str:
    """Convert :::code text ::: into pandoc bracketed spans with a custom style."""

    def repl(m: re.Match) -> str:
        code, body = m.group(1), m.group(2)
        if code not in HIGHLIGHTS:
            return m.group(0)  # unregistered: leave exactly as written
        label = HIGHLIGHTS[code][0]
        prefix = f"**\\[{label}\\]** " if label else ""
        return f'[{prefix}{body}]{{custom-style="{_style_name(code)}"}}'

    return TOKEN.sub(repl, md)


def markdown_to_docx_bytes(markdown_text: str) -> bytes:
    """Plain text -> original gfm path. Highlighted text -> pandoc-markdown path."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
        path = tmp.name
    try:
        if has_highlights(markdown_text):
            pypandoc.convert_text(
                source=tokens_to_spans(markdown_text),
                to="docx",
                format="markdown+tex_math_dollars",
                outputfile=path,
                extra_args=[f"--reference-doc={get_reference_doc()}"],
            )
        else:
            pypandoc.convert_text(
                source=markdown_text,
                to="docx",
                format="gfm+tex_math_dollars",
                outputfile=path,
            )
        with open(path, "rb") as f:
            return f.read()
    finally:
        if os.path.exists(path):
            os.remove(path)
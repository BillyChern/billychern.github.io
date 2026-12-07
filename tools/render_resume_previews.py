#!/usr/bin/env python3
"""Render the resume PDFs into page images and rewrite the viewer block in resume.html.

Usage (from the repository root):
    python3 tools/render_resume_previews.py

Inputs : data/Shi_Chen_Resume.pdf (two-page), data/Shi_Chen_Resume_1page.pdf (one-page)
Outputs: images/resume/<version>-p<N>-<width>.webp and the block between the
         BEGIN/END markers in resume.html (page images, link hotspots, file metadata).
Re-run it whenever either PDF changes so the page never drifts from the files.
"""
from __future__ import annotations

import html
import hashlib
import io
import os
import re
from pathlib import Path

import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "images" / "resume"
PAGE = ROOT / "resume.html"
WIDTHS = (1000, 1700)          # 1x and 2x for an ~820 px wide sheet
VERSIONS = [
    {"id": "one-page", "label": "One page", "pdf": "data/Shi_Chen_Resume_1page.pdf",
     "download": "Shi_Chen_Resume_1page.pdf"},
    {"id": "two-page", "label": "Two page", "pdf": "data/Shi_Chen_Resume.pdf",
     "download": "Shi_Chen_Resume.pdf"},
]
BEGIN, END = "<!-- BEGIN generated: resume viewer -->", "<!-- END generated: resume viewer -->"
DL_BEGIN, DL_END = "<!-- BEGIN generated: downloads -->", "<!-- END generated: downloads -->"
DOWNLOADS = [  # (label, pdf, saved file name)
    ("Resume, one page", "data/Shi_Chen_Resume_1page.pdf", "Shi_Chen_Resume_1page.pdf"),
    ("Resume, two page", "data/Shi_Chen_Resume.pdf", "Shi_Chen_Resume.pdf"),
    ("Curriculum vitae", "data/Shi_Chen_CV.pdf", "Shi_Chen_CV.pdf"),
]
FILE_ICON = ('<svg class="file" viewBox="0 0 30 36" aria-hidden="true"><path d="M3 1h16l8 8v24a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V3a2 2 0 0 1 2-2z" '
             'fill="#f6f7f9" stroke="#c9ced6"/><path d="M19 1v8h8" fill="none" stroke="#c9ced6"/>'
             '<rect x="1" y="20" width="20" height="10" rx="2" fill="#d6453d"/>'
             '<text x="11" y="27.6" font-size="7" font-family="Lato, Verdana, sans-serif" font-weight="700" fill="#fff" text-anchor="middle">PDF</text></svg>')
ARROW = '<svg class="arrow" viewBox="0 0 18 18" aria-hidden="true"><path d="M9 2.5v10M4.5 8.5 9 13l4.5-4.5M3 15.5h12"/></svg>'


def downloads_block() -> str:
    cards = []
    for label, pdf, name in DOWNLOADS:
        n = len(pymupdf.open(ROOT / pdf))
        kb = round(os.path.getsize(ROOT / pdf) / 1024)
        cards.append(f'  <a class="dl" href="{pdf}" download="{name}">{FILE_ICON}'
                     f'<span><span class="name">{label}</span><span class="sub">{n} {"page" if n == 1 else "pages"}, PDF, {kb} KB</span></span>{ARROW}</a>')
    return DL_BEGIN + '\n<div class="dl-grid">\n' + "\n".join(cards) + "\n</div>\n" + DL_END


def render(version: dict) -> str:
    doc = pymupdf.open(ROOT / version["pdf"])
    n = len(doc)
    size_kb = round(os.path.getsize(ROOT / version["pdf"]) / 1024)
    revision = hashlib.sha256((ROOT / version["pdf"]).read_bytes()).hexdigest()[:12]
    sheets = []
    for i, page in enumerate(doc, start=1):
        w_pt, h_pt = page.rect.width, page.rect.height
        srcs = []
        for w in WIDTHS:
            pix = page.get_pixmap(matrix=pymupdf.Matrix(w / w_pt, w / w_pt), alpha=False)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            name = f"{version['id']}-p{i}-{w}.webp"
            img.save(OUT_DIR / name, "WEBP", quality=92, method=6)
            srcs.append((f"images/resume/{name}?v={revision}", w))
        links = []
        for link in page.get_links():
            uri = link.get("uri")
            if not uri:
                continue
            r = link["from"]
            style = (f"left:{r.x0 / w_pt * 100:.3f}%;top:{r.y0 / h_pt * 100:.3f}%;"
                     f"width:{r.width / w_pt * 100:.3f}%;height:{r.height / h_pt * 100:.3f}%")
            ext = "" if uri.startswith("mailto:") else ' target="_blank" rel="noopener"'
            label = ("GitHub" if uri == "https://github.com/BillyChern" else
                     "LinkedIn" if uri.rstrip("/") == "https://www.linkedin.com/in/shibillychen" else
                     uri.replace("mailto:", "Email "))
            links.append(f'<a class="hotspot" href="{html.escape(uri)}"{ext} style="{style}" '
                         f'aria-label="{html.escape(label)}"></a>')
        srcset = ", ".join(f"{s} {w}w" for s, w in srcs)
        loading = "eager" if i == 1 else "lazy"
        sheets.append(
            f'<figure class="sheet" style="aspect-ratio:{w_pt:.0f}/{h_pt:.0f}">\n'
            f'  <img src="{srcs[0][0]}" srcset="{srcset}" sizes="(max-width: 880px) 96vw, 820px" '
            f'width="{WIDTHS[0]}" height="{round(WIDTHS[0] * h_pt / w_pt)}" loading="{loading}" decoding="async" '
            f'alt="{version["label"]} resume of Shi Chen, page {i} of {n}">\n'
            + "".join(f"  {a}\n" for a in links) +
            f'  <figcaption>Page {i} of {n}</figcaption>\n</figure>')
    return (f'<section class="version" id="panel-{version["id"]}" role="tabpanel" aria-labelledby="tab-{version["id"]}" '
            f'data-pdf="{version["pdf"]}" data-download="{version["download"]}" data-pages="{n}" data-kb="{size_kb}">\n'
            f'<h2 class="version-title">{version["label"]} resume</h2>\n' + "\n".join(sheets) + "\n</section>")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("*.webp"):
        old.unlink()
    block = BEGIN + "\n" + "\n".join(render(v) for v in VERSIONS) + "\n" + END
    text = PAGE.read_text(encoding="utf-8")
    new, count = re.subn(re.escape(BEGIN) + r".*?" + re.escape(END), lambda _m: block, text, flags=re.S)
    new, count2 = re.subn(re.escape(DL_BEGIN) + r".*?" + re.escape(DL_END), lambda _m: downloads_block(), new, flags=re.S)
    if count != 1 or count2 != 1:
        raise SystemExit("resume.html must contain exactly one of each generated block")
    PAGE.write_text(new, encoding="utf-8")
    total = sum(f.stat().st_size for f in OUT_DIR.glob("*.webp"))
    print(f"rendered {len(list(OUT_DIR.glob('*.webp')))} images ({total / 1e6:.2f} MB) and updated resume.html")


if __name__ == "__main__":
    main()

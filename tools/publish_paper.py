#!/usr/bin/env python3
"""Publish one finished DeepPaperNote reading into docs/papers/<slug>/.

The skill writes its output under DeepPaperNote_output/ (ignored by git). This
copies the parts worth sharing into a short, fixed layout and renders the web
page with linked images instead of embedded ones:

    docs/papers/<slug>/
      index.html     web page (images linked from images/)
      note.md        Markdown reading note
      report.md      source of the web page
      images/
      review/        scorecard.json, review_rounds/, insight_pass.json, lint and number checks

Refuses to publish when the scorecard does not match the note and report
(the same check as render_html.py --strict).

Usage: python3 tools/publish_paper.py <paper output dir> --slug <slug>
"""
import argparse
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / ".dsh" / "skills" / "deeppapernote" / "scripts"
REPO_BLOB = "https://github.com/CVI-yangwn/Med-Methods/blob/main/"
REVIEW_FILES = ("scorecard.json", "insight_pass.json", "insight_lint.json",
                "report_lint.json", "number_exceptions.json", "grounding_lint.json",
                "final_quality_review.json", "final_readability_review.json",
                "note_lint_final.json", "note_number_lint.json", "save_log.jsonl")

# The skill's own renderer and Markdown minifier: reuse them instead of keeping
# a second copy of the theme or a second Markdown dialect.
sys.path.insert(0, str(SCRIPTS))
import json  # noqa: E402

from lint_report import split_front_matter  # noqa: E402
from md_mini import inline as md_inline, render as md_render  # noqa: E402
from render_html import build, card_problems  # noqa: E402


PROSE_CSS = """<style>
.prose{font-size:1.02em;line-height:1.9;margin-top:8px}
.prose h3.note-sec{margin:38px 0 14px;font-size:1.32em;padding-bottom:9px;border-bottom:1px solid var(--bd)}
.prose h3.note-sec:first-child{margin-top:14px}
.prose h4{margin:26px 0 10px;font-size:1.1em;color:var(--ac)}
.prose h5{margin:20px 0 8px;font-size:1em}
.prose p{margin:13px 0;color:var(--tx2)}
.prose ul,.prose ol{margin:13px 0;padding-left:24px;color:var(--tx2)}
.prose li{margin:7px 0}
.prose strong{color:var(--tx)}
.prose table{width:100%;border-collapse:collapse;margin:18px 0;font-size:.92em}
.prose th,.prose td{border:1px solid var(--bd);padding:8px 11px;text-align:left;vertical-align:top}
.prose th{background:color-mix(in srgb,var(--ac) 8%,transparent);font-weight:700}
.prose figure{margin:22px 0}
.prose img{max-width:100%;border-radius:10px;cursor:zoom-in}
.prose figcaption{margin-top:7px;color:var(--mut);font-size:.85em;line-height:1.7}
.prose .math{overflow-x:auto;padding:10px 0;color:var(--tx)}
.prose code{background:color-mix(in srgb,var(--tx) 10%,transparent);padding:1px 5px;border-radius:4px;font-size:.9em}
.prose pre{background:color-mix(in srgb,var(--tx) 8%,transparent);padding:14px 16px;border-radius:10px;overflow-x:auto}
.prose pre code{background:none;padding:0}
.prose blockquote{border-left:3px solid var(--ac);margin:16px 0;padding:4px 16px;color:var(--mut)}
.prose .ph{border:1px dashed var(--bd);border-radius:10px;padding:12px 14px;color:var(--mut);margin:18px 0}
</style>"""


def note_html(note: Path) -> tuple[str, int]:
    """Render the full Markdown note into page-body HTML.

    md_mini maps `###` to h4, so the note's `##` sections become h3 and its
    `###` subsections become h4 — valid nesting under the page's h2.
    """
    _, body = split_front_matter(note.read_text(encoding="utf-8"))
    parts: list[str] = []
    buf: list[str] = []
    sections = 0

    def flush() -> None:
        if buf:
            parts.append(md_render("\n".join(buf)))
            buf.clear()

    for line in body.splitlines():
        s = line.rstrip()
        if s.startswith("## "):
            flush()
            sections += 1
            parts.append(f'<h3 class="note-sec">{md_inline(s[3:].strip())}</h3>')
        elif s.startswith("# "):
            continue
        else:
            buf.append(line)
    flush()
    return "\n".join(parts), sections


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paper_dir", type=Path)
    ap.add_argument("--slug", required=True)
    a = ap.parse_args()

    src = a.paper_dir.resolve()
    notes = [p for p in src.glob("*.md") if p.name != "reading_report.md"]
    if len(notes) != 1:
        sys.exit(f"expected one note .md in {src}, found {[p.name for p in notes]}")
    for need in ("reading_report.md", "scorecard.json", "review_rounds", "images"):
        if not (src / need).exists():
            sys.exit(f"{src} has no {need}; finish the reading first")

    problems = card_problems(json.loads((src / "scorecard.json").read_text(encoding="utf-8")),
                             src / "reading_report.md", notes[0])
    if problems:
        sys.exit("not published: " + "; ".join(problems))

    dest = ROOT / "docs" / "papers" / a.slug
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "review").mkdir(parents=True)
    shutil.copyfile(notes[0], dest / "note.md")
    shutil.copyfile(src / "reading_report.md", dest / "report.md")
    # Copy only the images the note and report actually reference: the skill
    # materializes extra variants (e.g. both `_review` and `_hd_review` crops of
    # the same figure), and shipping both doubles the page weight for nothing.
    refs = set(re.findall(r"images/([^)\s'\")]+)", "\n".join(
        f.read_text(encoding="utf-8") for f in (notes[0], src / "reading_report.md"))))
    (dest / "images").mkdir()
    copied = 0
    for name in sorted(refs):
        image = src / "images" / name
        if image.is_file():
            shutil.copyfile(image, dest / "images" / name)
            copied += 1
    if copied == 0:  # no inline references: keep the whole set rather than ship none
        shutil.rmtree(dest / "images")
        shutil.copytree(src / "images", dest / "images")
    for name in REVIEW_FILES:
        if (src / name).exists():
            shutil.copyfile(src / name, dest / "review" / name)
    shutil.copytree(src / "review_rounds", dest / "review" / "review_rounds")

    load = lambda name: (json.loads((dest / "review" / name).read_text(encoding="utf-8"))
                         if (dest / "review" / name).exists() else None)
    page = build(dest / "report.md", dest / "review" / "scorecard.json", dest / "note.md",
                 load("report_lint.json"), load("insight_pass.json"), embed=False,
                 note_href=REPO_BLOB + quote(f"docs/papers/{a.slug}/note.md"))

    content, sections = note_html(dest / "note.md")
    page = page.replace('<a href="#analysis">批判分析</a>',
                        '<a href="#analysis">批判分析</a><a href="#full">精读全文</a>', 1)
    page = page.replace("</style>", "</style>" + PROSE_CSS, 1)
    full = ('<section class="blk" id="full"><h2 class="sec">精读全文</h2>'
            f'<div class="desc">{sections} 节完整笔记，未经压缩</div>'
            f'<div class="prose">{content}</div></section>')
    if "</div><footer>" in page:
        page = page.replace("</div><footer>", full + "</div><footer>", 1)
    else:
        page = page.replace("</body>", full + "</body>", 1)

    (dest / "index.html").write_text(page, encoding="utf-8")
    size = sum(p.stat().st_size for p in dest.rglob("*") if p.is_file())
    print(f"docs/papers/{a.slug}/  {size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

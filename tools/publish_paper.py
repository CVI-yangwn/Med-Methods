#!/usr/bin/env python3
"""Publish one finished DeepPaperNote reading into docs/papers/<slug>/.

The skill writes its output under DeepPaperNote_output/ (ignored by git). This
copies the parts worth sharing into a short, fixed layout and renders the web
page from the note itself, with linked images instead of embedded ones:

    docs/papers/<slug>/
      index.html     web page: one card per note section, images linked from images/
      note.md        Markdown reading note
      report.md      the 图文解读 digest (kept for reference, not the page body)
      images/
      review/        scorecard.json, review_rounds/, insight_pass.json, lint and number checks

The page body is the note's own `##` sections, so what a reader sees on the web
is the reading itself rather than a condensed digest with the full text bolted
on below it. The theme, Markdown renderer, math loader and scorecard/check
chrome are the skill's own, imported rather than re-implemented.

Refuses to publish when the scorecard does not match the note and report
(the same check as render_html.py --strict).

Usage: python3 tools/publish_paper.py <paper output dir> --slug <slug>
"""
import argparse
import datetime as dt
import html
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
from render_html import (CSS, JS, KATEX, LOAD_MATH, card_problems,  # noqa: E402
                         checks_html, history_html, make_resolver, parse_list,
                         split_sections)

PAGE_CSS = """<style>
.toc{display:flex;flex-wrap:wrap;gap:8px;margin:4px 0 20px}
.toc a{font-size:.84em;color:var(--tx2);text-decoration:none;border:1px solid var(--bd);
background:var(--card);border-radius:999px;padding:3px 12px}
.toc a:hover{color:var(--ac);border-color:var(--ac)}
.card .num{font-size:.72em;font-weight:800;color:var(--ac);border:1px solid var(--ac);
border-radius:7px;padding:1px 7px;letter-spacing:.02em}
.card .fig{max-width:100%}
.card img{max-width:100%;height:auto;border-radius:10px;cursor:zoom-in;display:block;margin:6px 0}
.card table{display:block;overflow-x:auto}
.card pre code{background:none;padding:0}
</style>"""

# Core-info fields worth surfacing as links next to the title.
LINK_FIELDS = ("代码", "项目", "数据", "资源", "主页", "仓库")


def core_links(text: str) -> str:
    """Turn `- 代码 / 项目：https://...` bullets into hero links."""
    seen: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^[-*]\s*([^：:]+)[：:]\s*(.+)$", line.strip())
        if not m:
            continue
        label, value = m.group(1).strip(), m.group(2).strip()
        if not any(k in label for k in LINK_FIELDS):
            continue
        url = re.search(r"https?://[^\s)）]+", value)
        if not url:
            continue
        href = html.escape(url.group(0))
        seen.append(f'<a class="src" href="{href}" target="_blank" rel="noopener">{html.escape(label)}</a>')
    return "".join(dict.fromkeys(seen))


def build_note_page(report: Path, scorecard: Path | None, note: Path, lint, insight,
                    note_href: str = "") -> str:
    """Render the reading page: hero from the report's front matter, body from the note."""
    meta, _ = split_front_matter(report.read_text(encoding="utf-8"))
    _, note_body = split_front_matter(note.read_text(encoding="utf-8"))
    resolve = make_resolver(note.parent, False)

    cards: list[str] = []
    toc: list[str] = []
    links = ""
    for title, text in split_sections(note_body):
        name = title.strip()
        if name == "核心信息":
            links = core_links(text)
            continue
        idx = len(cards) + 1
        cards.append(
            f'<div class="card" id="sec{idx}"><h3><span class="num">{idx:02d}</span>'
            f"{md_inline(name)}</h3>{md_render(text, resolve)}</div>"
        )
        toc.append(f'<a href="#sec{idx}">{idx:02d} {md_inline(name)}</a>')
    body = "".join(cards)
    figures = body.count('<figure class="fig"')
    tables = body.count("<table>")

    card = json.loads(scorecard.read_text(encoding="utf-8")) if scorecard and scorecard.exists() else {}
    rounds = card.get("rounds") or []
    last = rounds[-1] if rounds else {}
    problems = card_problems(card, report, note) if rounds else []
    if problems:
        print("warning: scorecard does not match the final files: " + "; ".join(problems),
              file=sys.stderr)
    warn = f'（{"；".join(problems)}）' if problems else ""
    score = (
        f'<div class="score"><span class="v">{last.get("overall")}</span>'
        f'<span class="l">/ 10 · 模型自评 · {len(rounds)} 轮{warn}</span></div>' if rounds else ""
    )
    checks = checks_html(lint or {}, insight or {})
    tags = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in parse_list(meta.get("tags", "")))
    src = meta.get("source_url", "")
    note_link = (f'<a class="src" href="{html.escape(note_href or note.name)}">笔记原文（Markdown）</a>'
                 if note else "")
    nav = ['<a href="#overview">概览</a>', '<a href="#content">正文</a>']
    if rounds:
        nav.append('<a href="#history">自查记录</a>')
    history = (f'<section class="blk" id="history"><h2 class="sec">自查记录</h2>'
               f'<div class="desc">第 1 轮评原流程生成的笔记，第 2 轮评多轮思考与叙事修改后的笔记与文稿；'
               f'两轮都附当时笔记和文稿的哈希。分数是模型自评，不是外部评审</div>'
               f'{history_html(card)}</section>' if rounds else "")

    return f"""<!DOCTYPE html><html lang="zh-CN" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(meta.get("title", ""))}</title>
<style>{CSS}</style>{KATEX}{PAGE_CSS}</head><body>
<nav class="nav"><b>精读</b>{"".join(nav)}<span class="sp"></span><button id="tg" type="button"></button></nav>
<div class="wrap">
<section class="blk hero" id="overview"><h1>{md_inline(meta.get("subtitle") or meta.get("title", ""))}</h1>
<div class="sub">{md_inline(meta.get("title", ""))}</div>
<div class="meta">{md_inline(meta.get("authors", ""))} | {html.escape(meta.get("venue", ""))}</div>
<div><span class="chip">{html.escape(meta.get("type", ""))}</span>{tags}</div>
<div class="one">{md_inline(meta.get("one_sentence", ""))}</div>
<div>{checks}</div>
<div>{score}<a class="src" href="{html.escape(src)}" target="_blank" rel="noopener">查看原文</a>{links}{note_link}</div></section>
<section class="blk" id="content"><h2 class="sec">精读正文</h2>
<div class="desc">{len(cards)} 节 · {figures} 张图 · {tables} 张表，按论文的论证顺序展开</div>
<div class="toc">{"".join(toc)}</div>
{body}</section>
{history}
</div><footer>由 DeepPaperNote 生成 · 页面正文即笔记全文 | {dt.date.today().isoformat()}</footer>
<div id="lb"><img alt=""></div><script>{JS}{LOAD_MATH}</script></body></html>"""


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
    # Copy only the images the note actually references: the skill materializes
    # extra variants (e.g. both `_review` and `_hd_review` crops of one figure),
    # and shipping both doubles the page weight for nothing.
    refs = set(re.findall(r"images/([^)\s'\")]+)", notes[0].read_text(encoding="utf-8")))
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
    page = build_note_page(dest / "report.md", dest / "review" / "scorecard.json", dest / "note.md",
                           load("report_lint.json"), load("insight_pass.json"),
                           note_href=REPO_BLOB + quote(f"docs/papers/{a.slug}/note.md"))
    (dest / "index.html").write_text(page, encoding="utf-8")
    size = sum(p.stat().st_size for p in dest.rglob("*") if p.is_file())
    print(f"docs/papers/{a.slug}/  {size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

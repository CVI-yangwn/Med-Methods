#!/usr/bin/env python3
"""Build docs/index.html and the tables in README.md from one catalog.

Run from the repository root after tools/publish_paper.py. Each reading is read
from docs/papers/<slug>/ (report.md front matter and review/scorecard.json).
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "docs" / "papers"
PAGES = "https://cvi-yangwn.github.io/Med-Methods/papers/"
GITHUB = "https://github.com/CVI-yangwn/Med-Methods"
GH = '<svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>'

# One flat list, no groups. Add an entry here when a paper enters the queue:
#   name  display name (short, as people cite it)
#   year  publication year
#   venue short venue label, e.g. 'CVPR 2024' / 'Nature BME'; '' if unknown
#   paper paper URL (arXiv / DOI / publisher)
#   code  code or project URL; '' if none
#   task  the problem it attacks, one short phrase
#   idea  the core mechanism, one short sentence
#   slug  docs/papers/<slug>/ directory name
#   note  the note directory prefix under DeepPaperNote_output/医学方法/,
#         used by tools/publish_paper.py; None = no reading yet
CATALOG = [
    {'name': 'DeCAD', 'year': 2026, 'venue': 'arXiv 预印本',
     'paper': 'https://arxiv.org/abs/2611.30458', 'code': '',
     'task': '3D CT 报告生成（诊断一致性）',
     'idea': '把报告生成拆成诊断、区域文本、区域视觉三级，先定阳性发现再写报告',
     'slug': 'decad',
     'note': 'Decompose_and_Describe_Narrowing_the_Diagnosis_to_Report_Gap_in_3D_CT_Report_Generation'},
    {'name': 'MedSAM', 'year': 2024, 'venue': 'Nature Communications',
     'paper': 'https://doi.org/10.1038/s41467-024-44824-z',
     'code': 'https://github.com/bowang-lab/MedSAM',
     'task': '通用医学图像分割（框提示）',
     'idea': '在 157 万个医学图像-掩码对上微调 SAM，单个模型覆盖 10 种模态',
     'slug': 'medsam', 'note': 'Segment_Anything_in_Medical_Images'},
]

TITLE = "Med-Methods"
SUBTITLE = "医学影像与临床方法论文的中文图文解读"
DESC = ("医学影像、多模态与临床 AI 方法论文的中文精读：问题定义、方法链条、"
        "实验设置、失效边界，以及论文没有说明或前后对不上的地方。")


def front_matter(path: Path) -> dict:
    meta = {}
    for line in path.read_text(encoding="utf-8").split("---")[1].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    return meta


def reading(slug: str) -> dict:
    d = PAPERS / slug
    meta = front_matter(d / "report.md")
    meta["score"] = json.loads((d / "review" / "scorecard.json").read_text(encoding="utf-8"))["rounds"][-1]["overall"]
    return meta


def esc(s) -> str:
    return html.escape(str(s))


def card(item: dict) -> str:
    links = []
    if item["paper"]:
        links.append(f'<a href="{esc(item["paper"])}" target="_blank" rel="noopener">论文</a>')
    if item["code"]:
        label = f"{GH} 代码" if "github" in item["code"] else "代码"
        links.append(f'<a href="{esc(item["code"])}" target="_blank" rel="noopener">{label}</a>')
    facts = " · ".join(esc(x) for x in (item["year"], item["venue"], item["task"]) if x)
    if not item["note"]:
        return (f'<div class="card pending"><div class="top"><span class="name">{esc(item["name"])}</span>'
                f'<span class="state">精读待补</span></div><p class="facts">{facts}</p>'
                f'<p class="one">{esc(item["idea"]) if item.get("idea") else "已列入待读。"}</p>'
                f'<div class="links">{"".join(links)}</div></div>')
    r = reading(item["slug"])
    tags = "".join(f'<span class="tag">{esc(t.strip())}</span>' for t in r["tags"].strip("[]").split(",") if t.strip())
    return (f'<div class="card"><div class="top"><span class="name">{esc(item["name"])}</span>'
            f'<span class="score">{r["score"]}<small> / 10 自评</small></span></div>'
            f'<p class="facts">{facts}</p><p class="sub">{esc(r["subtitle"])}</p><p class="one">{esc(r["one_sentence"])}</p>'
            f'<div class="tags">{tags}</div><div class="links"><a class="go" href="papers/{item["slug"]}/">阅读精读 →</a>'
            f'{"".join(links)}</div></div>')


CSS = """
:root{--bg:#f6f7fb;--card:#fff;--bd:#e4e6f0;--tx:#1b1d2b;--tx2:#4b4f66;--mut:#7c8099;--ac:#4f5bd5;--ac2:#b84fa3}
@media(prefers-color-scheme:dark){:root{--bg:#12131c;--card:#1b1d2b;--bd:#2a2d42;--tx:#eef0fb;--tx2:#c3c6dc;--mut:#8a8ea8;--ac:#8b93ff;--ac2:#f07ad0}}
*{box-sizing:border-box}body{margin:0;font:16px/1.65 -apple-system,"PingFang SC","Microsoft YaHei",system-ui,sans-serif;background:var(--bg);color:var(--tx)}
header{padding:52px 20px 28px;text-align:center;background:linear-gradient(135deg,#4f5bd5,#8b5cf6 55%,#b84fa3);color:#fff}
header h1{margin:0 0 8px;font-size:2.05em}header p{margin:4px auto;max-width:720px;opacity:.92}header a{color:#fff}
.stats{display:flex;justify-content:center;gap:12px;flex-wrap:wrap;margin-top:16px}.stats span{background:rgba(255,255,255,.16);border-radius:999px;padding:3px 14px;font-size:.88em}
.wrap{max-width:1080px;margin:0 auto;padding:24px 18px 60px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:16px}
.card{display:flex;flex-direction:column;background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:18px 20px;transition:.18s}
.card:hover{box-shadow:0 10px 26px rgba(79,91,213,.14);border-color:var(--ac)}.card.pending{opacity:.75;border-style:dashed}
.top{display:flex;gap:8px;align-items:center}.name{font-weight:700;font-size:1.08em}
.score{margin-left:auto;font-weight:700;color:var(--ac2)}.score small{font-weight:400;color:var(--mut)}.state{margin-left:auto;color:var(--mut);font-size:.85em}
.facts{color:var(--mut);font-size:.84em;margin:4px 0 8px}.sub{color:var(--ac);margin:0 0 8px;font-size:.94em}.one{color:var(--tx2);font-size:.9em;margin:0 0 12px;flex:1}
.tags{margin-bottom:12px}.tag{display:inline-block;font-size:.74em;color:var(--mut);border:1px solid var(--bd);border-radius:6px;padding:0 6px;margin:2px 4px 2px 0}
.links{display:flex;gap:14px;align-items:center;flex-wrap:wrap;font-size:.88em}.links a{color:var(--tx2);text-decoration:none;display:inline-flex;gap:4px;align-items:center}
.links a:hover{color:var(--ac)}.links a.go{background:var(--ac);color:#fff;border-radius:8px;padding:4px 12px;font-weight:600}.links a.go:hover{opacity:.9;color:#fff}
.empty{margin:40px 0;padding:36px;text-align:center;color:var(--mut);background:var(--card);border:1px dashed var(--bd);border-radius:14px}
.note{margin-top:28px;color:var(--mut);font-size:.86em;text-align:center}
"""


def main() -> None:
    total = len(CATALOG)
    done = sum(1 for i in CATALOG if i["note"])
    body = ('<div class="grid">' + "".join(card(i) for i in CATALOG) + "</div>") if CATALOG else (
        '<div class="empty">还没有精读。<br>跑完第一篇后 <code>python3 tools/publish_paper.py</code> '
        '与 <code>python3 tools/build_site.py</code> 会自动把它填到这里。</div>')
    page = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{TITLE} · 论文精读</title><style>{CSS}</style></head><body>
<header><h1>🩺 {TITLE} · 论文精读</h1>
<p>{DESC}</p>
<div class="stats"><span>{total} 篇入库</span><span>{done} 篇精读</span></div>
<p style="margin-top:14px"><a href="{GITHUB}">GitHub 仓库</a></p></header>
<div class="wrap">{body}
<p class="note">每篇由 DeepPaperNote 两轮流程生成：第 1 轮为原版精读，第 2 轮为多轮追问与叙事修改。分数是模型自评，不是外部评审；数字经脚本与原文逐一核对。</p></div>
</body></html>"""
    (ROOT / "docs" / "index.html").write_text(page, encoding="utf-8")
    write_readme(total, done)
    print(f"docs/index.html and README.md: {total} methods, {done} readings")


GH_ICON = '<img src="https://github.githubassets.com/favicons/favicon.svg" width="16">'


def md_code(url: str) -> str:
    if not url:
        return ""
    if "github" in url:
        return f"[{GH_ICON}]({url})"
    if "huggingface" in url:
        return f"[🤗]({url})"
    return f"[代码]({url})"


def md_paper(url: str) -> str:
    if not url:
        return "链接待补"
    return f"[arXiv]({url})" if "arxiv" in url else f"[论文]({url})"


def readme_readings() -> str:
    rows = [i for i in CATALOG if i["note"]]
    if not rows:
        return "_还没有精读。第一篇跑通后 `tools/build_site.py` 会自动填这张表。_\n\n"
    out = "| 方法 | 一句话 | 阅读 |\n| :-- | :-- | :-- |\n"
    for i in rows:
        sub = reading(i["slug"])["subtitle"].replace("|", "｜")
        out += (f"| **{i['name']}** | {sub} | [🌐 网页]({PAGES}{i['slug']}/) · "
                f"[📝 笔记](docs/papers/{i['slug']}/note.md) |\n")
    return out + "\n"


def readme_tables() -> str:
    head = "### 全部方法\n\n"
    if not CATALOG:
        return head + "_还没有入库论文。在 `tools/build_site.py` 的 `CATALOG` 里加一条即可。_\n\n"
    out = "| 方法 | 年份 | 发表 | 论文 | 代码 | 任务 | 核心思路 | 精读 |\n| :-- | :--: | :--: | :--: | :--: | :-- | :-- | :--: |\n"
    for i in CATALOG:
        done = f"[✅]({PAGES}{i['slug']}/)" if i["note"] else "⏳"
        out += (f"| {i['name']} | {i['year']} | {md_paper(i['paper'])} | {i['venue']} | "
                f"{md_code(i['code'])} | {i['task']} | {i['idea']} | {done} |\n")
    return head + out + "\n"


def write_readme(total: int, done: int) -> None:
    import re

    path = ROOT / "README.md"
    s = path.read_text(encoding="utf-8")
    a = s.index("## 📚 论文精读\n")
    b = s.index("> 页面上的分数是模型自评")
    intro = ("## 📚 论文精读\n\n每篇精读都包含：问题与动机、核心观点速览、方法与实验、深入分析，"
             "以及**论文没有说明或前后对不上的地方**。\n\n")
    s = s[:a] + intro + readme_readings() + s[b:]
    a = s.index("### ", s.index("## 📊 方法总览"))
    b = s.index("---\n\n## 🔍")
    s = s[:a] + readme_tables() + s[b:]
    s = re.sub(r"精读论文-\d+-", f"精读论文-{done}-", s)
    s = re.sub(r"方法-\d+-", f"方法-{total}-", s)
    path.write_text(s, encoding="utf-8")


if __name__ == "__main__":
    main()

<div align="center">

# 🩺 Med-Methods

**医学影像与临床 AI 方法论文整理 · 附中文论文精读**

[![Papers](https://img.shields.io/badge/精读论文-2-4f5bd5)](https://cvi-yangwn.github.io/Med-Methods/)
[![Methods](https://img.shields.io/badge/方法-2-8b5cf6)](#-方法总览)
[![Reading](https://img.shields.io/badge/在线阅读-GitHub%20Pages-b84fa3)](https://cvi-yangwn.github.io/Med-Methods/)

[📚 在线阅读全部精读](https://cvi-yangwn.github.io/Med-Methods/) · [📊 方法总览](#-方法总览) · [🔍 精读是怎么做的](#-精读是怎么做的)

</div>

---

## 📚 论文精读

每篇精读都包含：问题与动机、核心观点速览、方法与实验、深入分析，以及**论文没有说明或前后对不上的地方**。

| 方法 | 一句话 | 阅读 |
| :-- | :-- | :-- |
| **DeCAD** | 先让模型说清「有什么病」，再让它写报告：一次把诊断-报告落差拆开量、再逐级补上的尝试 | [🌐 网页](https://cvi-yangwn.github.io/Med-Methods/papers/decad/) · [📝 笔记](docs/papers/decad/note.md) |
| **MedSAM** | 百万级配对数据把 SAM 改造成通用医学分割器，以及它换来了什么、没换来什么 | [🌐 网页](https://cvi-yangwn.github.io/Med-Methods/papers/medsam/) · [📝 笔记](docs/papers/medsam/note.md) |

> 页面上的分数是模型自评，不是外部评审；精读中的数字由脚本与论文原文逐一核对。

---

## 📊 方法总览

### 全部方法

| 方法 | 年份 | 发表 | 论文 | 代码 | 任务 | 核心思路 | 精读 |
| :-- | :--: | :--: | :--: | :--: | :-- | :-- | :--: |
| DeCAD | 2026 | [arXiv](https://arxiv.org/abs/2611.30458) | arXiv 预印本 |  | 3D CT 报告生成（诊断一致性） | 把报告生成拆成诊断、区域文本、区域视觉三级，先定阳性发现再写报告 | [✅](https://cvi-yangwn.github.io/Med-Methods/papers/decad/) |
| MedSAM | 2024 | [论文](https://doi.org/10.1038/s41467-024-44824-z) | Nature Communications | [<img src="https://github.githubassets.com/favicons/favicon.svg" width="16">](https://github.com/bowang-lab/MedSAM) | 通用医学图像分割（框提示） | 在 157 万个医学图像-掩码对上微调 SAM，单个模型覆盖 10 种模态 | [✅](https://cvi-yangwn.github.io/Med-Methods/papers/medsam/) |

---

## 🔍 精读是怎么做的

精读由仓库内的 DeepPaperNote Skill 完成，每次只处理一篇论文，固定两轮：

**第 1 轮（精读）** — 从 PDF 到笔记的可复现链条

1. 解析论文身份（标题 / DOI / arXiv / 本地 PDF），先查本地 Zotero，再走网络
2. 抓取 PDF，抽取权威原文（`*_raw_sections.jsonl` + `*_source_manifest.json`）
3. 抽取结构化索引与图表资源
4. 规划图位 → 生成完整图表决策表 → 组装 synthesis bundle
5. 模型在 grounding gate 通过后写 `note_plan`，再据此成文
6. 对笔记做 grounding lint、最终 lint（结构 / 风格 / 数字）、质量复核、可读性复核
7. Formal Save 写入 `DeepPaperNote_output/`

**第 2 轮（多轮追问与叙事改写）** — 必做，不是可选润色

1. Insight Pass：知识点梳理 → 用原文回答细节问题 → 对每条中心论点做反驳式追问，产出 `insight_pass.json`
2. 叙事复核：按「动机 → 核心观点速览 → 具体主张与实验 → 深入分析」重排，压缩冗余
3. 数字复核：脚本逐一对账，派生数字（求和、差值、四舍五入）需在例外文件中注明来源
4. 生成图文报告 `reading_report.md`，渲染为网页
5. 按评分卡重新打分，分数与被扣分项都写进 `review/`

**落盘约定**：技能先写在 `DeepPaperNote_output/医学方法/<论文标题>/`（已被 git 忽略），确认后才用 `tools/publish_paper.py` 复制到 `docs/papers/<slug>/`。

---

## 🛠 仓库结构

```
Med-Methods/
├── .dsh/skills/deeppapernote/   # DeepPaperNote Skill（DeepSeek Harness 版）
├── tools/
│   ├── publish_paper.py         # 一篇精读 → docs/papers/<slug>/
│   └── build_site.py            # docs/index.html + README 表格
├── docs/
│   ├── index.html               # GitHub Pages 首页（脚本生成，勿手改）
│   └── papers/<slug>/           # 每篇：note.md / report.md / index.html / images/ / review/
├── DeepPaperNote_output/        # 技能工作目录（git 忽略）
└── README.md                    # 本文件，表格部分由 build_site.py 回写
```

常用命令（在仓库根目录执行）：

```bash
# 把一篇跑完的精读发布到 docs/
python3 tools/publish_paper.py DeepPaperNote_output/医学方法/<论文标题> --slug <slug>

# 重新生成首页与 README 表格（改过 CATALOG 或发布新论文后都要跑）
python3 tools/build_site.py

# 本地预览
python3 -m http.server 8000 -d docs
```

注意：`README.md` 的「📚 论文精读」与「📊 方法总览」两节由 `build_site.py` 整段重写，手改会被覆盖；论文清单请改 `tools/build_site.py` 顶部的 `CATALOG`。

---

## 🖥 在 DeepSeek Harness 下使用

本仓库的 Skill 位于 `.dsh/skills/deeppapernote/`，这是 DeepSeek Harness 的项目级 Skill 根目录。它会自动出现在会话的技能目录里，无需任何额外配置。

直接说人话即可触发：

```
给这篇论文生成深度笔记：<标题 / arXiv 链接 / PDF 路径>
```

也可以显式点名：`/deeppapernote`。

运行环境：Python ≥ 3.10（当前机器 3.14.7），依赖 `pymupdf`；`pytesseract` + `Pillow` 可选，仅影响扫描版 PDF 的图表 OCR。

> 从 Claude Code 迁移过来时改了哪些地方，见 [PORTING.md](PORTING.md)。

---

## ⚖️ 说明

内容为个人阅读整理，版权归原论文作者所有；图片仅用于评论与说明，引用请回到原文。发现理解偏差或数字错误，欢迎开 issue。

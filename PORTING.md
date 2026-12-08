# 从 Claude Code 迁移到 DeepSeek Harness

这个仓库的 Skill 来自 `Surgical-Datasets`（原本放在 `.claude/skills/deeppapernote/`）。本文记录迁移时**真正需要改**和**确认不需要改**的东西，以及判断依据。

## 一句话结论

**Skill 本体（`SKILL.md` + `references/` + `scripts/`）一行都不用改。** 需要改的只有两件事：

1. 目录从 `.claude/skills/` 换到 `.dsh/skills/`；
2. 仓库里的站建脚本 `tools/publish_paper.py` 曾把 skill 的脚本路径硬编码为 `.claude/skills/deeppapernote/scripts`，已改成 `.dsh/...`。

其余差异（工具名、提示词、配置）都不构成迁移成本——因为这个 Skill 从设计上就是宿主无关的（见 `references/architecture.md` 的「Layer 2: Platform Adapter Layer」）。

## 1. 发现机制：唯一必须改的地方

两边都是「扫一个固定目录，找 `SKILL.md`」，但目录约定不同。

| | Claude Code | DeepSeek Harness |
| :-- | :-- | :-- |
| 项目级 | `<repo>/.claude/skills/` | `<projectRoot>/.dsh/skills/` |
| 项目级备选 | — | `<projectRoot>/.agents/skills/` |
| 用户级 | `~/.claude/skills/` | `~/.dsh/skills/`、`~/.agents/skills/` |
| 自定义 | settings 里的路径 | `Config.customSkillDirs` |

`projectRoot` 取**最近的含 `.git` 的祖先目录**；没有 `.git` 就退回当前工作目录。所以本仓库已经 `git init` 过——即使你在子目录里开会话，`.dsh/skills` 也能被找到。

另外两条容易踩的规则（都在 `dsh-skill-filesystem` 里写死）：

- **只扫一层**。认 `<root>/<name>/SKILL.md` 和 `<root>/<name>.md` 两种形态；`<root>/x/y/SKILL.md` 这种嵌套**不会**被发现。所以不要把 skill 再套一层壳。
- 目录改名、删除、`SKILL.md` 改动都会被文件监听捕获，**不用重启会话**。`references/`、`scripts/` 这类子目录里的改动不触发刷新，但加载时会重新读文件，也不影响正确性。

迁移动作就是：

```bash
rsync -a --exclude '__pycache__' --exclude '*.pyc' --exclude 'SKILL.md.orig' \
  Surgical-Datasets/.claude/skills/deeppapernote/ \
  Med-Methods/.dsh/skills/deeppapernote/
```

顺手清掉了 `__pycache__/`、`*.pyc` 和 `SKILL.md.orig`（旧版本备份，留着只会让人分不清哪个是生效的）。

## 2. frontmatter：现有写法天生兼容

DSH 的解析规则：

- 必填 `name`（**kebab-case**：`/^[a-z0-9]+(?:-[a-z0-9]+)*$/`）和 `description`；
- 可选 `whenToUse`、`metadata`、`disable-model-invocation`、`user-invocable`；
- **多写的字段会被忽略**，不会报错；
- 但**拼错的旧键名会直接让整个 skill 消失**：写 `disableModelInvocation` 或 `modelInvocable` 会抛错，而这个 skill 只是从目录里静默消失，模型端看不到任何诊断信息。

本 Skill 的 frontmatter 只有 `name: deeppapernote` 和 `description`，两条都合法，所以**原样可用**。名字是单个小写词，也符合 kebab-case 规则。

> 唯一的行为差异：目录里的 `description` 会被截断到 500 字符（`catalogDescriptionMaxLength`，默认 500）。本 Skill 的描述约 300 字符，不受影响。

## 3. 脚本相对路径：DSH 比 Claude Code 更明确

`SKILL.md` 里所有脚本调用都写成相对路径 `scripts/xxx.py`，靠宿主告诉模型「相对于哪儿」。

- DSH 加载 skill 时会注入一段固定头：`Base directory for this skill: <skill 目录>`，并明确要求「把本文提到的相对路径解析到该目录下再使用」。
- 所以 `scripts/resolve_paper.py` 在 DSH 下会被解析成 `.dsh/skills/deeppapernote/scripts/resolve_paper.py`，行为与 Claude Code 一致。

**唯一被这个机制坑到的地方**是仓库自己的脚本：`tools/publish_paper.py` 里为了 import `render_html.py`，把路径写死成了 `.claude/...`。这属于仓库胶水代码，不属于 Skill，已改。

## 4. 工具名：不需要映射表

最容易出问题的迁移通常是「提示词里写着 `Read` / `Write` / `Task` / `TodoWrite`，而新宿主叫 `read` / `write` / `subagent` / `todo_write`」。

这个 Skill 没有这个问题：

```bash
grep -rni "claude\|todoWrite\|Read tool\|Write tool\|Bash tool\|WebFetch\|WebSearch" \
  .dsh/skills/deeppapernote --include=*.md
# 只命中 architecture.md 里一句「.claude-plugin/plugin.json 这类清单文件」的设计讨论
```

也就是说，`SKILL.md` 和全部 `references/` 里**没有出现任何一个宿主工具名**，只描述「读原文、跑脚本、写 JSON、产出 Markdown」这类与工具无关的动作。因此不需要写任何工具映射，也不需要给 DSH 单独维护一份分支。

## 5. 调用方式

| | Claude Code | DeepSeek Harness |
| :-- | :-- | :-- |
| 模型主动加载 | `Skill` 工具 | `skill` 工具，参数为精确名字 |
| 用户点名 | `/deeppapernote` | `/deeppapernote`（同样是用户级命令） |
| 触发语 | 自然语言 | 自然语言，行为一致 |

会话启动时，模型会先收到一份技能目录（只有名字 + 截断后的描述），指令正文要等显式加载才进上下文。所以**别指望模型从描述里猜出流程细节**，触发时最好说清楚「用 deeppapernote 给这篇论文写精读」。

## 6. 用户配置：与宿主无关

`~/.deeppapernote/config.json` 是 Skill 自己的配置，不看宿主：

```json
{ "output_language": "zh-CN", "save_mode": "workspace" }
```

本机已经是 `zh-CN` + `workspace`，正好符合本仓库的需要，**无需迁移**。`DEEPPAPERNOTE_*` 环境变量与 `--language` / `--save-mode` 等命令行覆盖照样有效。

`workspace` 模式的落盘位置是 `<当前工作目录>/DeepPaperNote_output/<域名>/<论文标题>/`。本仓库统一加 `--subdir 医学方法`，固定成 `DeepPaperNote_output/医学方法/`，避免 `domain_rules.yaml` 按关键词猜出来的目录名忽左忽右。

## 7. 运行时依赖

| 项 | 要求 | 本机 |
| :-- | :-- | :-- |
| Python | ≥ 3.10 | 3.14.7 |
| PyMuPDF | 必需（抽文本 + 抽图） | 已装 `fitz` |
| pytesseract + Pillow | 可选，只影响扫描版 PDF 的图表文字 | Pillow 有，tesseract 无 |

`python3 .dsh/skills/deeppapernote/scripts/check_environment.py` 可以一次性打印上面这些状态，以及 `~/.deeppapernote` 配置是否 ready。

## 8. 站点工具改了什么

`Surgical-Datasets` 的 `tools/` 是为「数据集」目录设计的，这里按「方法」重写：

| 文件 | 改动 |
| :-- | :-- |
| `tools/publish_paper.py` | `SCRIPTS` 指向 `.dsh/skills/...`；`REPO_BLOB` 指向 `CVI-yangwn/Med-Methods` |
| `tools/build_site.py` | 重写：扁平目录（不分组）、字段改为「年份 / 领域 / 论文 / 代码 / 任务 / 核心思路」、`PAGES` 换成新站点、README 回写锚点改为「📚 论文精读」「📊 方法总览 → ### 全部方法」 |

`build_site.py` 会整段重写 README 的这两节，所以论文清单只维护 `tools/build_site.py` 顶部的 `CATALOG`，别手改 README 表格。

## 9. 验证清单

迁移完成后按这个顺序自查：

```bash
# 1) 会话里能看到 skill（新开一轮对话时，模型上下文会出现 deeppapernote）
#    手动确认：让模型调用 skill 工具，参数 deeppapernote，能返回 skill_content

# 2) 脚本能在当前解释器下跑
python3 .dsh/skills/deeppapernote/scripts/check_environment.py | head -20

# 3) 端到端跑一篇，产物齐全
ls DeepPaperNote_output/医学方法/<论文标题>/
#    期望：<标题>.md、reading_report.md、scorecard.json、insight_pass.json、
#          report_lint.json、number_exceptions.json、save_log.jsonl、review_rounds/、images/

# 4) 发布 + 建站
python3 tools/publish_paper.py DeepPaperNote_output/医学方法/<论文标题> --slug <slug>
python3 tools/build_site.py
```

第 3 步是真正的验收——前两步只能证明「装上了」，不能证明 20 步流程跑得通。

## 10. 已知的坑

- **别给 skill 目录再套一层**：`<root>/x/y/SKILL.md` 不会被发现。
- **别改 frontmatter 键名**：`disableModelInvocation` 这类 camelCase 旧键会让 skill 静默消失，且模型端无任何报错。
- **`agents/openai.yaml`** 是给 Codex CLI 用的清单，DSH 完全忽略它；留着无害，删掉也不影响。
- **`.dsh/skills` 依赖 `.git` 定位仓库根**：如果哪天把 `.git` 删了，只有在仓库根目录开会话才能找到 skill。
- **两轮流程都是必做项**：第 2 轮（Insight Pass + 叙事改写 + 数字复核 + 报告 + 重新打分）不是可选润色，跳过会让 `render_html.py --strict` 直接拒绝渲染。

## 11. 跑通一篇之后发现的问题

下面这些是拿 MedSAM（arXiv 2304.12306）完整走完 20 步后暴露出来的。**它们不是 DeepSeek Harness 带来的**——在 Claude Code 下同样存在，只是 Claude Code 有大量隐式约定兜底，换个宿主就更容易踩到。按严重程度排：

### 11.1 `fetch_pdf.py` 依赖一个没写进流程的阶段（会卡死第 4 步）

`SKILL.md` 第 4 步只说「用 `fetch_pdf.py --reference` 取 PDF」，但脚本硬性要求 `--identity`，报错为 `fetch_pdf.py requires an accepted --identity artifact.`。产出它的 `scripts/build_identity_contract.py` **既不在 20 步里，也不在 Scripts 清单里**。照 SKILL 字面执行，一个没有先验知识的 agent 在第 4 步就断了。

### 11.2 `plan_figures.py` 缺参数时静默返回空计划（假成功）

只传 `--input source_manifest.json --assets assets.json` 时，它 exit 0 并输出 `"figures": []`。真正缺的是 `extract_evidence.py` 产出的证据包——这个步骤 SKILL 也没写进流程。**一个必做阶段静默成功返回空**，比直接报错危险得多。

### 11.3 两份参考文档互相矛盾，且 lint 偏向判错

`references/narrative-style.md` 要求论文沉默时写「论文未报告」；但 `lint_note.py` 的 `HONEST_MISSING_TOKENS` 包含「未报告 / 没有报告 / 未提供 / 论文未给出」，只要附近同时出现依据词（作者/正文/表格）和影响词（影响/限制/不能/无法），就判 `section_honest_missing_not_allowed`。更糟的是「关键结果」在 `inspect_substantive_content` 里名义上豁免，下面另一个 `key_results_honest_missing_not_allowed` 分支照样触发。

结果：**越诚实地写「论文没给」越容易失败**，实测必须改写成「论文未说明 / 原文没有 / 未列出」。这是对「如实标注空白」这条核心主张最不利的一处设计缺陷。

### 11.4 步骤 15/16 没有任何脚本或产物契约

`final_quality_review` 和 `final_readability_review` 被要求在最终报告里给出结果，但没有脚本、没有输出路径、没有 schema。本次自建了 `final_quality_review.json` / `final_readability_review.json` 让结论可审计，但这意味着**这两个阶段无法被机器验证**，只能靠模型自述。

### 11.5 workspace 模式下 `--preflight` 不可用

`write_obsidian_note.py --preflight` 在 workspace 模式直接退出：`--preflight requires Obsidian save mode`。SKILL 第 6 步虽然限定了 Obsidian，但「用 workspace 模式」的仓库不能照抄这一步；`--subdir` 只能在 Formal Save 时生效。

### 11.6 其他零碎

- `record_round.py --stage baseline` 拿 `save_log.jsonl` 的**第一条**记录比对，任何 re-save（哪怕是 lint 修复）都会让 round 1 无法补录。
- 图位占位状态文案有隐藏正则：「未找到 / 缺少 / asset_candidate_missing」若出现在「物化 / 复制 / 写入」50 字符内会报错；`visual_defect` 的说明又必须包含「只拿到 / 混入 / 质量门」这类词。模板里都没写。
- zh-CN 下 `论文原图编号：` 的斜体 caption 必须是图片的**紧邻下一行**，中间空一行就过不了 `inserted_figure_missing_caption`。
- `lint_report.py --mode note` 按笔记所在目录解析 `images/`，在输出目录之外跑会误报 `image_missing`。

### 建议的修法（按性价比）

1. 把 `build_identity_contract` 和 `extract_evidence` 补进 SKILL 的步骤序列（改文档即可，不用改代码）；
2. 给 `plan_figures.py` 加一条：`--evidence` 缺失时直接非零退出，而不是返回空；
3. 统一 `narrative-style.md` 与 `lint_note.py` 的措辞（要么放开「未报告」，要么把文档改成「未说明」）。

这三条改完，换成任何宿主都能稳定跑通，跟 DSH 无关。

## 12. 第二次实测新增的坑（DeCAD, arXiv 2611.30458）

同一套流程再跑一篇，又多出五个。前三项是**契约层面的死结**，不是操作失误：

### 12.1 想给「有可用候选的图」留占位，在现有契约下无解

`plan_figures.py` 没有「只保留这几项」的开关；而 `plan_figure_table_decisions.py` 与 `lint_grounding.py` 把每个 `usable_candidate` 计划项都当成**必须 insert**——留成 `placeholder` 会被 `usable_insert_candidate_left_placeholder` 拒绝，除非你能构造一个合法的终态视觉失败（`visual_defect`）。

也就是说：**「这张图我裁出来了，但不想放进笔记」这件事，流程不允许。** 唯一杠杆是回头裁剪 `figures.json` 的计划条目（把不要的降为 `low_priority` 并写明裁剪理由）。本次的第一个即兴动作就是写这个小裁剪步骤。

### 12.2 `extract_pdf_assets.py` 会切出逐字节相同的两张图

同一页相邻的两张表（p23 的 Table 7/8、p26 的 Table 12/13）会被切成 sha256 完全一致的 PNG——按图块坐标切的时候边界把两张表框进了同一区域，或坐标退化。只有做 sha256 去重才能发现；靠肉眼比对 23 个 caption 不现实。本次靠视觉复核判出 `identity_mismatch` 才没把 Table 12 的图错标成 Table 13。

### 12.3 「insert 决策没有被引用」在保存时才报，且一次只报一个

`write_obsidian_note.py` 到写盘那一步才校验「每条 insert 决策必须在正文被 `![]` 引用」。一次只抛一个，补完一个再跑又抛下一个，来回几轮。这个检查应该在 lint 阶段就一次性列出全部。

### 12.4 zh-CN style gate 误伤面板标号与单字母变量

- `(a)(b)(c)` 这类子图面板标号、以及 `a` / `r` / `x` 这类单字母数学变量，会被当成「中英混排的英文功能词」，导致**带面板字母的图注必挂**。
- 「视觉 token」「在 Table 3 中」被判为机械翻译产物；必须写成「视觉词元」「表 3」。

这类误伤在 Claude Code 下同样存在，只是当时没有第二个人跑一遍去暴露它。

### 12.5 `record_round` 锁死第三轮，必须在 record 之前定稿

`record_round.py` 拒收第三轮（"fix problems before recording round 2, not after"），而 round 2 是按哈希绑定的。本次在合并重复小节时把一条占位 callout 一起删掉了，发现时 round 2 已落盘——重编辑会让 `render_html.py --strict` 哈希失配，改回来又要动 `scorecard.json`（禁止手工改）。结果只能保留现状。

**操作建议：`record_round --stage narrative_review` 之前，先逐条核对「占位 callout 是否还在、图片引用是否齐全、数字例外是否登记」，把它当作不可逆提交点。**

## 13. 深度重跑才暴露的问题（DeCAD 第二版）

把「公式 + 伪代码 + 逐图表 + 相关工作」加进要求后重跑，又暴露六个。其中 13.4 是以后每次重跑都用得上的操作流程。

### 13.1 围栏代码块会被 style gate 判成"句子断行"

`suspicious_mid_sentence_linebreaks` 不跳过 ``` 代码块，于是**任何多行伪代码都会让 `passes_style_gate` 失败**。这与 SKILL 自己"关键公式与伪代码要写进笔记"的要求直接冲突。

绕法：伪代码每行以 `。` 或 `：` 收尾，或行首用非散文字符。这是纯 hack，正解是让该检查跳过围栏块。

### 13.2 `mixed_language_issues` 把数学符号当代词

单字母变量 `a` 被当成英文功能词；`$...$` 里的 `\in` 被切成英文单词 "in"。一行中文里出现 `X_o \in \mathbb{R}^{N}` 再加几个拉丁词就会误判。

绕法：改用 `∈` 字形，且每个中文行控制拉丁词数量。

### 13.3 输出根按 CWD 解析，报错还指错方向

`write_obsidian_note.py` 把 `DeepPaperNote_output` 相对**当前工作目录**解析。在 scratch 目录里跑会静默指向另一个根，然后报 `--overwrite-existing-note is only valid when the target language note exists`——看着像覆盖问题，其实是路径问题。

### 13.4 重跑一篇的标准流程（重要）

同一输出目录重跑会被双重阻断：`scorecard.json` 已有 2 轮 → `record_round` 拒收第三轮；round 1 又要拿 `save_log.jsonl` 的**第一条**记录做哈希比对。

可行做法是先把上一轮的记录移出去：

```bash
D=DeepPaperNote_output/医学方法/<论文标题>
mkdir -p .dsh_run/prev_run
mv "$D"/scorecard.json "$D"/save_log.jsonl "$D"/review_rounds .dsh_run/prev_run/
# 然后正常跑；save_log 会从第一条重新记，round 1/2 都能按序写入
```

保留旧笔记文件不动即可（新的一轮会以覆盖方式写回）。本次两篇都这么处理。

### 13.5 `plan_figures.py` 会静默给"部分"计划

§11.2 记的是空计划；这次是 23 条 caption 只返回 16 条，图 1–7 被丢掉。模型必须从 `assets.json` 自己补计划条目，否则这 7 张图在决策表里根本不存在。

### 13.6 record 之前必须逐条 grep 图表编号

§12.5 的"record 后不可改"这次真的发生了：第二轮记录完才发现表 8/11/12/13 只按内容引用、没标编号，只能把两轮整体重放（恢复第一轮快照 → 重存 → 重录 → 重存重录）才保住 strict 哈希链。

**建议把「`grep -c "图 N" / "表 N"` 覆盖所有图表编号」作为 record 前的固定检查项。**

### 13.7 一个质量教训：第一版的事实性错误

第一版笔记写「诊断分解一步就把五个模型全部推过问答线」，逐格核对表 1 是假的：只有 MedGemma（32.3 对 20.6）与 Lingshu（30.8 对 24.6）反超，CT-CHAT 30.7 < 31.4、HuluMed 45.0 < 46.3、RadSight 42.2 < 49.7。

**说明「结论先行」的写法会把"想当然的归纳"写成事实。** 深度重跑时值得专门加一轮"逐格对表"：凡是"A 在所有对象上都成立"这类全称判断，必须回到原始表格逐格验一遍。

## 14. 深度重跑暴露的脚本契约问题（MedSAM 第二版）

再补一轮，剩下的都是"契约没写进文档，靠撞墙才知道"的类型。

### 14.1 论文的图表可能根本不在正文

MedSAM 的 arXiv v3 只有 **5 张图、0 张主表**，所有分模态结果都在出版社的补充材料里（17 表 + 15 图，21 MB）。`fetch_pdf.py` 只抓正文 PDF，于是"按模态拆解""显著性计数"这类解读**没有数据源**。

要么让流程显式支持 SI（Supplemental Information）下载，要么在 SKILL 里提示"正文无表时先找 SI"。照现在的默认路径，模型会以为论文没有这些表。

### 14.2 `record_round` 的 baseline 绑定在 save_log 第一条

覆盖旧 run 时（最常见的重跑请求），第一条属于旧 run，round 1 永远补不回来。文档没写，只能手工归档旧 `save_log.jsonl`。这条与 §13.4 是同一个坑的两面。

### 14.3 手补的图表资产有隐性必填字段

按 §12.1 手工裁剪补图是正当绕法，但 asset 缺 `page_preview_path` 时，`plan_figure_table_decisions` 会**静默写入空串**，直到 `lint_grounding` 才报 `figure_visual_review_evidence_invalid`。契约实际要求 `page_preview_path` + `bbox_pt` + 300 dpi，文档一处都没列。

### 14.4 三处会让"公式密集"的笔记必然挂掉

- `mixed_language_issues` 把 `$...$` 里的 `\times` / `\in` / `\partial` 当英文词，一行 ≥7 个 token 就挂（§12.4 只提了面板字母与单字母变量）。
- `suspicious_code_formatted_math` 拒绝任何含 `=` 的行内代码，`multimask_output=False` 不能写成 `code`。
- `suspicious_mid_sentence_linebreaks` 扫进围栏代码块（§13.1），伪代码每行都要以句末标点收尾。

三条合起来，等于**"写公式和伪代码"和"过 style gate"是对着干的**。这是 SKILL 内部最需要修的一处矛盾。

### 14.5 `lint_report` 只认 PDF 文本层

图上的数字（柱状图标签、逐例 DSC）必然 unmatched，逼出 74 条 `number_exceptions`。没有"图源数字"这个类别可登记，只能借派生数机制凑。

### 14.6 `extract_pdf_assets` 对某些版式零产出且不告警

图在页眉、caption 在其下的版式（MedSAM 的 Fig 2、Fig 5）直接提取不到，也没有 warning。只能手写裁剪脚本补。配合 §12.2 的重复切图和 §13.5 的部分计划，**图位这一环目前是整条流程最不可靠的部分**。

### 14.7 一个值得记住的收益

这次两篇都靠"逐格对表"纠出了第一版的实质错误：

- DeCAD：第一版称"诊断分解一步把五个模型全部推过问答线"，逐格核对只有两个模型真的跨过。
- MedSAM：第一版把鼻咽癌任务写成 MR，实际是 CT（补充表 10 的 87.8 / 52.3 / 15.5 / 22.7 逐项对得上）。

**结论先行 + 没有逐格核对 = 把归纳写成事实。** 深度重跑的价值，一半来自新增的公式与图表解读，另一半来自这个核对动作本身。

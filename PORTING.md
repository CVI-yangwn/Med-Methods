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

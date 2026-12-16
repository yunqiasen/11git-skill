# OpenCLI Skill 的跨 AI 安装与安全分发

何时读：将 Skill 给其他 AI 使用、迁移设备、排查触发或制作分发包

## Skill 与运行适配器

`opencli/` 是 Agent Skill，包含 AI 指引、适配器源码和安装工具；官方 OpenCLI npm 本体另行安装

```text
opencli/
├── SKILL.md
├── references/    AI 按需读取的权威指南
└── assets/        安装器、源码、锁定资源和 bundle
```

加载 Skill 不会自动安装适配器。接到安装请求后，按 [Skill 安装流程](../SKILL.md#安装与适配器部署) 选择当前随包入口，部署到目标用户的 `~/.opencli/clis/`，不修改官方 CLI 核心

只复制 `SKILL.md` 会丢失安装器和指南；直接复制开发工作树又会夹带本地数据。跨设备传递的是保留完整运行资源、已经核验的干净分发目录

## 制作干净分发包

开发者优先从明确的已提交 Git 版本导出，不对当前目录直接递归压缩，也不假定通用 Skill 打包器会读取 `.gitignore`

1. 从实际 `SKILL.md` 确定 `SKILL_ROOT`，确认它是维护仓库根目录
2. 检查下列发布范围的修改；存在未提交或未跟踪的新文件时先停止，另获用户提交授权后再导出，不能用旧版本代替这些修改

```bash
git -C "$SKILL_ROOT" status --short --untracked-files=all -- SKILL.md references assets .gitignore .gitattributes
```

3. 确认 HEAD 就是要分发的提交，选择测试目录下不存在的 `OUTPUT_ZIP` 绝对路径；变量需在同一 shell 设置，不覆盖旧包

```bash
git -C "$SKILL_ROOT" archive --format=zip --prefix=opencli/ --output="$OUTPUT_ZIP" HEAD SKILL.md references assets .gitignore .gitattributes
```

`git archive` 只导出已提交版本，不包括 Git 元数据或未跟踪文件；它不会提交当前修改，也不会上传包。已跟踪的文件仍需审查，Git 不能自动识别其中的秘密

4. 查看归档清单，再解压到独立测试目录检查资源与指引

```bash
python3 -B -m zipfile --list "$OUTPUT_ZIP"
```

发布前确认：

- 保留 `SKILL.md`、所有直接引用的 references、QQ 代码和安装器、Telegram 指引及完整抖音资产
- 抖音 `upstream/`、`vendor/`、`bundle/`、来源许可和锁文件完整，安装器能校验构建清单，不将 bundle 当作可丢弃缓存
- 不包含 `.git`、`.ace-tool`、`.DS_Store`、`node_modules`、venv、`__pycache__`、Cookie、token、session 或本机配置
- 不包含 `tests/douyin-integration/live-validation/`、历史 `dist/`、机器验收 JSON、真实媒体或消息记录
- 安装后的文件属于目标 `~/.opencli/`，不回写 Skill 分发目录

`.gitignore` 约束 Git 候选文件，不替普通复制或第三方压缩工具过滤工作树。没有 Git 的设备只迁移已核验的干净分发包，不用本机运行目录重建发行源

## 安装到不同 AI

复制已核验分发包中的 `opencli/` 目录，保持目录名与 `name: opencli` 一致

| 宿主 | 常用位置 | 显式调用 |
|---|---|---|
| Codex / 跨客户端 | `~/.agents/skills/opencli/` | `$opencli` 或宿主技能菜单 |
| Codex 项目级 | `<project>/.agents/skills/opencli/` | `$opencli` |
| Claude Code | `~/.claude/skills/opencli/` | `/opencli` |
| Claude Code 项目级 | `<project>/.claude/skills/opencli/` | `/opencli` |
| OpenClaw 或其他 Agent | 宿主配置的 skills 目录 | 由宿主菜单或 skill 工具决定 |

Agent Skills 规范不规定唯一安装目录，实际扫描路径以宿主文档为准。云端或沙箱 AI 看不到本机目录，需要上传干净包、通过插件安装或由宿主挂载，不能只给一个本机绝对路径

目标已经存在同名 Skill 时先比较、备份并确认替换，不长期同时暴露两份 `opencli`。安装 Skill、安装官方 CLI、部署定制适配器是三个独立步骤，分别按用户授权执行

## 触发与资源解析

显式调用由宿主定位 Skill；隐式调用通常先只加载 `name` 和 `description`，匹配任务后再读取正文。这不是自动运行脚本，description 不会自己执行版本检查或安装

- 命中 OpenCLI、抖音、QQ/NapCat、Telegram 用户账号及微信相关任务后，先读 SKILL.md，再按路由读取所需指南
- 通用 Telegram Bot API、Discord API 或普通网页抓取不因为平台名就匹配本 Skill
- 不一次加载整个 references、assets、测试记录或源码树

资源相对 `SKILL.md` 的父目录解析，执行时转换为绝对路径。例如 `references/qq.md` 对应当前 Skill 根下的同名文件，不相对参考文档或终端工作目录猜测

`SKILL_ROOT` 不是宿主保证存在的环境变量。使用 shell 示例前在同一执行环境赋值并引用路径；PowerShell 用适合该 shell 的调用方式，不照抄 Bash 语法

## 验证与维护

先使用已有校验器检查 frontmatter；没有校验器时先征得依赖安装授权，不因为校验文档而静默联网安装。官方参考工具入口为：

```bash
agentskills validate "$SKILL_ROOT"
```

该入口来自 `skills-ref` 包。还需检查名称与目录一致、直接导航有效、脚本与清单存在、归档边界正确；格式通过不等于 AI 实际操作或平台业务验收通过

移动 Skill 不要求重装已一致的用户适配器。仅改指引不重建 bundle；修改适配器源码时再运行相应回归、构建、比较差异并部署。维护源与目标用户运行副本不得混用

## 官方规范

- [Agent Skills Specification](https://agentskills.io/specification)
- [Adding Skills Support](https://agentskills.io/client-implementation/adding-skills-support)
- [Codex Skills](https://developers.openai.com/codex/skills)
- [Claude Code Skills](https://code.claude.com/docs/en/skills)

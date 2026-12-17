# 11git-skill 开发与维护指南

## 1. 仓库定位与收录边界

- 本仓库是**公开仓库**，用于托管个人自研、深度二开或需固定版本的 Agent Skill（面向 Codex / Claude Code / OpenClaw）。
- **不重复收录官方/市场活跃维护的 Skill**：如 `lark-doc`、`lark-shared`、`ui-ux-pro-max`、`skill-vetter`、`pua` 等已有上游持续维护的 Skill，统一通过 Magpie Library 订阅原仓库，不纳入本仓库自行维护。
- 每个一级目录对应一个独立 Skill，必须包含 `SKILL.md`；不创建指向仓库外部的软链接。

## 2. 开发与提交红线

- **禁止外部软链接**：仓库内所有 Skill 必须是实体目录，确保他人 `git clone` 后立即可用。
- **禁止嵌套 `.git`**：从独立本地 Git 仓库导入 Skill 时，必须剥离其 `.git/`，不引入子模块或嵌入式 Git 仓库。
- **禁止敏感信息与运行产物入库**：提交前确保无 API Key / JWT / Token / Cookie、无 `.env*` / `keys.json`、无 `.venv*` / `__pycache__` / `node_modules` / `*.log` / 测试大体积产物。
- **禁止本机绝对路径泄露**：文档、示例与脚本中不得残留 `/Users/<name>/...` 或 `/Volumes/...` 等本机路径，统一改用相对路径或占位符（测试中的防泄露断言除外）。
- **文档边界**：不在各 Skill 子目录内擅自新增或改写 `README.md`（除非明确要求）；仓库根目录 `README.md` 作为总索引，增删 Skill 或核心能力变动时同步维护。
- **改动确认与回滚**：修改或删除本地文件前先说明方案并征得确认，保持改动最小化并确保可通过 `git revert` 清晰回滚。

## 3. 外部 Skill 复刻（单向发布）4 步流程

外部独立开发的 Skill 不做自动同步脚本、不写死本机绝对路径；需要发布到本仓库时，由用户提供源路径，严格按以下 4 步执行：

1. **干净覆盖导入（带 `--delete`）**
   - 源目录含 `.git`：先用 `git -C <源路径> ls-files -z --cached --others --exclude-standard` 生成有效文件清单，再用 `rsync -a --delete --from0 --files-from=...` 覆盖到 `<skill>/`，天然复用源仓库 `.gitignore` 并剥离 `.git`。
   - 源目录无 `.git`：使用 `rsync -a --delete` 同步，显式排除 `.git/`、`.venv*`、`__pycache__/`、`*.py[cod]`、`node_modules/`、`.DS_Store`、`*.log`、`.env*`、`keys.json`、`cookies*` 等产物。
2. **入库前 4 项安全检查**
   - 检查是否存在嵌套 `.git` 或外部软链接；
   - 检查单文件体积（重点关注 `>5 MB` 的媒体/压缩包/测试残留）；
   - 扫描本机绝对路径（`/Users/`、`/Volumes/`）；
   - 扫描密钥与凭据形态（JWT、`sk-`、`fc-`、`ghp_`/`github_pat_`、`AKIA`、私钥头等）。
3. **Git Diff 核对**
   - 执行 `git status` 与 `git diff --stat`，确认增删文件与预期一致后再提交。
4. **同步根目录索引**
   - 如涉及新增、删除 Skill 或能力摘要变更，同步更新根目录 `README.md` 与本文件第 4 节索引表。

## 4. Skill 开发源索引

> 下表中的外部路径均采用**相对本仓库根目录**的约定路径；实际同步时以用户当次提供的路径为准。

| Skill | 维护类型 | 外部开发源（相对路径） | 维护注意事项 |
| --- | --- | --- | --- |
| `opencli` | 深度二开（外部开发 → 单向导入） | `../opencli-claw/opencli` | 源目录自有本地 `.git`（仅作本地版本管理，不推送）；抖音适配器源码在源目录 `assets/douyin-chat-adapter/additions/` 与 `runtime/`，`bundle/` 为构建产物勿手改，`upstream/` 与 `vendor/` 为锁定来源；导入时必须过滤 `tests/` 下大体积验证产物并剥离 `.git`。 |
| `session-context` | 自研 / 持续迭代 | `../agent/session相关技能/session-context`（可选参考） | 高信息密度跨端（Claude Code / Codex）会话交接 Skill；注意文档示例不保留本机绝对路径。 |
| `mining-session-skills` | 自研 / 配合工具链 | `../agent/session相关技能/mining-session-skills`（可选参考） | 基于导出的会话 Markdown 挖掘高频摩擦点并提炼 Skill；迭代脚本时同步跑 `scripts/test_extract_session_signals.py`。 |
| `skill-creator-full` | 二开 / 工具套件 | `../agent/skill-creator-full`（可选参考） | 覆盖 Skill 创建、评测（`eval-viewer`）与描述优化；注意勿提交 `scripts/__pycache__/` 与临时 eval 产物。 |
| `smart-search-cli` | 自研 / 二开（外部开发 → 单向导入） | `../search/smartsearch/skills/smart-search-cli` | 配套本地 `smart-search` CLI 的检索与调研 Skill；外部改完后按 4 步流覆盖导入，勿混入本机配置、API Key 或临时输出文件。 |
| `translation-service` | 自研（仓库内直改） | 本仓库内直接维护 | 多渠道翻译路由（DeepLX / GoogleTrans / SiliconFlow）与格式/术语保护；禁止提交真实 API Key、`.env` 及 `__pycache__`。 |
| `huashu-md-html` | 留存参考 / 按需二开 | 上游 `alchaincyf/huashu-md-html`（MIT） | Markdown / HTML / DOCX 多向流水线；`examples/output/*.html` 中的样式表引用需保持相对路径 `../../templates/<theme>/theme.css`。 |

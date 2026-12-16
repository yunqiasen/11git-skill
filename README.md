# 11git-skill

面向 Codex / Claude Code / OpenClaw 的个人 Skill 集合仓库，每个一级目录为一个独立 Skill。

## Skill 目录一览

| Skill | 简介 | 主要适用场景 |
| --- | --- | --- |
| [`huashu-md-html`](./huashu-md-html/SKILL.md) | Markdown / HTML / DOCX 多向文档流水线（支持 markitdown、Pandoc 多主题模板、html-to-markdown、python-docx） | 文件或网页转 Markdown、Markdown 生成定制 HTML 或出版级 DOCX |
| [`lark-doc`](./lark-doc/SKILL.md) | 飞书云文档（Docx / Wiki，v2 API）读写、编辑与媒体附件操作（基于 `lark-cli`） | 读取、创建、更新飞书/豆包云文档及插图下载 |
| [`lark-shared`](./lark-shared/SKILL.md) | `lark-cli` 通用初始化、登录鉴权、`--as` 身份切换与权限排错规范 | 配合 `lark-doc` 等飞书 Skill 做认证和排错 |
| [`mining-session-skills`](./mining-session-skills/SKILL.md) | 从已导出的 Claude Code / Codex 会话中挖掘高频摩擦点，提炼可复用 Skill 方案 | 会话复盘、判断新建/更新/复用 Skill |
| [`opencli`](./opencli/SKILL.md) | OpenCLI 适配器调度与安装指南（覆盖抖音作品/评论/群聊、QQ/NapCat、Telegram、微信公众号/视频号、Browser Bridge） | 通过 OpenCLI 采集多平台数据或维护适配器 |
| [`pua`](./pua/SKILL.md) | 通用反摆烂激励与系统化排错方法论（强调穷尽排查、先查后问、端到端交付） | 复杂排错、反复失败或需要强主动推进的任务 |
| [`session-context`](./session-context/SKILL.md) | 高信息密度、跨客户端（Claude Code / Codex）的会话交接摘要生成器 | 压缩上下文、保存检查点、跨会话无缝续接 |
| [`skill-creator-full`](./skill-creator-full/SKILL.md) | Skill 创建、封装、评估（eval / benchmark）与触发描述优化全流程工具 | 从零编写 Skill、将项目/MCP 封装为 Skill、优化触发率 |
| [`skill-vetter`](./skill-vetter/SKILL.md) | Skill 安装前安全审计协议（检查恶意代码、权限越界、typosquat 与风险信号） | 安装第三方 Skill 前的安全审查 |
| [`translation-service`](./translation-service/SKILL.md) | 中英双向多渠道翻译路由（DeepLX / GoogleTrans / SiliconFlow），支持长文本分段与格式/术语保护 | 翻译 Markdown、YAML、HTML、文档正文及批量文件 |
| [`ui-ux-pro-max`](./ui-ux-pro-max/SKILL.md) | Web 与移动端 UI/UX 设计知识库（含样式、配色、字体、图表与 10 种主流前端栈规范） | 页面与组件设计、设计系统选型、UI/UX 代码审查 |

## 使用方式

1. 克隆本仓库到本地：
   ```bash
   git clone https://github.com/yunqiasen/11git-skill.git
   ```
2. 按需将对应 Skill 目录复制到你使用的 Agent Skill 目录（例如 `~/.codex/skills/`、`~/.claude/skills/` 或 `~/.agents/skills/`）。
3. 每个 Skill 的具体依赖、配置项与触发规则请查看其目录内的 `SKILL.md`。

## 许可证

- 本仓库整体及原创内容采用 [GNU AGPL-3.0](./LICENSE) 协议：任何修改、再分发或作为网络服务提供衍生版本，均须保留版权与许可声明，并以相同协议公开完整源代码。
- 仓库内收录的部分第三方 Skill 或上游组件（如 `huashu-md-html`、`pua`、`opencli` 内置上游模块等）仍遵循其目录内各自声明的原始开源许可证。

---
name: opencli
description: "通过 OpenCLI 安装、检查和调用网站及本地工具适配器，含抖音内容下载、用户作品范围、默认一级评论去噪、可选回复和群聊，以及 QQ/NapCat、Telegram 用户账号、微信公众号、视频号与 Browser Bridge。Use this skill when the user names OpenCLI, opencli browser/douyin/qq/wechat-channels, needs to migrate legacy opencli tg calls, asks to install or troubleshoot these adapters, collect Douyin works/comments/group history, or develop an OpenCLI adapter. Also use for QQ/NapCat group messages, Telegram user-account history/export, and WeChat official-account or Channels workflows through OpenCLI. Do not trigger for generic Telegram Bot API, Discord API, ordinary web scraping, or unrelated CLI development."
---

# OpenCLI 使用指南

本 Skill 是调用与安装调度器，官方 OpenCLI CLI 另行安装；加载 Skill 不会自动部署适配器或执行网站操作。Skill 资源目录与用户运行目录 `~/.opencli/clis/` 不能混用

## 先定位，再按需执行

1. 从宿主提供的本次 `SKILL.md` 路径确定 `SKILL_ROOT`，解析符号链接；它不是预设环境变量。所有资源路径相对该目录解析，执行前转换为正确引用的绝对路径
2. 根据下表只读相关文档，不一次加载全部 references、源码或测试资料。迁移宿主或制作干净分发包时读 [移植指南](references/portability.md)
3. 执行已有命令前查现场 `opencli <site> <command> --help`；未知命令先查 `opencli list`，以实时帮助为准
4. 安装、迁移或排错时检查 `opencli --version`，同一会话不重复检查。本 Skill 以 **OpenCLI 2.0.x**（实际验证 2.0.2）为验证基线；其他版本先核对兼容性，不自动升级或降级
5. 只有用户询问更新或明确要求升级时才查询远端版本，设置短超时；流程见 [升级指南](references/upgrade.md)。普通读取任务不为版本检查额外联网、重装或重启

## 命令发现与结果

用 `opencli list QUERY --site SITE --limit 20` 缩小范围；返回 `data.commands`、`data.total` 和可选 `data.nextOffset`。存在 `nextOffset` 时用 `--offset` 继续，不能把第一页当作全部命令；详细参数查具体命令帮助

## 按任务加载

| 任务 | 权威指南 |
|---|---|
| 安装给其他 AI、迁移 Skill、触发和安全分发 | [portability.md](references/portability.md) |
| 抖音适配器安装、升级、构建、回滚 | [douyin-maintenance.md](references/douyin-maintenance.md) |
| 抖音作品/用户资料、范围遍历、下载、图集、评论 | [douyin-content.md](references/douyin-content.md) |
| 抖音群聊列表、历史、监听、搜索、导出 | [douyin-chat.md](references/douyin-chat.md) |
| Browser Bridge 网页操作 | [browser.md](references/browser.md) |
| 旧 Electron 工作流与 v2 移除边界 | [electron.md](references/electron.md) |
| 微信公众号搜索、下载、草稿 | [weixin.md](references/weixin.md) |
| 微信视频号登录、草稿和发布 | [wechat-channels.md](references/wechat-channels.md) |
| QQ / NapCat 安装、配置及用户消息 | [qq.md](references/qq.md) |
| Telegram 用户账号安装、登录、代理 | [tg-install-auth.md](references/tg-install-auth.md) |
| Telegram 群频道、同步、监听、导出 | [tg-data-workflows.md](references/tg-data-workflows.md) |
| Telegram 排错、FloodWait、升级卸载 | [tg-troubleshooting.md](references/tg-troubleshooting.md) |
| 管 adapter / profile / daemon / plugin / auth | [management.md](references/management.md) |
| 命令报错、空结果或非零退出 | [troubleshooting.md](references/troubleshooting.md) |
| 选择站点策略 | [adapter-strategies.md](references/adapter-strategies.md) |
| 开发 JavaScript / YAML 适配器 | [adapter-author.md](references/adapter-author.md) |
| CLI 升级、同步上游、切官方版 | [upgrade.md](references/upgrade.md) |

`assets/` 保留安装器、源码、锁定资源和 bundle；其中 README 与旧文档路径仅作兼容导航，不再维护第二套安装步骤

## 安全和调用边界

- 不修改官方 npm 核心来加载定制适配器；修复回到维护源，构建、验证后再部署，不能只改运行副本
- 只执行用户授权的读取或写入。安装、升级、覆盖、发送、发布、删除等操作需要对应授权；询问用法或修改 Skill 不等于授权安装
- 不在命令行、stdout、日志或分发包中放 Cookie、token、session。抖音 `auth-sync` 仅在明确授权后读取选定 profile 的 douyin.com 会话
- 遇到登录墙、验证码、权限不足或限流停止相关采集，保存部分结果；不代答验证码，不换账号、代理或通道绕过访问控制
- 结构校验、依赖健康和离线测试不证明网站账号已可用；空数组、部分结果或只取得地址不代表完整成功
- 默认不并行发起同账号的多个采集任务。请求间隔只约束单任务时，不将其描述为全局限速或免风控保证

### 结果信封（v2）

命令默认输出 JSON `{ok:true,data:...}`；失败时返回非零退出码和 `{ok:false,error:{code,message,hint?,...}}`，诊断日志走 stderr。返回业务数组的命令由 CLI 加信封，适配器不自行双包。空成功结果与执行失败不同——先看退出码，再看 `ok` 字段

写入操作返回 `error.outcome` 为 `unknown` 时，**先检查受影响的状态再决定是否重试**，不盲目重复写入。`--help -f json` 用于获取结构化帮助；help、version、completion 保留各自格式

## 安装与适配器部署

以下路径均相对当前 `SKILL_ROOT`。官方 CLI 已兼容时直接复用，不自动安装另一份官方 Skill 覆盖本定制版

| 目标 | 随包入口与部署范围 |
|---|---|
| 抖音增强 | `assets/douyin-chat-adapter/scripts/install.py`；完整用户层适配器，按 `assets/douyin-chat-adapter/bundle/douyin-enhanced-manifest.json` 校验 |
| QQ / NapCat | `assets/qq-adapter/install.py`；只部署 QQ 适配器，NapCat 后端另行配置 |
| Telegram 用户账号 | 原生 `tg` 命令与 [Telegram 指南](references/tg-install-auth.md)；不套用抖音安装器 |
| 微信公众号 / 视频号 | 官方内置 `weixin` / `wechat-channels`；不构造不存在的安装脚本 |

执行顺序：

1. 读对应维护指南、构建清单和当前安装器 `--help`，检测已有 CLI、解释器和工具；首次安装前不调用尚未注册的增强命令，`status` 等放在安装成功之后
2. 比较已安装文件与期望构建。完全一致就跳过；有差异先保留有效修改，不因命令存在就认定已更新，不默认使用 `--force`
3. 抖音安装要求 Node.js 20.18.1+、Python 3.12+、FFmpeg/ffprobe；复用健康隔离解释器，仅在明确授权后安装锁定依赖，不擅自安装系统工具
4. 抖音和 QQ 先用安装器的 `--dry-run` 只读预检；首次安装不加 `--force`，只有确认差异并取得替换授权后才追加该选项。Telegram 按原生 tg 的安装指南处理
5. 安装后检查命令注册、文件哈希及本机状态，再按授权验证少量业务请求。失败先核对配置、后端、登录与内容权限，不无依据重装或重启

`~/.opencli/clis/` 是默认运行位置，不是 Skill 路径；隔离验证使用隔离 HOME 下的 `.opencli`。卸载、恢复和上游同步按维护指南操作，保留采集成果

## 抖音调用约定

一套 `opencli douyin` 命令整合 TikTokDownloader 内容内核与 Browser Bridge 群聊，不要求调用方另开下载器

- 内容入口：`video-detail`、`user-info`、`user-works`、`download`、`comments`、`comments-clean`
- 群聊入口：`chat-list`、`chat-history`、`chat-watch`、`chat-search`、`chat-export`
- 准备入口：`status`、`config`、显式授权的 `auth-sync`；参数查实时帮助
- 评论默认只抓一级并执行 B 去噪；用户明确需要二级时才加 `--replies`。`--all` 和回复预算不会隐式开启回复
- 原始、清洗结果和过滤原因分别保存；二级评论未完成真实整流程验收，不默认承诺稳定可用
- 下载有整篇源视频就原样保存；只有图集时按顺序配乐成片，保留动态素材动作，不加平移、缩放或转场，标明直接下载或合成
- 用户作品范围先枚举固定清单；批量下载按媒体身份和文件校验去重，不以数量相同、作品 ID 存在或已取得地址代替完整性验证

自动化示例，替换 `AWEME_ID` 为目标作品 ID 或官方链接：

```bash
opencli douyin comments AWEME_ID --limit 25 --with-meta -f json
```

先检查退出码与顶层 `ok`，再取 `data`：默认是评论行数组；`--with-meta` 时用 `data[0]` 读取 `items`、统计、请求计数、产物和回执。检查 `data[0].completeness.range_complete`，`source_exhausted=false` 仅表示完成所选范围；失败从 stdout 的 `error.hint` 中读取 `任务回执：<路径>`，该提示可缺省，不假定公开错误有 `error.receipt`，不连续重跑

## 浏览器与其他后端

- 浏览器链路为 OpenCLI、daemon、Browser Bridge 扩展；需要时设置 `OPENCLI_BROWSER_BACKEND=bridge`，从 `opencli profile list` 选择实际 connected 的 profile，不硬编码设备名称
- 浏览器页面命令使用 `opencli browser <command> --session NAME`，复用同一 session；元素 `[N]` 每次快照重新分配，不跨快照复用。`--session` 是 flag，不是位置参数
- 原生 Chrome 管理使用 `opencli browser chrome describe [method]` 和 `opencli browser chrome call <method> [args]`，无需 session；用 Chrome 返回的数字 ID，不硬编示例值
- `opencli doctor` 的扩展未连接不影响所有命令；PUBLIC/LOCAL 可不依赖扩展，按具体策略判断
- QQ 使用用户层适配器和 NapCat OneBot v11；Telegram 通过原生 `tg` 调用 tg-cli/MTProto 用户账号，不是 Bot API
- 用户没要求安装或发消息时，不顺手部署后端或执行写入；视频号保存草稿、人工确认模式也会上传内容，不是只读预检

## 开发约束

先用 `opencli list` 检查已有命令，再按策略选择 PUBLIC、COOKIE、INTERCEPT、UI 或 LOCAL，复用现有组件

- 用 `cli({...})` 从 `@jackwener/opencli/registry` 注册，不用 `export default` 代替
- `func` 返回业务对象或数组，由 CLI 加 JSON 信封 `{ok:true,data:...}`，适配器不双包；本项目增强命令继续使用行数组，本地和浏览器函数分别接收 args、page 与 args
- 错误抛 `CliError`（来自 `@jackwener/opencli/errors`），OpenCLI 据此映射到正确退出码和 `{ok:false,error:{code,message,hint?}}`
- 适配器开发使用 `opencli adapter init <site>/<name>` 生成脚手架、`opencli adapter check <site>/<name>` 结构校验、`opencli adapter test <site>/<name> --args '<json>'` 执行验证；`adapter test` 执行真实命令，可能产生写入
- `adapter eject <site>` 复制官方适配器到本地修改，`adapter reset <site>` 恢复官方版
- 抖音源码在资产目录的 `additions/` 与 `runtime/`；`upstream/`、`vendor/` 是锁定来源，`bundle/` 是安装产物，不手改镜像
- 变更后跑对应测试；修改运行代码再完整验证和隔离安装，纯文档变更不重建 bundle。开发记录、真实数据和旧压缩包不混入分发内容

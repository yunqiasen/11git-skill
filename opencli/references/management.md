# 管理命令详解

何时读：用户想本地覆盖官方适配器、管理 Chrome profile、操作 daemon、装插件、检查登录状态

管理命令也默认返回 `{ok,data}` 信封。安装、覆盖、删除、profile 重命名或切换、会话刷新和 daemon 重启需要对应授权，不作为普通读取任务的附带操作

## 本地覆盖官方适配器（adapter）

- `adapter eject <site>` 复制官方适配器到 `~/.opencli/clis/<site>/` 做本地修改
- `adapter reset <site>` 删除本地覆盖，恢复使用官方版
- `adapter status` 查看哪些适配器有本地覆盖
- `adapter init <site>/<name>` 在 `~/.opencli/clis/` 生成适配器脚手架
- `adapter check <site>/<name>` 结构校验，不执行适配器（不支持 `-f/--format`）
- `adapter test <site>/<name> --args '<json>'` 执行适配器并可选对比 fixture；**执行真实命令，可能产生写入**

典型场景：官方适配器选择器过时返回空，先 eject 本地修，等官方修好再 reset

## OpenCLI Browser Bridge Profile

目标设备可能使用 Chrome、Chromium 或带兼容扩展的浏览器。不要写死 profile 名称；先读取实时列表，再选择 connected 的 profile

- `profile list` 列出已连接 profile
- `profile rename <contextId> <name>` 给 profile 起本地别名
- `profile use <name>` 设为默认 profile

只有一个 profile 时自动选用，无需手动设

## OpenCLI Daemon

OpenCLI Browser Bridge 扩展通过 daemon 接收命令：

- `daemon status` 看 PID、uptime、内存、扩展连接状态
- `daemon restart` 重启 daemon（升级 CLI 后或 doctor 报异常时用）
- `daemon stop` 优雅停止

## 插件（plugin）

- `plugin install <source>` 从 Git 安装插件
- `plugin uninstall <name>`
- `plugin list` 列出已安装插件
- `plugin update [name]` 更新单个或 `--all` 全部
- `plugin create <name>` 创建插件脚手架

## 登录状态（auth）

- `auth status` 查看各站点登录状态
- `auth refresh` 触发已登录站点的会话刷新

## 内置 Skill 内容（skills）

- `skills list` 列出内置 opencli-* skill
- `skills read <skill> [path]` 读取 skill 的 SKILL.md 或 reference 文件，`-f plain` 输出纯文本

## 约定审计（convention-audit）

- `convention-audit <site>` 扫描适配器的 agent-native 约定违规
- `--strict` 有违规时返回非零
- `-f table|json|yaml` 选择输出格式

## 外部 CLI

v2 已移除 `external install/register` 命令。旧版的 `opencli external` 和 `opencli register` 不再存在。需要纳入外部工具时，编写本地适配器或使用 `adapter init` 创建新 site

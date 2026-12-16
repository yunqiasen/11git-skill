# QQ / NapCat 安装与调用

何时读：安装 QQ 用户层适配器、配置 NapCat 端点、读取 QQ 消息，或排查连接

## 接入边界

OpenCLI QQ 适配器调用 NapCat 的 OneBot v11 HTTP API，不负责启动 QQ、安装 NapCat、注入客户端或切换账号。目标设备的 QQ 和 NapCat 必须已按该系统的官方方案运行

本 Skill 只部署 `~/.opencli/clis/qq/` 中的适配器；源码来自 `$SKILL_ROOT/assets/qq-adapter/`。`SKILL_ROOT` 从实际加载的 `SKILL.md` 解析，不是环境预设路径

- 复用兼容的 OpenCLI 和 Node.js 20.18.1+，不因查看用法而重装
- 安装器只使用 Python 3 标准库，不在 Skill 目录安装依赖
- NapCat HTTP 端点、QQ 账号和客户端路径属于目标设备，不能从开发机器照抄
- 安装、覆盖、修改配置和远端写入需要对应的明确授权

## 预检与首次安装

以下 Bash 示例由 AI 将 `SKILL_ROOT` 和 `PYTHON` 设置为现场绝对路径后执行；`PYTHON` 是可用的 Python 3 解释器。PowerShell 使用 `&` 调用解释器并用 `Join-Path` 解析同一资源，不照抄 Bash 变量语法

```bash
"$PYTHON" -B "$SKILL_ROOT/assets/qq-adapter/install.py" --help
```

```bash
"$PYTHON" -B "$SKILL_ROOT/assets/qq-adapter/install.py" --dry-run
```

预检只显示源、目标、文件数量和目标是否存在，不连接 NapCat，也不验证账号。先比较已有文件与随包源码，一致则跳过；有差异先保留有效修改

首次安装获得授权后执行，不带强制覆盖参数：

```bash
"$PYTHON" -B "$SKILL_ROOT/assets/qq-adapter/install.py"
```

已有适配器时安装器默认拒绝覆盖。只有确认差异并获得替换授权后才追加 `--force`；它会先备份旧目录再替换完整文件集。`--no-verify` 仅用于明确要求跳过校验的情况，不作为默认选项

默认运行目录是目标用户的 `~/.opencli`。OpenCLI 2.0.x 从 HOME 下的 `.opencli/clis/` 发现用户适配器；隔离验证保持此布局，不把任意复制目录或 Skill 根目录称为已集成

## 配置 NapCat

优先级为 `NAPCAT_BASE` / `NAPCAT_ENDPOINTS` 环境变量、`~/.opencli/qq-napcat.json`、本机回环地址候选端口

配置结构：

```json
{
  "base": "http://127.0.0.1:5700",
  "token": "",
  "timezone": "auto",
  "timeoutMs": 15000
}
```

端口以目标设备实际配置为准。NapCat 配置了 token 时通过私有配置或已注入的 `NAPCAT_TOKEN` 提供；不把真实值写进命令行、日志、报告或源码，创建私有文件时限制权限

临时选择不含凭据的端点：

```bash
NAPCAT_BASE=http://127.0.0.1:5700 opencli qq status
```

多个本机端点可用 `NAPCAT_ENDPOINTS` 传入逗号分隔的地址。不要扫描未授权网络，也不自动更换账号绕过权限

## 安装后验证

```bash
opencli adapter check qq
```

```bash
opencli qq --help
```

获得账号读取授权后检查在线状态和实际身份：

```bash
opencli qq status -f json
```

```bash
opencli qq me
```

```bash
opencli qq groups --limit 0 -f json
```

`status` 返回实际端点、在线状态和登录账号；结构校验通过不能代替这些业务检查。`groups` 同时提供群名和当前账号的本地群备注，按现场结果选择目标群

## 读取、监听与导出

先查目标命令的实时 `--help`，确认用户授权的群、时间范围和产物目录。下列相对输出路径应在用户选择的工作目录执行，不写入 Skill 源码

```bash
opencli qq history GROUP_ID --count 100 --from-time 2026-10-01 --to-time 2026-10-02 -f json
```

```bash
opencli qq search GROUP_ID 关键词 --scan-count 500 --count 50 -f json
```

```bash
opencli qq images GROUP_ID --scan-count 500 --count 20 --download-dir ./qq-images -f json
```

```bash
opencli qq watch GROUP_ID --duration 300 --interval 2 -f json > ./qq-watch.json
```

时间默认使用目标设备本地时区，可用 `NAPCAT_TIMEZONE` 指定。`friends`、`group-members` 等命令按实际帮助调用；受扫描预算限制的结果不等于全部历史

## 写入与排错

修改群备注需要明确目标及内容，并使用命令自带确认选项：

```bash
opencli qq group-remark GROUP_ID '用途说明' --confirm_remote
```

`send-msg`、`send-group`、`recall` 同样属于远端写入，只有用户明确要求对应操作后才查询参数并执行，不作为安装自检

排错依次检查 QQ 是否登录、NapCat 是否运行、HTTP 地址和 token 是否匹配。可查看 `opencli qq config` 的配置诊断，避免将敏感字段写入报告；端点错误修配置，不通过重启 QQ 或强制重装来碰运气

QQ 安装路径、注入方式和账号由 NapCat 管理；适配器故障不构成关闭客户端、抢前台或更换账号的授权

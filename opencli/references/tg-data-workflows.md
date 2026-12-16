# Telegram / tg-cli 数据工作流

何时读：列出用户账号的群或频道、同步历史、监听、搜索、统计、导出或发送消息

先确认用户授权的账号、会话、时间范围和输出位置，参数以现场 `--help` 为准。安装登录见 [认证指南](tg-install-auth.md)，故障见 [排错指南](tg-troubleshooting.md)

下文延续 tg-cli 0.6.x 的验证约定：`--json` 输出使用 tg 自身信封 `{"ok": true, "schema_version": "...", "data": ...}`，先检查退出码和 `ok`，再读取 `data`，不能把根对象当数组，也不要将它与 OpenCLI 的信封格式混淆

## 会话与范围

```bash
tg chats --json
```

```bash
tg chats --type group --json
```

`--type` 可按帮助选择 group、supergroup、channel 或 user，分别对应普通群、超级群、广播频道、私聊及机器人会话

```bash
tg info CHAT --json
```

`CHAT` 支持名称、`@username` 或数字 ID；有重名或部分匹配时使用返回的 ID，不自动扩大到其他聊天

本地库主要保存 chat_id、群名、msg_id、发送者 ID/名称、文本和时间戳。tg-cli 0.6.0 不下载图片、视频或文件，也没有群成员清单命令；纯媒体及编辑、删除事件不属于完整归档范围

## 历史与增量同步

拉取指定聊天最近 N 条并写入本地库：

```bash
tg history CHAT -n 1000 --json
```

只取本地最新消息之后的新消息：

```bash
tg sync CHAT -n 5000 --json
```

用户授权多个会话时先限制小范围：

```bash
tg sync-all --max-chats 5 --delay 1 --json
```

只有明确需要全部会话时才取消会话数量限制：

```bash
tg sync-all --delay 1 --json
```

`refresh` 与 `sync-all` 使用同一套全 dialogs 增量逻辑，不是只读查询：

```bash
tg refresh --delay 1 --json
```

### 历史深度

- `sync-all` 首次遇到某个聊天时，tg-cli 0.6.0 内部最多取最近 500 条
- 后续 `sync` / `sync-all` 只取比本地最大消息 ID 更新的消息
- 调大 `sync-all -n` 不会自动补齐更老历史
- 需要更深历史时，显式选择聊天并增大 `history` 的数量，聊天之间保留间隔

```bash
tg history CHAT -n 5000 --json
```

不把取到 N 条等同于全部历史；遇到权限、登录或限流停止相关任务，不切换账号规避限制

## 实时监听

用户明确要求监听全部新消息时执行：

```bash
tg listen --persist
```

只监听指定会话：

```bash
tg listen CHAT_A CHAT_B --persist --retry-seconds 5
```

长期监听器和其他联网命令不要同时复用同一个 Telethon session。独立监听 session 的示例：

```bash
TG_SESSION_NAME=tg_listener tg listen --persist
```

新 session 首次启动需要用户再次登录，消息仍默认进入同一 messages.db。不能为一次历史查询自动新建账号会话或启动长期监听

## 本地搜索

```bash
tg search "关键词" -n 100 --json
```

```bash
tg search "关键词" --chat "群名" --hours 24 -n 100 --json
```

```bash
tg search "正则表达式" --regex --json
```

多个关键词 OR 筛选：

```bash
tg filter "Rust,Golang,远程" --hours 48 --json
```

```bash
tg filter "关键词A,关键词B" --chat "群名" --json
```

查看最近消息：

```bash
tg recent --hours 24 -n 500 --json
```

```bash
tg recent --chat "群名" --hours 72 -n 1000 --json
```

```bash
tg today --json
```

只有用户要求刷新数据时才加 `--sync-first`，它会先联网同步：

```bash
tg search "关键词" --sync-first --sync-limit 1000 -n 100 --json
```

```bash
tg recent --sync-first --hours 24 -n 500 --json
```

不加 `--sync-first` 时，search、filter、recent、today、stats、top、timeline 只读本地 SQLite，不连接 Telegram

## 统计

```bash
tg stats --json
```

```bash
tg top --hours 168 -n 20 --json
```

```bash
tg timeline --hours 168 --by day --json
```

```bash
tg timeline --hours 24 --by hour --json
```

## 导出

导出读取本地 SQLite，不会自动联网补齐。将相对路径替换为用户选定的产物目录，不写入 Skill 源码

```bash
tg export CHAT --format text --output ./telegram.txt
```

```bash
tg export CHAT --format json --output ./telegram.json
```

```bash
tg export CHAT --format yaml --output ./telegram.yaml
```

```bash
tg export CHAT --format json --hours 24 --output ./telegram-today.json
```

通常先按授权增量同步，再在确有需要时补旧历史，之后用本地查询缩小范围并导出；不为每次总结重复拉全量

## 发送、编辑与删除

这些操作需要明确的目标、内容和写入授权，不作为安装或读取验证

```bash
tg send CHAT "消息内容" --json
```

```bash
tg send CHAT "回复内容" --reply MSG_ID --json
```

```bash
tg edit CHAT MSG_ID "新内容" --json
```

```bash
tg delete CHAT MSG_ID --json
```

```bash
tg delete CHAT MSG_ID_A MSG_ID_B --json
```

`purge` 只清理本地数据库，不删除远端消息，仍需用户确认删除范围：

```bash
tg purge CHAT
```

只有已确认范围并允许跳过交互确认时才使用其 `--yes` 选项。账号 session、原始消息与导出成果不进入分发包

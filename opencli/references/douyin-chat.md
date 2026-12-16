# 抖音群聊数据工作流

何时读：列出抖音会话、采集授权群历史、监听新增消息、搜索或导出本地数据

先查实时 `--help`，确认用户授权的群、时间范围和产物目录。安装见 [维护指南](douyin-maintenance.md)；Browser Bridge 需连接同一已登录 profile，登录墙、验证码、权限或限流错误时停止

示例中的相对输出路径应在用户选定的工作目录执行，不写入 Skill 源码

## 列出会话

```bash
opencli douyin chat-list --limit 200 --max-scrolls 60 --format json --window background --site-session persistent
```

输出含 `name`、`preview`、`time`、`unread`。`chat-history` 的群名直接复制 `name`，不手敲 emoji 或全角字符

## 采集历史

```bash
opencli douyin chat-history "群聊名称" --step 500 --settle-ms 350 --max-steps 400 --find-scrolls 80 --output ./group.jsonl --file-format jsonl --format json --window background --site-session persistent
```

流程是打开 `www.douyin.com/chat`，精确定位会话并等待消息列表加载，再从底部向顶部分段滚动，读取可见消息、稳定 React 键和虚拟索引，去重追加到 JSONL，按虚拟索引整理为旧到新

`--max-steps` 控制扫描预算，`--settle-ms` 控制页面等待。需要诊断时可追加 `--trace retain-on-failure`；trace 可能含页面私有数据，只留在目标设备的私有诊断目录，不加入分发包

## 持续监听

```bash
opencli douyin chat-watch "群聊名称" --duration 3600 --interval 10 --settle-ms 200 --find-scrolls 80 --format json --window background --site-session persistent
```

这是前台轮询进程，浏览器标签可以在后台。每轮固定到最新消息端，只读取最新可见窗口并追加到同一本地 JSONL；中断时保留此前数据。长期托管需用户明确要求，不因一次采集自动常驻

## 范围、回执与失败

`chat-history` 与 `chat-watch` 的 stdout 为 `{ok:true,data:...}`；默认 `data` 是消息行数组，加 `--with-meta` 后从 `data[0]` 读取 items、统计、完整性和 receipt。失败从 stdout 的 `error` 读取错误与回执提示，不能把错误信封当作消息行

- `all_history` 始终为 false，当前网页可访问范围不是平台全部历史
- 达到滚动预算返回非零及 partial/step_budget，已取消息仍保存
- 浏览器或页面中途异常保留快照、增量消息和 interrupted 回执，不能将失败当空结果
- 监听达到约定时长且最后一轮读取成功才正常结束；没有新消息不能证明新增分支已验收
- 列表未加载、未登录和持续为空分别报错；时间无法解析时保留原始显示值，不用采集时间替代
- 回执位于群聊数据目录的 tasks 子目录，原有 messages.jsonl、搜索和导出仍可用

## 本地搜索

```bash
opencli douyin chat-search "关键词" --group "群聊名称" --hours 72 --limit 100 --format json
```

搜索范围含群名、发送者、消息类型和内容，只查本地已保存数据，不回网页补抓历史

## 导出

```bash
opencli douyin chat-export ./group.md --group "群聊名称" --file-format md --format json
```

```bash
opencli douyin chat-export ./group.json --group "群聊名称" --file-format json --format json
```

```bash
opencli douyin chat-export ./group.jsonl --group "群聊名称" --file-format jsonl --format json
```

导出不会清空本地库。JSONL 每行一条记录，可按 `chat_name`、`timestamp`、`message_type` 分组后总结；不将其放进 Skill 包

## 数据字段

| 字段 | 含义 |
|---|---|
| `message_id` | React 消息键或 DOM 消息 ID，用于跨轮去重 |
| `virtual_index` | 虚拟列表位置，辅助排序和无 ID 消息去重 |
| `sender` | 页面可见发送者名称 |
| `timestamp` | 页面显示时间，可能为空 |
| `message_type` | text、group_notice、recalled、video、live、image、voice、file、sticker 等实际类型 |
| `content` | 纯文本、系统通知或带类型标签的可见内容 |
| `chat_name` | 所属会话 |
| `collected_at` | 本机采集时间 ISO 字符串 |
| `source` | 固定为 douyin-chat |

网页常显示相对时间或不显示每条消息的时间；空 `timestamp` 不等于采集失败，结合相邻日期和 `virtual_index` 处理

## 参数调整

| 情况 | 处理 |
|---|---|
| 群名找不到 | 从 `chat-list` 复制完整名称，按需要提高 `--find-scrolls` |
| 页面加载慢 | 提高 `--settle-ms`，不通过连续重试增加请求 |
| 历史覆盖不足 | 在授权范围内增加 `--max-steps`，必要时降低 `--step` |
| 消息区持续为空 | 区分未加载、登录失效和权限问题，再保留失败诊断 |
| 只看最近消息 | 使用 `chat-history` 的 `--latest-only` |

默认数据目录为目标用户的 `~/.opencli/data/douyin-chat/`，`DOUYIN_CHAT_DATA_DIR` 可选择其他数据目录；配置与成果不属于 Skill 源码

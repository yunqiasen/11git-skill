# OpenCLI 适配器发现与策略选择

何时读：判断某个任务是否有现成命令、是否需要浏览器登录，或为新适配器选择执行策略

## 先查当前能力

v2 的命令列表是分页索引，不是完整能力表。先用关键词或站点缩小范围：

```bash
opencli list comments --site douyin --limit 20
```

返回 `{ok:true,data:{commands,total,nextOffset?}}`；命令摘要含 `command`、`description`、`access`，不含完整参数与策略。存在 `nextOffset` 时传入 `--offset` 继续，不能把第一页数量当作站点全部命令

```bash
opencli douyin comments --help -f json
```

按结构化帮助的 `strategy`、`browser`、`access` 和参数判断；信息不足时读取实际适配器源码。不维护跨版本固定的站点数量或站点策略清单，以免把已删除的 Electron 命令当作现役能力

## 选择最简单的可用策略

| 策略 | 适用场景 | 需要核对 |
|---|---|---|
| PUBLIC | 公开 HTTP API | 返回结构、限流和访问权限 |
| COOKIE | 已登录浏览器内读取 | 实际连接的 profile 和用户授权 |
| INTERCEPT | 观察页面已发出的请求 | 请求来源、参数与响应，不伪造访问权限 |
| UI | 页面 DOM 或可访问性树交互 | 当前快照、元素定位、状态变化 |
| LOCAL | 本机 HTTP、文件、数据库或外部程序 | 路径、依赖、输入输出和本地权限 |

同一站点的子命令可以使用不同策略。PUBLIC/LOCAL 不依赖扩展不等于对应远端无需账号，也不等于操作只读；是否写入以 `access` 和实际行为判断

有稳定公开 API 时优先复用；需要登录或页面状态时使用合法的已授权会话。没有可靠 API 再使用语义 UI 交互，不固定为无限尝试的降级链路

## 本项目的组合

- 抖音内容内核、浏览器兼容和群聊各有执行路径，按 [内容指南](douyin-content.md) 与 [群聊指南](douyin-chat.md) 判断，不把一个策略标签代表全部能力
- [QQ](qq.md) 使用本机 NapCat HTTP 服务，仍需要 QQ 已登录且 NapCat 在线
- [Telegram](tg-install-auth.md) 使用原生 `tg`，不在 v2 的命令列表或 external Hub 中
- [Electron](electron.md) 桌面自动化已从 v2 移除，不能按旧列表调用

登录墙、验证码、权限不足或限流时停止相关操作，不换策略、账号或代理绕过。新适配器的实现和测试见 [开发指南](adapter-author.md)

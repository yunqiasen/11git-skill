# OpenCLI v2 浏览器工作流

何时读：使用 Browser Bridge 操作网页、检查网络、处理表单、读取内容或管理 Chrome 标签和分组

## 会话与输出

页面命令使用 `--session NAME`，不再把 session 放在子命令前。复用同一 session 保持页面状态，需要选择 profile 时从实际列表取得名称，再用 `--profile` 指定

```bash
opencli browser open https://example.com --session research
```

```bash
opencli browser state --session research
```

```bash
opencli browser close --session research
```

输出默认 `{ok:true,data:...}`，失败为 stdout 上的 `{ok:false,error:{code,message,hint?,...}}` 和非零退出码；诊断日志使用 stderr。先检查退出码与 `ok`，再消费 `data`，不要把空结果当失败或把失败当空数组

`network --follow`、`console --follow` 逐行输出 JSON 信封。写入返回 `error.outcome=unknown` 时先检查状态，不盲目重复操作

## 先定位再交互

读取 `state` 或 `find` 返回的当前元素引用，遇到导航、SPA 更新或过期引用后重新获取。以下 `REF` 替换为当次返回的值，不硬编码历史编号

```bash
opencli browser state --source ax --session research
```

```bash
opencli browser find --role button --name "Search" --session research
```

```bash
opencli browser fill --role textbox --name "Search" "关键词" --session research
```

```bash
opencli browser click REF --session research
```

```bash
opencli browser get value REF --session research
```

`fill` 替换文本并验证，`type` 模拟键入。React 受控输入、autocomplete 和 mask 可能改变结果，重要操作后再次读取。密码、验证码和 Cookie 不通过命令行填写或回显，由用户完成登录

| 需求 | 页面命令 |
|---|---|
| 导航与显示 | open、back、scroll、screenshot |
| 元素定位 | state、find，支持 ref、CSS 和语义定位；多匹配用 `--nth` |
| 交互 | click、dblclick、hover、focus、fill、type、check、uncheck、upload、drag、keys |
| 表单 | select 处理原生下拉，自定义弹层先点击触发器、重新取快照、再点击选项 |
| 读取 | get text/value/attributes/html 等，按实际帮助取值 |
| 等待 | wait selector/text/xhr/download/time |
| 弹窗 | dialog accept/dismiss，按用户授权处理 |
| 多标签 | tab list/new/select/close |

所有页面命令都带同一任务的 `--session`。`--tab` 使用 session 返回的页面身份，不是原生 Chrome 数字 tabId。上传、提交和原生浏览器状态修改需要对应授权

## 网络证据与静态分析

```bash
opencli browser network --session research
```

```bash
opencli browser network --detail RequestKey --session research
```

```bash
opencli browser network --filter "title,score" --session research
```

```bash
opencli browser network --static --session research
```

`RequestKey` 从本次结果取得。默认网络结果提供响应形状和请求键，`--detail` 读取缓存中的完整项，`--raw` 展示完整响应。完整请求、响应和 trace 可能包含私有数据，不上传或写进分发包

`--static` 用 Acorn 分析已加载脚本，返回端点候选和源码位置，不执行候选接口。检查 `analysisComplete`、遗漏脚本、解析错误与 `networkSource`；`EXPR` 表示未解析表达式。缓存结果与当前抓取要按实际来源区分

`--filter` 按字段路径做 AND 匹配，不是任意正则搜索。登录墙、验证码、权限不足或限流时停止，不通过重新播放请求绕过

## 页面诊断与长内容

```bash
opencli browser state --diagnostics --session research
```

```bash
opencli browser extract --chunk-size 8000 --session research
```

后续根据返回的分块位置继续读取，不固定假定第一页就是全文。`eval` 会在页面执行 JavaScript，可以改变状态；只读任务只使用不修改页面的表达式，不能把任意 eval 标为安全读取

```bash
opencli browser frames --session research
```

跨 iframe 操作先读取 frame 身份，再按 `eval --frame` 的帮助选择。敏感表单值不读取、不写进日志；有合适语义操作时不使用脚本强行提交

## 绑定用户现有标签

```bash
opencli browser bind --session research
```

```bash
opencli browser unbind --session research
```

绑定的 session 可以导航，但不允许新建、选择或关闭标签；`unbind` 释放绑定，不关闭用户标签。自有 session 的标签保留到 close 或空闲到期，窗口前后台由 `--window` 控制

## 原生 Chrome 管理

这些命令不需要 session，也不附加页面。先查询支持的方法、参数与实时权限：

```bash
opencli browser chrome describe
```

```bash
opencli browser chrome describe tabs.group
```

```bash
opencli browser chrome call tabs.query '[{}]'
```

创建分组、移动或关闭标签是状态修改。用户明确要求后，再使用 `describe` 返回的方法签名和查询得到的数字 ID 生成 `chrome call`；不照抄示例 ID。原生创建的标签和窗口会持久保留

对活动 OpenCLI session 标签或受管分组的修改可能返回 `managed_resource_conflict`，不要强行关闭或解绑。扩展不支持方法时按版本和能力排查，不自动降级到权限更大的通道

## 连接排查

查看 `opencli daemon status`、`opencli profile list` 和 `opencli doctor`，区分 daemon 版本过期、扩展断开和选错 profile。只有证据支持且已获授权时才重启 daemon 或更新扩展，不因某个站点空结果就重装

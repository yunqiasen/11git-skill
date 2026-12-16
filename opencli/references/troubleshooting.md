# OpenCLI v2 故障排查

何时读：命令不存在、返回异常、浏览器连接失败、安装不兼容或需要修复适配器

## 先确认失败类型

默认成功输出 `{ok:true,data:...}`；失败在 stdout 输出 `{ok:false,error:{code,message,hint?,...}}` 并返回非零退出码，stderr 是诊断日志。先保留完整信封和退出码，再按 `error.code` 判断，不只搜索 stderr 文本

- `{ok:true,data:[]}` 是成功的空结果，先核对查询范围、可见数据和权限，不直接改代码
- `error.outcome=unknown` 表示写入结果未知，先查看实际状态，避免重复发送、发布或删除
- `network --follow`、`console --follow` 是逐行 JSON，不按单个数组解析
- help、version、completion 保留自己的格式；站点结构化帮助可用 `--help -f json`，管理命令以其帮助支持的格式为准

## 退出码

| 退出码 | 处理 |
|---|---|
| 0 | 继续检查成功信封及业务完整性 |
| 1 | 命令执行失败，按具体错误和回执排查 |
| 2 | 参数或命令错误，查询当前帮助 |
| 66 | 命令显式报告无可用输入或结果，不等同于所有空数组 |
| 69 | 服务或浏览器连接不可用，检查后端 |
| 75 | 临时失败或限流，保留部分数据并遵守等待要求 |
| 77 | 登录、权限或验证码限制，停止相关采集 |
| 78 | 配置或依赖缺项，定位实际配置来源 |

具体语义以 `error.code` 为准。结构校验、依赖健康和登录状态不是同一件事

## v1 命令在 v2 失效

| 旧流程 | v2 处理 |
|---|---|
| 浏览器位置参数 session | 页面命令带 `--session NAME`，见 [浏览器指南](browser.md) |
| validate / browser init / verify | 使用 adapter check / init / test，见 [开发指南](adapter-author.md) |
| analyze / discover | 使用 browser state 的 `--diagnostics` 或 network 的 `--static` |
| external Hub 与 Telegram 转发 | 调用原生 `tg`，见 [Telegram 指南](tg-install-auth.md) |
| Electron 应用探测与桌面命令 | 已移除，见 [迁移边界](electron.md) |

先用 `opencli list QUERY` 和 `--site` 查当前命令，结果按 `nextOffset` 翻页；没有命令不代表需要安装最新 CLI，更不意味着要恢复已删除功能

## 浏览器连不上

```bash
opencli daemon status
```

```bash
opencli profile list
```

```bash
opencli doctor
```

按实际结果区分 daemon 未运行、版本过期、扩展未连接或 profile 不可用。升级 CLI 后只有发现旧 daemon 或相应连接问题时才按授权重启；不要关闭用户 Chrome、登出或重启其他应用

原生 Chrome 方法不支持时核对扩展版本与 `chrome describe` 的权限，不把旧扩展可连接当作具备全部新能力。Direct CDP 保留给 Chrome，不表示旧 Electron 命令可用

PUBLIC/LOCAL 命令可以不依赖扩展，不能因 doctor 报浏览器问题就认定所有命令失效。账号未登录、验证码或访问限制由用户处理，不更换账号、代理或通道绕过

`doctor` 列出 `adapterShadows` 时先识别来源：本项目抖音增强通过用户层覆盖官方同名命令，这是预期结构。不要为消除这条提示执行 `adapter reset` 或删除用户层目录，否则会移除定制功能

## 配置与依赖

- v2.0.2 要求 Node.js >=20.18.1，先查看实际版本，安装或切换运行时需用户授权
- `OPENCLI_DAEMON_PORT` 指定 daemon 端口；不照抄其他机器的进程或端口配置
- `OPENCLI_BROWSER_BACKEND` 区分已配置的浏览器后端；本 Skill 常规路径使用 bridge，不因失败自动切换
- 用 `--profile` 和 `--window` 明确目标与窗口模式，参数以帮助为准
- 抖音、QQ 安装问题回到各自的维护指南，先只读预检，再处理确切缺项，不擅自安装系统工具

## 用 trace 修复已确认的问题

只有排除登录、权限、验证码、限流和数据本来为空后，才判断 DOM 或 API 是否发生变化

1. 对已授权且结果可控的命令使用 `--trace retain-on-failure` 收集证据；写入结果未知时不能为拿 trace 盲目重跑
2. 从返回的错误、trace 元信息和诊断中取得实际 `summaryPath`，不假定固定设备目录或仅从 stderr 查找
3. 先读 summary，再按需读网络、页面和控制台证据；trace 不进入源码或分发包
4. 按 `adapterSourcePath` 定位来源。本项目适配器回维护源修改、测试和构建后部署，不只改用户运行副本，也不改官方 npm 核心
5. 用 `adapter check` 验证定义，再在授权范围内运行回归；`adapter test` 会执行真实命令，不是只读自检

不通过删除 fixture 断言、返回空数组或吞掉错误来让测试变绿。需要提交上游问题时先脱敏并取得发布授权，不自动上传日志

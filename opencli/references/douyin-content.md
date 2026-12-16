# 抖音作品、下载与评论工作流

何时读：作品或用户资料、指定范围遍历、批量下载、图集合成、评论及回复去噪

先查询目标命令的实时 `--help`；安装方式见 [维护指南](douyin-maintenance.md)，不要用本文示例假定适配器已经安装

## 准备与认证

```bash
opencli douyin status -f json
```

```bash
opencli douyin config -f json
```

用户明确授权同步当前抖音会话后，选择实际 connected 的 profile 调用 `auth-sync`。凭据只保存在目标用户私有文件，不让用户在命令行粘贴 Cookie，不把值写进报告

```bash
opencli douyin auth-sync -f json
```

统一配置由 `config --set` 接收 JSON，支持输出与状态目录、媒体工具路径、浏览器 profile、凭据文件引用、分页预算、并发、图集时长和去噪规则；只查询配置不触发安装

## 作品与用户资料

```bash
opencli douyin video-detail AWEME_ID -f json
```

```bash
opencli douyin user-info SEC_UID -f json
```

作品接受数字 ID、官方 `/video/`、`/note/` 长链接和可验证的官方短链；用户接受 sec_uid 或官方主页链接。返回原有详情字段，并补充有序媒体、来源和地址获取时间；地址会过期，不能当作作品身份或已下载证明

- `images[].urls` / `images[].video_urls`：保留原有图片与单页动态素材地址
- `media`：按页排列，区分 image、dynamic、video；下载使用实际响应和解码结果确认类型
- `whole_video_candidates`：有明确整篇视频来源的候选，不把配乐或单页片段冒充整篇
- `music_duration`：接口秒值；旧 `duration` 不变，新增明确单位字段供新流程使用
- `source`：内容内核或浏览器兼容传输的实际来源

查询不下载媒体，`profile` 仍表示当前账号，不替代 `user-info`

## 用户作品范围

```bash
opencli douyin user-works SEC_UID --limit 20 -f json
```

```bash
opencli douyin user-works SEC_UID --since 2026-10-01 --until 2026-10-14 -f json
```

```bash
opencli douyin user-works SEC_UID --range 2:10 -f json
```

```bash
opencli douyin user-works SEC_UID --all --max-pages 200 -f json
```

数量、日期、序号、ID 清单和全部模式互斥。日期默认上海时区，日期型终点包含当天；序号从 1 开始且包含两端，按发布时间从新到旧和稳定作品 ID 排序，置顶不改变选择

数量与时间范围使用用户指定值，只有明确需要全部时才加 `--all`。先枚举形成固定清单，再筛范围；`--resume` 读取上次任务回执。同样数量不代表全量，检查 `range_complete`、`source_exhausted` 和停止原因。预算、重复游标、缺失身份或权限错误返回非零及部分回执

`user-videos` 保留原 20 条兼容语义和热门评论字段；完整范围使用 `user-works`

## 下载与恢复

```bash
opencli douyin download AWEME_ID -f json
```

```bash
opencli douyin download --input works.json -f json
```

```bash
opencli douyin download --user SEC_UID --range 1:10 -f json
```

```bash
opencli douyin download AWEME_ID --preview -f json
```

```bash
opencli douyin download --resume receipt.json -f json
```

`--directory` 覆盖输出目录；单个目标、输入文件、用户范围及恢复模式只能选择一种。输入文件支持作品 ID/链接的逐行文本或 JSON 清单，`--input -` 表示标准输入

v2 单次 CLI 的成功 JSON 也可直接作为输入：接受 `data` 中的作品行数组，或 `range_complete=true` 的单行 `items` 回执（例如 user-works 输出）。失败信封或未完成范围的回执直接拒绝，不将部分范围伪装成完整下载清单

- 每个媒体按作品、角色/页序号、质量和目标库记录，已完成文件需大小与摘要匹配才跳过
- 临时地址变化不触发重复下载，损坏或丢失可以修复；未知同名或被修改文件保留，不静默覆盖
- 批量部分失败保留成功文件；CLI 的 stdout 错误信封提供错误码和回执提示，stderr 只作诊断，详细结果在任务回执，不能只看最后一条成功记录
- 用户范围枚举中断时，下载回执保留 `selection_receipt`；用该下载回执 `--resume` 先续采原选择范围和游标，确定完整清单后才下载媒体
- 批量遇到验证码、认证冲突、权限不足或限流，立即停止后续作品，未开始项保留在回执中
- 完整校验视频轨、实际长度和解码；音频、HTML 和空文件不能冒充视频

## 图集最终效果

存在可确认的整篇源视频就原样保存。没有整篇源视频时，按页面顺序生成一个 MP4，保留静态图片与单页动态素材原有动作，不新增平移、放大缩小或转场

- 静态页默认 3 秒，可用 `--image-seconds` 或配置调整
- 动态页按实际时长播放一次，不只保存封面
- 使用可用作品配乐，长则裁切、短则循环；无配乐时保留素材原声或补静音
- 可以显式关闭配乐；配乐地址存在但获取失败时报告未完成，不能悄悄降级为无声成功
- 图像等比补边不裁内容，成片及原素材同时保留；改合成参数只重做成片
- `delivery_mode` 区分 source_video 与 image_composition，合成默认时长不是原作翻页时间的还原

该流程由本适配器 `download` 完成，不需要另行调用独立 video-pipeline

## 评论及回复

默认只抓一级评论，最多 100 条并执行 B 去噪，不需要调用方启动 Python 或原版下载器：

```bash
opencli douyin comments AWEME_ID -f json
```

自动化建议显式限定数量并返回完整回执：

```bash
opencli douyin comments AWEME_ID --limit 25 --with-meta -f json
```

仅在明确需要二级回复时加 `--replies`，并控制每条父评论的范围；二级评论尚未完成真实整流程验收，不能默认承诺稳定可用：

```bash
opencli douyin comments AWEME_ID --limit 25 --replies --reply-limit 20 --reply-max-pages 2 --with-meta -f json
```

只调整本地清洗规则，不重新请求平台：

```bash
opencli douyin comments-clean comments-raw.json --clean useful -f json
```

本地重洗接受原始 JSON 数组、原始 JSONL，或单次成功 CLI 结果中的评论数组/完整 items 回执；失败信封和不完整回执不按空成功处理。重洗已清洗的 CLI 输出不能找回此前被过滤的评论，重新选择规则时优先使用 `artifacts.raw` 指向的原始文件

数量上限按去噪前的不同一级评论计算；`--all` 只取消一级数量上限，既不取消页预算，也不开启二级回复。`--reply-limit`、`--reply-max-pages` 只在 `--replies` 开启时生效；无效的数量或页数在采集前报错。启用回复后保留父关系，父评论被过滤不删有内容的回复

一级与二级的浏览器兼容请求都定位到作品页并等待初始化，同一任务复用会话，不为每页重复打开首页。每次仍核对账号、页面与人工验证状态，结束或失败时释放会话；遇到 `CAPTCHA_REQUIRED` 由用户在抖音浏览器完成人工验证，不能把已取到的一级评论算作回复成功

配置了凭据的内核在同一任务内记住成功使用浏览器兼容的接口，后续分页不重复尝试该接口的失败直连。直连、重试与浏览器补发统一遵守 `request_interval`，从前次请求完成后起算；无凭据的浏览器直读同样处理一级到回复、不同父评论之间的间隔

该间隔不协调独立命令进程，批量任务仍应串行。HTTP 429、登录或验证码错误停止采集并保留已取结果，不切换账号或通道继续尝试

`request.replies` 标明是否开启二级采集；`request_control` 记录间隔和 `http`、`browser` 调度次数。调度可能在页面校验时停止，计数不代表全部站点网络流量。提高间隔与减少重复请求不能保证免风控，小样本成功不等于全量或长期稳定

| 模式 | 清洗行为 |
|---|---|
| useful（默认 B） | 去重、空白、明确广告、纯表情、确定窗口刷屏和整句匹配无信息量短语 |
| basic | 仅去重、空白、明确广告 |
| off | 不过滤内容，仍合并同一评论 ID 的重复采集 |

原始、清洗、过滤原因分别保存，不按负面观点或单纯字数删除评论。不同用户相同表达不算重复抓取

有凭据和浏览器直读的返回约定一致：先检查退出码及 `{ok:true,data:...}` 信封；默认 `data` 是评论行数组，`--with-meta` 时 `data[0]` 是包含 `items`、`completeness`、`statistics`、`request_control`、`artifacts`、`receipt` 的报告。检查 `data[0].completeness.range_complete`；源是否穷尽看 `data[0].completeness.comments.source_exhausted`

成功报告的 `receipt` 是文件路径字符串，不是嵌套对象。带 `--with-meta` 时即使评论全被过滤，也保留一行报告；不能把顶层 `data:[]` 当作已有完整回执。下面仅示意字段类型，不是实测数据：

```json
{"ok":true,"data":[{"items":[],"completeness":{"range_complete":true,"comments":{"source_exhausted":false},"replies":{}},"statistics":{"received":25,"kept":0,"filtered":25},"artifacts":{"raw":"<原始评论文件路径>"},"receipt":"<任务回执文件路径>"}]}
```

非零退出时读取 stdout 的 `error.code`、`error.message` 和可选 `error.hint`。已有任务回执时，`error.hint` 的格式为 `任务回执：<路径>`，按该提示读取部分结果；失败发生在任务创建前时可以没有回执

```json
{"ok":false,"error":{"code":"PAGE_BUDGET","message":"所选范围未完成","hint":"任务回执：<目标设备回执路径>","exitCode":1}}
```

公开 CLI 错误没有保证提供 `error.receipt`；该字段属于 Python runner 的内部协议，已由 JS 包装器转换为 hint。调用指引只依据此公开契约和实时帮助，不从内部 runner 输出推断 CLI 字段

不要因 stdout 没有成功 data 就连续重采，也不要假定 comments 支持 `--resume`。已有原始数据需要换规则时使用 `comments-clean`；新的网络采集先处理停止原因并按用户要求执行。全部被过滤不等于平台没有评论，失败不能写成完整成功

## 失败和安全边界

签名实现不适配时可用同账号已有 Browser Bridge 完成允许的读取；登录墙、验证码、权限不足或限流不切账号绕过。分别检查配置、连接、登录和内容权限，不无依据重装或重启

任务产物与配置属于目标设备，不回写源码；退出码和回执必须一起核对，stderr 诊断不能混入 stdout JSON

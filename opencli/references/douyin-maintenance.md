# 抖音适配器安装、维护与回滚

何时读：安装或迁移抖音增强适配器、更新二开代码、比较上游或恢复备份

`SKILL_ROOT` 来自宿主实际加载的 `SKILL.md`，不是预设环境变量。以下示例中的 `PYTHON` 是现场探测到的 Python 3.12+ 解释器绝对路径；由 AI 在同一执行环境赋值并正确引用。Windows 使用对应 PowerShell 调用语法，不照抄 Bash 变量

## 安装前检查

1. 使用完整、干净的 Skill 分发目录，不只复制 `bundle/clis/douyin/`
2. 确认 OpenCLI 与 Node.js 20.18.1+ 已可用；本 Skill 的验证基线为 OpenCLI 2.0.x（实际 2.0.2），其他版本先核对兼容性，不自动升级
3. 探测 Python 3.12+、FFmpeg 和 ffprobe；优先复用已有健康的隔离解释器，不解析虚拟环境入口为系统 Python
4. 核对 `assets/douyin-chat-adapter/bundle/clis/douyin/` 和 `assets/douyin-chat-adapter/bundle/douyin-enhanced-manifest.json`
5. 比较目标用户层文件与构建清单；代码一致且依赖健康才复用，有差异先保留有效修改

首次安装前只检查已有 CLI、解释器、工具和随包资源，不调用尚未注册的 `douyin status` 等增强命令；这些健康检查放在安装成功之后

只读查看当前安装器选项：

```bash
"$PYTHON" -B "$SKILL_ROOT/assets/douyin-chat-adapter/scripts/install.py" --help
```

只读预检，不构建、不安装依赖、不执行平台业务：

```bash
"$PYTHON" -B "$SKILL_ROOT/assets/douyin-chat-adapter/scripts/install.py" --python "$PYTHON" --dry-run
```

缺少 Python 包时预检返回非零，不能把缺项当作已安装，也不能因此自动安装系统工具。记录缺项，再判断是否已有可复用环境或已获依赖安装授权

## 按授权安装

安装、替换已有版本和安装依赖分别需要明确授权。首次安装不加 `--force`；只有比较差异并获得替换授权后才追加该选项，安装器会先备份旧版本

复用健康解释器：

```bash
"$PYTHON" -B "$SKILL_ROOT/assets/douyin-chat-adapter/scripts/install.py" --python "$PYTHON"
```

仅在已明确授权安装锁定 Python 依赖时使用：

```bash
"$PYTHON" -B "$SKILL_ROOT/assets/douyin-chat-adapter/scripts/install.py" --python "$PYTHON" --install-deps
```

`--install-deps` 在目标运行目录准备独立环境，不升级系统 Python，也不安装 Node.js、FFmpeg 或 ffprobe。不要在 Skill 源码目录创建业务运行环境

安装器核对目标 `douyin.json` 的 `python`、`ffmpeg`、`ffprobe`。旧配置与本次选择冲突时停止，由用户确认调整配置，不能用另一个健康解释器冒充安装成功。配置路径支持 `~/`

## 安装器选项

以当前 `--help` 为准：

| 参数 | 使用边界 |
|---|---|
| `--dry-run` | 只读检查源、目标、构建标识和依赖；缺产物或依赖返回非零 |
| `--python` | 复用健康解释器，保留虚拟环境入口路径 |
| `--ffmpeg` / `--ffprobe` | 指定已有媒体工具，默认探测目标环境 |
| `--install-deps` | 明确授权后创建锁定依赖环境 |
| `--build` | 源码变更后重新构建，不代表完整回归已通过 |
| `--opencli-dir` | 默认是目标用户的 `.opencli`；隔离校验也使用隔离 HOME 下的 `.opencli`，不是 Skill 根目录 |
| `--force` | 确认差异和替换授权后，先备份再覆盖 |
| `--no-verify` | 仅按明确要求跳过结构校验，必须标记未验证，不作为默认安装方式 |

安装器使用 SHA-256 校验构建资源，通过用户层覆盖同名命令，不修改官方 npm 包。失败时事务恢复旧适配器与配套环境

## 安装后验收

```bash
opencli adapter check douyin
```

```bash
opencli douyin --help
```

```bash
opencli douyin status -f json
```

核对命令注册、运行文件与构建清单一致，再在授权范围内做小量业务验证。`adapter check` 的实际字段是顶层 `ok` 及 `data.ok`、`data.errors`、`data.commands`、`data.results[].label`；命令数量和标签与当前构建清单比对，不抄固定数量或猜 `checked` 字段

`status` 的健康信息在 `data[0].runtime`，不是 Python 内部协议的 `rows[0]`。结构校验通过不等于登录态或全部业务可用，`configured_not_verified` 只证明凭据文件存在

内容认证通过明确授权的 `auth-sync` 同步选定 profile 的 douyin.com 会话，不读取其他站点。Browser Bridge 群聊和浏览器兼容请求需要对应 profile 已连接且登录；具体调用见 [内容指南](douyin-content.md) 和 [群聊指南](douyin-chat.md)

协议固定 UTF-8，健康检查包含 IANA 时区数据。Windows 的 `tzdata` 随锁安装，其他系统需有时区数据库。私有 JSON 在 POSIX 使用 0600，在 Windows 使用所有者与 SYSTEM 的受保护 ACL；权限设置失败时不写入敏感内容、不替换旧文件

## 二开与上游同步

以下路径均相对 `$SKILL_ROOT/assets/douyin-chat-adapter/`，执行时生成绝对路径：

| 目录 | 职责 |
|---|---|
| `additions/douyin/` | 命令注册与浏览器群聊逻辑 |
| `runtime/` | Python 集成和本地任务协议 |
| `upstream/`、`upstream.lock.json` | 锁定官方快照与摘要 |
| `vendor/` | 固定 TikTokDownloader 源码、来源哈希和许可 |
| `patches/clis/` | 官方适配器文件覆盖层 |
| `scripts/` | 构建、安装、同步与验证 |
| `bundle/clis/douyin/` | 含 `_engine` 的完整安装源 |

修改后运行本适配器的 `scripts/build.py`、`scripts/verify.py` 及相关测试，再比较并部署。`verify.py` 会重建 bundle，不是只读检查；测试使用健康解释器，临时产物放测试目录，不把凭据或线上媒体加入源码

不手改 bundle、vendor 或只改运行副本。升级 CLI 不等于必须同步固定快照；先比较目标版本与 `upstream.lock.json`，明确授权后再执行 `scripts/sync_upstream.py`、构建和验证。需要 `--package-root` 时使用现场查到的 npm 包路径

同步会重写上游快照与锁；构建逐文件校验 SHA-256，不一致时停止，不生成半套产物

## 卸载与恢复

先查询当前随包帮助：

```bash
"$PYTHON" -B "$SKILL_ROOT/assets/douyin-chat-adapter/scripts/uninstall.py" --help
```

| 用户确认的目标 | 参数 |
|---|---|
| 移除用户增强层、恢复官方内置命令 | `--yes` |
| 恢复最近一次用户适配器备份 | `--restore-latest --yes` |

备份位于目标运行目录的 `backups/douyin-chat-adapter/<timestamp>/douyin/`。移除将当前版本移入备份；恢复先复制校验再切换，失败保留当前版本，原备份和被替换版本均保留

源码回退和运行目录恢复分开处理，不删除配置、下载成果或 `data/douyin-chat/` 消息库

# 微信公众号搜索、下载与草稿

何时读：搜索或备份公众号文章、列出或创建公众号草稿。视频号使用独立的 [wechat-channels 指南](wechat-channels.md)

本页命令按 OpenCLI 2.0.2 的实际帮助核对；参数以目标设备 `--help` 为准。使用官方内置 `weixin`，不需要安装抖音或 QQ 适配器

## 准备与授权

- 搜狗微信搜索使用 public 策略，不要求公众号后台登录
- 文章下载、草稿箱和创建草稿使用浏览器链路；Browser Bridge 已连接，需要登录或权限时由用户在 Chrome 完成
- 封面上传依赖 Browser Bridge 的文件上传能力
- 下载会写本地文件，创建草稿会写平台后台，分别需要用户授权；创建草稿不是只读安装测试

## 命令地图

| 命令 | 用途 |
|---|---|
| `opencli weixin search QUERY` | 通过搜狗搜索公众号文章 |
| `opencli weixin download --url URL` | 下载文章及图片到输出目录 |
| `opencli weixin drafts` | 列出后台草稿 |
| `opencli weixin create-draft CONTENT --title TITLE` | 创建公众号图文草稿 |

先读取目标命令帮助，不将网址当作 `download` 的位置参数：

```bash
opencli weixin download --help
```

## 搜索与下载

```bash
opencli weixin search "AI 编程" --limit 20
```

```bash
opencli weixin download --url "https://mp.weixin.qq.com/s/ARTICLE_ID" --output "./weixin-articles"
```

`--output` 是目录，不是 Markdown 文件名；默认目录为 `./weixin-articles`，`--download-images` 默认开启。将示例输出目录替换为用户指定位置，不写入 Skill 源码

## 草稿

获得账号读取授权后列出草稿：

```bash
opencli weixin drafts
```

用户明确授权创建指定内容后执行：

```bash
opencli weixin create-draft "这里是正文内容" --title "周报" --author "OpenCLI" --summary "本周更新摘要"
```

带封面的草稿：

```bash
opencli weixin create-draft "正文内容" --title "封面示例" --cover-image "./cover.png"
```

当前帮助要求 `--title`，正文是位置参数；标题、作者、摘要及封面能力以现场帮助为准，不默认承诺正文语法转换。`--timeout` 默认 180 秒，不因超时连续创建重复草稿

## 结果与限制

- 当前 `weixin` 工作流只创建草稿，不直接群发或定时发布；最终发布由用户在后台确认
- 先检查退出码和返回状态，分别报告已下载、已创建草稿或失败，不能将草稿当作已发布文章
- 登录墙、验证码、权限错误或限流时停止，用户完成处理后再决定是否重试
- 上传失败先检查扩展能力，升级扩展另需授权，不因一次失败自动重装
- 客服消息、公众号回复和精细排版不属于这些命令的能力，不套用视频号发布命令

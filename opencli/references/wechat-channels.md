# 微信视频号安装与发布指引

何时读：使用 OpenCLI 登录视频号、检查当前账号、上传视频、保存草稿或发布

视频号使用 `opencli wechat-channels`，公众号使用 `opencli weixin`，两者不是同一站点。以下命令和选项已按 OpenCLI 2.0.2 的实际帮助核对，不代表目标账号已完成业务验收

## 准备

- 使用兼容的官方 OpenCLI；视频号适配器已内置，不运行抖音或 QQ 安装器
- Browser Bridge 扩展已连接，选择实际 connected 的 profile，目标站点为 `https://channels.weixin.qq.com`
- 查本机命令帮助，不为查帮助自动安装、升级或登录

```bash
opencli wechat-channels publish --help
```

当前发布命令接受一个视频文件位置参数，支持 `.mp4`、`.mov`、`.avi`、`.webm`；先确认文件存在及用户希望操作的账号、标题和描述

## 登录与身份检查

登录会打开网页并等待用户完成验证，需要明确授权；不代答验证码，不读取或输出 Cookie

```bash
opencli wechat-channels login --window foreground --site-session persistent
```

在用户授权检查账号后读取状态：

```bash
opencli wechat-channels whoami -f json
```

未登录、没有权限、验证码或限流时停止，说明需要用户处理的步骤，不换 profile、账号或代理绕过

## 按用户要求选择写入方式

以下三种方式都会上传内容或改变平台状态，均需要明确授权；`--draft` 和 `--manual` 都不是只读预检，也不能用来测试安装是否成功

### 保存草稿

用户只要求草稿时，不替用户发布：

```bash
opencli wechat-channels publish "VIDEO_PATH" --title "短标题" --caption "视频描述" --draft -f json
```

### 填写后由用户手动发布

`--manual` 必须同时带 `--site-session persistent`，否则临时会话结束会重置表单；执行后只报告已填写、待人工发表，不能报告已发布

```bash
opencli wechat-channels publish "VIDEO_PATH" --title "短标题" --caption "视频描述" --manual --site-session persistent --window foreground -f json
```

### 直接发布

仅在用户明确同意将指定视频发布到确认的账号后执行：

```bash
opencli wechat-channels publish "VIDEO_PATH" --title "短标题" --caption "视频描述" -f json
```

`--schedule` 可按当前帮助传 ISO8601 或 Unix 秒值；使用前确认用户期望的时间和时区。`--timeout` 默认 600 秒，覆盖登录等待、上传和转码，不因超时就盲目重复提交

## 结果判定

先看退出码，再检查返回的 `status`、`title`、`detail`。分别报告草稿、待人工操作、成功发布或失败，不能把已选文件、上传中或空结果当作发布成功

失败后先核对网页和返回状态，排除上一次已成功的情况再决定是否重试，避免重复发布。该指南不承诺视频号历史下载、评论采集或群发能力

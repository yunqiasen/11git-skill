# OpenCLI 定制 Skill 与适配器维护源

本目录是 OpenCLI 定制 Skill 与用户层自定义适配器的唯一维护源（独立 Git 仓库）。官方 `@jackwener/opencli` npm 核心包保持原样、另行安装，不在此修改。

验证基线：**OpenCLI 2.0.x**（当前验证版本 `2.0.2`）。

## 目录结构与职责

- `SKILL.md`：Skill 主入口、任务路由与调用边界
- `references/`：全部权威指南（抖音维护/内容/群聊、QQ、Telegram、公众号、视频号、Browser Bridge、排错、升级、跨 AI 移植等）
- `assets/douyin-chat-adapter/`：统一抖音增强适配器（31 个命令，TikTokDownloader 5.8 内容内核 + Browser Bridge 群聊）
  - `additions/`、`runtime/`、`patches/`：自有维护源码
  - `upstream/`、`vendor/`：锁定上游快照与来源许可
  - `bundle/`：由脚本构建出的安装包，不直接手改
  - `scripts/`：构建、安装、卸载回滚、上游同步与验证脚本
- `assets/qq-adapter/`：QQ / NapCat 用户层适配器（14 个命令）及安装器
- `assets/tg-cli/`：旧路径兼容导航（Telegram 在 v2 直接调用原生 `tg` / `kabi-tg-cli`，权威指南在 `references/tg-*.md`）
- `tests/`：Skill 包检查、QQ v2 安装测试及抖音集成规格/验收报告

`~/.opencli/clis/` 仅是目标用户的运行安装目录，不是维护源。修改代码必须先改本仓库源码，构建验证后再部署，不要直接改运行副本。

## 常用验证与构建命令

在 `opencli/` 目录执行：

```bash
# Skill 结构、链接、路径与 v2 边界检查
python3 -B -m unittest discover -s tests -p 'test_skill_package.py' -v

# 抖音适配器重建 bundle（仅修改适配器源码时运行）
python3 -B assets/douyin-chat-adapter/scripts/build.py

# 抖音适配器完整构建与回归验证（会重建 bundle，默认不请求真实平台）
python3 -B assets/douyin-chat-adapter/scripts/verify.py
```

安装、替换与卸载步骤统一维护在 `references/douyin-maintenance.md`、`references/qq.md` 和 `references/portability.md`，本文件不重复维护第二套安装命令。

## 当前边界

- 抖音评论默认仅抓取一级并执行去噪，显式传 `--replies` 才抓二级；二级评论线上完整流程仍受验证码影响，未承诺全自动稳定可用
- 抖音图集有整篇源视频时原样下载，否则按原顺序配乐合成（保留动态页动作，不加缩放或转场）
- 抖音为官方内置 site，官方 CLI 升级可能覆盖 `~/.opencli/clis/douyin/`，升级后需核对兼容性并按维护指南重新部署
- QQ 依赖本地或远程 NapCat OneBot v11 服务；公众号、视频号依赖对应浏览器登录态；Telegram 依赖原生 `tg` 命令
- 分发给其他 AI 或设备时，按 `references/portability.md` 从已提交 Git 版本 `git archive` 导出，不直接打包含本地数据的开发目录

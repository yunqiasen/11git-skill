# 抖音增强版 OpenCLI 适配器

本目录保存用户层抖音适配器的源码、安装工具、锁定来源及 bundle；官方 OpenCLI npm 核心保持独立

AI 指引统一维护在 Skill 根目录的 references，分发时保留完整 Skill，不只复制本目录或 bundle：

- [安装、依赖、更新与回滚](../../references/douyin-maintenance.md)
- [作品、范围、下载、图集与评论](../../references/douyin-content.md)
- [群聊历史、监听、搜索与导出](../../references/douyin-chat.md)

`additions/` 和 `runtime/` 是集成源码；`upstream/`、`vendor/` 保留固定来源、摘要和许可；`bundle/` 是安装源，不能当作可丢弃缓存

安装到目标用户的 `~/.opencli/clis/douyin/`，依赖与授权按维护指南处理，不从本文件推断已安装或已登录。本页不保留第二套安装命令

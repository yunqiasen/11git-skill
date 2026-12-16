# OpenCLI Telegram / tg-cli 指南入口

`tg` 是基于 Telethon/MTProto 的 Telegram 用户账号 CLI，不是 Bot API，也不依赖 Telegram Desktop

OpenCLI 2.0 移除了 external hub 和 `opencli tg` passthrough；用户账号能力全部保留，改为直接调用已安装的原生 `tg` 命令。如果之前使用 `opencli tg ...`，迁移方式是把前缀去掉，其余参数不变

AI 指引统一维护在 Skill 根目录的 references：

- [安装、登录、API 参数、代理与 session](../../references/tg-install-auth.md)
- [群频道、历史、同步、监听、搜索与导出](../../references/tg-data-workflows.md)
- [排错、FloodWait、升级与卸载](../../references/tg-troubleshooting.md)

本目录保留旧路径兼容，不维护第二套安装或操作命令。账号 session 与本地消息库属于目标设备，不加入 Skill 包

上游来源：[OpenCLI](https://github.com/jackwener/OpenCLI)、[tg-cli](https://github.com/jackwener/tg-cli)、[Telethon](https://github.com/LonamiWebs/Telethon)、[Telegram MTProto](https://core.telegram.org/api)

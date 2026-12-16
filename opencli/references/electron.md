# Electron 在 OpenCLI v2 的迁移边界

何时读：用户沿用旧版 Electron 工作流，或询问 Cursor、Codex、Chatwise、Discord 等桌面客户端的 OpenCLI 命令

**OpenCLI 2.0 已移除 Electron 桌面自动化、应用注册表及启动器导出**；旧版桌面 site 适配器不再是 v2 内置能力，不能仅改版本号后继续提供旧命令

## 区分 Chrome 与 Electron

v2 保留 Direct CDP 连接 **Chrome 浏览器**，不代表原 Electron 应用探测、启动和专用命令仍然存在。不要把设置浏览器 CDP 端点描述为已完成 Electron 迁移，也不自动给桌面客户端加调试端口或重启应用

## 用户需要桌面端功能时

1. 确认需求是否可由对应网站的 v2 适配器完成，用 `opencli list QUERY` 查当前能力，不凭旧应用清单猜测
2. 能在网页版完成且用户同意该方式时，使用网站适配器或 [Browser Bridge 指南](browser.md)
3. 必须操作桌面客户端时，说明 OpenCLI v2 不提供该能力；使用用户已配置且明确授权的专用桌面工具或官方 CLI，不自动降级 OpenCLI、安装旧包或伪造同名命令
4. 需要新增集成时，先确认新的工具和权限范围，再按 [适配器开发指南](adapter-author.md) 设计；不将未实现能力算作迁移完成

原生 Telegram 用户账号 CLI `tg` 不属于 Electron，使用 [Telegram 安装指南](tg-install-auth.md)，无需启动 Telegram Desktop

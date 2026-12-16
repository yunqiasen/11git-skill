# OpenCLI QQ / NapCat 适配器

本目录保存调用 NapCat OneBot v11 HTTP API 的用户层适配器和安装器，不负责安装或启动 QQ、注入 NapCat、切换账号或修改客户端

安装、配置、消息读取、写入授权和排错统一见 [QQ / NapCat 指南](../../references/qq.md)

安装器只使用 Python 标准库，部署到目标用户的 `~/.opencli/clis/qq/`；已有文件如何比较与备份，以权威指南和当前安装器帮助为准

账号、端点、token 和消息数据属于目标设备，不放进源码或分发包。本页不保留第二套安装步骤

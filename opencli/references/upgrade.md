# 更新与同步指引

何时读：用户询问版本、明确要求升级、比较上游变更或切换到官方 Skill

## 更新边界

本 Skill 是带用户层适配器的定制版，官方 OpenCLI npm 包、Browser Bridge 扩展、Skill 指引和运行适配器分别维护，不要求版本号一致

- 不自动查询远端、升级、降级或覆盖本定制 Skill
- 用户询问更新时可以只读比较；实际安装、替换和同步仍需对应的明确授权
- 命令报错时先检查当前帮助、配置、登录和后端，不把重新安装当作默认修复
- 本 Skill 以 OpenCLI 2.0.x（实际验证 2.0.2）为验证基线；版本更新提示不是兼容性结论，不因出现提示就执行安装

## 比较版本与上游

复用本会话已有版本结果，未检查时再执行：

```bash
opencli --version
```

仅在用户询问更新或要求升级时查询 npm，并限制网络等待：

```bash
npm view @jackwener/opencli version --fetch-timeout=10000 --fetch-retries=0
```

对照目标版本的 [CHANGELOG](https://github.com/jackwener/OpenCLI/blob/main/CHANGELOG.md) 与 [Releases](https://github.com/jackwener/OpenCLI/releases)，重点核对新增、删除、改名和行为变化。最新版本不等于本项目已验收版本

需要更新 AI 指引时，比较上游对应资料，而不是将它们整份覆盖进本项目：

| 上游 Skill | 比较内容 |
|---|---|
| [opencli-usage](https://github.com/jackwener/OpenCLI/blob/main/skills/opencli-usage/SKILL.md) | 调用和结果约定 |
| [opencli-browser](https://github.com/jackwener/OpenCLI/blob/main/skills/opencli-browser/SKILL.md) | Browser Bridge 工作流 |
| [opencli-adapter-author](https://github.com/jackwener/OpenCLI/blob/main/skills/opencli-adapter-author/SKILL.md) | 注册和开发接口 |
| [opencli-autofix](https://github.com/jackwener/OpenCLI/blob/main/skills/opencli-autofix/SKILL.md) | 排错边界 |

只引入有证据的变化，保留中文路由、授权约束、默认一级评论、结构化回执和定制适配器资源；不重新引入旧的重复导航。官方 autofix Skill 含过时的 stderr 和 session 片段，不盲搬；以实际 v2 usage/browser 契约为准

## 按组件更新

| 组件 | 执行方式 |
|---|---|
| 官方 CLI | 明确目标版本和安装授权后，通过原包管理方式更新，不修改 npm 核心 |
| Browser Bridge | 明确授权后按浏览器扩展流程更新，再检查连接 |
| Skill | 从唯一维护源更新干净分发内容，不覆盖设备运行配置 |
| 抖音适配器 | 按 [维护指南](douyin-maintenance.md) 构建、验证、比较差异后部署 |
| QQ 适配器 | 按 [QQ 指南](qq.md) 比较源码，授权替换后使用备份安装 |
| Telegram 原生 CLI | 按 [Telegram 排错指南](tg-troubleshooting.md) 确认环境和升级范围；v2 中 Telegram 通过原生 `tg` 调用，不再使用 `external` |

仅改指引不需要重装运行适配器；修改适配器源码后才构建和部署。升级官方 CLI 不会自动更新用户适配器，同名用户命令仍会覆盖内置命令，应另行核验兼容性

## 验证与回退

1. 检查 frontmatter、直接导航、文件路径和关键命令帮助
2. 改了源码再运行相应回归、构建和隔离安装；不要为纯文档修改重建 bundle
3. 分别记录结构校验、依赖健康、登录状态和真实业务结果，不能用一种通过代替另一种
4. 失败时按对应层回退：文档回到原版本，运行适配器恢复安装器备份，保留采集成果

格式校验和干净分发方法见 [移植指南](portability.md)。不为验证静态文档擅自安装校验工具

## 切换到官方 Skill

用户明确要求完全替换时，先把本定制版保存到其选定的备份位置，比较官方内容，再由目标宿主安装。临时比较目录放在测试目录，不把两个同名 `opencli` 同时放进宿主扫描路径

切换会失去本项目维护的定制适配器安装导航和专用工作流，不等于卸载已部署的用户层代码。Skill 替换、适配器卸载及数据删除必须分别确认

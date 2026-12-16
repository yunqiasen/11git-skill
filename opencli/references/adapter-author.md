# OpenCLI v2 适配器开发

何时读：新增网站命令、修复已有适配器，或将旧 YAML 工作流迁移到 JavaScript

## 先发现已有能力

```bash
opencli list search --site example --limit 20
```

`list` 返回分页的 `data.commands`，有 `nextOffset` 时继续读取。详细参数、strategy 和 browser 属性查看具体命令的 `--help -f json`，不要凭旧站点清单重写已有功能

策略选择见 [策略指南](adapter-strategies.md)。旧 Electron 工作流先看 [v2 迁移边界](electron.md)，不能直接假定桌面应用仍是内置 site

## 来源与路径

用户适配器位于目标 HOME 下的 `.opencli/clis/<site>/<command>.js`；官方仓库的 `clis/<site>/` 是另一种源码位置，不是本 Skill 的维护目录

本项目源码在当前 `$SKILL_ROOT/assets/`。修改随包适配器时先改这里、测试和构建后再部署，不只改用户运行副本；所有路径从现场 Skill 根和 HOME 解析

v2 不要求站点记忆文件、草稿目录或晋升步骤。trace 使用错误结果实际返回的路径，不把某台机器的目录写进源码

## 证据收集

先在授权范围内观察真实页面，页面命令带同一 session：

```bash
opencli browser open https://example.com --session research
```

```bash
opencli browser state --diagnostics --session research
```

```bash
opencli browser network --static --session research
```

静态分析给出候选端点，不能证明接口已可调用；结合网络实际请求、源码位置、未解析表达式与页面结果核对。验证码、权限和限流不是换策略继续尝试的理由

## 注册与返回契约

通过 `@jackwener/opencli/registry` 的 `cli({...})` 注册，不以 `export default` 代替。普通本地函数接收 args，浏览器函数接收 page 和 args；既有兼容签名不必为迁移而无意义重写

```javascript
import { cli, Strategy } from '@jackwener/opencli/registry';
import { CommandExecutionError } from '@jackwener/opencli/errors';

cli({
  site: 'example',
  name: 'search',
  description: '搜索示例条目',
  access: 'read',
  strategy: Strategy.PUBLIC,
  browser: false,
  args: [{ name: 'query', positional: true, required: true }],
  columns: ['id', 'title'],
  func: async (args) => {
    const url = new URL('https://example.com/api/search');
    url.searchParams.set('query', args.query);
    const response = await fetch(url);
    if (!response.ok) throw new CommandExecutionError(`HTTP ${response.status}`);
    const data = await response.json();
    return data.items;
  },
});
```

这是结构示例，实际端点、参数和返回字段必须先取证。不要把示例网址当作已验证 API

- 返回业务对象或数组，由 CLI 添加 `{ok:true,data:...}`，不要在适配器里再包一层 CLI 信封
- 本项目的抖音增强命令继续返回行数组；带 meta 时业务回执是该数组中的一行
- 抛出 `CliError` 或对应类型错误，CLI 输出非零退出码及 `{ok:false,error:...}`，诊断日志与 JSON 分开
- `columns` 控制表格导出，JSON 保留嵌套字段；`defaultFormat` 不再覆盖 v2 的 JSON 默认值
- 浏览器读取用 Page 的 `evaluate`、`fetchJson` 或请求拦截能力，不构造不存在的 `browser.fetch()`
- 简单声明式抓取可复用既有 pipeline；实现选择以现场接口和相邻代码为准，不为适配 v2 重造通用执行框架

## 创建、检查和测试

以下创建操作会写目标用户目录，需要开发授权。对本项目既有适配器直接修改维护源，不用 eject 覆盖定制版本

```bash
opencli adapter init example/search
```

```bash
opencli adapter check example/search
```

`adapter check` 不执行适配器，不支持 `-f/--format`。验证时同时看退出码、顶层 ok、`data.ok`、错误数量和实际检查到的命令，不能靠一个 PASS 字符串判断

```bash
opencli adapter test example/search --args '{"query":"hello"}'
```

`adapter test` 会执行真实命令；写入命令即使在测试中也需要授权，优先使用已提供的无副作用测试输入或命令自己的 dry-run

fixture 由 `--write-fixture`、`--update-fixture`、`--no-fixture` 控制，具体支持以帮助为准。不能为让测试变绿删除或放宽有效断言；上游字段真的变更时记录证据后再更新期望

`convention-audit` 在 v2 仍可作为额外检查，不代替生产路径回归。测试至少覆盖标识符、字段单位、分页、空结果、错误、权限停止及部分数据保留

## 部署与反馈

按对应安装指南比较、备份并部署；随后核对命令注册、文件哈希和授权范围内的业务结果。定义通过不代表线上验收通过

源码与分发职责见 [移植指南](portability.md)，QQ 安装示例见 [QQ 指南](qq.md)。向上游提交问题或代码前另行取得发布授权，不上传含私有数据的 trace

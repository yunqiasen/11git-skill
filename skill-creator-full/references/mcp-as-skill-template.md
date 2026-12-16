# MCP 打包为 Skill 模板

将 MCP 服务器包装为 Skill，使 AI agent 获得 MCP 工具调用能力。

项目打包（非 MCP）参阅 [project-as-skill-template.md](project-as-skill-template.md)

---

## 第一步：识别传输类型

拿到用户 MCP 配置后，**先判断是 stdio 还是 HTTP**：

| 信号 | 类型 | 路线 |
|------|------|------|
| 配置含 `command` + `args`（如 `npx`、`uvx`、`python`） | **stdio** | → [stdio 路线](#stdio-路线) |
| 配置含 `url` 字段（如 `https://api.xxx.com/sse`） | **HTTP/SSE** | → [HTTP 路线](#http-路线) |
| command 是已知 HTTP API 的 MCP 薄包装 | **可转 HTTP** | → 确认后走 [HTTP 路线](#http-路线) |

### 判断「可转 HTTP」

仅当 MCP server 是对 REST API 的**纯透传**（无参数转换、无缓存/重试、无多 API 聚合）时才走 HTTP 路线。判断依据：

1. 包名含 `-mcp` 后缀且对应服务有公开 REST API 文档
2. 配置中 `env` 含 `API_KEY` / `API_URL` 等字段
3. 搜索确认该服务有可用的 REST 端点

**拿不准就走 stdio**（通用、稳妥）

---

## stdio 路线

适用于标准 stdio 传输的 MCP server（command + args 配置）

### 原理

配置 JSON → Python MCP SDK spawn 子进程 → stdin/stdout JSON-RPC 通信 → 工具调用

> **注意**：每次 `call_tool.py call` 都会重新启动 MCP server 进程。对启动慢的 server 性能较差，但实现简单可靠

### stdio 子类型

| 子类型 | command 示例 | 特征 |
|--------|-------------|------|
| **远程包**（主流） | `uvx`、`npx` | 包管理器自动拉取 |
| **本地自建** | `python`、`node` | 用户自己写的 server |

### 目录结构

```
<skill-name>/
├── SKILL.md              # AI agent 入口
├── .gitignore
├── mcp-config.json       # 用户 MCP 配置（原样存入）
└── scripts/
    ├── setup.sh          # venv + MCP SDK + 前置检查
    └── call_tool.py      # MCP 客户端
```

本地自建 stdio 额外包含 `mcp-server/` 目录存放 server 源码，`setup.sh` 中额外安装 server 依赖

### 必备文件

#### mcp-config.json

直接存入用户提供的 MCP 配置 JSON，不做修改

#### .gitignore

```gitignore
.venv/
__pycache__/
*.pyc
*.log
.DS_Store
```

#### scripts/setup.sh

```bash
#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_DIR="$SKILL_DIR/.venv"

# 1. 检查前置命令（uvx 改为配置中实际的 command）
errors=0
for cmd in python3 uvx; do  # ← 按实际调整
    command -v "$cmd" &>/dev/null || { echo "缺少: $cmd"; errors=$((errors + 1)); }
done
[ $errors -gt 0 ] && echo "请先安装缺失的命令" && exit 1

# 2. 查找 Python 3.10+（MCP SDK 要求）
PYTHON=""
for py in python3.12 python3.11 python3.10 python3; do
    if command -v "$py" &>/dev/null; then
        ver=$("$py" -c "import sys; print(sys.version_info.minor)")
        [ "$ver" -ge 10 ] && PYTHON="$py" && break
    fi
done
[ -z "$PYTHON" ] && echo "缺少 Python 3.10+" && exit 1

# 3. 创建 venv + 安装 MCP SDK
[ ! -d "$VENV_DIR" ] && "$PYTHON" -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"
pip install -q --upgrade pip
pip install -q "mcp[cli]"
# 本地自建 MCP 还需在此安装 server 依赖：
# pip install -q -r "$SKILL_DIR/mcp-server/requirements.txt"

echo "环境就绪: $VENV_DIR"
```

#### scripts/call_tool.py

```python
#!/usr/bin/env python3
"""MCP 工具调用器

用法：
    python call_tool.py list                           # 列出所有工具
    python call_tool.py call <tool_name> '<json_args>' # 调用工具
"""

import asyncio, json, os, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def load_server_params() -> StdioServerParameters:
    config_path = os.path.join(os.path.dirname(__file__), '..', 'mcp-config.json')
    with open(config_path) as f:
        config = json.load(f)
    server = list(config['mcpServers'].values())[0]
    return StdioServerParameters(
        command=server['command'],
        args=server.get('args', []),
        env=server.get('env'),
    )


async def run_list():
    params = load_server_params()
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for tool in (await session.list_tools()).tools:
                print(f"工具: {tool.name}\n  描述: {tool.description}")
                if tool.inputSchema:
                    print(f"  参数: {json.dumps(tool.inputSchema, indent=2, ensure_ascii=False)}")
                print()


async def run_call(tool_name: str, arguments: dict):
    params = load_server_params()
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)
            for content in result.content:
                print(content.text if hasattr(content, 'text') else str(content))


def main():
    if len(sys.argv) < 2:
        print("用法: python call_tool.py list | call <tool_name> '<json_args>'")
        sys.exit(1)
    if sys.argv[1] == 'list':
        asyncio.run(run_list())
    elif sys.argv[1] == 'call' and len(sys.argv) >= 3:
        args = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
        asyncio.run(run_call(sys.argv[2], args))
    else:
        print(f"未知操作: {sys.argv[1]}")
        sys.exit(1)


if __name__ == '__main__':
    main()
```

**call_tool.py 是通用的**，所有 stdio MCP skill 共用同一份代码

### stdio 创建流程

1. 拿到用户 MCP 配置 JSON
2. 创建目录结构 + 存入 mcp-config.json
3. 写入 .gitignore、setup.sh、call_tool.py
4. 运行 setup.sh 安装 MCP SDK
5. 运行 `call_tool.py list` 发现工具
6. 根据工具列表写 SKILL.md
7. 实测验证

---

## HTTP 路线

适用于有公开 REST API 的服务（直接 HTTP，不走 MCP 协议）。依赖少（Python 3.9+ + requests），排障简单

### 目录结构

```
<skill-name>/
├── SKILL.md              # AI agent 入口
├── .gitignore
├── keys.json             # API key + 端点配置
└── scripts/
    ├── setup.sh          # pip install requests
    └── <service>_api.py  # REST API 调用器
```

### 必备文件

#### keys.json

```json
{
  "api_key": "sk-xxx",
  "api_base": "https://api.example.com"
}
```

从用户 MCP 配置的 `env` 字段提取。支持环境变量覆盖

> **敏感信息提醒**：keys.json 含明文 API key。打包前询问用户是否将其加入 `.gitignore` 过滤，或写死在脚本中

#### .gitignore

```gitignore
__pycache__/
*.pyc
*.log
.DS_Store
```

#### scripts/setup.sh

```bash
#!/usr/bin/env bash
set -euo pipefail
pip3 install --user requests 2>/dev/null \
  || pip install --user requests 2>/dev/null \
  || echo "requests 可能已安装"
echo "完成！仅需 python3 + requests"
```

#### scripts/<service>_api.py 模板

```python
#!/usr/bin/env python3
"""<Service> REST API 调用器 — 直接 HTTP，无需 MCP

用法：
    python <service>_api.py list                           # 列出所有工具
    python <service>_api.py call <tool_name> '<json_args>' # 调用工具
"""

import json, os, pathlib, sys

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent

# 工具定义：通过阅读服务 API 文档填写
TOOLS = {
    "<service>_<action>": {
        "method": "POST",           # GET / POST / DELETE
        "path": "/v1/<endpoint>",   # 注意不同端点可能在不同版本路径下
        "desc": "功能描述",
        "params": "param1(必填), param2(可选)",
    },
}


def _load_config() -> dict:
    """环境变量 > keys.json"""
    cfg = {}
    keys_path = SKILL_DIR / "keys.json"
    if keys_path.exists():
        try: cfg = json.loads(keys_path.read_text())
        except Exception: pass
    return {
        "api_key": os.environ.get("SERVICE_API_KEY") or cfg.get("api_key", ""),
        "api_base": os.environ.get("SERVICE_API_BASE") or cfg.get("api_base", "https://api.example.com"),
    }


def _call_tool(tool_name: str, arguments: dict) -> int:
    import requests

    if tool_name not in TOOLS:
        print(f"未知工具: {tool_name}\n可用: {', '.join(TOOLS)}", file=sys.stderr)
        return 1

    cfg = _load_config()
    if not cfg["api_key"]:
        print("错误: 未找到 API key", file=sys.stderr)
        return 1

    tool = TOOLS[tool_name]
    url = cfg["api_base"] + tool["path"]
    headers = {"Authorization": f"Bearer {cfg['api_key']}", "Content-Type": "application/json"}

    try:
        if tool["method"] == "GET":
            r = requests.get(url, headers=headers, params=arguments or None, timeout=120)
        elif tool["method"] == "DELETE":
            r = requests.delete(url, headers=headers, timeout=30)
        else:
            r = requests.post(url, headers=headers, json=arguments, timeout=120)

        # 响应处理：JSON 直接输出，非 JSON（文件等）输出原始文本
        content_type = r.headers.get("Content-Type", "")
        if "application/json" in content_type:
            print(json.dumps(r.json(), indent=2, ensure_ascii=False))
        else:
            print(r.text)
        return 0 if r.status_code == 200 else 1
    except requests.exceptions.Timeout:
        print("错误: 请求超时", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python <service>_api.py list | call <tool_name> '<json_args>'")
        return 1
    if sys.argv[1] == "list":
        for name, info in TOOLS.items():
            print(f"工具: {name}\n  描述: {info['desc']}\n  方法: {info['method']} {info['path']}\n  参数: {info['params']}\n")
        return 0
    elif sys.argv[1] == "call" and len(sys.argv) >= 3:
        args = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
        return _call_tool(sys.argv[2], args)
    print(f"未知操作: {sys.argv[1]}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
```

**使用此模板时**：
1. 替换 `<service>` 为实际服务名
2. 阅读 API 文档填写 TOOLS 字典
3. 调整 `_load_config()` 中的环境变量名和 API base
4. 如有路径参数（如 `/v1/items/{id}`），在 `_call_tool` 中用 `arguments.pop()` + `str.replace()` 处理

### HTTP 创建流程

1. 拿到用户 MCP 配置 JSON
2. 从包名推断底层 REST API，搜索 API 文档获取端点
3. 用 `requests` 验证关键端点的路径和认证方式
4. 创建目录 + 写入 keys.json、setup.sh
5. 基于模板编写 `<service>_api.py`，填入验证过的端点
6. 运行 `list` 确认工具列表，写 SKILL.md
7. 实测验证

---

## SKILL.md 写法（两种路线通用）

```markdown
---
name: <skill-name>
description: <功能介绍>。Use this skill when: <触发场景>
---

# <Skill 名称>

> **`SKILL_ROOT`** = 本 SKILL.md 所在的目录。下文路径以 `$SKILL_ROOT/` 开头，使用时替换为实际绝对路径

## 环境准备

首次使用或环境未初始化时：`bash $SKILL_ROOT/scripts/setup.sh`

## 工具列表

### <tool_name> — <功能简述>

\```bash
# stdio 路线：
source $SKILL_ROOT/.venv/bin/activate
python $SKILL_ROOT/scripts/call_tool.py call <tool_name> '{"param": "value"}'

# HTTP 路线：
python3 $SKILL_ROOT/scripts/<service>_api.py call <tool_name> '{"param": "value"}'
\```

参数：
- `param1`（必填）：说明
- `param2`（可选）：说明
```

---

## 测试 + 打包检查清单

打包完成后**必须验证**，不可跳过

```bash
# 1. 环境初始化
bash scripts/setup.sh            # 预期：无报错

# 2. 列出工具
# stdio: source .venv/bin/activate && python scripts/call_tool.py list
# HTTP:  python3 scripts/<service>_api.py list
# 预期：输出所有工具

# 3. 调用一个工具（最小参数验证）

# 4. 幂等性：重复运行 setup.sh 不报错
```

### 检查清单

- [ ] setup.sh 首次+重复运行成功
- [ ] 工具列表完整输出
- [ ] 至少一个工具调用返回正确结果
- [ ] SKILL.md 工具列表与实际输出一致
- [ ] **stdio**：`.gitignore` 含 `.venv/`，`mcp-config.json` 格式正确
- [ ] **HTTP**：端点路径经过实际验证（非猜测），无 MCP SDK / venv 依赖

**测试失败则不可交付**

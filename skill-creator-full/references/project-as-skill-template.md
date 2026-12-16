# 项目打包为 Skill 模板

将现有项目（Python 包、CLI 工具、自动化脚本等）封装为 Skill。

MCP 服务器打包参阅 [mcp-as-skill-template.md](mcp-as-skill-template.md)。

## 方式选择指南

| 项目规模 | 推荐方式 | 理由 |
|----------|---------|------|
| 单文件脚本 / 几个 .py 文件 | **B 拆分重组** | 文件少，直接放 src/ 更轻巧整洁 |
| 多模块项目 / 有复杂目录结构 | **A 项目嵌套** | 零改动不易出错，整体移入即可 |

**决策原则**：拆分重组更轻巧，但复杂项目容易出错丢文件；嵌套包装稍重但万无一失。拿不准就用嵌套。

---

## 原理：项目 vs Skill 的区别

**普通项目**（独立运行）：
```
my-project/
├── main.py
├── utils.py
├── config.yaml
├── requirements.txt
└── README.md
```

**Skill**（AI agent 调用）：需要 `SKILL.md` 作为入口 + 环境管理脚本 + `.gitignore`。

**核心转换思路**：给项目套一层 Skill 壳（SKILL.md + 脚本），让 AI agent 知道怎么初始化和调用。

---

## 方式 A：项目嵌套（零改动，适合多模块项目）

**原项目原封不动放进 skill 目录**，只在外层加 SKILL.md 和管理脚本。

```
my-skill/
├── SKILL.md              # AI agent 入口
├── .gitignore            # 规避运行时文件
├── scripts/
│   ├── setup.sh          # 初始化依赖
│   └── run.sh            # 统一调用入口（可选）
└── my-project/           # ← 原项目原样嵌入，不改任何东西
    ├── main.py
    ├── utils.py
    ├── config.yaml
    ├── requirements.txt
    └── ...
```

**转换步骤**：
1. 创建 skill 目录：`mkdir my-skill`
2. 原项目整体移入：`mv my-project/ my-skill/my-project/`
3. 如果原项目含 `.git/` 目录，移入后删除：`rm -rf my-skill/my-project/.git`
4. 写 `SKILL.md`、`scripts/setup.sh`、`.gitignore`
5. 完成

**优点**：项目代码零改动 / 升级时直接替换整个子目录 / 最简单

## 方式 B：拆分重组（轻巧，适合简单脚本/小项目）

**项目源码提取到 src/**，适合文件少、结构简单的项目。

```
my-skill/
├── SKILL.md
├── .gitignore
├── scripts/
│   ├── setup.sh
│   └── check_deps.sh
├── src/                  # ← 从原项目中提取的核心代码
│   ├── main.py
│   ├── config.yaml
│   └── requirements.txt
└── references/           # 可选：使用文档
    └── troubleshooting.md
```

**转换步骤**：
1. 创建 skill 目录结构：`mkdir -p my-skill/{scripts,src,references}`
2. 从原项目复制核心代码到 `src/`（去掉测试、文档等非必要文件）
3. 写 `SKILL.md`、`scripts/setup.sh`、`.gitignore`
4. 可选：将使用说明/排错表放入 `references/`

**注意**：复杂项目用此方式容易漏文件或破坏内部引用关系（如 `from my_project.utils import xxx` 移到 `src/` 后路径会断），遇到导入问题可通过添加 `__init__.py` 或 `sys.path` 调整解决。拿不准就用方式 A。

---

## 必备组件

### .gitignore（两种方式都必须有）

```gitignore
# 运行时生成
.venv/
node_modules/
__pycache__/
*.pyc
*.pyo

# 敏感信息
.env
keys.json

# 输出文件（按项目调整）
output/
data/
*.log

# 系统文件
.DS_Store
```

### scripts/setup.sh — 环境初始化

**方式 A（项目嵌套）**：
```bash
#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PROJECT_DIR="$SKILL_DIR/my-project"    # ← 改为实际项目目录名
VENV_DIR="$SKILL_DIR/.venv"

# Python 版本探测（按项目需求调整最低版本）
PYTHON="$(command -v python3.12 || command -v python3.11 || command -v python3)"
[ -z "$PYTHON" ] && echo "缺少 python3" && exit 1

if [ ! -d "$VENV_DIR" ]; then
    "$PYTHON" -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"
pip install -q --upgrade pip
pip install -q -r "$PROJECT_DIR/requirements.txt"

echo "环境就绪: $VENV_DIR"
```

**方式 B（拆分重组）**：
```bash
#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_DIR="$SKILL_DIR/.venv"

PYTHON="$(command -v python3.12 || command -v python3.11 || command -v python3)"
[ -z "$PYTHON" ] && echo "缺少 python3" && exit 1

if [ ! -d "$VENV_DIR" ]; then
    "$PYTHON" -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"
pip install -q --upgrade pip
pip install -q -r "$SKILL_DIR/src/requirements.txt"

echo "环境就绪: $VENV_DIR"
```

**要点**：`$SKILL_DIR` 相对定位 / venv 放 skill 目录内隔离 / 幂等可重复执行

> **非 Python 项目**：参照同样思路，把 venv 换成对应包管理（`npm install` / `go mod download`），run.sh 换成对应启动命令

### scripts/check_deps.sh — 依赖预检（可选）

以下为演示，实际以项目依赖为准：

```bash
#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
errors=0

[ ! -d "$SKILL_DIR/.venv" ] && echo "venv 不存在，运行: bash scripts/setup.sh" && errors=$((errors + 1))

for cmd in python3 ffmpeg; do  # ← 改为实际依赖的命令
    command -v "$cmd" &>/dev/null || { echo "缺少: $cmd"; errors=$((errors + 1)); }
done

[ $errors -eq 0 ] && echo "所有依赖就绪" || { echo "有 $errors 个问题"; exit 1; }
```

### scripts/run.sh — 统一调用入口（方式 A 推荐）

```bash
#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
source "$SKILL_DIR/.venv/bin/activate"

python "$SKILL_DIR/my-project/main.py" "$@"  # ← 改为实际入口文件
```

SKILL.md 中写 `bash scripts/run.sh --input <URL>` 即可。

---

## SKILL.md 写法要点

**Frontmatter**：description 用 `介绍做什么，Use this skill when: 触发场景` 格式

**Body 结构**：
```markdown
# [技能名]

> **`SKILL_ROOT`** = 本 SKILL.md 所在的目录。下文路径以 `$SKILL_ROOT/` 开头，使用时替换为实际绝对路径

## 环境准备
首次使用或环境未初始化时：`bash $SKILL_ROOT/scripts/setup.sh`
验证依赖：`bash $SKILL_ROOT/scripts/check_deps.sh`

## 使用方式

### 完整流水线
bash $SKILL_ROOT/scripts/run.sh --input <URL>

### 单步操作（方式 B 适用）
source $SKILL_ROOT/.venv/bin/activate
python $SKILL_ROOT/src/download.py --url <URL>

## 配置
修改 `$SKILL_ROOT/my-project/config.yaml`（或 `$SKILL_ROOT/src/config.yaml`）调整参数

## 排错
参阅 [troubleshooting.md](references/troubleshooting.md)
```

**原则**：SKILL.md 只写「怎么调用」不写实现 / 细节放 references/ / 路径用 `$SKILL_ROOT/` 前缀

---

## 强制功能测试（项目型 Skill 必须执行）

项目型 skill 不同于纯文档 skill，**打包完成后必须验证可用性**，不可跳过。

### 测试步骤

```bash
# 1. 环境初始化测试
bash scripts/setup.sh
# 预期：无报错，输出"环境就绪"

# 2. 依赖预检测试（如有）
bash scripts/check_deps.sh
# 预期：无报错，输出"所有依赖就绪"

# 3. 核心功能测试 — 用最小输入跑通主流程
bash scripts/run.sh --input <测试输入>
# 或：source .venv/bin/activate && python src/main.py --input <测试输入>
# 预期：正常输出结果，无报错
```

### 测试检查清单

- [ ] setup.sh 首次运行成功
- [ ] setup.sh 重复运行不报错（幂等性）
- [ ] 主功能至少跑通一个完整流程
- [ ] 输出文件/结果符合预期

**测试失败则不可交付**，修复后重新测试直到通过。

---

## 实际案例：video-pipeline（方式 B）

```
video-pipeline/                        # Skill 根目录
├── SKILL.md                           # ~70行调用流程
├── .gitignore                         # .venv/ + output/ + __pycache__/
├── scripts/
│   ├── setup.sh                       # venv + pip install
│   └── check_deps.sh                  # python3/ffmpeg/yt-dlp 检查
├── src/                               # 项目核心代码
│   ├── pipeline.py                    # 主入口
│   ├── download_video.py
│   ├── parallel_transcribe.py
│   ├── generate_summary.py
│   ├── bcut_asr.py
│   ├── config.yaml
│   └── requirements.txt
└── references/
    ├── platforms.md                    # 6 平台降级链路
    └── troubleshooting.md             # 错误速查表
```

---

## 打包检查清单

- [ ] 选择打包方式（A 嵌套 / B 拆分）
- [ ] `.gitignore` 包含 `.venv/`、`__pycache__/`、输出目录
- [ ] setup.sh 一键初始化，幂等可重复
- [ ] 项目代码可独立运行（不依赖 skill 目录外的文件）
- [ ] config 不含敏感信息（API key 用环境变量），`.env`/`keys.json` 已加入 `.gitignore`
- [ ] SKILL.md description 包含功能触发词
- [ ] SKILL.md 内路径使用 `$SKILL_ROOT/` 前缀（如引用内部文件）
- [ ] 首次流程清晰：setup → check → run
- [ ] **功能测试通过**（见上方强制测试章节）

## 跨平台注意

- shebang: `#!/usr/bin/env bash`
- 路径: `/` 不用 `\`
- Python: `python3` 不用 `python`
- macOS 缺工具标注 `brew install` 方式

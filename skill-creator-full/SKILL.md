---
name: skill-creator-full
description: >
  创建、修改、优化 skill 并衡量其性能。
  Use this skill when: 从零创建 skill、写 SKILL.md、将现有项目/MCP 封装打包为 skill、
  更新或优化已有 skill、运行 eval 测试 skill、benchmark 性能对比、优化 description 提高触发准确率、
  turn this into a skill、技能创建
---

# Skill Creator

核心流程：Draft → Test → Review → Improve → Repeat

- 确定 skill 功能和实现思路
- 写草稿
- 创建 test prompt，用 claude-with-access-to-the-skill 运行
- 用 `eval-viewer/generate_review.py` 展示结果，用户定性+定量评估
- 根据反馈改进，重复直到满意
- 扩大测试集，再验证一轮

判断用户在流程中的位置，灵活切入。已有草稿可直接进 eval/iterate。用户不想跑 eval 也可以 vibe 模式。完成后可用 description optimizer 优化触发率

## Communicating with the user

注意用户技术水平差异，根据上下文线索调整术语。"evaluation"/"benchmark" 可直接用，"JSON"/"assertion" 等需确认用户理解后再用，不确定时简要解释

---

## Creating a skill

### Skill Type Detection

先判断用户要创建的 skill 类型：

- **从零开始写** → 继续下方 Capture Intent 流程
- **把现有项目封装为 skill** → 参阅 [project-as-skill-template.md](references/project-as-skill-template.md)
- **把 MCP server 封装为 skill** → 参阅 [mcp-as-skill-template.md](references/mcp-as-skill-template.md)
- **为 Openclaw 平台创建 skill** → 参阅 [openclaw-skill-guide.md](references/openclaw-skill-guide.md) 了解扩展 YAML 字段，其他流程照旧

封装型 skill 完成后，同样可进入下方的 eval/iterate 流程进行质量验证

### Capture Intent

Start by understanding the user's intent. The current conversation might already contain a workflow the user wants to capture (e.g., they say "turn this into a skill"). If so, extract answers from the conversation history first — tools used, step sequence, corrections made, input/output formats observed. The user may need to fill gaps, and should confirm before proceeding

1. What should this skill enable AI agent to do?
2. When should this skill trigger? (what user phrases/contexts)
3. What's the expected output format?
4. Should we set up test cases to verify the skill works? Skills with objectively verifiable outputs (file transforms, data extraction, code generation, fixed workflow steps) benefit from test cases. Skills with subjective outputs (writing style, art) often don't need them. Suggest the appropriate default based on skill type, but let the user decide

### Interview and Research

Proactively ask questions about edge cases, input/output formats, example files, success criteria, and dependencies. Wait to write test prompts until this part is ironed out

Check available MCPs — if useful for research (searching docs, finding similar skills, looking up best practices), research in parallel via subagents if available, otherwise inline. Come prepared with context to reduce burden on the user

### Write the SKILL.md

YAML frontmatter 字段：

- **name**: skill 标识符
- **description**: 唯一的触发判据（≤1024字符）。推荐格式：`介绍做什么，Use this skill when: 触发场景/关键词`。AI agent 倾向于 undertrigger，所以 description 要写得"主动"一些，把相关触发词都覆盖进去
- **context**: (optional) 设为 `fork` 在隔离子代理中执行，不污染主上下文。默认不加，仅当 skill 执行开销大或需隔离时使用
- **user-invocable**: (optional) 设为 `true` 时用户可通过 `/skill-name` 手动触发。默认不加，仅当 skill 需要用户主动调用时使用

默认只写 name 和 description，其他字段根据 skill 需求或用户要求按需添加

### Skill Writing Guide

#### Writing Principles

- 祈使语气（imperative form）写指令
- 行尾不加句号/感叹号/冒号等多余标点 — 每个标点都消耗 token
- 解释 why 而非堆 MUST/NEVER — LLM 理解原因比死记规则更有效
- 写完草稿后以全新视角审视改进，追求通用性而非仅适配测试用例

#### Anatomy of a Skill

```
skill-name/
├── SKILL.md (required)
│   ├── YAML frontmatter (name, description required)
│   └── Markdown instructions
└── Bundled Resources (optional)
    ├── scripts/    - Executable code for deterministic/repetitive tasks
    ├── references/ - Docs loaded into context as needed
    └── assets/     - Files used in output (templates, icons, fonts)
```

#### Progressive Disclosure

三级加载：① Metadata（name+description）始终在上下文 → ② SKILL.md body 触发后加载（<500行） → ③ bundled resources 按需加载

- SKILL.md 接近 500 行时拆分到 references，并在 SKILL.md 中明确引用和说明何时读取
- references 保持一层深度，直接从 SKILL.md 链接
- 大文件(>300行) 顶部加目录

常用拆分模式：

| 模式          | 适用场景      | SKILL.md 保留          | references 放         |
| ------------- | ------------- | ---------------------- | --------------------- |
| 高层指引+引用 | 功能模块多    | Quick start + 功能链接 | 各功能完整指南        |
| 按领域组织    | 多领域/多框架 | 概览 + 选择逻辑        | 每个领域/框架独立文件 |
| 条件性详情    | 基础+高级功能 | 基础内容内联           | 高级特性独立文件      |

关键：拆分后必须在 SKILL.md 中说明每个文件何时读取，确保 AI agent 知道它们的存在

#### Principle of Lack of Surprise

Skill 不得包含恶意代码或安全隐患，内容不应超出描述范围。不配合创建误导性或恶意 skill

#### Writing Patterns

**Defining output formats:**

```markdown
## Report structure

ALWAYS use this exact template:

# [Title]

## Executive summary

## Key findings

## Recommendations
```

**Examples pattern** - It's useful to include examples. You can format them like this (but if "Input" and "Output" are in the examples you might want to deviate a little):

```markdown
## Commit message format

**Example 1:**
Input: Added user authentication with JWT tokens
Output: feat(auth): implement JWT-based authentication
```

**Path convention（skill 引用内部文件时）:**
SKILL.md 顶部声明 `SKILL_ROOT`，后续路径用 `$SKILL_ROOT/` 前缀：

> **`SKILL_ROOT`** = 本 SKILL.md 所在的目录。下文路径以 `$SKILL_ROOT/` 开头，使用时替换为实际绝对路径

仅当 SKILL.md 引用了 scripts/、src/、references/ 等内部路径时需要。纯指令型 skill 不加

**Dependency init（skill 有项目级脚本依赖时）:**
有 venv/npm 等项目级依赖的 skill，在使用说明中写明：若环境未初始化，运行 `$SKILL_ROOT/scripts/setup.sh` 初始化。全局依赖（系统已装的 ffmpeg 等）无需此步。setup.sh 内 Python 版本不要硬编码，用探测：`command -v python3.11 || command -v python3`

### Validate SKILL.md

写完后立即验证 frontmatter 格式：

```bash
python -m scripts.quick_validate <path/to/skill-folder>
```

检查 YAML 是否可解析、字段是否只用了允许的 key（name/description/license/allowed-tools/metadata/compatibility）。通过后再进入测试阶段

### Test Cases

After writing the skill draft, come up with 2-3 realistic test prompts — the kind of thing a real user would actually say. Share them with the user: "Here are a few test cases I'd like to try. Do these look right, or do you want to add more?" Then run them

Save test cases to `evals/evals.json`. Don't write assertions yet — just the prompts. Draft assertions in the next step while runs are in progress

```json
{
  "skill_name": "example-skill",
  "evals": [
    {
      "id": 1,
      "prompt": "User's task prompt",
      "expected_output": "Description of expected result",
      "files": []
    }
  ]
}
```

See `references/schemas.md` for the full schema (including the `assertions` field, added later)

## Running and evaluating test cases

This section is one continuous sequence — don't stop partway through. Do NOT use `/skill-test` or any other testing skill

Put results in `<skill-name>-workspace/` as a sibling to the skill directory. Within the workspace, organize by iteration (`iteration-1/`, `iteration-2/`, etc.) and within that, each test case gets a directory (`eval-0/`, `eval-1/`, etc.). Create directories as you go

### Step 1: Spawn all runs (with-skill AND baseline) in the same turn

For each test case, spawn two subagents in the same turn — one with the skill, one without. Don't spawn with-skill runs first and come back for baselines later. Launch everything at once so it finishes around the same time

**With-skill run:**

```
Execute this task:
- Skill path: <path-to-skill>
- Task: <eval prompt>
- Input files: <eval files if any, or "none">
- Save outputs to: <workspace>/iteration-<N>/eval-<ID>/with_skill/outputs/
- Outputs to save: <what the user cares about — e.g., "the .docx file", "the final CSV">
```

**Baseline run** (same prompt, but the baseline depends on context):

- **Creating a new skill**: no skill at all. Same prompt, no skill path, save to `without_skill/outputs/`
- **Improving an existing skill**: the old version. Before editing, snapshot the skill (`cp -r <skill-path> <workspace>/skill-snapshot/`), then point baseline subagent at the snapshot. Save to `old_skill/outputs/`

Write an `eval_metadata.json` for each test case (assertions can be empty for now). Give each eval a descriptive name based on what it's testing — not just "eval-0". Use this name for the directory too. If this iteration uses new or modified eval prompts, create these files for each new eval directory — don't assume they carry over

```json
{
  "eval_id": 0,
  "eval_name": "descriptive-name-here",
  "prompt": "The user's task prompt",
  "assertions": []
}
```

### Step 2: While runs are in progress, draft assertions

Don't just wait for runs to finish — use this time productively. Draft quantitative assertions for each test case and explain them to the user. If assertions already exist in `evals/evals.json`, review them and explain what they check

Good assertions are objectively verifiable with descriptive names — they should read clearly in the benchmark viewer so someone glancing at results immediately understands what each one checks. Subjective skills (writing style, design quality) are better evaluated qualitatively — don't force assertions onto things that need human judgment

Update `eval_metadata.json` files and `evals/evals.json` with the assertions once drafted. Also explain to the user what they'll see in the viewer — both qualitative outputs and quantitative benchmark

### Step 3: As runs complete, capture timing data

When each subagent task completes, you receive a notification containing `total_tokens` and `duration_ms`. Save this data immediately to `timing.json` in the run directory:

```json
{
  "total_tokens": 84852,
  "duration_ms": 23332,
  "total_duration_seconds": 23.3
}
```

This is the only opportunity to capture this data — it comes through the task notification and isn't persisted elsewhere. Process each notification as it arrives rather than batching

### Step 4: Grade, aggregate, and launch the viewer

Once all runs are done:

1. **Grade each run** — spawn a grader subagent (or grade inline) per `agents/grader.md`, evaluate each assertion against outputs. Save to `grading.json` in each run directory. The grading.json expectations array must use fields `text`, `passed`, and `evidence` (not `name`/`met`/`details` or other variants) — the viewer depends on exact field names. For assertions that can be checked programmatically, write and run a script rather than eyeballing it

2. **Aggregate into benchmark** — run the aggregation script from the skill-creator directory:

   ```bash
   python -m scripts.aggregate_benchmark <workspace>/iteration-N --skill-name <name>
   ```

   This produces `benchmark.json` and `benchmark.md` with pass_rate, time, and tokens for each configuration, with mean ± stddev and delta. If generating benchmark.json manually, see `references/schemas.md` for the exact schema
   Put each with_skill version before its baseline counterpart

3. **Do an analyst pass** — read benchmark data and surface patterns the aggregate stats might hide. See `agents/analyzer.md` ("Analyzing Benchmark Results" section) for what to look for — non-discriminating assertions, high-variance evals, time/token tradeoffs

4. **Launch the viewer** with both qualitative outputs and quantitative data:

   ```bash
   nohup python <skill-creator-path>/eval-viewer/generate_review.py \
     <workspace>/iteration-N \
     --skill-name "my-skill" \
     --benchmark <workspace>/iteration-N/benchmark.json \
     > /dev/null 2>&1 &
   VIEWER_PID=$!
   ```

   For iteration 2+, also pass `--previous-workspace <workspace>/iteration-<N-1>`.

   **Cowork / headless environments:** If `webbrowser.open()` is not available or no display, use `--static <output_path>` to write a standalone HTML file. Feedback will be downloaded as `feedback.json` when the user clicks "Submit All Reviews". Copy into workspace directory for next iteration

Note: use generate_review.py to create the viewer; no need to write custom HTML

5. **Tell the user** something like: "I've opened the results in your browser. There are two tabs — 'Outputs' lets you click through each test case and leave feedback, 'Benchmark' shows the quantitative comparison. When you're done, come back here and let me know."

### What the user sees in the viewer

The "Outputs" tab shows one test case at a time:

- **Prompt**: the task given
- **Output**: files the skill produced, rendered inline where possible
- **Previous Output** (iteration 2+): collapsed, showing last iteration's output
- **Formal Grades** (if grading was run): collapsed, showing assertion pass/fail
- **Feedback**: textbox that auto-saves as they type
- **Previous Feedback** (iteration 2+): their comments from last time, below the textbox

The "Benchmark" tab shows stats summary: pass rates, timing, token usage per configuration, with per-eval breakdowns and analyst observations

Navigation via prev/next buttons or arrow keys. When done, click "Submit All Reviews" which saves all feedback to `feedback.json`

### Step 5: Read the feedback

When the user tells you they're done, read `feedback.json`:

```json
{
  "reviews": [
    {
      "run_id": "eval-0-with_skill",
      "feedback": "the chart is missing axis labels",
      "timestamp": "..."
    },
    { "run_id": "eval-1-with_skill", "feedback": "", "timestamp": "..." },
    {
      "run_id": "eval-2-with_skill",
      "feedback": "perfect, love this",
      "timestamp": "..."
    }
  ],
  "status": "complete"
}
```

Empty feedback means the user thought it was fine. Focus improvements on test cases where the user had specific complaints

Kill the viewer server when you're done with it:

```bash
kill $VIEWER_PID 2>/dev/null
```

---

## Improving the skill

This is the heart of the loop. You've run test cases, the user has reviewed results, and now you need to make the skill better based on their feedback

### How to think about improvements

1. **从反馈中泛化** — skill 会被无数不同的 prompt 使用，别为了当前测试用例过拟合。与其加 fiddly 补丁或 MUST 约束，不如换个思路/比喻/模式
2. **保持精简** — 读 transcript 而非只看结果，找出 skill 让模型浪费时间的指令，删掉无效部分
3. **解释 why** — LLM 理解原因比死记规则更强大。发现自己写 ALWAYS/NEVER 全大写时，重构为 reasoning
4. **发现重复劳动** — 如果多个测试的 subagent 都独立写了类似脚本（如 `create_docx.py`），把它提取到 `scripts/` 中复用

### The iteration loop

After improving the skill:

1. Apply your improvements to the skill
2. Validate the changes: `python -m scripts.quick_validate <path/to/skill-folder>`
3. Rerun all test cases into a new `iteration-<N+1>/` directory, including baseline runs. If creating a new skill, baseline is always `without_skill` — stays the same across iterations. If improving an existing skill, use your judgment on the baseline: original version the user came in with, or previous iteration
4. Launch the reviewer with `--previous-workspace` pointing at the previous iteration
5. Wait for the user to review and tell you they're done
6. Read the new feedback, improve again, repeat

Keep going until:

- The user says they're happy
- The feedback is all empty (everything looks good)
- You're not making meaningful progress

---

## Advanced: Blind comparison

For more rigorous comparison between two skill versions, there's a blind comparison system — see `agents/comparator.md` and `agents/analyzer.md`. Basic idea: give two outputs to an independent agent without telling it which is which, let it judge quality, then analyze why the winner won. Optional, requires subagents, most users won't need it

---

## Description Optimization

The description field in SKILL.md frontmatter is the primary mechanism determining whether AI agent invokes a skill. After creating or improving a skill, offer to optimize the description for better triggering accuracy

### Step 1: Generate trigger eval queries

Create 20 eval queries — a mix of should-trigger and should-not-trigger. Save as JSON:

```json
[
  { "query": "the user prompt", "should_trigger": true },
  { "query": "another prompt", "should_trigger": false }
]
```

The queries must be realistic — concrete, specific, with detail like file paths, personal context, column names, URLs, backstory. Some in lowercase, with abbreviations/typos/casual speech. Mix different lengths, focus on edge cases rather than clear-cut

Bad: `"Format this data"`, `"Extract text from PDF"`, `"Create a chart"`

Good: `"ok so my boss just sent me this xlsx file (its in my downloads, called something like 'Q4 sales final FINAL v2.xlsx') and she wants me to add a column that shows the profit margin as a percentage. The revenue is in column C and costs are in column D i think"`

For **should-trigger** queries (8-10): different phrasings of the same intent — some formal, some casual. Include cases where the user doesn't explicitly name the skill but clearly needs it. Uncommon use cases and cases where this skill competes with another but should win

For **should-not-trigger** queries (8-10): most valuable are near-misses — queries sharing keywords or concepts with the skill but actually needing something different. Adjacent domains, ambiguous phrasing where naive keyword match would trigger but shouldn't

Key: don't make should-not-trigger queries obviously irrelevant. "Write a fibonacci function" as a negative test for a PDF skill is too easy — doesn't test anything. Negative cases should be genuinely tricky

### Step 2: Review with user

Present the eval set to the user for review using the HTML template:

1. Read the template from `assets/eval_review.html`
2. Replace the placeholders:
   - `__EVAL_DATA_PLACEHOLDER__` → the JSON array of eval items (no quotes around it — it's a JS variable assignment)
   - `__SKILL_NAME_PLACEHOLDER__` → the skill's name
   - `__SKILL_DESCRIPTION_PLACEHOLDER__` → the skill's current description
3. Write to a temp file (e.g., `/tmp/eval_review_<skill-name>.html`) and open it: `open /tmp/eval_review_<skill-name>.html`
4. The user can edit queries, toggle should-trigger, add/remove entries, then click "Export Eval Set"
5. The file downloads to `~/Downloads/eval_set.json` — check Downloads folder for the most recent version in case there are multiple (e.g., `eval_set (1).json`)

This step matters — bad eval queries lead to bad descriptions

### Step 3: Run the optimization loop

Tell the user: "This will take some time — I'll run the optimization loop in the background and check on it periodically."

Save the eval set to the workspace, then run in the background:

```bash
python -m scripts.run_loop \
  --eval-set <path-to-trigger-eval.json> \
  --skill-path <path-to-skill> \
  --model <model-id-powering-this-session> \
  --max-iterations 5 \
  --verbose
```

Use the model ID from your system prompt (the one powering the current session) so triggering test matches what the user actually experiences

While it runs, periodically tail the output to give the user updates on iteration progress and scores

This handles the full optimization loop automatically: splits eval set 60/40 train/test, evaluates current description (3 runs per query for reliability), calls AI agent with extended thinking to propose improvements, re-evaluates on both train and test, iterating up to 5 times. Opens HTML report when done, returns JSON with `best_description` — selected by test score to avoid overfitting

### How skill triggering works

Understanding the triggering mechanism helps design better eval queries. Skills appear in AI agent's `available_skills` list with name + description, and AI agent decides whether to consult based on that description. Key insight: AI agent only consults skills for tasks it can't easily handle on its own — simple one-step queries may not trigger even if description matches perfectly, because AI agent can handle them directly with basic tools

This means eval queries should be substantive enough that AI agent would benefit from consulting a skill. Simple queries like "read file X" are poor test cases — they won't trigger regardless of description quality

### Step 4: Apply the result

Take `best_description` from the JSON output and update the skill's SKILL.md frontmatter. Show the user before/after and report the scores

---

### Package and Present (only if `present_files` tool is available)

Check whether you have access to the `present_files` tool. If not, skip this step. If yes, package the skill and present the .skill file to the user:

```bash
# Default: excludes .venv, node_modules, .git, .env, build artifacts, etc.
python -m scripts.package_skill <path/to/skill-folder>

# Preview what would be packaged without creating the file
python -m scripts.package_skill <path/to/skill-folder> --dry-run

# Force-include dirs/files that are excluded by default (repeatable)
python -m scripts.package_skill <path/to/skill-folder> --include .venv --include node_modules
```

After packaging, direct the user to the resulting `.skill` file path so they can install it

---

## 环境适配

| 环境          | 差异                                                                                                                                                                                      |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Claude.ai** | 无 subagent → 测试逐个串行执行，跳过 baseline。无浏览器时跳过 viewer，在对话中直接展示结果。跳过 quantitative benchmark 和 description optimization（需 `claude -p`）。packaging 正常可用 |
| **Cowork**    | 有 subagent，主流程不变。viewer 用 `--static <path>` 生成静态 HTML 供用户下载打开。feedback.json 通过文件下载获取。description optimization 正常可用                                      |

两个环境都必须在自己修改 skill 前先让用户看到结果 — Claude.ai 在对话中展示，Cowork 用 `generate_review.py --static`

---

## Reference files

The agents/ directory contains instructions for specialized subagents. Read them when spawning the relevant subagent

- `agents/grader.md` — How to evaluate assertions against outputs
- `agents/comparator.md` — How to do blind A/B comparison between two outputs
- `agents/analyzer.md` — How to analyze why one version beat another

The references/ directory has additional documentation:

- `references/schemas.md` — JSON structures for evals.json, grading.json, etc
- `references/project-as-skill-template.md` — 将现有项目封装为 skill 的模板和流程
- `references/mcp-as-skill-template.md` — 将 MCP server 封装为 skill 的模板和流程
- `references/openclaw-skill-guide.md` — Openclaw 平台扩展 YAML 字段说明
- `references/stress-testing.md` — 防御型 skill 的压力场景测试方法（TDD Red/Green/Refactor）

---

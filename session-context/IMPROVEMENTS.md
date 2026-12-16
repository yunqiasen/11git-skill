# Session-Context Skill 改进日志

**日期**: 2026-04-01  
**触发原因**: 用户反馈"生成的记忆文档不够详细，感觉丢失了一些东西"

---

## 🔴 诊断：三层信息丢失

| 层级 | 问题 | 后果 |
|------|------|------|
| **颗粒度不足** | Timeline 规则模糊，"materially distinct" 无定义 | 5 个相关决策被合并成 1 句话 |
| **维度分类混乱** | Timeline、Evidence、Decisions 职责重叠 | 同一信息在多处被压缩，关键上下文丢失 |
| **验证状态透明** | 没有区分"已验证 vs 假设 vs 未验证" | 下一会话不知道信息的置信度 |

---

## ✅ 四处关键改进

### 1. **Session Timeline** — 从模糊到精确
**之前**:
```
- [Absolute time or ordered step] [action / discovery / correction] — [impact]
```

**之后**:
```markdown
### Session Timeline Format
Each bullet = **one materially distinct event only**

- Mark type: `[Attempt]` `[Discovery]` `[Correction]` `[Verification]`
- Mark status: `✓ verified`, `✗ rejected`, `? pending`
- Format: `- [Type] [what] — [why it changed work]`
- **Do NOT merge**: "tried X, found Y, decided Z" = **3 separate bullets**

Example:
- [Attempt] npm start with NODE_ENV=prod — crashed OOM
- [Discovery] Memory leak only in prod mode — suggests env-specific issue
- [Correction] User said "must work in prod" — invalidates test-only approach
- [Verification] ✓ Fixed with --max-old-space-size=4096 — load test passed
```

**效果**: 从"5 个步骤" → "5 个清晰的独立事件"

---

### 2. **拆分 Evidence 为三个独立维度**
**之前**:
- `Files and Commands` 混在一起
- `Evidence and Verification` 很模糊

**之后**:
```markdown
### Critical State Snapshots
[记录验证状态：✓ verified / ✗ rejected / ? pending]

### Material Files and Changes
[完整路径 + 状态 + 为什么重要 + 关键行号]

### Commands That Changed Work
[精确命令 + 目的 + 结果 + 为什么重要]

### Evidence Matrix (complex only)
[假设/测试方式/结果 的矩阵]
```

**效果**: 不再混淆文件、命令、状态——每个维度清晰独立

---

### 3. **Decisions** — 补充决策背景（WHY）
**之前**:
```
- [Important decision or correction]
- [Why it was chosen or why the earlier path was wrong]
```

**之后**:
```markdown
- **Decision**: [exactly what was chosen]
  - **Why**: [constraint that locked it in]
  - **Rejected**: [alternatives tried and why not]
  - **Still valid?**: [will user keep this choice?]
```

**效果**: 不是"用了 async/await"，而是"用了 async/await，因为用户代码库已经全是 async/await，一致性比微优化重要。这个决策在用户改架构之前一直有效"

---

### 4. **Reusable Lessons** — 从泛泛而谈到可复用
**之前**:
```
- **Lesson:** [non-obvious takeaway]
- **Why it matters:** [...]
```

**之后**:
```markdown
- **Lesson**: [general principle]
  - **Specific incident**: [what happened in THIS session]
  - **Why costly**: [what was surprising or time-consuming]
  - **When to apply**: [pattern to watch for]
  - **Action next time**: [concrete first step]
```

**例子**（改前 vs 改后）:

❌ 改前:
```
- **Lesson**: JSON 解析注意空格
```

✅ 改后:
```
- **Lesson**: JSON 解析失败常常是空格，不是格式
  - **Incident**: 这个会话花了 30min 调 "Invalid JSON"，实际是 Windows BOM 字符
  - **Action next time**: JSON 前先跑 `file -b` 和 `head -c 1 | od -c`
```

---

## 📊 改进前后对比

| 维度 | 改前 | 改后 |
|------|------|------|
| **Timeline 颗粒度** | "尝试了 X，发现了问题" 1 行 | "Attempt"、"Discovery"、"Correction" 各占 1 行 + 验证状态 |
| **文件+命令信息** | 重复定义，难以区分 | 独立 3 个维度（State / Files / Commands），各有清晰格式 |
| **验证状态** | 隐含在描述中 | 显式标记 ✓/✗/? |
| **决策记录** | "选了 A"，原因隐含 | "选了 A，因为 [user constraint]，试过 B 但 [reason]，有效期到..." |
| **经验教训** | 泛泛而谈 | 带具体发生的场景 + 下次具体怎么做 |

---

## 🎯 效果预期

使用改进后的规则生成的文档：

✅ **能做到**:
- 下一个会话不需要打开完整 transcript，看 Snapshot + Timeline + Resume Here 就能继续
- 清楚地知道每个状态/决策的置信度（✓ 验证过 vs ? 还没验证）
- 看到具体为什么做了这个选择，下次就不会重复踩坑
- Timeline 不会出现"逻辑跳跃"，每一步都清晰

❌ **能避免**:
- "记忆里有个问题，但找不到具体是什么"
- "上次为什么这么做呢？" — 原因丢失
- Timeline 5 个步骤被压缩成 1 句话，下一次复现要重新调查
- 重复踩同一个坑（因为教训太泛泛）

---

## 🔧 如何使用

下次调用 `/session-context` 时，skill 会自动按新规则生成文档。

**关键检查清单**（生成时内部验证）:
- [ ] Timeline 中每个事件都有类型标记 `[Action]` 
- [ ] 状态都有 ✓/✗/? 标记
- [ ] 决策后面都有 "Why" 和约束信息
- [ ] 文件列表包括完整路径 + key lines
- [ ] Lessons 都带具体发生过的场景，不是泛泛而谈
- [ ] 没有句子合并多个独立事件

---

## 📝 改动清单

修改文件: `/Users/yunqiroot/.cc-switch/skills/session-context/SKILL.md`

1. ✅ 补充 Session Timeline 颗粒度规则 + 类型标记
2. ✅ 拆分文件/命令/状态为独立维度，各含格式规范
3. ✅ 补充 Decisions 的决策背景（Why + Alternatives + Validity）
4. ✅ 增强 Reusable Lessons 的可复用性（Incident + When + Action）
5. ✅ 更新 Quality Bar 与新规则对齐
6. ✅ 补充 Detailed Format Rules 部分（新增）

---

**核心逻辑**: 从"压缩内容以追求短"改为"保留细节但优化组织结构"。  
**抓手**: 验证状态 ✓/✗/? + 事件类型标记 + 决策约束记录 = 下一会话的清晰上下文。

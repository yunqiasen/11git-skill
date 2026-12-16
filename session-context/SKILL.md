---
name: session-context
description: >
  Create a restart-ready, client-agnostic handoff summary of the current conversation, capture the reusable lessons and decision trail worth carrying forward, and save it to the project root as a short themed markdown filename plus timestamp. The saved handoff is plain Markdown any agent (Claude Code or Codex) can read to resume later.
  Use this skill when: the user asks to compress context, compact the session, summarize current progress, save progress for later, create a handoff summary, create a checkpoint, hand off to a new session, or persist session context in the project root
---

# Session Context

Create a handoff that helps the next session continue immediately

This skill is for dense, high-signal handoff notes, not ultra-short summaries

Prefer high information density over aggressive compression:

- Use short bullets instead of long paragraphs
- Keep one materially distinct fact per bullet
- Preserve every decision, correction, artifact, test, and blocker that changed the work
- Compress wording, not coverage

Do not dump the full transcript back to the user. Preserve only what matters for resuming work and avoiding repeated mistakes

## What to capture

- The current task and why it matters now
- The latest concrete state of the work
- The exact current hypothesis or root cause if one exists
- Important decisions, corrections, and rejected paths
- Important user feedback that changed direction, tone, or acceptance criteria
- Each materially distinct step in the investigation or implementation
- Files, commands, outputs, and verification that the next session will need
- Distinct errors, symptoms, or failure signatures that established a pattern
- For debugging: requested model/provider/tool vs actual model/provider/tool vs why they differed
- The reusable lessons or gotchas that would save time next time
- Pending tasks and the exact restart point

Ignore filler, repeated phrasing, and obvious facts that are already easy to recover from code or docs

## Do not duplicate existing artifacts

Content already captured in other artifacts — specs, plans, ADRs, issues, commits, diffs, prior handoffs — must not be restated. Reference them by path or URL instead, with one line on what they contain and which part is relevant. A pointer plus relevance beats a lossy paraphrase, and keeps this handoff focused on what exists only in the conversation

Do not over-compress distinct events into one generic sentence. If five different models, files, or failed attempts mattered, list all five in compact form

Convert relative dates to absolute dates when they matter. For example, replace `today` with `2026-03-31`

If any state is unclear, inspect the workspace or recent changes before summarizing instead of guessing

### Preserve identifiers verbatim

Technical identifiers are the first thing lost when a summary paraphrases prose. A handoff that says "updated the config file" instead of `config/redis.ts` forces the next session to re-explore — the exact cost this skill exists to avoid.

Copy these verbatim, never paraphrase, round, or reword:

- File paths — full paths, e.g. `src/auth/session.service.ts`, not "the session service"
- Function, class, variable names — `refreshToken()`, not "the refresh helper"
- Error messages and error codes — the literal string / code, e.g. `ECONNREFUSED`, `401 Unauthorized`
- Commit SHAs, branch names, version pins — `a3f9c21`, `PyJWT 2.8`, not "the recent commit"
- Numeric values that carry meaning — ports, timeouts, line numbers, test counts

When an identifier appears in prose, still keep it exact. Prose around it may compress; the identifier itself may not.

### Anchor early-session constraints

The first turns of a session often carry constraints, requirements, and architectural decisions that cannot be re-derived from code or later messages. These are the easiest to lose because they scroll out of recent context, yet losing them silently breaks future work.

Extract them into a dedicated preamble section that survives regardless of how much the rest is compressed. Capture: hard requirements the user stated, acceptance criteria, chosen architecture and why, and any explicit "must / must not" the user set. Treat this section as non-compressible — it is carried forward whole into every future handoff.

## Coverage policy

When the session is medium or large, the summary must be dense enough that the next session does not need to re-open the whole transcript

Use these rules:

- Keep prose tight, but do not omit materially distinct facts
- Prefer 1 line per event over 1 paragraph that merges many events
- If the session involved multiple models, providers, agents, channels, files, or commands, enumerate them explicitly
- If the user corrected the approach multiple times, keep each correction that changed work
- If there were multiple failed hypotheses, keep each failed hypothesis and the evidence that killed it
- If there were 5 or more material commands, include all of them unless they are exact duplicates
- If there were 5 or more material files, include all of them unless they are trivial
- For complex debugging sessions, include a compact timeline and a verification matrix

Do not target a tiny file. For a complex multi-step session, a handoff under roughly 150 lines is usually under-documented unless the work truly was simple

## Optional focus hint

`$ARGUMENTS` may contain a short topic hint such as `openclaw skill` or `telegram setup`

If it is present:

- Use it to bias the summary emphasis
- Use it to help choose the filename theme
- Do not omit other active blockers or pending work that the next session still needs

If it is empty, infer the dominant topic from the conversation

## Probe-based self-check

Before writing the summary, silently probe it the way the next session will. Freeform checklists let omissions pass silently — a probe fails out loud because it asks a concrete question the handoff must answer. If you cannot answer a probe from your draft alone, the draft is missing something; add it before saving.

Run one probe from each category:

- **Recall** — "What was the exact original error / symptom?" Tests that literal errors, codes, and starting state survived, not a vague paraphrase.
- **Artifact** — "Which files were created or modified, by full path, and what changed in each?" Tests that the artifact trail is complete and identifiers are verbatim.
- **Continuation** — "What is the exact next action, and what does it depend on?" Tests that the restart point is actionable without re-reading the transcript.
- **Decision** — "What did we decide about X, why, and what did we reject?" Tests that the decision trail and its rationale survived, so the next session does not reopen settled questions.

Add probes for the session's own risk areas — a debugging session probes each failed hypothesis and what killed it; a migration probes source-vs-target schema. A probe that only checks file names misses signature loss, so cover the dimension that actually mattered this session.

Do not expose this probing or an `Analysis` section in the final output

## Detailed Format Rules for Each Section

### Session Timeline Format
Each bullet = **one materially distinct event only**. Do NOT merge multiple steps into one bullet.
- Mark type: `[Attempt]` `[Discovery]` `[Correction]` `[Verification]`
- Format: `- [Type] [what exactly] — [why it changed work or what it proved]`
- Use timestamps when timing matters: ISO format `2026-04-01T14:30`, or step numbers `Step 1`, `Step 2`
- Mark verification status on claims: `✓ verified`, `✗ rejected`, `? pending`
- **Separate different event types**: "tried X, found Y, then changed Z" = **3 bullets**, not 1

Example (good):
```
- [Attempt] Ran `npm start` with NODE_ENV=prod — crashed with OOM
- [Discovery] Memory grows unbounded, only in prod mode — suggests memory leak
- [Correction] User said "must work in prod" — test-only approach won't work
- [Verification] ✓ Fixed with `--max-old-space-size=4096` — load test passed
```

### Decisions and Corrections Format  
Each decision gets **context of why it was locked in**.
- **Decision**: [exactly what was chosen]
- **Why**: [the constraint that forced this choice — user requirement / technical limit / cost]
- **Rejected**: [what was tried instead and why not good enough]
- **Still valid?**: [will user likely keep this choice, or could it change?]

### Critical State Snapshots Format
Record important facts **at the time they mattered**, not generic background.
- Use markers: `✓ verified` (proven by test/log/command), `✗ rejected` (tried, failed), `? pending` (not checked yet)
- Format: `- [Status] [claim] — [how you know or why unverified]`

### Material Files and Changes Format
- **[full/path/to/file.ext]** — [action: created/modified/deleted]
  - **Status**: `✓ correct` or `✗ broke something` or `? untested`
  - **Why**: [what depends on it, what breaks if wrong, what it controls]
  - **Key lines** (if complex): "lines 45-50 handle retry logic", "lines 100-120 parse response"

### Commands That Changed Work Format
Include only commands that **proved/disproved something** or **produced output you saved**.
- **Command**: `exact-command-here` (copy-paste ready)
- **Purpose**: [what you were testing or proving]
- **Result**: [what the output showed — not just success/fail, include the signal]
- **Status**: `✓ worked` or `✗ failed` or `? inconclusive`

### Reusable Lessons Format
Only include lessons **that would save time if you hit this pattern again**.
- **Lesson**: [general principle]
- **Specific incident**: [what happened in this session]
- **Why it was costly**: [what was surprising or took long to debug]
- **When to apply**: [pattern to watch for, condition that triggers it]
- **Action next time**: [concrete first step, not generic advice]

Do NOT include: obvious commands, things visible in code, or generic principles.

## Output structure

Present the summary in this exact structure:

```markdown
## Session Summary

### Locked Constraints (Preamble)
[Non-compressible. Hard requirements, acceptance criteria, chosen architecture + why, explicit must/must-not the user set — especially from early turns. Carried forward whole into every future handoff. Omit only if the session genuinely set none]

### Snapshot
[2-4 sentences on dominant task, current state, critical blockers if any]

### Current Goal
- [Primary objective]
- [Current status: in-progress / blocked / waiting-on-X]
- [Last concrete action completed]

### Session Timeline
[Follow the detailed format above — each distinct event gets one bullet with type marker]

### Decisions and Corrections
[Follow the detailed format above — include constraint that locked each decision]

### Critical State Snapshots
[Record what matters, with verification status — ✓/✗/? marks]

### Material Files and Changes
[List files with status + why they matter. Include line numbers if key logic is in them]

### Commands That Changed Work
[Include exact commands + result + why it mattered]

### Evidence Matrix
[Optional, only if multiple hypotheses were tested. Use table format above]

### User Constraints That Matter
[Only constraints that affect future work — not general feedback]

### Reusable Lessons
[Include incident, why it mattered, when to apply, concrete action next time]

### Suggested Skills
[Which skills the next session should invoke — by skill name, with the trigger context. E.g. "use `lark-doc` when editing the spec doc", "invoke `agent-session-manager` to archive this session when done". Omit if none apply]

### Pending Work
- [Unfinished tasks]
- [Open questions with their blocking status]
- [Dependencies waiting for user feedback]

### Resume Here
[Exact next step quoted from latest user request, plus any context it needs]
```

You may add compact subsections inside a section if it improves scanability, but do not remove any top-level section above

If the user passed a focus hint as arguments, tailor the doc's emphasis and filename theme to it — but do not omit other active blockers or pending work the next session still needs

## Quality bar

- **Never merge distinct events** — "tried X, found Y, decided Z" is 3 separate bullets with type markers
- Keep `Snapshot` tight (2-4 sentences max)
- Keep `Session Timeline` exhaustive but terse:
  - Medium session: 8-15 bullets (each is one distinct action/discovery/correction/verification)
  - Complex debugging: 15-30 bullets (one hypothesis + test + result per bullet)
  - Rule: if you can't fit a bullet in one line, split it into two
- **Verification status matters**: mark every state/hypothesis/claim with `✓ verified` / `✗ rejected` / `? pending`
- **Include all material files**: not just the "2-3 headline items", but every file touched if it changed work
- **Include all material commands**: if 5+ commands were run, include all of them with results (unless exact duplicates)
- **Lesson quality**: each lesson must include the specific incident that taught it, not generic principles
- **Timestamp format**: use ISO when time matters (`2026-04-01T14:30`), otherwise use step numbers
- **Path format**: always use full absolute paths, never relative paths
- Do NOT trade distinct facts for shorter file. A 300-line handoff with accurate detail beats a 100-line summary that lost critical information
- If the summary reads like an executive summary and a junior could not resume work from it, it is too compressed

## Save to file

After generating the summary, save it to the current project root as a markdown file

### Filename rule

Choose a very short English theme label before saving:

- Use 1 or 2 short English words
- Use lowercase kebab-case
- Prefer concrete labels derived from the dominant topic
- Keep it short. Aim for `<= 16` characters for the theme portion
- Avoid generic names like `session-context`, `summary`, `conversation`, `notes`, or `progress` unless nothing better fits

Good examples:

- `openclaw`
- `skill-fork`
- `debug-fix`
- `cache-note`
- `model-test`
- `handoff`

Save using this format:

```text
./<theme>-<YYYYMMDD-HHMMSS>.md
```

Examples:

- `./openclaw-20260331-213045.md`
- `./skill-fork-20260331-213045.md`

If a file with the same name already exists, keep the same theme and append a short suffix such as `-2`

## Incremental merge, not full rewrite

When a prior handoff from this skill already exists in the project root (a long session compressed more than once, or a resumed session being re-saved), do not regenerate the whole summary from scratch. Each full regeneration is a fresh pass that silently deprioritizes details it considers minor but the task needs — repeat it a few times and the core memory drifts away.

Instead, merge:

1. Load the newest existing handoff first
2. Summarize only what is new since it was written — the newly-truncated span, not the whole history
3. Merge new facts into the existing sections rather than rewriting them, deduplicating by identity: same file path, same decision, same error signature = one entry, updated in place
4. Carry `Locked Constraints (Preamble)` forward verbatim — never re-derive it; early constraints must not decay across cycles
5. When a fact changed (a decision reversed, a test that was failing now passes), update it and mark the change, rather than dropping the old state silently

A merged handoff replaces the older file (or supersedes it via the `-2` suffix rule). Prefer updating over accumulating stale parallel copies.

Guard against stale carry-over: a merged summary looks authoritative but may still describe a state the work has moved past. Before saving, re-validate the preamble and current-state sections against where the work actually is now.

## File content format

Use this exact wrapper for the saved file:

```markdown
# Session Context
**Saved at**: [ISO timestamp]
**Theme**: [short theme]
**Focus**: [dominant task or topic]

> **Resume**: To continue in a new session (Claude Code or Codex), give the agent this file's path and ask it to read Locked Constraints → Snapshot → Pending Work → Resume Here.

[Insert the full summary generated above]

---
*Auto-generated by the session-context skill for future handoff. Edit only if you need to correct facts.*
```

## Resuming from a handoff

To continue in a new session, point the agent at the saved handoff file directly — give it the path (`read <path>/<theme>-<YYYYMMDD-HHMMSS>.md`). Any agent (Claude Code, Codex, or another) can read it, since the handoff is plain Markdown.

When reading a handoff to resume, read the load-bearing sections first, in order: `### Locked Constraints (Preamble)` → `### Snapshot` → `### Pending Work` → `### Resume Here`. Pull other sections only when a detail is needed.

Treat the handoff as what was true when it was written. If it names a file, flag, or decision, verify that still holds before relying on it — the work may have moved on since.

## Borrowed principles

This skill is a handoff skill first, not a memory dump

Borrow the good parts of a lessons-learned workflow:

- Keep only non-obvious takeaways
- Prefer actionable lessons over generic advice
- Convert relative dates to absolute dates
- Be honest when there is little worth preserving

But do not turn this into a pure lessons list. The primary output is still a restart-ready session handoff

For complex sessions, a good handoff should let the next agent answer these without reopening the full transcript:

- What exactly happened, in order
- What was changed and where
- What was tested and what the result was
- What the user rejected or insisted on
- What remains unresolved

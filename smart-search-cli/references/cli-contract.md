# Smart Search CLI Reference Map

JEV/TinyFish/You.com: see `setup-config.md` for keys and bounded-loop settings, `provider-routing.md` for candidate selection and fallback, `cli-core.md` for explicit commands and mode-specific output. Auto selects JEV with TypeSafe, otherwise hybrid; text synthesis uses SUMMARY_* settings. JEV selects channels and can summarize discovery; it is not a mandatory all-provider broadcast or fetched-page proof.

This compatibility entrypoint no longer stores the full CLI contract. Read the focused reference that matches the task.

## Read These Files

- `cli-core.md`: entrypoints, command signatures, aliases, JSON/Markdown/content output expectations, exit codes, and tool policy.
- `command-patterns.md`: source-directed examples, evidence files, timeout retry policy, and everyday guardrails.
- `deep-research-mode.md`: Deep Research trigger rules, offline planner, live executor, `research_plan` shape, allowed tools, gap check, provider advantage routing, and smoke matrix.
- `provider-routing.md`: intent routing/JEV, free Reddit/GitHub, paid platform fallback, demand/trends/profile/discussion orchestration, source provenance, OpenAI-compatible relay, You.com, TinyFish, AnySearch, Exa, Tavily, Firecrawl, Context7, and maintenance guardrails.
- `setup-config.md`: config storage, setup/config commands, skill installation, endpoint setup, shared or independent summary models, OpenAI-compatible diagnostics, streaming, and router configuration.
- `regression-release.md`: regression behavior, packaged-install checks, release lanes, and release closeout lessons.

## Selection Hints

- Need to choose or explain a search/docs/fetch/platform route: read `provider-routing.md`, then `command-patterns.md`.
- Need command syntax, aliases, output fields, or exit codes: read `cli-core.md`.
- Need demand research, X/Reddit trends, account analysis, or comment-thread analysis: read `provider-routing.md`, then `command-patterns.md` and `cli-core.md`.
- Need setup, API keys, config paths, atomic/batched config writes, service API revision conflicts, optional-provider health scopes, or `providers status/reset`: read `setup-config.md`, then `cli-core.md`. Skill update behavior and provider endpoint flags are also in `setup-config.md`.
- Need summary model inheritance, partial-chunk fallback, quote-matching limits, or X model-output provenance: read `setup-config.md`, then `provider-routing.md` and `cli-core.md`.
- Need page-backed search, combined video-caption/comment analysis, or local/AI summary review: read `provider-routing.md` and `cli-core.md`; invocation examples are in `command-patterns.md`, review configuration in `setup-config.md`.
- Need deep search, deep research, multi-source verification, serious review, or selection/comparison research: read `deep-research-mode.md`.
- Need search deadline/partial-result recovery, saved evidence files, or source-first fallback examples: read `command-patterns.md` and `cli-core.md`.
- Need Context7 subject-based selection, AnySearch `tools/list`, structured parameters, or local extract length limits: read `provider-routing.md`, then `cli-core.md`.
- Need to install/update the bundled skill: use `skills update --targets ...`; read `setup-config.md` for targets/root semantics. It works for first installation too.
- Need to edit/sync this skill: maintain sibling `../smart-search-cli`, then run `npm run sync:skill`; `--check` is read-only. Read `regression-release.md` for source/public/assets checks, isolated `smoke:tarball` and release validation. Publishing instructions do not authorize a release or imply an owned GitHub remote.

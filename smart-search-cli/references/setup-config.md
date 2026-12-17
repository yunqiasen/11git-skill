# Setup And Config

## JEV, TinyFish And You.com

```bash
smart-search config set TYPESAFE_API_KEY '<key-or-JSON-array>'
smart-search config set SMART_SEARCH_INTENT_ROUTER auto
smart-search config set TINYFISH_API_KEY '<key-or-JSON-array>'
smart-search config set YOU_API_KEY '<key-or-JSON-array>'
smart-search route 'question' --router-mode jev --remote --format json
```

These commands are examples; never replace real keys without user instruction.
`setup --typesafe-key ... --typesafe-api-url ... --typesafe-model ... --intent-router jev`
and `--tinyfish-key ... --tinyfish-search-api-url ... --tinyfish-fetch-api-url ... --tinyfish-timeout ...`
provide the same configuration. `config set` validates all settings atomically. Single strings, comma-separated keys and JSON arrays are supported.

| Key | Default / accepted values |
| --- | --- |
| `SMART_SEARCH_INTENT_ROUTER` | auto; auto uses JEV with a TypeSafe key, otherwise hybrid; explicit jev/hybrid/rules/off supported |
| `TYPESAFE_API_URL` | `https://api.typesafe.ai/v1`; `/systemone` appended, not OpenAI chat |
| `TYPESAFE_MODEL` | `jev-latest` |
| `SMART_SEARCH_JEV_TIMEOUT_SECONDS` | 15, range 0.01..300; capped by request deadline |
| `SMART_SEARCH_JEV_MAX_ROUNDS` | 3, range 1..10 |
| `SMART_SEARCH_JEV_MAX_CHANNELS` | 3, range 1..10 |
| `SMART_SEARCH_JEV_RESULTS_PER_CHANNEL` | 5, range 1..20 |
| `SMART_SEARCH_JEV_ROUTE_THRESHOLD` | 0.5, range 0..1 |
| `SMART_SEARCH_JEV_SUFFICIENCY_THRESHOLD` | 0.75, range 0..1 |
| `SMART_SEARCH_JEV_FILTER_RESULTS` | false; true enables conservative binary filtering |
| `SMART_SEARCH_JEV_FILTER_THRESHOLD` | 0.1, range 0..0.49 |
| `SMART_SEARCH_JEV_SYNTHESIZE` | auto (default) / true / false; Search only; auto requires a configured summary model and probability > 0.5 |
| `TINYFISH_SEARCH_API_URL` | `https://api.search.tinyfish.ai` |
| `TINYFISH_FETCH_API_URL` | `https://api.fetch.tinyfish.ai` |
| `TINYFISH_TIMEOUT_SECONDS` | 150; capped by request deadline |

JEV uses TypeSafe only for judgments. Text generation uses the existing independent `SUMMARY_*` settings.
The same TypeSafe connection covers fetch/platform/library/demand/post choices and auto insight summaries. No new model API or credential group is needed. Existing saved explicit router modes are not rewritten; set auto or jev explicitly when migrating such a config.
`doctor` adds `jev_connection_test`, `tinyfish_connection_test`, and `you_connection_test`; only tested health scopes are reset.

## Table of Contents

- Config storage
- Search budget and optional-provider health
- Doctor and diagnostics
- Setup workflow
- Skill installation sync
- Provider endpoint setup
- Summary model setup
- Intent router setup

## Config Storage

- Prefer the CLI's local config file managed by `smart-search setup` / `smart-search config`.
- Environment variables remain supported for CI and advanced users, and override the local config file.
- Setup capability status uses the same environment-over-file precedence as runtime; environment credentials are not copied into the saved config.
- Config writes use a cross-process lock around read/merge/write and atomic replacement with restricted file permissions; network calls do not hold that lock. Unknown untouched fields survive updates.
- Setup validates the complete batch before one save; `config set` and `config unset` use the same transaction path. Invalid or corrupt existing config is reported instead of overwritten as an empty object.
- Service/config API callers can supply a revision to reject stale writes. Ordinary updates reread and merge under the lock; revision checking does not introduce a new `config` CLI subcommand.
- Do not ask users to set Windows global API-key environment variables by default.
- If keys are changed with `smart-search config set`, rerun the CLI; no Codex restart is needed.
- If PATH is changed, a new terminal or Codex restart may be needed.
- On Windows, the default local config file is `%LOCALAPPDATA%\smart-search\config.json`. Linux/macOS default to `~/.config/smart-search/config.json`.
- In sandboxed runtimes where the default config directory is not writable or must be pinned, set `SMART_SEARCH_CONFIG_DIR` to an absolute writable path. The CLI uses it for both config and relative logs and skips default-directory selection.
- Earlier Windows source defaults used `~\.config\smart-search\config.json`, while some installs were already pinned to `%LOCALAPPDATA%\smart-search` through `SMART_SEARCH_CONFIG_DIR`. If the new default file is missing but the old file exists, `doctor` reports `legacy_windows_home` as the active source so upgrades do not silently lose configuration.
- When a Windows user reports different config paths, diagnose in this order: `config_dir_source`, `config_dir_override_value`, `config_dir_override_matches_default`, then `legacy_windows_config_exists`. Do not delete either config file or the user-level override until the upgraded CLI has been verified with `config path`, `doctor`, and smoke/regression checks.

## Search Budget And Optional-Provider Health

| Setting | Default | Meaning |
| --- | --- | --- |
| `SMART_SEARCH_TIMEOUT_SECONDS` | `90` | Total search budget; explicit `search --timeout` wins |
| `SMART_SEARCH_PROVIDER_COOLDOWN_SECONDS` | `900` | Optional-provider cooldown; `0` disables this cache |
| `SMART_SEARCH_PROVIDER_FAILURE_THRESHOLD` | `2` | Consecutive soft failures before cooldown |

- Search uses one monotonic deadline across routing, main search, supplemental sources, HTTP retries, and waits; fallback candidates share remaining time rather than 30-second slices. Completed results and attempts survive; unfinished tasks are cancelled and awaited. Inspect `partial_success`, `phase_attempts`, and `timed_out_phases`.
- Summary settings remain `SUMMARY_CONCURRENCY=3`, `SUMMARY_TIMEOUT_SECONDS=180`, including merge and review. Standalone summaries use their own deadline; `search --read-pages` also enforces the remaining search budget. Increasing a search timeout does not extend the summary limit.
- Optional-provider health persists in `provider_health.json` beside the active config, with a fingerprint of normalized endpoint and the complete key pool, never plaintext keys. Environment-over-file effective values are used consistently by status and scheduling without being written back to config.
- Auth failures such as HTTP 401 and explicit configuration errors cause hard blocking after available keys are exhausted; time alone does not restore them. Correct the endpoint/key configuration or obtain a successful `doctor` probe. Transient failures reach cooldown at the configured threshold and become probe-eligible after it expires.
- Empty results and parameter errors do not count as health failures. A failing key does not block the provider while other usable keys remain; this cache complements, not replaces, key rotation.
- State is scoped by capability and, for specialty platforms, by platform/operation so one failure does not disable unrelated operations. Read exact scope identifiers from `providers status`; `main_search` is never disabled by optional health, and explicit research exclusions remain in effect.
- `providers status` reads local state; `providers reset` clears matching local entries. Neither calls a provider, changes credentials, re-enables user-disabled providers, nor proves connectivity. Use filters to avoid clearing unrelated scopes; reset is an explicit override, not an auth repair.
- Health notices appear in `provider_notices` once per channel while provider attempts retain their actual errors and skip reasons.

```powershell
smart-search config set SMART_SEARCH_TIMEOUT_SECONDS 90 --format json
smart-search providers status --format json
smart-search providers status --provider tavily --scope web_search --format markdown
smart-search providers reset --provider tavily --scope web_search --format json
```

## Doctor And Diagnostics

- Use `smart-search doctor --format json` for agent/script parsing and `smart-search doctor --format markdown` when a human wants a detailed diagnostic report.
- If `smart-search doctor --format json` returns `ok: false`, follow the `error` field's guidance (`smart-search setup` or `smart-search config set KEY VALUE`); do not silently fall back to native web search.
- `doctor --format markdown` must render a detailed diagnostic report with overall status, active/default/legacy config paths, log path resolution, file-logging status, masked config values with sources, minimum profile, capability status, main-search provider checks, provider connectivity checks, intent router status, embedding threshold/margin metadata, model metadata, and full long error/message detail.
- `summary_connection_test` checks the configured summary model through Chat Completions, not `/models`. Fully inherited settings reuse the main connection check; explicit summary failures and invalid summary parameters affect overall health. `model current` reports both model roles and connection inheritance.
- Use `smart-search diagnose openai-compatible --format markdown` when `doctor` succeeds but OpenAI-compatible `search` appears to hang, returns a timeout, or differs between `--stream` and `--no-stream`. It is the beginner-facing one-command report for upstream/relay compatibility.
- `diagnose openai-compatible --format markdown` must render a short copy-pasteable troubleshooting report with masked config, quick chat check, real search-shape `stream=false` and `stream=true` checks, a plain-language summary, and a next command.

## Setup Workflow

- Interactive `smart-search setup` presents the standard `main_search`, `docs_search`, and fetch groups, then optional paid specialty platforms and a GitHub token. Runtime minimums depend on router mode: traditional standard requires those three capabilities; JEV requires TypeSafe plus at least one retrieval capability. Free Reddit JSON and unauthenticated GitHub REST need no setup.
- Default `smart-search setup` shows a Smart Search ASCII banner, asks for `zh` or `en`, offers user-level `smart-search-cli` skill installation, then shows a grouped provider wizard.
- The grouped wizard should use an arrow-key / Space / Enter selector when packaged TUI dependencies are available, with a text fallback for non-TTY and tests.
- Use `smart-search setup --lang en` for an English wizard.
- Use `smart-search setup --advanced` only when low-level config keys must be shown one by one; normal intent router, embeddings, and classifier setup is available in the default wizard. `--advanced` does not show the skill prompt unless `--install-skills` is explicit.
- `--non-interactive` keeps script behavior and only saves values passed as flags.
- Standard-profile groups are `main_search`, `docs_search`, and `web_fetch`; `web_search` is reinforcement, followed by optional router and summary configuration. JEV does not require a Grok connection when another retrieval channel is available. Setup and runtime share the capability catalog, including free Reddit/GitHub and site map.
- Unchecking a configured provider must not delete existing config values; use `smart-search config unset KEY` for deletion.
- Interactive output should summarize `minimum_profile_ok`, missing required capabilities, and next-step commands.
- Beginner filling examples for official-service and relay/pooled-endpoint minimum profiles must appear in the grouped wizard on stderr, not stdout. They must cover `main_search`, `docs_search`, and `web_fetch`.

## Skill Installation Sync

- The CLI includes one `smart-search-cli` skill, currently nine delivery files, not nine separate skills. It is an AI usage guide; using the CLI directly does not require installing it.
- `smart-search skills update --targets codex --format json` handles first-time installation and updates. It creates a missing target directory; no prior setup or `skills install` command is needed.
- Skill installation installs the bundled `smart-search-cli` skill into selected AI-tool skill directories and must not run `trellis init`, create hooks, create agents, create commands, or modify other skills.
- Targets are user-level/global directories under the current user's home directory, for example Codex `~/.agents/skills/` (legacy `~/.codex/skills/` is reported read-only), Claude Code `~/.claude/skills/` (or `$CLAUDE_CONFIG_DIR/skills/`), Cursor `~/.cursor/skills/`, OpenCode `~/.config/opencode/skills/`, Cline `~/.cline/skills/`, Roo Code `~/.roo/skills/`, GitHub Copilot `~/.copilot/skills/`, and Hermes Agent `~/.hermes/skills/`. Updates create a pre-write backup, preserve extra files, and refuse symlinks.
- Skill targets are `codex`, `claude`, `cursor`, `opencode`, `copilot`, `gemini`, `kiro`, `qoder`, `codebuddy`, `droid`, `pi`, `kilo`, `antigravity`, `windsurf`, and `hermes`.
- `setup --skip-skills` disables setup's skill installation prompt; it is not a `skills update` option.
- `setup --install-skills codex,claude,cursor,hermes` selects setup targets explicitly. `skills update` uses `--targets`, not `--install-skills`.
- `--skills-root PATH` is an advanced override for the home/install root, not a direct skill-directory path. For Codex the destination is `PATH/.agents/skills/smart-search-cli`. Normal users should omit it.
- `smart-search skills status --targets codex,claude,cursor,hermes --format json` compares bundled skill files with installed user-level skill directories. Status values are `missing`, `up_to_date`, `stale`, `extra_files`, and `error`. It reports target paths, bundled file count, installed file count, hashes, hash match flags, missing files, stale files, and extra files. It must not write or delete files.
- `smart-search skills update --targets codex,claude,cursor,hermes --format json` overwrites the managed bundled `smart-search-cli` files for selected targets. `smart-search skills update --all --format json` selects every target id.
- This daily sync path must not change provider keys, run setup prompts, create Trellis files, create hooks, create agents, create commands, or delete leftover files. Extra installed files are only reported by `skills status`.
- `smart-search setup --non-interactive --install-skills codex` remains the first-time setup compatibility path. Prefer `skills status` and `skills update` for routine global skill synchronization after CLI upgrades.

Project maintenance is a separate direction: authoring `../smart-search-cli` -> `npm run sync:skill` -> project `skills/smart-search-cli` and packaged assets -> explicit `smart-search skills update --targets ...` -> selected AI installation. Source sync does not install anything globally or run automatically during npm install. See `regression-release.md` for `--source` and `--check`.

## Provider Endpoint Setup

- Setup and config output should include `ok` and `config_file`. Saved API keys must be masked in command output.
- Use `smart-search setup --non-interactive --tinyfish-key "key"` for TinyFish search/fetch. `TINYFISH_TIMEOUT_SECONDS` defaults to 150; search still enforces its shared deadline.
- Use `smart-search setup --non-interactive --openai-compatible-stream true` only when an OpenAI-compatible relay benefits from SSE streaming for long requests. Default remains false.
- Use `smart-search setup --non-interactive --openai-compatible-fallback-models "model-a,model-b"` to save ordered OpenAI-compatible backup models for primary model instability. `--fallback off` and `search --model MODEL` disable this model fallback for one invocation.
- Use `smart-search setup --non-interactive --anysearch-api-url "https://api.anysearch.com/mcp" --anysearch-key "key"` only for experimental AnySearch acceptance; do not add it to the normal minimum-profile setup.
- `TAVILY_API_URL` defaults to `https://api.tavily.com` and only affects Tavily REST calls.
- Use `TAVILY_API_URL=https://<host>/api/tavily` for Tavily Hikari / pooled endpoints. Root host and `/mcp` inputs are normalized by setup; `/mcp` itself is not the REST base Smart Search should call.
- `TAVILY_TIMEOUT_SECONDS` controls the Tavily `doctor` connectivity timeout and defaults to `30`. Raise it for slower pooled/community Tavily endpoints before judging the provider unhealthy.
- `ANYSEARCH_API_URL` defaults to `https://api.anysearch.com/mcp`; `ANYSEARCH_TIMEOUT_SECONDS` defaults to `30`.
- Use `smart-search setup --non-interactive --you-key "key"` for You.com. Optional `--you-api-url` defaults to `https://ydc-index.io/v1/search`; `--you-timeout` defaults to 30. Keys accept single strings, comma-separated values or JSON arrays. The wizard offers You.com separately from fetch providers. Retired provider settings are removed on the next explicit save, without overwriting unknown extension fields or changing config during reads.
- `REDDIT_PUBLIC_API_URL` defaults to `https://www.reddit.com`; `REDDIT_USER_AGENT` identifies the CLI; `REDDIT_TIMEOUT_SECONDS` defaults to `30`. No key is required. If the current network blocks Reddit, automatic requests fall through to CreatorCrawl/ScrapeCreators, and the in-process breaker skips repeated waits during the same demand/profile/discussion run.
- `GITHUB_API_URL` defaults to `https://api.github.com`; `GITHUB_TOKEN` is optional; `GITHUB_TIMEOUT_SECONDS` defaults to `30`. Without a token, public REST/search limits apply. Multiple tokens can be stored and rotated like other key pools.
- Non-interactive flags are `--reddit-public-api-url`, `--reddit-user-agent`, `--reddit-timeout`, `--github-api-url`, `--github-token`, and `--github-timeout`.
- Use `--scrapecreators-key` / `SCRAPECREATORS_API_KEY` and `--creatorcrawl-key` / `CREATORCRAWL_API_KEY` for paid specialty data. Their default bases are `https://api.scrapecreators.com` and `https://creatorcrawl.com`; both timeouts default to `60`.
- Fallback is platform-specific: Reddit Public -> CreatorCrawl -> ScrapeCreators; GitHub Public only; TikTok/Instagram/YouTube CreatorCrawl -> ScrapeCreators; Rumble/Threads/Google direct to ScrapeCreators.
- `doctor` runs `reddit_public_connection_test`, `github_public_connection_test`, masked `scrapecreators_connection_test`, and masked `creatorcrawl_connection_test`.
- Multiple API keys can be stored as comma-separated values or JSON arrays in `config.json`. Configure rotation with `SMART_SEARCH_KEY_ROTATION_MODE=failover|round_robin|random|least_used`, `SMART_SEARCH_KEY_ROTATION_COOLDOWN_SECONDS`, and `SMART_SEARCH_KEY_ROTATION_MAX_ROTATIONS_PER_REQUEST`.
- `FIRECRAWL_API_URL` defaults to `https://api.firecrawl.dev/v2`. Use it only for a Firecrawl-compatible REST base.

## Summary Model Setup

All summary routes reuse the existing OpenAI-compatible text client; they do not need a new provider protocol.

| Setting / flag | Behavior |
| --- | --- |
| `SUMMARY_MODEL` / `--summary-model` | Optional text model; model-only setup shares search endpoint and keys |
| `SUMMARY_API_URL` / `--summary-api-url` | Optional independent Chat Completions base; requires its own summary key |
| `SUMMARY_API_KEY` / `--summary-api-key` | Summary keys; accepts one string, CSV, or JSON array |
| `SUMMARY_FALLBACK_MODELS` / `--summary-fallback-models` | Ordered summary-only backup models |
| `SUMMARY_CONCURRENCY` / `--summary-concurrency` | Default 3; integer 1-16 |
| `SUMMARY_TIMEOUT_SECONDS` / `--summary-timeout` | Total deadline including merge and review; default 180 seconds, range 0.01-3600 |
| `SUMMARY_REVIEW_MODE` / `--summary-review-mode` | `local` (default): lexical checks, no extra model call; `ai`: semantic assessment using the summary API; `off`: skip review |

- With no summary connection settings, inherit search model, endpoint, keys, and backups for compatibility.
- A model-only override does not inherit search backup models. Once explicitly configured, summary fallback stays in `SUMMARY_FALLBACK_MODELS`, then degrades locally rather than switching back to search models.
- Connection overrides require `SUMMARY_MODEL`. An independent URL without `SUMMARY_API_KEY` is an error; never forward search credentials to it.
- The guided wizard supports optional summary setup after intent routing; `--advanced` exposes all seven fields. Changing summary configuration does not change search or X retrieval settings.
- Review is included in every AI summary subworkflow, after final merging. AI review never restarts the deadline, requires matching evidence for each verdict, and reports incomplete work as `needs_review`. It does not establish source authenticity. Extractive synthesis makes no summary-model calls, but JEV judgments or Grok/X collection may still call their APIs. `model current` reports `summary_review_mode`; config diagnostics validate the enum.
- Key cooldown/use counts share endpoint/key identity with search, but different endpoints remain isolated. Network failures do not cycle every key by default.
- Failed/timed-out chunks become local excerpts; successful chunks and all raw input remain available. See `provider-routing.md` for quote-matching limits.

```powershell
smart-search setup --non-interactive --summary-model "text-model" --summary-concurrency 3 --summary-timeout 180
smart-search setup --non-interactive --summary-review-mode ai
smart-search setup --non-interactive --summary-model "text-model" --summary-api-url "https://text.example/v1" --summary-api-key "key1,key2" --summary-fallback-models "text-backup"
smart-search model current --format json
```

## Intent Router Setup

- Interactive setup asks for `SMART_SEARCH_INTENT_ROUTER`, `INTENT_EMBEDDING_*`, `INTENT_CLASSIFIER_*`, and `INTENT_ROUTER_TIMEOUT_SECONDS` when optional smart intent routing is selected. Keep examples official or neutral and keep keys masked.
- Default guided setup can configure `SMART_SEARCH_INTENT_ROUTER`, `INTENT_EMBEDDING_*`, `INTENT_CLASSIFIER_*`, and `INTENT_ROUTER_TIMEOUT_SECONDS` without `--advanced`.
- Default guided setup recommends SiliconFlow + `Qwen/Qwen3-Embedding-8B` for embeddings and auto-fills threshold `0.475` plus margin `0.053` when no explicit threshold/margin exists.
- Existing mismatched threshold/margin values should produce a warning rather than being silently overwritten.

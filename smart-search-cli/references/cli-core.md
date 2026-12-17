# CLI Core

## You.com / TinyFish / JEV

- `tinyfish-search QUERY [--count 5]`: TinyFish web discovery, multi-key and health handling.
- `tinyfish-fetch URL [--postprocess off|clean|ai] [--focus TEXT]`: TinyFish Markdown extraction; default off, original content preserved for processing.
- `you-search QUERY [--type all|web|news] [--count N]`: web/news discovery, not page extraction or structured platform data.
- `route QUERY --router-mode jev [--remote]`: offline candidates by default; explicit remote only judges candidates, never searches.
- `SMART_SEARCH_INTENT_ROUTER=auto` (default): use JEV when a TypeSafe key is configured, otherwise hybrid. Explicit `jev` enables dynamic search/research. JSON exposes `jev.rounds`, `jev.calls`, `jev.usage`, `jev.assessment`, `jev.stop_reason`, `original_evidence`, and existing evidence/summary fields. Shared workflow choices expose `decisions` and `decision_usage`. `read-pages` does not trigger a duplicate legacy fetch pass.
- All new commands support existing JSON/Markdown/content output and output files. Existing commands, aliases and hybrid/rules/off semantics stay available.

## Table of Contents

- Entrypoints
- Commands
- Command-specific contracts
- Aliases
- Output format expectations
- Exit codes
- Tool policy

## Entrypoints

- `smart-search` is the primary CLI and should resolve from the user's PATH.
- `smart-search --version`, `smart-search --v`, and `smart-search -v` print the installed version and exit with code `0`.
- This is one bundled skill. Its authoring source is `../smart-search-cli` beside `smartsearch`; `npm run sync:skill` updates both repository delivery copies. `skills update` installs those bundled copies for AI tools, not CLI code.
- Private API keys should be saved with `smart-search setup` or `smart-search config set`; environment variables remain supported for CI and advanced users.
- Do not depend on MCP inline `env` values or committed API-key environment variables for CLI use.
- On Windows with mise, the managed package name is `npm:@yunqi001/smart-search`; the executable remains `smart-search`. Diagnose mise managed installs with `mise ls "npm:@yunqi001/smart-search"` and `mise which smart-search`.

## Commands

- `smart-search search QUERY [--platform NAME] [--model ID] [--extra-sources N] [--validation fast|balanced|strict] [--fallback auto|off] [--providers auto|CSV] [--source-mode fallback|multi] [--read-pages N] [--stream|--no-stream] [--timeout SECONDS] [--format json|markdown|content] [--output PATH]`
- `smart-search route QUERY [--validation fast|balanced|strict] [--router-mode auto|jev|hybrid|rules|off] [--remote] [--format json|markdown|content] [--output PATH]`
- `smart-search fetch URL [--timeout SECONDS] [--postprocess off|clean|ai] [--focus TEXT] [--format json|markdown|content] [--output PATH]`
- `smart-search exa-search QUERY [--num-results N] [--search-type neural|keyword|auto] [--include-text] [--include-highlights] [--start-published-date YYYY-MM-DD] [--include-domains DOMAIN...] [--exclude-domains DOMAIN...] [--category NAME] [--format json|markdown|content] [--output PATH]`
- `smart-search exa-similar URL [--num-results N] [--format json|markdown|content] [--output PATH]`
- `smart-search you-search QUERY [--count N] [--type all|web|news] [--format json|markdown|content] [--output PATH]` (aliases: `you`, `ys`)
- `smart-search tinyfish-fetch URL [--postprocess off|clean|ai] [--focus TEXT] [--format json|markdown|content] [--output PATH]`
- `smart-search tinyfish-search QUERY [--count N] [--format json|markdown|content] [--output PATH]`
- `smart-search platform-capabilities [--provider auto|reddit-public|github-public|creatorcrawl|scrapecreators] [--format json|markdown|content] [--output PATH]`
- `smart-search platform-search QUERY --platform PLATFORM [--provider auto|reddit-public|github-public|creatorcrawl|scrapecreators] [--limit N] [--cursor TOKEN] [--param KEY=VALUE] [--raw] [--postprocess off|clean|ai] [--focus TEXT] [--format json|markdown|content] [--output PATH]`
- `smart-search platform-profile IDENTIFIER --platform PLATFORM [--provider ...] [--param KEY=VALUE] [--raw] [--postprocess off|clean|ai] [--focus TEXT] [--format ...]`
- `smart-search platform-posts IDENTIFIER --platform PLATFORM [--provider ...] [--limit N] [--cursor TOKEN] [--param KEY=VALUE] [--raw] [--postprocess off|clean|ai] [--focus TEXT] [--format ...]`
- `smart-search platform-post URL --platform PLATFORM [--provider ...] [--param KEY=VALUE] [--raw] [--postprocess off|clean|ai] [--focus TEXT] [--format ...]`
- `smart-search platform-comments URL --platform PLATFORM [--provider ...] [--limit N] [--cursor TOKEN] [--param KEY=VALUE] [--raw] [--postprocess off|clean|ai] [--focus TEXT] [--format ...]`
- `smart-search platform-transcript URL --platform PLATFORM [--provider ...] [--param KEY=VALUE] [--raw] [--postprocess off|clean|ai] [--focus TEXT] [--format ...]`
- `smart-search demand QUERY [--category auto|developer_tools|creator_economy|ai_saas|hardware|gaming|education|health|b2b|social|consumer|general] [--platforms auto|CSV] [--depth N] [--limit N] [--comments-per-post N] [--synthesis extractive|auto|ai] [--fallback auto|off] [--format ...]`
- `smart-search trends [QUERY] [--platform x|reddit|all] [--region NAME] [--time-range VALUE] [--limit N] [--reddit-sort hot|rising|new|top] [--synthesis extractive|auto|ai] [--fallback auto|off] [--format ...]`
- `smart-search profile-analysis IDENTIFIER --platform PLATFORM [--limit N] [--comment-posts N] [--comments-per-post N] [--synthesis extractive|auto|ai] [--fallback auto|off] [--format ...]`
- `smart-search discussion-analysis URL --platform PLATFORM [--limit N] [--no-transcript] [--synthesis extractive|auto|ai] [--fallback auto|off] [--format ...]`
- `smart-search anysearch-domains [DOMAIN] [--format json|markdown|content] [--output PATH]`
- `smart-search anysearch-search QUERY [--domain DOMAIN] [--sub-domain SUB_DOMAIN] [--sub-domain-params JSON] [--param KEY=VALUE ...] [--max-results N] [--format json|markdown|content] [--output PATH]`
- `smart-search anysearch-extract URL [--max-length N] [--postprocess off|clean|ai] [--focus TEXT] [--format json|markdown|content] [--output PATH]`
- `smart-search anysearch-batch QUERY... [--max-results N] [--format json|markdown|content] [--output PATH]`
- `smart-search context7-library NAME [QUERY] [--format json|markdown|content] [--output PATH]`
- `smart-search context7-docs LIBRARY_ID QUERY [--postprocess off|clean|ai] [--focus TEXT] [--format json|markdown|content] [--output PATH]`
- `smart-search deep QUERY [--budget quick|standard|deep] [--evidence-dir PATH] [--format json|markdown|content] [--output PATH]`
- `smart-search research QUERY [--budget quick|standard|deep] [--evidence-dir PATH] [--fallback auto|off] [--synthesis extractive|auto|ai] [--format json|markdown|content] [--output PATH]`
- `smart-search route-calibrate [--models CSV] [--format json|markdown|content] [--output PATH]`
- `smart-search map URL [--instructions TEXT] [--max-depth N] [--max-breadth N] [--limit N] [--timeout SECONDS] [--format json|markdown|content] [--output PATH]`
- `smart-search doctor [--format json|markdown|content] [--output PATH]`
- `smart-search setup [--non-interactive] [--summary-model ID] [--summary-api-url URL] [--summary-api-key KEYS] [--summary-fallback-models CSV] [--summary-concurrency N] [--summary-timeout SECONDS] [--summary-review-mode off|local|ai]` (other provider/installation flags: `setup-config.md`)
- `smart-search diagnose openai-compatible [--timeout SECONDS] [--format json|markdown] [--output PATH]`
- `smart-search config path|list|set|unset ... [--format json|markdown|content] [--output PATH]`
- `smart-search skills status [--targets CSV] [--all] [--skills-root PATH] [--format json|markdown|content] [--output PATH]`
- `smart-search skills update [--targets CSV] [--all] [--skills-root PATH] [--format json|markdown|content] [--output PATH]`
- `smart-search providers status [--provider NAME] [--scope SCOPE] [--format json|markdown|content] [--output PATH]`
- `smart-search providers reset [--provider NAME] [--scope SCOPE] [--format json|markdown|content] [--output PATH]`
- `smart-search model set MODEL [--format json|markdown|content] [--output PATH]`
- `smart-search model current [--format json|markdown|content] [--output PATH]`
- `smart-search regression`
- `smart-search smoke [--mode mock|live] [--mock] [--live] [--format json|markdown|content] [--output PATH]`

## Command-Specific Contracts

- Resolve router mode before interpreting a workflow: auto + TypeSafe uses JEV, otherwise auto uses hybrid; explicit jev/hybrid/rules/off wins. Traditional multi broadcasts to its configured source pool; JEV runs only selected operations. `--validation fast` skips traditional supplemental routing, not every JEV judgment/read. See `provider-routing.md` for full mode differences.
- `skills update` handles first-time installation and updates; there is no separate `skills install` command. `skills status` is read-only and reports legacy locations. `--skills-root` replaces the home root, so Codex installs under `PATH/.agents/skills/smart-search-cli`, not directly into `PATH`. Updates back up existing skill directories before atomic file replacement and refuse symlink targets. Setup-only flags are `--install-skills` and `--skip-skills`.
- `search --timeout` and `fetch --timeout` override `SMART_SEARCH_TIMEOUT_SECONDS` (default 300 seconds). One monotonic deadline covers routing, main search, source collection, optional page reading/summary, HTTP retries, and retry waits; backup models do not create 30-second slices or restart the budget, and single failures exceeding 10 seconds skip in-place retry to fail over immediately. Completed results survive timeout; unfinished work is cancelled and awaited. Summary concurrency 3 / timeout 180 seconds remain separate upper limits; standalone summaries have their own budget.
- `search --read-pages N` is opt-in, default 0, range 0-10. Traditional mode prioritizes input URLs, then scored/deduplicated discovery URLs, with at most 3 concurrent reads through TinyFish -> Tavily -> Firecrawl. JEV integrates selected reads into its bounded loop, not a duplicate legacy fetch pass. Page-backed synthesis uses complete cleaned read text, not snippets or Grok's earlier answer; JEV can choose local excerpts instead of AI synthesis. Keep successful evidence on failure and return source candidates if all reads fail.
- `discussion-analysis` includes captions for YouTube/TikTok/Instagram by default via CreatorCrawl -> ScrapeCreators, in parallel with post/comments. Caption-aware statistics use comments only, while synthesis keeps creator/audience roles. `--no-transcript` restores the old route. Missing captions are explicit and do not trigger new ASR calls; X and other platforms are unchanged.
- `anysearch-domains` without a domain reads domain enums from `tools/list` schema; a supplied domain keeps the sub-domain lookup. `anysearch-search --sub-domain-params` requires a JSON object; repeatable `--param KEY=VALUE` merges strings over it, with later values winning. Invalid structures fail before network calls. These flags do not apply to all commands.
- `anysearch-extract --max-length` clips displayed content locally; `max_length` is not sent upstream and full `raw_content` remains available for evidence and postprocessing.
- `providers status/reset` are local-only health operations. `--scope` selects an affected capability or platform/operation scope reported by status. Reset clears matching cached state, not keys or user-disabled-provider settings; it does not prove connectivity. Service/config API revision conflicts do not add a `config` CLI command.

## Aliases

Nested aliases: `config path`/`cfg p`, `config list`/`cfg ls`/`cfg l`, `config set`/`cfg s`, `config unset`/`cfg rm`/`cfg u`, `model current`/`mdl cur`/`mdl c`, and `model set`/`mdl s`. Platform aliases are `pcaps`, `ps`/`social-search`, `pp`/`social-profile`, `pps`/`social-posts`, `pitem`/`social-post`, `pc`/`social-comments`, and `ptr`/`social-transcript`. Insight aliases are `demand-research`/`requesthunt`/`rh`, `trend`/`hot`, `pa`/`audience`, and `da`/`discussion`.

## Output Format Expectations

- `--format json` is the stable machine-readable contract for agents and scripts. JSON output remains parseable and uses readable non-ASCII text when the terminal encoding supports it.
- `--format markdown` is the human-readable report format. `route --format markdown`, `route-calibrate --format markdown`, `doctor --format markdown`, and `diagnose openai-compatible --format markdown` must render useful reports rather than raw JSON dumps.
- `--format content` prints content for ordinary content-bearing routes. AI-postprocessed extraction/platform commands print the summary with links/review status, while JSON retains original content fields. A source-only search prints candidate links instead of empty output. Commands without content, including `route`, `route-calibrate`, `doctor`, `smoke`, `config`, and `model`, print a compact text summary.
- Successful traditional search output includes `ok`, `query`, `primary_api_mode`, `content`, `sources`, `sources_count`, `primary_sources`, `primary_sources_count`, `extra_sources`, `extra_sources_count`, `source_warning`, `routing_decision`, `providers_used`, `provider_attempts`, `fallback_used`, `validation_level`, and `elapsed_ms`. JEV uses `mode=jev_search`, leaves `primary_sources` empty, and stores collected URLs in `sources`/`extra_sources`; `primary_api_mode` is not required there.
- Search additionally reports `partial_success`, `phase_attempts`, and `timed_out_phases` for shared-budget execution while retaining completed content, sources, and provider attempts. Optional-provider health decisions expose `provider_notices` with deduplicated channel notices, per-attempt errors, and skip reasons; do not discard usable results solely because another phase timed out.
- Traditional page-reading search additionally returns `answer_basis=fetched_content|fetched_excerpt|sources_only`, `discovery_content`, `reading` page counts/failures, complete `evidence_items`, `citations`, `summary`, `evidence_spans`, and `synthesis`. Unfetched URLs remain discovery candidates. Traditional search without `--read-pages` has no additional page-summary pass.
- JEV search uses `answer_basis=fetched_pages|discovery_evidence|sources_only`, `original_evidence`, retained `evidence_items` with `read`/`kind`/`evidence_kind`, and `jev.rounds`, `calls`, `usage`, `assessment`, `stop_reason`, `synthesis_decision`. Explicit page reading adds `read_pages.requested` and `read_pages.fetched`, not traditional `reading`/`discovery_content`. JEV can summarize discovery without page reading; only actually read content contributes page citations.
- Route diagnostic output includes `ok`, `query`, `executed_search=false`, `provider_selection=not_executed`, backward-compatible fields `docs_intent`, `zh_current_intent`, `web_current_intent`, `fetch_intent`, `supplemental_paths`, and unified intent-router fields `intent_router_mode`, `required_capabilities`, `intent_signals`, `confidence`, `router_engines_used`, `degraded`, `degraded_reason`, `reasons`, `embedding_model`, `embedding_threshold`, `embedding_margin`, `embedding_threshold_source`, and `embedding_margin_source`. `smart-search route` must not call search/docs/fetch providers.
- Route calibration output includes `ok`, `metric`, `primary_metric=semantic_macro_f1`, `full_route_metric_role=validation`, `models`, `model_results`, `dataset_size`, `dataset_counts`, `capabilities`, `recommended_model`, `recommended_threshold`, `recommended_margin`, and `failed_models`.
- Fetch-like output includes `ok`, `url`, `provider`, `content`, `provider_attempts`, `fallback_used`, and `elapsed_ms`. With postprocessing it also includes exact `raw_content`, `cleaned_content`, `content_loss_check`, `postprocess`, and, for AI mode, `summary` plus `evidence_spans`.
- Shared `postprocess` / `synthesis` metadata includes `chunks`, `merge_status`, `content_loss_checks`, `unsupported_points`, and coverage counts for AI, extractive, submitted, and processed chunks. Cross-platform `trends --platform all` exposes this same audit. Partial failure retains successful chunks and raw input. `summary.verification.scope=quote_matching` does not check semantic support or source authenticity. X model output uses `quote_scope=model_output` and retains every reported source URL.
- AI summaries add `review`: mode, status, scope, issues, omissions, and (for AI review) chunk coverage/unreviewed points. `SUMMARY_REVIEW_MODE=local` performs lexical checks only; `ai` assesses the final summary against original evidence through the same summary API/deadline; `off` skips review. AI `support_status` distinguishes assessed support, uncertainty, and exact source excerpts. `needs_review` means unresolved/failed checking, not verified truth; source authenticity remains unchecked.
- AI `review.local_checks` describes the final revised summary. Remaining local issues also appear in `review.issues`; pending omissions remain visible separately from added excerpts and keep `needs_review` even when the model approves a point.
- Exa search output includes `ok`, `query`, `search_type`, `results`, `total`, and `elapsed_ms`. Exa similar output includes `ok`, `url`, `results`, `total`, and `elapsed_ms`.
- Context7 library output includes `ok`, `query`, `provider`, `results`, `total`, and `elapsed_ms`; Context7 docs output also includes `library_id`, `content`, and result metadata.
- Map output includes `ok`, `base_url`, `results`, `response_time`, `url`, and `elapsed_ms`.
- Platform capability output includes free `reddit-public`, optional-token `github-public`, paid provider state, provider order, per-provider matrix, and the X/Grok relay boundary. Platform data output includes normalized rows, pagination/rate-limit/credit metadata, attempts, providers, fallback, and elapsed time. `platform-transcript` additionally returns merged text and timestamped segments.
- Demand output includes `category`, selected `platforms`, `report.top_feature_requests`, `top_pain_points`, `top_questions`, `platform_signal_comparison`, `opportunities`, `evidence_items`, source-linked quotes, synthesis metadata, and failed platform details.
- Trend output includes structured `results`, raw/combined `content`, `platform=x|reddit|all`, region/time range, evidence, source URLs, and degraded provider details. X uses Grok; Reddit uses public JSON.
- Profile/discussion analysis output includes deterministic metrics/themes/sentiment plus optional evidence-backed AI `summary`, `evidence_spans`, raw datasets, and provider attempts.
- Caption-aware discussions include `video_context.transcript_status`, creator/audience evidence IDs, and `analysis.sample_basis=collected_comments`. Transcript spans expose `timestamp_status=available|unavailable|ambiguous`, valid `time_range`, and YouTube `timestamp_url` when available. Quotes that repeat cannot imply a unique timestamp; generic start/end/duration are seconds, explicit Ms/ms fields milliseconds.
- Deep planner output includes `ok`, `mode`, `query_mode`, `question`, `trigger_source`, `difficulty`, `intent_signals`, `decomposition`, `capability_plan`, `evidence_policy`, `preflight`, `steps`, `gap_check`, `final_answer_policy`, `usage_boundary`, `allowed_tools`, `evidence_dir`, and `elapsed_ms`.
- Traditional research executor output includes `ok`, `mode=deep_research_execution`, `query_mode=research`, `question`, `budget`, `research_plan`, `routing_decision`, `stage_results`, `discovery_sources`, `final_answer`, `content`, `summary`, `evidence_spans`, `content_loss_check`, `synthesis_mode`, `synthesis`, `citations`, `evidence_items`, `gap_check`, `provider_attempts`, `providers_used`, `fallback_used`, `degraded`, `route_policy_version`, `evidence_dir`, `minimum_profile_ok`, `capability_status`, and `elapsed_ms`. `gap_check.coverage` records per-subquestion capability coverage and linked evidence IDs. JEV research keeps plan/evidence/summary/gap/artifact fields and adds `jev`/`original_evidence`; do not require traditional `route_policy_version`, `minimum_profile_ok`, or `capability_status` on its result.
- Research evidence retains `research_tasks` and `subquestion_ids`. Coverage separates `capability_status`, lexical `content_relevance`, `content_sufficiency`, and `claim_verification`; unknown sufficiency leaves gaps open. `closure_basis=retrieval_only` is available for fulfilled known-URL retrieval tasks, not verified factual answers.
- Diagnostic output masks keys and reports config paths, provider timeout values, capability/minimum-profile/router status, main-search tests, paid-provider tests, `reddit_public_connection_test`, and `github_public_connection_test`. OpenAI-compatible health must be validated through `/chat/completions`; `/models` is supplementary metadata.
- Diagnostics also include `summary_connection_test`; `model current` distinguishes search and summary model/fallback settings, connection inheritance, and `summary_review_mode`. Fully inherited summaries reuse the main connection check.
- Smoke output includes `ok`, `mode`, `failed_cases`, `cases`, `provider_attempts`, and `elapsed_ms`. Live smoke may include `degraded_cases` when a provider fails but a same-capability fallback remains available.

## Exit Codes

- `0`: success
- `2`: parameter error
- `3`: authentication or configuration error
- `4`: timeout, network, rate-limit, upstream parse, provider, or insufficient-evidence error (including strict search failures)
- `5`: runtime error

A returned partial result is not factual verification. Inspect `partial_success`, `phase_attempts`, `timed_out_phases`, provider attempts, and the evidence boundary rather than treating non-empty output as a verified answer.

## Tool Policy

Web research through this skill should use `smart-search` CLI. If the CLI is unavailable, report the blocker and recovery steps instead of silently falling back to another web-search route.

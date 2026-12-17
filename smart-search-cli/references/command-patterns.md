# Command Patterns

## You.com, TinyFish And JEV

```bash
smart-search tinyfish-search 'release details' --count 5 --format json
smart-search tinyfish-fetch 'https://example.com' --postprocess clean --format markdown
smart-search you-search 'latest technology news' --type news --count 5 --format json
smart-search route 'compare current releases' --router-mode jev --format json
smart-search route 'compare current releases' --router-mode jev --remote --format json
```

Enable JEV in config before `search`/`research`; the offline route override does not change saved settings.
`search --providers tinyfish,exa --read-pages 2` constrains JEV to those providers; it cannot read pages if neither selected provider has fetch capability.
JEV search synthesis defaults to judgment with `SMART_SEARCH_JEV_SYNTHESIZE=auto`; true forces it and false skips it. This setting does not alter traditional search. Research and insights retain `--synthesis`; auto is judged in JEV, explicit ai/extractive is honored. Extractive skips the summary model, not TypeSafe judgments or Grok retrieval. Router auto uses JEV only when a TypeSafe key is configured.

## Table of Contents

- Evidence files
- Common commands
- Short aliases
- Timeout retry policy
- Guardrails

## Evidence Files

For multi-source research, use `--output` to save evidence with a descriptive timestamped filename. Stdout should still contain the full JSON result unless markdown or content output was explicitly chosen for human reading.

For claim-level evidence, prefer this order:

1. Discover candidate URLs with source-focused `search`, Context7 for docs/API/library topics, or `exa-search` for official/trusted domains and papers.
2. Fetch the exact pages that matter.
3. Use broad `search` only as synthesis or discovery, and mark claims as unverified when only `extra_sources` are available.

Deep Research planner output uses an explicit `--evidence-dir` when supplied, otherwise a generated `smart-search-evidence` directory under `tempfile.gettempdir()`. Preserve the CLI's planned `--output` path and `output_path` match; do not rewrite evidence contracts unless a separate docs/runtime fix is in scope. Hard-coded paths such as `C:\tmp\smart-search-evidence\...` should be treated as user-chosen explicit output locations.

## Common Commands

```powershell
smart-search search "query" --extra-sources 5 --timeout 90 --format json --output result.json
smart-search search "query" --stream --format json
smart-search diagnose openai-compatible --format markdown
smart-search search "query" --platform "Reuters" --model "model-id" --extra-sources 3 --timeout 90 --format json
smart-search search "nba战报" --format content
smart-search search "query" --validation strict --fallback auto --providers auto --format json
smart-search search "query" --source-mode multi --validation strict --extra-sources 3 --format json
smart-search exa-search "query" --num-results 5 --search-type neural --include-text --include-highlights --include-domains docs.example.com developer.mozilla.org --format json
smart-search exa-similar "https://example.com/article" --num-results 5 --format json
smart-search context7-library "react" "hooks" --format json
smart-search context7-docs "/facebook/react" "useEffect cleanup" --postprocess ai --format json
smart-search anysearch-domains --format json
smart-search anysearch-domains security --format json
smart-search anysearch-search "CVE-2024-3094" --domain security.cve --max-results 3 --format json
smart-search anysearch-search "query" --domain DOMAIN --sub-domain SUB_DOMAIN --sub-domain-params '{}' --param FIELD=first --param FIELD=second --format json
smart-search anysearch-extract "https://example.com/source" --postprocess ai --focus "key facts" --format json
smart-search anysearch-batch "AAPL" "RAG papers" --max-results 2 --format json
smart-search you-search "OpenAI Responses API" --count 3 --format json
smart-search tinyfish-fetch "https://example.com" --postprocess clean --format markdown
smart-search tinyfish-search "OpenAI official documentation" --count 3 --format json
smart-search platform-capabilities --format markdown
smart-search platform-search "OpenAI" --platform youtube --limit 5 --format json
smart-search platform-profile "@openai" --platform youtube --format json
smart-search platform-posts "@openai" --platform youtube --limit 10 --format json
smart-search platform-post "https://www.youtube.com/watch?v=VIDEO_ID" --platform youtube --format json
smart-search platform-comments "https://www.youtube.com/watch?v=VIDEO_ID" --platform youtube --limit 20 --postprocess ai --focus "main themes" --format json
smart-search platform-transcript "https://www.youtube.com/watch?v=VIDEO_ID" --platform youtube --format content
smart-search platform-transcript "https://www.youtube.com/watch?v=VIDEO_ID" --platform youtube --postprocess ai --focus "key claims" --format json
smart-search discussion-analysis "https://www.youtube.com/watch?v=VIDEO_ID" --platform youtube --format markdown
smart-search discussion-analysis "https://www.youtube.com/watch?v=VIDEO_ID" --platform youtube --no-transcript --format json
smart-search platform-search "feature request" --platform reddit --provider reddit-public --limit 10 --format json
smart-search platform-search "offline mode" --platform github --provider github-public --param type=issue --limit 10 --format json
smart-search demand "AI coding assistant" --category developer_tools --platforms auto --depth 2 --comments-per-post 20 --synthesis auto --format markdown
smart-search demand "wireless earbuds" --category hardware --platforms youtube,reddit,google,x --synthesis extractive --format json
smart-search trends "AI agents" --platform x --region global --time-range 24h --limit 10 --format markdown
smart-search trends --platform reddit --reddit-sort rising --limit 10 --format json
smart-search trends "AI" --platform all --synthesis auto --format markdown
smart-search profile-analysis "openai/openai-python" --platform github --limit 20 --comment-posts 3 --format markdown
smart-search profile-analysis "@creator" --platform youtube --limit 20 --comment-posts 3 --format json
smart-search discussion-analysis "https://github.com/owner/repo/issues/123" --platform github --limit 50 --format markdown
smart-search discussion-analysis "https://x.com/user/status/123" --platform x --limit 50 --format markdown
smart-search search "OpenAI" --platform youtube --format json
smart-search fetch "https://example.com" --postprocess ai --focus "dates, names, and numbers" --format markdown --output page.md
smart-search map "https://docs.example.com" --instructions "Find API reference pages" --max-depth 1 --max-breadth 20 --limit 50 --format json
smart-search research "OpenAI Responses API web_search vs Chat Completions search" --budget deep --fallback auto --synthesis auto --format json
smart-search rs "https://example.com/source" --fallback off --format markdown
smart-search setup
smart-search setup --lang en
smart-search setup --advanced
smart-search setup --non-interactive --install-skills hermes
smart-search skills status --targets codex --format json
smart-search skills update --targets codex --format json
smart-search skills update --all --format json
smart-search route "React useEffect API docs" --format markdown
smart-search setup --non-interactive --openai-compatible-stream true
smart-search setup --non-interactive --openai-compatible-fallback-models "model-a,model-b"
smart-search setup --non-interactive --anysearch-api-url "https://api.anysearch.com/mcp" --anysearch-key "key"
smart-search setup --non-interactive --tavily-api-url "https://api.tavily.com" --tavily-key "key"
smart-search --version
smart-search config path --format json
smart-search config list --format json
smart-search config list --format markdown
smart-search config set OPENAI_COMPATIBLE_API_URL "https://api.openai.com/v1" --format json
smart-search config set OPENAI_COMPATIBLE_API_KEY "key1,key2,key3" --format json
smart-search config set OPENAI_COMPATIBLE_MODEL "model-id" --format json
smart-search config set OPENAI_COMPATIBLE_FALLBACK_MODELS "model-a,model-b" --format json
smart-search setup --non-interactive --summary-model "text-model" --summary-concurrency 3 --summary-timeout 180
smart-search setup --non-interactive --summary-review-mode ai
smart-search search "subscription pricing and restrictions" --read-pages 3 --format markdown
smart-search search "current policy changes" --source-mode multi --read-pages 3 --timeout 180 --format json
smart-search setup --non-interactive --summary-model "text-model" --summary-api-url "https://text.example/v1" --summary-api-key "key1,key2" --summary-fallback-models "text-backup"
smart-search config set OPENAI_COMPATIBLE_STREAM "true" --format json
smart-search config set SMART_SEARCH_TIMEOUT_SECONDS "90" --format json
smart-search providers status --format json
smart-search providers status --provider tavily --scope web_search --format markdown
smart-search providers reset --provider tavily --scope web_search --format json
smart-search config set SMART_SEARCH_KEY_ROTATION_MODE "failover" --format json
smart-search config set SMART_SEARCH_KEY_ROTATION_MODE "round_robin" --format json
smart-search config set ANYSEARCH_API_URL "https://api.anysearch.com/mcp" --format json
smart-search config set ANYSEARCH_API_KEY "key" --format json
smart-search config set ANYSEARCH_TIMEOUT_SECONDS "30" --format json
smart-search config set YOU_API_KEY "key" --format json
smart-search config set YOU_API_URL "https://ydc-index.io/v1/search" --format json
smart-search you-search "latest technology news" --type news --count 5 --format markdown
smart-search config set SMART_SEARCH_INTENT_ROUTER "hybrid" --format json
smart-search config set INTENT_EMBEDDING_API_URL "https://api.siliconflow.cn/v1/embeddings" --format json
smart-search config set INTENT_EMBEDDING_API_KEY "key" --format json
smart-search config set INTENT_EMBEDDING_MODEL "Qwen/Qwen3-Embedding-8B" --format json
smart-search config set INTENT_EMBEDDING_THRESHOLD "0.475" --format json
smart-search config set INTENT_EMBEDDING_MARGIN "0.053" --format json
smart-search route-calibrate --models "Qwen/Qwen3-Embedding-8B" --format json
smart-search config set INTENT_CLASSIFIER_API_URL "https://api.openai.com/v1/chat/completions" --format json
smart-search config set INTENT_CLASSIFIER_API_KEY "key" --format json
smart-search config set INTENT_CLASSIFIER_MODEL "gpt-4.1-mini" --format json
smart-search config set INTENT_ROUTER_TIMEOUT_SECONDS "8" --format json
smart-search config set EXA_API_KEY "key" --format json
smart-search config set CONTEXT7_API_KEY "key" --format json
smart-search config set TAVILY_API_URL "https://api.tavily.com" --format json
smart-search config set TAVILY_TIMEOUT_SECONDS "45" --format json
smart-search config set FIRECRAWL_API_URL "https://api.firecrawl.dev/v2" --format json
smart-search model current --format json
smart-search doctor --format json
smart-search doctor --format markdown
smart-search diagnose openai-compatible --format markdown
smart-search regression
smart-search smoke --mock --format json
smart-search smoke --mock --format markdown
```

## Short Aliases

```powershell
smart-search --v
smart-search s "query" --format json
smart-search rt "React useEffect API docs" --format markdown
smart-search s "nba战报" --format content
smart-search rs "query" --format json
smart-search f "https://example.com" --format markdown
smart-search exa "OpenAI Responses API documentation" --format json
smart-search c7 "react" "hooks" --format json
smart-search c7docs "/facebook/react" "useEffect cleanup" --format json
smart-search ps "OpenAI" --platform youtube --format json
smart-search pc "https://www.youtube.com/watch?v=VIDEO_ID" --platform youtube --format json
smart-search ptr "https://www.youtube.com/watch?v=VIDEO_ID" --platform youtube --format content
smart-search rh "AI coding assistant" --format markdown
smart-search hot "AI" --platform x --format markdown
smart-search pa "openai/openai-python" --platform github --format markdown
smart-search da "https://github.com/owner/repo/issues/123" --platform github --format markdown
smart-search cfg ls --format json
smart-search d --format markdown
smart-search mdl cur --format json
smart-search sm --format json
smart-search reg
```

## Timeout Retry Policy

Search uses `SMART_SEARCH_TIMEOUT_SECONDS` (default 90), with explicit `--timeout` taking precedence. A monotonic deadline is shared by routing, main search, sources, optional page reading/summary, HTTP retries, and retry waits; backup models do not divide it into 30-second slices. Standalone summaries default to concurrency 3 / total timeout 180 seconds including merge/review; page-backed search also enforces remaining search time.

When a search times out, inspect `error_type=timeout` (or legacy `network_error` with a timeout message), `partial_success`, `phase_attempts`, and `timed_out_phases`. Completed content, sources, and attempts are retained; a failed optional phase is not grounds to discard successful work.

1. Preserve usable partial output first. When required work is still missing and retrying is appropriate, use up to 3 total attempts with explicit `--timeout 180`, waiting about 5 seconds between attempts; this is a retry policy, not the default budget.
2. Use `--format json` and `--output PATH` for each attempt; inspect saved JSON and stop when the required work has completed. `ok: true` or `partial_success` does not prove factual verification.
3. Use `--extra-sources 1` during retry attempts to bound per-channel source collection; the actual channels depend on the scenario and router mode.
4. Always use the CLI's `--timeout` option. Do not wrap `smart-search` in a shell-level `timeout` command because shell termination can prevent structured failure JSON.
5. Do not rely on `SMART_SEARCH_RETRY_*` settings; search command timeouts are surfaced by the CLI result contract and should be handled by the agent workflow.
6. If all attempts time out, fall back to source-first evidence:
   - Run `exa-search` with the original query.
   - Run `exa-search --include-domains` when likely official domains are known.
   - `fetch` the top 1-2 relevant URLs before making claim-level statements.
   - Mark the final answer as `source_mode: "fallback"` or clearly state that the answer was assembled from fetched sources rather than generated by `search`.

Agent timeout handling contract: retain completed work before considering another attempt; `smart-search search ... --timeout 180 --extra-sources 1 --format json --output PATH` is the explicit retry shape; it is not a shell-level `timeout` wrapper. `SMART_SEARCH_RETRY_*` settings are not the contract for this path. After repeated timeout failures, switch to source-first fallback with `exa-search`, `exa-search --include-domains`, and fetched evidence. Final answers assembled through that fallback should explicitly label the evidence mode, for example `source_mode: "fallback"` or equivalent prose.

## Guardrails

- Prefer JSON for agent parsing and markdown for fetched page text intended for reading.
- Use `--output` for multi-source work, long pages, or anything the answer may need to cite later.
- Keep `--extra-sources` small (`1` to `3`) unless the user asks for broad coverage.
- Use `search --source-mode multi` for multi-provider discovery, result comparison, dedupe and URL-level agreement. Traditional mode runs Grok with configured Tavily, You.com, Firecrawl, TinyFish, Exa, free Reddit JSON, ScrapeCreators Google and CreatorCrawl Reddit; main failure reuses those results. JEV chooses and runs a bounded subset, not the entire pool. Inspect `jev.rounds` for actual selected channels.
- Use `search --platform PLATFORM` for main synthesis plus structured specialty sources. Use explicit `platform-*` commands for profiles, post lists, one post, or comments. Run `platform-capabilities` before uncommon platform/operation combinations.
- Use `demand` for product-demand research, not generic fact research. Auto mode selects 4-5 useful platforms by category; `--platforms` pins the exact set. Keep `depth` and `comments-per-post` small when paid platform credits matter.
- Use `trends --platform x` for Grok-backed X trends; use `--platform reddit` for public hot/rising lists; use `all` only when cross-platform comparison is wanted.
- Use `profile-analysis` for account/repository strategy and `discussion-analysis` for one thread's viewpoints. Both preserve raw datasets and evidence spans.
- `reddit-public` and `github-public` need no key. Reddit may be blocked by the current network; automatic Reddit fallback then proceeds to CreatorCrawl/ScrapeCreators. `GITHUB_TOKEN` is optional and raises GitHub REST rate limits.
- Use `--postprocess clean` only on content-bearing routes when conservative cleanup is useful. Use `--postprocess ai --focus TEXT` for fetched pages, docs, or structured platform rows; inspect `raw_content`, `content_loss_check`, and `evidence_spans` in JSON when loss or citation fidelity matters.
- Configure `SUMMARY_MODEL` for all summary subworkflows; model-only setup reuses search URL/keys. Independent endpoints require their own `SUMMARY_API_KEY`. Inspect `chunks` and `coverage` for local-fallback blocks; quote matching is not factual verification, and X model-output quotes are not original-post evidence.
- Use `search --read-pages N` for page-backed answers. Traditional mode runs discovery -> capped full-text reads -> summary; inspect `reading` and `discovery_content`. JEV integrates reads into its loop, may choose local excerpts, and reports `read_pages`/`original_evidence` instead. Both retain `answer_basis` and `evidence_items`. Without this option JEV may summarize discovery; that is not page-backed evidence. Map and explicit discovery-only commands remain unsummarized.
- Video discussion includes post/comments/captions in parallel on YouTube/TikTok/Instagram; `--no-transcript` disables caption collection. Check `video_context` and use only available timestamp links; do not guess speech or time positions. No new audio transcription fallback is provided.
- `SUMMARY_REVIEW_MODE=local` is a free lexical-check pass; `ai` adds summary-model review of final points within the same deadline; `off` disables it. Read `review.status`, issues, and coverage. AI review and exact quotes do not prove source authenticity; unresolved reviews remain `needs_review`.
- `--param` is not a universal option. For raw platform commands, pin `--provider` when passing upstream-specific filters. For `anysearch-search`, `--sub-domain-params` must be a JSON object; repeatable `--param KEY=VALUE` keeps values as strings, with later values overriding earlier/JSON values. Discover supported fields first; the example above demonstrates merge syntax, not a guaranteed filter for every domain. Keep Twitter/X on the OpenAI-compatible Grok relay.
- `providers status/reset` are local-only; select exact scopes from status, and do not treat reset as a successful probe. Auth/config failures need repaired effective configuration or a successful doctor probe; soft-failure cooldown can expire. Empty results and parameter errors must not cause provider health penalties.
- Exit codes distinguish parameter errors (`2`), authentication/configuration (`3`), timeout/network/rate-limit/parse/provider/evidence failures (`4`), and runtime failures (`5`). Do not repeatedly retry bad credentials or invalid arguments as if they were timeouts.
- Do not cite `extra_sources` as proof for a sentence in `content`; fetch the URL first or cite it only as a candidate source.
- Prefer `exa-search --include-domains` for official documentation when likely domains are known.
- Do not expose API keys. Treat `doctor` output as safe only because it is expected to mask secrets.
- In this CLI-first workflow, native `web_search` is disabled unless the user explicitly configures another approved route.
- If `doctor` or a command fails, report the failure and recovery steps; do not silently fall back to another web-search route.
- Do not use legacy MCP tool names in prompts, notes, or generated instructions for this workflow.
- Multi-key rotation is provider retry behavior, not automatic credential replacement. Never print stored keys or change them without the user's request.

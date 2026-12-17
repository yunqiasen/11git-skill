# Provider Routing

Local extractive summaries select up to three question-related original passages per source, rather than blindly returning the first paragraph. They preserve quote backreferences and are not AI synthesis or a guarantee of complete coverage.

## JEV Provider Selection

`SMART_SEARCH_INTENT_ROUTER=auto` is the default: use JEV when a TypeSafe key exists, otherwise hybrid. Explicit `jev`, `hybrid`, `rules` and `off` override this choice.
JEV selects concrete operations from configured providers; honors provider filters, research disabled/preferred lists and optional-provider cooldowns. Tavily disabled means no JEV Tavily candidate.
Follow-up judgments receive explicit gap definitions and distinguish source discovery from final-answer sufficiency: finding a source to read later is a valid next action. Empty judgments still use the bounded recovery below; raw scores are never rewritten as successful model decisions.
Candidates include Grok relay, Tavily, You.com, Firecrawl, TinyFish, Exa, Context7, AnySearch, free Reddit, CreatorCrawl Reddit and ScrapeCreators Google; an explicit platform also exposes supported platform search operations, including GitHub.
Search -> assess -> follow-up query or page read -> reassess; no repeated identical action, bounded rounds/concurrency/deadline. TypeSafe failure permits deterministic fallback over the same allowed set only when fallback is auto; no embedding/classifier calls.
`fallback off` disallows local fallback and follow-up searches, but research/read-pages can still read initially discovered URLs.
Each action carries its actual platform and result type: CreatorCrawl Reddit bridging is not YouTube search. Explicit platform constraints and clear market-data-only requests are checked again before execution, including outage fallback. Market requests do not certify AnySearch field availability. Mixed/negative/documentation requests retain ordinary discovery choices.
If useful evidence remains incomplete and JEV selects nothing, auto fallback can read an existing source or retry a previously useful provider with a new query, at most one recovery action that round. Research/read-pages can also recover an empty selection before the first page read using an already discovered URL; snippets alone are not claimed as useful read evidence. Existing deadlines, round limits and read-page caps still apply. Unsupported first requests are not forced into web search. `jev.rounds` exposes `raw_selected_ids`, `rejected_action_ids`, `selection_fallback` and `executed`, including rounds rejected before execution; `scores` remain raw JEV scores. Chinese evidence previews match short phrases as well as words, without replacing original evidence or guaranteeing that every relevant passage fits.
Google platform search is a valid platform-tagged web-results action. Narrow documentation requests explicitly excluding live quotes reject specialized-data actions; negative and mixed requests retain ordinary source choices. These conservative checks do not replace semantic intent classification.
JEV receives each action's scenario, strengths, exclusions and default priority, plus evidence dates/media. News actions use real provider news modes; Exa academic actions set `category=research paper`. Local rules supply preferences only; JEV is not bound to them. Identical upstream requests are not offered again under another profile. Explicit source mode, provider filters, streaming and result count remain effective.

### Execution Modes

| Behavior | Traditional (hybrid/rules/off) | JEV (explicit or auto with TypeSafe) |
| --- | --- | --- |
| Main search | Grok relay first, then intent-based supplements; fast skips legacy supplements | Chooses allowed operations; Grok is a candidate, not a mandatory first step |
| `--source-mode multi` | Grok and configured source pool run concurrently | Selected operations run concurrently; does not broadcast to every provider |
| Page reading | Input-URL supplement, or explicit `--read-pages N` for full-text synthesis | May choose reads in the bounded loop; `--read-pages N` requires read evidence and caps fetch selection |
| Additional summary | Only when page reading is enabled | Auto judgment / `SMART_SEARCH_JEV_SYNTHESIZE`; can summarize discovery with its provenance retained |
| Research | Parallel discovery -> scored candidate reads -> gap report, no automatic re-search | Selected discovery/reads -> assess -> bounded follow-up -> gap report |
| Minimum config | `standard`: main_search + docs_search + web_fetch | TypeSafe key plus at least one retrieval capability |

JEV may summarize discovery evidence without `--read-pages`. Its `answer_basis=discovery_evidence` and `read=false` records are not fetched-page proof, even if quotes match perfectly. For page-backed answers, request `--read-pages N` or `research` and inspect actual read evidence/citations.

| Scenario | Default chain / JEV preference |
| --- | --- |
| General web | Tavily -> You.com -> Firecrawl -> TinyFish |
| Dated news / hot topics | You.com News -> Exa News -> Firecrawl News -> Tavily News -> TinyFish |
| Official entry URLs | TinyFish -> You.com -> Exa |
| API / framework docs | Context7 -> Exa -> TinyFish -> You.com |
| Academic / finance / legal / vulnerabilities | AnySearch; public-web fallback Exa -> You.com -> TinyFish, explicitly not specialty data |
| All URL reads: fetch / Search / research, including PDF and dynamic pages | TinyFish -> Tavily -> Firecrawl; JEV may select a different capable extractor |
| Site map | Tavily only |

JEV selection also covers auto platform-provider choice, Context7 library choice after identity checks, demand category/platform choice, representative posts for comment reads, and auto summary decisions. Explicit providers/platforms and ai/extractive choices remain authoritative; cursors do not trigger rerouting. No model chooses keys, invents endpoints, changes numeric statistics or weakens quote verification.

Shared standalone decisions offer at most 40 candidates and a 20,000-character preview. Per workflow they reuse identical choices, cap calls at max_rounds * max_channels and judge-time allowance at timeout * max_rounds (also constrained by any search deadline). In-flight judgments reserve their allowance; concurrent choices without remaining allowance use defaults. Errors trip a request-local circuit; low confidence retains deterministic defaults. `decisions` records selections/defaults/scores/reasons and `decision_usage` reports actual usage. These limits are separate from the existing search/research loop's assessment/filter calls. Original evidence is never replaced by judge previews. Auto summary choices require an available summary model; otherwise use local excerpts without a judge call.

## Table of Contents

- Source provenance
- Intent routing diagnostics
- Provider boundaries
- Provider output details
- Routing heuristics
- Maintenance guardrails

## Source Provenance

- Traditional `primary_sources`: sources extracted from the OpenAI-compatible relay answer. JEV leaves this list empty and records collected URLs in `sources`/`extra_sources` and provenance in `original_evidence`.
- `extra_sources`: web-discovery candidates from Tavily / You.com / Firecrawl / TinyFish / Exa plus the multi-source-only free Reddit JSON, ScrapeCreators Google, and CreatorCrawl Reddit bridges. They are not automatic evidence for generated `content`.
- `sources`: backward-compatible URL-deduped merge of primary and extra sources.
- `platform_search`: normalized structured specialty results. With `search --platform PLATFORM`, these become supplemental sources and may become source-first output when main search fails.
- Traditional `search --source-mode multi` starts Grok and the configured web pool together: Tavily, You.com, Firecrawl, TinyFish, Exa, free Reddit JSON, ScrapeCreators Google Search, and CreatorCrawl Reddit Search. It canonicalizes URLs, scores relevance, and records `matched_providers`. Main failure reuses these results as source-first output without calling the pool again. JEV selects a bounded subset instead; `jev.rounds` records actual calls.
- `confidence=high` means multiple providers returned the same canonical URL. `confidence_basis=cross_provider_url_match` and `independent_source_count=1` make clear this is not independent-document corroboration.
- In traditional fallback search, `--extra-sources N` follows the scenario fallback chain and exact provider filter; it no longer splits requests between hard-coded Tavily/Firecrawl peers. In multi mode it bounds per-channel collection; JEV uses a positive value as its per-channel result limit (capped at 20). Identical traditional search/docs requests reuse one transport call and expose `reused_discovery`.

### Page-Backed Search

In traditional mode, `search --read-pages N` works after ordinary or multi-source discovery, including source-first recovery after a main-search failure. It is opt-in (0-10, default 0): input URLs first -> score/dedupe candidate URLs -> fetch up to N pages with at most 3 concurrent requests through the normal web-fetch chain -> full-text cleaning/chunks -> summary model -> citations. Canonical URLs identify duplicates; `retrieval_url` preserves the original request URL. Input URLs bypass the old supplemental fetch stage so they are not fetched twice.

`discovery_content` retains the prior answer; `evidence_items` retains fetched text. `answer_basis` is `fetched_content`, `fetched_excerpt`, or `sources_only`; `reading` reports selected/successful/failed pages. Never treat unfetched candidates or the prior Grok answer as page evidence. Fetch/summary failure preserves successful evidence; all-fetch failure exposes candidate sources rather than silently reusing the old answer. Reading and summary use the remaining search deadline, also bounded by the summary deadline. This is not a research gap-search loop.

JEV integrates `--read-pages` into its own loop, with no second legacy fetch pass. It summarizes only retained read evidence in this mode, reports `read_pages.requested`/`fetched`, and uses `answer_basis=fetched_pages` or `sources_only`. Search summary remains governed by `SMART_SEARCH_JEV_SYNTHESIZE`; successful reads can yield local excerpts instead of an AI summary. Do not require traditional `reading` or `discovery_content` fields on JEV output.

## Intent Routing Diagnostics

`smart-search route "query"` explains selected capabilities without search/docs/fetch calls; optional embedding/classifier APIs may run.

- `SMART_SEARCH_INTENT_ROUTER=auto|jev|hybrid|rules|off`, default `auto`. The following embedding/classifier rules describe hybrid mode; JEV selects concrete operations as described above.
- Optional semantic routing uses `INTENT_EMBEDDING_API_URL`, `INTENT_EMBEDDING_API_KEY`, `INTENT_EMBEDDING_MODEL`, `INTENT_EMBEDDING_THRESHOLD`, and `INTENT_EMBEDDING_MARGIN`.
- Normal users should use the Qwen3-Embedding-8B preset: SiliconFlow endpoint `https://api.siliconflow.cn/v1/embeddings`, model `Qwen/Qwen3-Embedding-8B`, threshold `0.475`, and margin `0.053`.
- `smart-search setup` auto-fills threshold/margin when Qwen3-Embedding-8B is selected and no explicit values are already configured.
- Optional model classification uses `INTENT_CLASSIFIER_API_URL`, `INTENT_CLASSIFIER_API_KEY`, and `INTENT_CLASSIFIER_MODEL`.
- `INTENT_ROUTER_TIMEOUT_SECONDS` defaults to `8`.
- Missing or failing embeddings/classifier degrade to rules and should not fail ordinary `search`.
- Semantic matches add a capability only when threshold and margin both pass.
- The router returns capabilities only: `docs_search`, `web_search`, `web_fetch`, and `vertical_search`.
- Classifier output cannot select providers. Unknown capability names and provider names are ignored.
- `search` and `research` use the unified router. `deep` remains an offline planner.
- `route-calibrate` is a manual embedding-model/threshold/margin benchmark. Search/research never call it automatically; it neither calibrates JEV nor is required to use rules/JEV. `route --router-mode jev` is offline without `--remote`; hybrid route may call its optional embedding/classifier APIs.

## Provider Boundaries

- OpenAI-compatible is the only `main_search` provider. Configure it with `OPENAI_COMPATIBLE_API_URL`, `OPENAI_COMPATIBLE_API_KEY`, `OPENAI_COMPATIBLE_MODEL`, `OPENAI_COMPATIBLE_FALLBACK_MODELS`, and `OPENAI_COMPATIBLE_STREAM`.
- X/Grok search is expected through the configured relay. Main-search fallback is model/key fallback inside the same provider.
- The traditional standard minimum profile requires one configured provider in each of `main_search`, `docs_search`, and fetch capability. JEV instead requires a TypeSafe key plus at least one configured retrieval capability.
- Fallback preserves capability labels; AnySearch failure can yield explicitly labeled `vertical_to_web` supplementation, not specialty-data success.
- `main_search`: OpenAI-compatible relay only.
- `docs_search`: prioritize relevant Context7 library/API docs and use Exa for official-domain, paper, product-page, trusted-site, or low-noise discovery. Match the query subject against library title/id, not the first candidate or description keywords. Operation words such as `cleanup`/`tutorial` alone do not qualify; reject mismatched entities such as React versus React Native. Traditional research retains parallel Context7/Exa discovery and preserves Exa results when no library qualifies; JEV runs the selected docs operations only.
- `web_search`: Tavily -> You.com -> Firecrawl -> TinyFish in fallback mode; multi mode additionally runs free Reddit JSON, ScrapeCreators Google, and CreatorCrawl Reddit bridges. The bridges do not change the single-source fallback chain.
- `web_fetch`: TinyFish -> Tavily -> Firecrawl; shared with research.
- `map`: Tavily only; no hidden search/fetch or recursive page reading.
- `platform_search`: Reddit uses `reddit-public -> CreatorCrawl -> ScrapeCreators`; GitHub uses `github-public`; TikTok/Instagram/YouTube use `CreatorCrawl -> ScrapeCreators`; Rumble/Threads/Google use ScrapeCreators directly.
- Multi-source web discovery reuses three platform-native search operations: free Reddit JSON search, ScrapeCreators `google/search`, and CreatorCrawl `reddit/search`. Profiles, posts, single-post, and comments remain in `platform_search`.
- `fetch` and known-URL `search "https://..."` use the same fetch fallback chain.
- Content postprocessing is a separate `content_synthesis` capability. Fetch/research/page-backed summaries use read text or normalized platform fields. JEV discovery summaries may use snippets/model output with that provenance preserved; they must not turn it into fetched-page or verified claim evidence.
- You.com supports web/docs URL discovery, not fetch. TinyFish supports web/docs discovery and fetch. They do not supply comments, captions, or structured specialty records.
- AnySearch is optional experimental `vertical_search`, not part of the `web_search` fallback and not required by the `standard` minimum profile.
- Runtime config priority is environment variables, then local config file, then defaults.
- `setup` and `config` read/write local configuration and do not call providers.
- `model current` reports search/summary models, their fallback models, and whether summary URL/keys are inherited; `model set` is a migration guard.

Key rotation:

- API key fields accept one key, comma-separated keys, or a JSON array.
- `SMART_SEARCH_KEY_ROTATION_MODE` supports `failover`, `round_robin`, `random`, and `least_used`.
- HTTP 401/402/403/429, configured quota/error content, and false-200 error bodies can rotate keys.
- Network/proxy/timeout/DNS errors are excluded by default.
- Keys, diagnostics, and nested provider errors must be recursively redacted.
- Key failures must not trip the model breaker before other keys run. Cooldown/usage state is shared by endpoint/key identity, not just provider name or the complete key list.
- Successful bodies mentioning quota/error terminology are ordinary content, not false-200 errors.

Optional-provider health:

- `provider_health.json` lives beside config and persists scoped health across processes. Endpoint/full-key-pool fingerprints are based on effective configuration and do not store plaintext keys.
- `SMART_SEARCH_PROVIDER_COOLDOWN_SECONDS=900` and `SMART_SEARCH_PROVIDER_FAILURE_THRESHOLD=2` are defaults; cooldown `0` disables this cache. Auth/config hard failures block until effective configuration changes or a doctor probe succeeds; transient soft failures permit a fresh probe after cooldown.
- Record a logical request failure only after available keys are exhausted; empty results and parameter errors do not penalize health. Keep key rotation and its separate cooldown intact.
- Isolate capabilities and platform/operation scopes; do not turn a failed platform operation into a provider-wide ban. Optional health never disables `main_search`, bypasses user-disabled providers, or changes same-capability fallback.
- `providers status/reset --provider NAME --scope SCOPE --format json|markdown|content` only inspect/reset local health. Read exact scopes from status; reset is not a connectivity test. Preserve per-attempt errors/skip reasons and one `provider_notices` notice per channel.

OpenAI-compatible streaming:

- `OPENAI_COMPATIBLE_STREAM` defaults to `false`.
- `search --stream` prefers stream first; retryable empty/protocol failures can retry non-stream on the same provider/model.
- `search --no-stream` forces non-streaming for the invocation.
- `OPENAI_COMPATIBLE_FALLBACK_MODELS` is tried after the primary model fails. `--fallback off` or `--model MODEL` disables model fallback for that invocation.
- Attempts may include `model`, `transport`, `fallback_from_transport`, `fallback_from_model`, `key_suffix`, and `breaker_state`.
- `SMART_SEARCH_TIMEOUT_SECONDS` defaults to 90; `search --timeout` overrides it. One monotonic deadline covers routing, main search, sources, HTTP, retries, and waits. Models share remaining time without a 30-second slice per candidate. Preserve completed answers/sources and `phase_attempts`; expose `partial_success`/`timed_out_phases`, cancel and await unfinished work, and never rerun a completed multi-source pool just because main search failed.

Specialty platform data:

- With an active shared search deadline, TLS transport failure falls through via cancellable async provider paths rather than starting the uncancellable stdlib HTTP thread fallback. Standalone calls without a shared search deadline retain TLS compatibility fallback.

- Explicit commands are `platform-capabilities`, `platform-search`, `platform-profile`, `platform-posts`, `platform-post`, `platform-comments`, and `platform-transcript`.
- Use specialty platform commands for platform-native objects: accounts/channels/subreddits, creator feeds, individual posts/videos, comments/replies, and engagement metrics. Do not route generic webpage extraction or documentation lookup here.
- `search --platform PLATFORM` supplements main-search output and can return specialty source-first output if main search fails.
- Reddit Public JSON is first for Reddit search/subreddit/posts/post/comments. It requires no key; 429/network failures fall through to paid providers. A short in-process breaker avoids repeating a blocked Reddit connection during comment expansion.
- GitHub Public REST handles repository/user profiles, issue/PR search, repository issues, one issue/PR, issue comments, and PR review comments. `GITHUB_TOKEN` is optional and participates in key rotation when multiple tokens are configured.
- CreatorCrawl is primary for TikTok, Instagram, and YouTube, and is Reddit's fallback after the free provider.
- ScrapeCreators is secondary for shared platforms and directly covers Rumble, Threads, and Google Search according to its operation matrix.
- Empty results fall through to the next compatible provider without consuming another key from the same provider. Provider-specific response envelopes and cursors are normalized before fallback decisions.
- Twitter/X is not a specialty REST platform here; keep X search, profile analysis, discussion analysis, and trends on the OpenAI-compatible Grok relay.
- `--param` is provider-specific. Pin `--provider` when passing endpoint-specific filters.
- `SCRAPECREATORS_API_KEY` and `CREATORCRAWL_API_KEY` support multi-key rotation, cooldown, quota/auth/false-200 detection, and recursive redaction.

Insight/report routes:

- `demand` is an orchestration layer, not a new raw provider. It selects platforms by category, runs platform search in parallel, samples comments from high-engagement posts, ranks explicit requests/pain/questions, and synthesizes only from normalized rows.
- Default category routing: developer tools/AI SaaS use Reddit + GitHub + X + YouTube; creator/social products add TikTok/Instagram; hardware/consumer products favor YouTube + Reddit + Google; explicit `--platforms` always wins.
- `profile-analysis` combines profile, posts, metrics, sampled comments, themes, sentiment, and evidence-backed synthesis. `discussion-analysis` combines post and comments/replies with viewpoint/sentiment/controversy analysis.
- YouTube/TikTok/Instagram discussion analysis adds parallel caption collection by default through CreatorCrawl -> ScrapeCreators. `video_context` separates creator and audience evidence IDs and reports caption availability. Local sentiment/controversy uses comments only; the summary receives all evidence with roles. `--no-transcript` restores the old post/comment route. Missing captions preserve other results and never trigger a new audio download/transcription path. Other platforms and X are unchanged.
- Transcript spans include `time_range` and, on YouTube, `timestamp_url` when supplied timing is valid and the quote is unambiguous. Generic start/end/duration values are seconds; explicit Ms/ms fields are milliseconds. Plain captions remain usable without invented times; repeated quotes have `timestamp_status=ambiguous`.
- `trends --platform x` uses Grok; `--platform reddit` uses public hot/rising/new/top; `--platform all` compares both. Do not add an unofficial X REST provider to this chain.
- Demand/profile/discussion calculate local statistics first, then pass collected evidence (not the statistics report) to the shared summary chain and combine both outputs. X evidence is `model_generated`, retains all reported URLs, and cannot be presented as fetched original posts. Standalone X trends does not run the summary chain.

Content postprocessing:

- `fetch`, `tinyfish-fetch`, `anysearch-extract`, and `context7-docs` accept `--postprocess off|clean|ai` and optional `--focus TEXT`.
- `off` preserves old output and makes no synthesis call. `clean` retains exact `raw_content`, conservatively normalizes Markdown, removes only adjacent exact duplicate blocks, and reports `content_loss_check`.
- `ai` uses the configured summary model with bounded concurrency (default 3) and one total deadline including merge/review (default 180 seconds). Standalone summaries have their own budget; page-backed search also enforces the remaining search budget. Failed chunks degrade locally; successful chunks survive; failed/omitting merges retain chunk points. Output includes `chunks`, `coverage`, `merge_status`, `summary`, `evidence_spans`, unsupported points, and attempts, with all raw input retained.
- `SUMMARY_MODEL` alone shares search URL/keys; full `SUMMARY_API_URL` / `SUMMARY_API_KEY` can isolate the summary connection. Explicit summaries use only `SUMMARY_FALLBACK_MODELS`; leaving summary settings unset preserves search inheritance. See `setup-config.md` for validation and flags.
- `short`/`detailed` are built only from quote-backed points. `verification.scope=quote_matching` is not semantic/factual/source-authenticity verification. X spans use `quote_scope=model_output`; `verification_status=model_output_matched` only matches the relay text. `semantic_completeness=not_checked` must not be described as lossless summarization.
- `SUMMARY_REVIEW_MODE` defaults to `local`: lexical number/date/negation/condition/bound checks and possible omissions, no extra completion. `ai` reviews final merged points against evidence chunks using the same API and deadline. Contradictions become exact excerpts, uncertainty is marked, and supported missing excerpts are added. Every verdict and quote must validate; failure leaves the existing summary/raw evidence and `review.status=needs_review`. `review.scope=model_assessment` and per-point `support_status` describe assessment, not factual verification. `off` skips this extra review; extractive synthesis stays local, while JEV judgments and Grok collection can still use APIs.
- AI revisions are checked locally again. Remaining number/qualification issues or candidate omissions keep `needs_review`; model approval cannot silently suppress them. Output distinguishes added excerpts from unconfirmed omissions.
- Platform `clean` mode audits normalized fields without rewriting rows. Platform `ai` mode summarizes title/description/author/date/metrics fields and returns `field`, `result_index`, and `item_id` backreferences.
- `search` keeps its existing main-search synthesis unless `--read-pages` explicitly adds fetched-text synthesis. It never summarizes its generated answer as source evidence. `map`, `you-search`, `exa-search`, `exa-similar`, `anysearch-search`, `anysearch-batch`, and `context7-library` stay source-first.

You.com and TinyFish:

- `YOU_API_URL` defaults to `https://ydc-index.io/v1/search`; POST query/count with `X-API-Key`. `--type all|web|news` selects locally from returned buckets. Preserve full snippets, `page_age` dates and media; never promote snippets to fetched evidence.
- `TINYFISH_SEARCH_API_URL` defaults to `https://api.search.tinyfish.ai`; `TINYFISH_FETCH_API_URL` defaults to `https://api.fetch.tinyfish.ai`. Only returned fetch text is read evidence.
- `doctor` runs `you_connection_test` and `tinyfish_connection_test`; empty successful HTTP responses are not proof of usable search.
- Challenge pages and auth/rate/timeout/network failures must be recorded and allow same-capability fallback.

AnySearch:

- AnySearch uses JSON-RPC 2.0 `tools/call` at `ANYSEARCH_API_URL`; `anysearch-domains` with no domain instead reads domain enums from `tools/list` schema, while a supplied domain keeps sub-domain discovery.
- `anysearch-search --sub-domain-params JSON` requires a JSON object; repeatable `--param KEY=VALUE` adds string values and later values override earlier ones, including JSON-object entries. Reject malformed parameters before any network request. Do not assume these options exist on batch, extract, or unrelated CLI commands.
- Extract requests omit unsupported `max_length`; `--max-length` only clips local displayed content, while full `raw_content` remains available for postprocessing and evidence auditing.
- HTTP 200 with `result.isError=true` is a provider error.
- `anysearch-batch` accepts at most 5 queries.

Exa domain filters:

- `--include-domains` and `--exclude-domains` accept comma-separated or whitespace-separated domains.
- This normalization supports PowerShell wrappers.

## Provider Output Details

- Exa HTTP `400` or `422` maps to `error_type=parameter_error`.
- AnySearch preserves structured results without URLs as raw/structured evidence.
- Firecrawl doctor status currently reports whether its key is configured.
- You.com returns `web_results` and `news_results` as well as the bounded selected `results`; publication dates/media survive normalization, scoring and JEV evidence previews.
- Platform responses normalize item title, URL, description, author, publication date, metrics, pagination cursor, and credit fields where available. Comment result URLs remain the parent post URL. Transcript responses normalize merged full text plus a timestamped segment array; `transcript: null` or empty upstream text means the video has no captions and yields an empty result that falls through to the next provider without consuming another key from the same pool. YouTube/TikTok transcripts come from the platform caption track (YouTube auto-captions usually exist); Instagram transcripts are AI-generated by the upstream provider, so they also cover videos without embedded captions.
- Postprocessed content returns exact raw input, cleaned content, structure/retention checks, evidence-backed summaries, and source spans. A summary is compressed output; raw content remains the authoritative recovery path.

## Routing Heuristics

- Use `smart-search route "query" --format markdown` to explain capability routing.
- Prefer Context7 before Exa for docs/API questions.
- Use `exa-search --include-domains` when official domains are known.
- Use `exa-search --start-published-date` for date-constrained source discovery.
- Use `exa-similar` for adjacent sources from a known page.
- Use `search --source-mode multi` for multi-provider discovery and URL-level agreement.
- Fetch important URLs before claim-level conclusions.

## Maintenance Guardrails

- Keep OpenAI-compatible as the only `main_search` implementation.
- Keep fallback labels truthful; public-web supplementation cannot satisfy structured specialty-data requirements.
- Keep the free Reddit/Google/paid Reddit bridges limited to traditional `source-mode=multi` and research `web_discovery`; JEV may select these supported actions in its own loop. Preserve the traditional scenario-specific fallback orders.
- Preserve multi-key parsing, rotation metadata, cooldowns, quota detection, false-200 detection, and secret masking.
- Preserve platform-specific fallback, public-provider breakers, optional GitHub token handling, paid-provider key rotation, response normalization, cursor mapping, official authentication headers, and the no-X-REST boundary.
- Preserve traditional `research` parallel docs/web/known-URL/vertical/candidate stages and JEV's bounded selection loop. Both retain per-subquestion coverage and read-evidence-only research synthesis.
- Preserve disabled providers through research fetch fallback; an empty allowed list must not restore defaults. Carry task/subquestion origins through URL dedupe and already-fetched URL reuse. Capability coverage cannot substitute for content sufficiency or automatically close unknown gaps.
- Preserve `raw_content`, no-hard-truncation chunk coverage, exact quote validation, AI-to-extractive degradation, and field-level platform evidence backreferences.
- Keep public skill files and packaged assets byte-for-byte synchronized.

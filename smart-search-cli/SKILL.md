---
name: smart-search-cli
description: "Use the local smart-search CLI for current web/news research, URL and documentation retrieval, platform posts/comments/captions, demand reports, X/Reddit trends, account/discussion analysis, and source-linked summaries."
---

# Smart Search CLI

This is the AI usage guide for the `smart-search` CLI, not a separate search engine or MCP server. Terminal users can use the same commands without installing this skill. Load only the references needed for the task.

## Start Here

1. Use `smart-search` from PATH, normally with `--format json`; save long results with `--output PATH`.
2. When configuration is uncertain, run `smart-search doctor --format json`. It probes configured providers; do not run it before every query. Store user-supplied keys through `setup` or `config set`, not global shell settings by default.
3. If the Grok relay hangs despite a successful doctor check, run `smart-search diagnose openai-compatible --format markdown`. Preserve partial results before retrying; see [command-patterns.md](references/command-patterns.md).
4. Use CLI commands for this workflow. Native `web_search` is disabled unless the user explicitly chooses another route; do not silently fall back to another web-search route.

## Choose A Workflow

| Need | Command | What runs |
| --- | --- | --- |
| Broad or current search | `search QUERY` | Traditional mode: Grok answer plus intent-based sources. JEV: select useful retrieval operations, assess, optionally summarize. |
| Multiple discovery channels | `search QUERY --source-mode multi` | Traditional mode: Grok and configured source pool concurrently. JEV: selected channels concurrently, not every provider. |
| Page-backed answer | `search QUERY --read-pages 3` | Discover -> read selected pages -> clean -> optional summary -> source citations. Default page-reading limit is 0. |
| One URL | `fetch URL --postprocess clean` or `ai --focus TEXT` | TinyFish -> Tavily -> Firecrawl by default; JEV may choose another allowed extractor. Raw text is retained. |
| Dated news / official links | `you-search QUERY --type news`, `tinyfish-search QUERY`, `exa-search QUERY` | Explicit discovery; fetch relevant URLs before making page-backed claims. |
| Library / SDK / API docs | `context7-library`, then `context7-docs` | Resolve the correct library by subject; docs discovery fallback is Context7 -> Exa -> TinyFish -> You.com. |
| Site URL structure | `map URL` | Tavily only; does not recursively fetch page bodies. |
| Academic / financial / other vertical data | `anysearch-domains`, then `anysearch-search` | Experimental specialty retrieval; any public-web fallback is labeled as a capability downgrade. |
| Platform profiles / posts / comments | `platform-capabilities`, then the matching `platform-*` command | Platform-native providers and supported operations; see [provider-routing.md](references/provider-routing.md). |
| Video captions | `platform-transcript URL --platform youtube` | YouTube/TikTok/Instagram: CreatorCrawl -> ScrapeCreators; merged text and available timing, optional `--postprocess ai`. |
| One discussion / video and comments | `discussion-analysis URL --platform PLATFORM` | Post/comments, plus captions for supported video platforms -> local statistics -> evidence summary. `--no-transcript` disables captions. |
| Product-demand report | `demand QUERY` | Select platforms -> parallel discovery -> sample comments -> rank needs -> evidence summary. |
| Account / repository profile | `profile-analysis IDENTIFIER --platform PLATFORM` | Profile/posts -> representative comments -> local metrics/themes -> evidence summary. |
| X / Reddit trends | `trends QUERY --platform x`, `reddit`, or `all` | X uses Grok; Reddit uses public hot/rising/new/top. Only cross-platform comparison adds the shared summary stage. |
| End-to-end deep research | `research QUERY --synthesis auto` | Plan -> discovery -> read -> coverage/gaps -> evidence summary/artifacts. JEV can perform bounded follow-up searches. |
| Plan only | `deep QUERY` | Offline decomposition and executable steps; no provider calls. |
| Explain routing / tune embeddings | `route QUERY` / `route-calibrate` | Route diagnoses choices without searching; calibration is a separate manual embedding benchmark, not a workflow step. |

## Router Modes

`SMART_SEARCH_INTENT_ROUTER=auto` uses JEV when `TYPESAFE_API_KEY` exists, otherwise hybrid. Explicit `jev|hybrid|rules|off` settings win. A `route --router-mode ...` override does not configure later `search` calls.

- JEV uses TypeSafe judgments to choose allowed retrieval operations, assess evidence, and select auto summary behavior. It also handles automatic fetch/platform/library/category/post choices. Explicit provider/platform/cursor and `ai`/`extractive` choices remain authoritative.
- Actions describe their actual platform and result type. Execution guards reject incompatible platform/structured-market choices; incomplete evidence with an empty next selection permits one recovery action per remaining round (not with `fallback off`). Research/page-reading can recover the first read from existing discovery URLs. Inspect `jev.rounds` raw selections, rejections, execution flags and fallback reasons; these are not model-accuracy guarantees.
- Hybrid combines rules with optional embedding/classifier APIs. Rules/off do not require those APIs. Traditional research does not automatically re-search gaps; JEV has round/channel/deadline limits.
- `route --router-mode jev` is offline unless `--remote` is specified. `route-calibrate` evaluates embedding models/thresholds; it does not calibrate JEV or run automatically during search.
- Traditional `standard` requires at least one configured and enabled keyed retrieval provider (not all three categories). JEV requires a TypeSafe key plus at least one retrieval capability, not a mandatory Grok connection.

## Evidence And Summary Boundaries

- OpenAI-compatible is the only `main_search` family. X search/trends/analysis use its configured Grok relay; structured REST platform providers do not replace it. Key/model fallback is not multi-relay failover.
- The source pool includes Tavily, You.com, Firecrawl, TinyFish, Exa, free Reddit JSON, ScrapeCreators Google, and CreatorCrawl Reddit. Discovery snippets and matching URLs are candidates, not independent corroboration or fetched-page proof.
- In traditional search, no `--read-pages` means no additional page-summary pass. JEV can read or summarize when useful even without that option; check `answer_basis` and each evidence item's `read` flag. Do not present a discovery summary as a page-backed answer.
- All summaries use `SUMMARY_*`, inheriting the search connection only when unset. Model-only overrides share search URL/keys; an independent summary URL requires its own key. Inspect `model current` for actual inheritance.
- `--postprocess off|clean|ai` defaults to `off`. `clean` performs conservative local cleanup/audit; `ai` adds chunked, quote-backed summaries. Research/insight CLI commands default to `--synthesis auto`; `extractive` skips the summary model, not necessarily JEV judgments or Grok collection.
- Raw evidence survives cleaning, summary failures and partial chunk fallback. Quote matching and `SUMMARY_REVIEW_MODE=local|ai|off` do not prove factual truth or source authenticity. Keep `needs_review`, coverage gaps and model-generated X provenance visible.
- Captions are upstream text, not a new local audio-transcription feature. Use available unambiguous timestamp links; missing captions/timing are not permission to invent speech or time positions.
- Search and `fetch` share the configured deadline (`--timeout`, default 300 seconds). Main search rejects `NO_WEB_SEARCH`, 0-source, and preface-only model answers and falls back when allowed. Preserve `partial_success`, `phase_attempts`, `timed_out_phases`, `answer_check` and successful evidence before retrying. Detailed mode-specific JSON fields are in [cli-core.md](references/cli-core.md).

## Install And Maintain

`smart-search skills update --targets codex --format json` installs or updates this one skill from the CLI's bundled files. `smart-search skills status --targets codex --format json` checks it without writing. Choose other targets explicitly; these commands do not configure provider keys.

Authoring and packaging are separate from installation: maintain `../smart-search-cli` beside the project, then run `npm run sync:skill` in `smartsearch`. It updates the public and packaged skill copies, not global AI directories. See [regression-release.md](references/regression-release.md) for read-only drift checks.

## References

- [command-patterns.md](references/command-patterns.md): concrete commands, saved evidence, timeout retries.
- [provider-routing.md](references/provider-routing.md): channel chains, JEV/traditional differences, platform/summary boundaries.
- [cli-core.md](references/cli-core.md): complete command syntax, aliases, mode-specific output fields, exit codes.
- [setup-config.md](references/setup-config.md): keys, models, endpoints, skill installation, diagnostics and provider health.
- [deep-research-mode.md](references/deep-research-mode.md): offline plan versus live execution, gaps and evidence artifacts.
- [regression-release.md](references/regression-release.md): authoring sync, offline/packaged checks and release procedures.
- [cli-contract.md](references/cli-contract.md): compatibility index for older references.

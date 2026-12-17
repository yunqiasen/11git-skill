# Regression And Release

## JEV / TinyFish Port Checks

Run `tests/test_jev_port.py`, `tests/test_jev_workflow_decisions.py`, `tests/test_tinyfish_port.py`, and Node JEV tests for HTTP/end-to-end contracts. Cover auto routing, TinyFish-first defaults, semantic choices/explicit overrides, bounded judgments, probabilities/multi-key/false-200, parallel search, follow-up queries, read-before-cite, raw preservation, separate summaries and remote-route opt-in.
Mock smoke includes the shared TinyFish-first fetch chain and JEV bounded/allowlisted preview/config checks; regression tests also cover concurrent decision allowances, cancellation, unavailable summaries and one-pass X collection. Live keys/latency are not implied by mock success. Keep all nine public/assets skill files byte-identical before packing.

## Skill Source Sync

There is one skill with nine delivery files: `SKILL.md`, seven references, and `agents/openai.yaml`. Maintain the sibling authoring directory `../smart-search-cli`, then sync it into both project copies. Do not edit only packaged assets or an installed AI-tool copy.

```bash
npm run sync:skill
npm run sync:skill -- --check
npm run sync:skill -- --source /path/to/smart-search-cli --check
npm run check:skill-parity
```

- Run these from the `smartsearch` project. `sync:skill` copies `SKILL.md` plus `references`, `agents`, `scripts`, and `assets` if present; it skips hidden files/caches such as `.gitignore`, `.DS_Store`, and `.ace-tool`.
- `--check` compares the authoring source against both delivery copies without creating, rewriting, or deleting files; drift exits nonzero. It does not silently synchronize during a check.
- Sync refuses missing/empty sources, symbolic links in managed paths, overlapping paths, conflicting file/directory types, and unexpected destination files. It validates both targets before writing, never deletes extras, replaces changed files atomically, and preserves script permissions.
- The authoring directory is not bundled with npm. A standalone clone/install can still run `check:skill-parity`; source sync requires the sibling directory or explicit `--source`. Do not make package installation depend on that external directory.
- This is a developer sync command, not AI installation. Use `smart-search skills update --targets codex --format json` explicitly to install/update the bundled skill. Neither source sync nor parity calls providers or changes API keys.

## Table of Contents

- Regression
- Skill source sync
- Smoke matrix
- Packaged install checks
- Release lanes
- Release closeout lessons

## Regression

Run `smart-search regression` before considering CLI or skill changes complete.

- In a source checkout, it runs offline pytest coverage for CLI, service, smoke, provider, and skill contract behavior.
- In npm / mise packaged installs, repository test files are not bundled; since v0.1.8 it falls back to built-in mock smoke regression so users can still verify installed CLI health.
- For release validation, use a source checkout for full pytest-backed regression and use packaged-install regression only as an install-health check.
- Provider architecture changes must be verified as distributable CLI behavior, not as behavior that only works because one developer machine has a specific wrapper, shell profile, or local config file.
- After provider-routing changes, run source-checkout regression plus `smart-search smoke --mock --format json`. If live keys were used, run a targeted secret scan for exact key substrings before committing.

## Smoke Matrix

- Deep Research smoke coverage is mock-full plus live-limited.
- Mock-full coverage should cover trigger phrases, normal search requests that should not trigger Deep Research, required `research_plan` fields, allowed tool whitelist, `fetch_before_claim`, evidence paths, capability boundaries, `intent_signals`, `capability_plan`, `gap_check`, simple current prompts such as `深度搜索一下最近的比特币行情`, docs/API prompts, claim-verification prompts, user-provided URL fetch-first flows, missing-provider failure guidance, research provider advantage routing, same-capability research fallback, and the rule that fixed topic recipe ids are not required schema.
- Live coverage should run `doctor`, main `search`, one quick `research`, web-fetch fallback, multi-source discovery, public Reddit/GitHub probes, X trends through Grok, and You.com search and TinyFish search/fetch when configured. It should also probe configured CreatorCrawl/ScrapeCreators keys when credits permit.
- If a smoke issue is found, fix the affected docs/code/tests and rerun the affected smoke until it passes or is proven to be an external provider blocker.
- Mock coverage for specialty platforms must include free Reddit first, optional-token GitHub, public-provider breaker behavior, paid fallback, no Twitter/X REST route, key rotation/redaction, normalized output, and provider-specific pagination.
- Mock coverage for insight routes must include category-to-platform demand routing, source-linked request/pain ranking, profile themes/engagement, discussion sentiment/controversy, and X trend parsing through the Grok relay boundary.
- Mock coverage for content postprocessing must include exact raw preservation, conservative duplicate cleanup, precise evidence spans, AI-to-extractive degradation, and field-level platform-comment backreferences.
- Summary regressions must cover inherited/model-only/independent connections, no credential forwarding to a new endpoint, summary-only fallbacks, endpoint/key cooldown sharing, invalid parameters, setup/doctor parity, bounded concurrency, whole-run deadline, partial chunk preservation, and merge omissions.
- Page-reading regressions distinguish traditional default-off behavior from JEV's optional reads/discovery summaries; cover 0-10 validation, original retrieval URLs, malformed-URL skipping, known-URL dedupe, main-search/source-first recovery, partial/all fetch failure, mode-specific output fields, and shared deadlines. Video regressions cover parallel detail/comment/caption retrieval, provider fallback, missing captions, role separation, and honest timing/ambiguity.
- Review regressions cover local no-extra-call checks, AI corrections/omissions, every verdict and quote, invalid JSON/IDs, incomplete review, final-merge review, shared concurrency/deadline, and off mode. Markdown/content must expose citation links and review status without duplicate summary text. `tests/test_node_evidence_features.py` runs real Node -> Python -> local HTTP flows without paid-provider calls.
- Evidence regressions must reject unsupported free prose, preserve distinct points sharing one quote, distinguish X model output from original text, retain all X URLs, and avoid no-ID platform record collisions.
- Multi-source HTTP tests must prove Grok/source overlap and no duplicate source-first calls. Research tests must preserve disabled-provider exclusions and task provenance, including already-fetched URL reuse, and must not close gaps from capabilities or two URLs alone.
- Run the full isolated pytest suite, Node wrapper checks, `smoke --mock`, `npm run check:skill-parity`, `npm pack --dry-run`, and `npm run smoke:tarball` before release. Do not substitute mock results for real-provider checks. Keep public skills and packaged copies byte-for-byte identical.
- Reliability regressions must cover a single search deadline with preserved completed work, no 30-second model slices, subject-based Context7 selection, all-key exhaustion before scoped health blocking, hard versus soft cooldown recovery, invalid/corrupt config protection, atomic batch writes, environment-value non-persistence, and AnySearch schema/parameter/extract-wire contracts.

## Packaged Install Checks

```powershell
npm run check:skill-parity
npm run smoke:tarball
```

- Parity compares `skills/smart-search-cli` with `src/smart_search/assets/skills/smart-search-cli` byte for byte, including references. When the authoring directory is available, first run `npm run sync:skill -- --check` to detect source-to-project drift too.
- Tarball smoke uses the package name dynamically from `package.json`, packs a real `.tgz`, and installs it into isolated prefix/cache/config directories under `tests/`; it checks the installed CLI version and mock behavior rather than only a source checkout. Dependency downloads may require network access; real-provider API calls are not part of this check.
- Keep temporary validation environments under `tests/`. Do not use global `npm link`, replace an installed CLI, require desktop assets, or publish as part of this validation.
- Report commands and results from the actual run; the historical 442 pytest / 42 mock baseline is not proof of this revision passing. Record untested live channels separately.

## Release Lanes

The reliability port uses upstream `v0.1.19` / `83b8b409e0a7a015ddd622db5e5bcc03d19df84e` on `feat/upstream-reliability-20260920`; local package version stays `0.2.1`. Both `origin` and `upstream` still target `konbakuyomu/smartsearch`, not a verified owned remote. The retained release procedures below require a verified owned destination and explicit authorization; this port does not commit, push, tag, or publish. Rollback must restore only this port's changes from the pre-port working-tree backup, preserving earlier uncommitted work rather than resetting to HEAD.

Preserve local summary configuration, multi-key rotation, real multi-source/research concurrency, and citation auditing. Responses transport, Sciverse and desktop features are not part of this fork. JEV now supports bounded gap-driven searches/reads; traditional hybrid/rules/off research still has no automatic gap loop.

- Stable releases are pushed as `vX.Y.Z` Git tags and publish npm `X.Y.Z` with dist-tag `latest`.
- Test releases are pushed from `main` and publish `<package.json version>-beta.N` with dist-tag `next`. The beta counter resets per base version, so `0.1.9-beta.1` and `0.1.10-beta.1` are separate sequences.
- Stable bump commits must use `chore(release): bump version to X.Y.Z`; the branch push is skipped by the npm workflow so the matching `vX.Y.Z` tag is the only publisher for npm `latest`.
- Stable GitHub release notes should be stored as `.github/releases/vX.Y.Z.md` before tagging. The publish workflow appends npm package, dist-tag, and workflow-run metadata to that body automatically.
- Historical test builds can be backfilled through GitHub Actions `workflow_dispatch` by supplying an explicit `target_ref`, exact `version`, and a non-`latest` npm tag such as `backfill`.
- npm versions are immutable. Old `*-dev.*` packages cannot be renamed in place; publish replacement `*-beta.N` packages and optionally deprecate the old names when npm owner credentials are available.

## Release Closeout Lessons

- Always read back npm before and after publishing with `npm view @yunqi001/smart-search versions --json` and `npm view @yunqi001/smart-search dist-tags --json`. A test release must leave `latest` on the stable version and move only `next` or the explicitly supplied non-`latest` tag.
- Backfill jobs can publish npm successfully even if GitHub release creation fails because the workflow token cannot access the release API. In that case, leave npm intact and create the missing GitHub prerelease with authenticated local `gh release create ... --prerelease --latest=false`.
- If concurrent backfill jobs hit npm `E409`, re-dispatch only the affected versions serially after checking whether the version already appeared in the registry.
- Finish with a diff-style gap check: expected beta version list minus npm versions equals empty, and expected `vX.Y.Z-beta.N` list minus GitHub prereleases equals empty.
- Local verification after a test release must use an exact install target, such as `mise use -g "npm:@yunqi001/smart-search@0.1.10-beta.3" -y --pin`, followed by `mise reshim`, `where.exe smart-search`, `smart-search --version`, packaged `smart-search regression`, and `smart-search smoke --mock --format json`.
- Also pipe a non-ASCII JSON command such as `smart-search deep "深度搜索一下最近的比特币行情" --format json | ConvertFrom-Json` to verify the Windows npm/mise wrapper is emitting UTF-8 JSON, not locale-encoded bytes.

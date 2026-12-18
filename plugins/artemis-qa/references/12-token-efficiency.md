# Token efficiency: mechanism registry

rules-version: 1

Token efficiency is a permanent Core requirement, not an optional optimization. It never outranks
QA accuracy, evidence traceability or coverage.

## Registry rules

- Every mechanism has a stable ID: `T` = carried over from the previous QA skill, `N` = new. IDs are
  never reused.
- No mechanism is removed or weakened without written justification and the user's explicit
  approval. Every change is recorded in the changelog.
- **Active** = in force now (a rule in `SKILL.md` or an available reference or script).
  **Planned (Mx)** = it arrives in that migration phase. Until then, runs keep using the project's
  existing QA skill, where the carried-over mechanisms already apply.

## Carried-over mechanisms (T1–T20)

| ID | Mechanism | Purpose and expected effect | Decision | Home in this skill | Status |
|---|---|---|---|---|---|
| T1 | Read the requirement sources once; afterwards refer to IDs | no re-reading of large documents | Preserve | `SKILL.md` token rules; `06-requirements.md` | Active (M10) |
| T2 | Requirements cache keyed by source hashes; skip analysis when nothing changed | no repeated analysis | **Improve**: the previous cache was documented but never written. Replaced by a manifest with section- or ID-level hashes, rule, analyzer and template versions, and `changes.py` | `index/manifest.json`, `scripts/changes.py` | Active (M10b) |
| T3 | Scenario scope and mutation list approved once per run | no repeated listing and approval | Preserve | Gate 4 in `SKILL.md`; `09-execution.md` | Active (M13) |
| T4 | Raw logcat is never read; the capture goes straight to the parser and is not kept | no raw log dumps in context | Preserve | capture adapter | Active (M4) |
| T5 | Clear logcat before each scenario, so a capture covers only that scenario | small, scenario-scoped captures | Preserve | `scripts/collect_api_log.py` | Active (M4) |
| T6 | The parser prints one summary line per API call | small tool output | Preserve | `scripts/capture/pretty_dio.py`, `scripts/capture/rn_http.py` | Active (M4) |
| T7 | Open only the API call that matters, not the whole capture file | avoids reading large `api.json` files | **Improve**: `api_query.py` returns one call or a filtered set | `scripts/api_query.py` | Active (M13) |
| T8 | Keep only the headers that matter in captured evidence | smaller evidence files | Preserve; the header list moves to the profile | profile `capture.keep_headers`; capture adapter | Active (profile key M2; adapter M4) |
| T9 | A short `evidence_excerpt` instead of the full body | small results file | Preserve | results schema (unchanged); `statuses.md` section 6 | Active |
| T10 | Save each scenario as soon as it is decided; resume from disk | no repeated work after a break | **Improve**: `append_result.py` appends with validation, without reading the whole results file | `scripts/append_result.py` | Active (M13) |
| T11 | Suggest `/clear` after about 8 scenarios and resume from the results file | bounded context | Preserve | `SKILL.md` token rules | Active |
| T12 | Hierarchy + screenshot per step to act; short notes; no dumps | minimal per-step context | **Improve** (N9): the hierarchy is the compact one; loading re-checks skip the screenshot | `SKILL.md` token rules; `09-execution.md`; `02-artemis-tools.md` section 4 | Active (M13) |
| T13 | Reports are built and validated by scripts only | no hand-written reports | Preserve | hard rule 10 in `SKILL.md`; report scripts | Active (M5) |
| T14 | Validators print a short verdict and an exit code; details go to a file | small tool output | Preserve | report scripts | Active (M5) |
| T15 | `--map` shows evidence ownership without writing anything | cheap inspection | Preserve | final report script | Active (M5) |
| T16 | The per-suite report folder can be regenerated from results + evidence | no hand patching | Preserve | `10-reporting.md` | Active (M13) |
| T17 | Screenshots as files through `mobile_get_device_state`; base64 `take_screenshot` only to save evidence | keeps base64 images out of context | **Include**: previously only in machine-level rules, which another machine would not have | `SKILL.md` token rules; `02-artemis-tools.md` | Active (M6) |
| T18 | One `mobile_diagnose` per tool error; at most 2 retries per step | no diagnosis loops | Preserve | `SKILL.md` token rules; `09-execution.md` | Active (M13) |
| T19 | Read only the sources of the requested scope | less loading | **Improve**: load sections from the source index instead of whole documents | `SKILL.md` token rules; `scripts/index_sources.py` | Active (M7) |
| T20 | Run creation prints the run folder; the run records its environment | no re-discovery on every command | Preserve | `scripts/init_run.py` | Active (M4) |

## New mechanisms (N1–N8)

| ID | Mechanism | Purpose | Home | Status |
|---|---|---|---|---|
| N1 | Compact project discovery inventory | no repeated repository exploration | `index/discovery.json`, `scripts/discover_project.py` | Active (M7) |
| N2 | Source section index: headings with line ranges, IDs, hashes and cross-references | load one section, plus the sections it cites, instead of a whole document | `scripts/index_sources.py` | Active (M7) |
| N3 | Documentation drafting feature by feature, with only that feature's index slices | no whole-project dumps | `05-doc-drafting.md` | Active (M9) |
| N4 | Requirements ↔ test-case traceability index | coverage without re-reading the catalog | `scripts/trace_index.py` | Active (M12) |
| N5 | Change detection: re-analyze only the affected artifacts | no stale cache and no full re-analysis | `index/manifest.json`, `scripts/changes.py` | Active (M10b) |
| N6 | Catalog split into one file per feature; incremental generation | unchanged test cases are not regenerated | `07-test-case-generation.md` | Active (M11) |
| N7 | Focused questions: each shows only the items it unblocks, ordered by how many test cases it unblocks | no repeated full-project presentations | `04-readiness-gate.md` | Active (M8) |
| N8 | Static guards: `SKILL.md` ≤ 250 lines; no reference loads every source at once; no project-specific content in the Core | keeps the always-loaded part small | review checks at each phase; `tests/test_core_guards.py` | Active (review checks; automated test since M2) |
| N9 | Compact act-side hierarchy: `get_ui_hierarchy(compact=true)` per step, the full JSON only when a compact line is not enough; loading re-checks without a screenshot | the per-step hierarchy drops from every node with every attribute to one line per useful element. Output-size proxy on a synthetic 58-element screen: about 32,700 → 2,200 characters | `02-artemis-tools.md` sections 2 and 4; ARTEMIS custom-1.1.0 (ARTEMIS-CUSTOM-0004) | Active |

## Trade-offs and mitigations

| Risk | Mitigation |
|---|---|
| Loading one section can miss context elsewhere | The source index records cross-references; a cited section is loaded together with the one that cites it. |
| One-line summaries can hide details | No PASS or FAIL until the actual call or screen has been inspected. |
| A cache can go stale | The manifest records rule, analyzer and template versions; a logic change without a version bump fails a test; a full rebuild is always available. |

## Measuring token use

**Primary: actual usage metadata.** Source: the session transcripts (`message.usage` on assistant
messages), reported as *transcript-visible usage*.

- Deduplicate by `message.id`: one message can appear on several transcript lines, each with the
  same usage.
- Per request:
  - Uncached input = `input_tokens`
  - Cache read input = `cache_read_input_tokens`
  - Cache creation input = `cache_creation_input_tokens`
  - Output = `output_tokens`
  - Total processed input = uncached + cache read + cache creation
  - Total = total processed input + output
- Never add `cache_creation.*`, `output_tokens_details.thinking_tokens` or `iterations` on top of
  the top-level values: they are parts of them, or equal to them. If a request has more than one
  iteration, record each one separately and flag it; do not add them up.
- Report the main session and the subagents (separate transcript files) separately.
- Input is cumulative: a stage total means "tokens processed by the requests made during that
  stage", not "tokens caused by that stage". Never attribute tokens to a single tool.
- Tokens are not cost. Compare old and new only on the same task with the same model.

**Secondary: output-size proxy.** Bytes of tool results or transcript size, always labelled
*output-size proxy* and never called tokens.

No invented percentages. Measure with `scripts/usage_report.py <main.jsonl> [--since ISO --until ISO]
[--out FILE]`: it applies the rules above (dedupe by `message.id`, main session and subagents apart,
multi-iteration requests flagged, the byte proxy labelled) and computes no grand total.

## Changelog

| rules-version | Date | Change | Kind |
|---|---|---|---|
| 1 | 2026-12-10 | Initial registry (M1): T1–T20 carried over, none removed; N1–N8 added. | semantic |
| 1 | 2026-12-10 | Status only (M2): T8 profile key active; N8 automated guard test added. No rule changed. | editorial |
| 1 | 2026-12-10 | Status only (M16): every T and N mechanism is Active in its listed home; `usage_report.py` added for measurement. No rule changed. | editorial |
| 1 | 2026-12-18 | N9 added and T12 improved, approved by the user: compact hierarchy per step, loading re-checks without a screenshot. Execution only: no analysis artifact depends on it, so `rules-version` stays 1 and no project is re-analysed. | execution |

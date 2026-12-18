# Status vocabularies

rules-version: 1

The values in sections 1, 3, 4 and 5 must stay identical to what the report validator accepts. A
change here is a semantic change: bump `rules-version` and change the validator in the same step.

## 1. Test-case result statuses

| Status | Meaning |
|---|---|
| PASS | Matches the quoted expected result; screen and API both checked. |
| FAIL | Contradicts the approved requirement, with screen + API / code evidence. |
| BLOCKED | Could not reach or finish the step (prior failure, environment, requirement ambiguous or not ready). A missing data state is NOT TESTED. |
| NEEDS MORE EVIDENCE | Something looks wrong, but the evidence cannot prove who or what. Say what is missing. |
| NOT TESTED | The state the test case needs did not exist during the run (condition not produced). Say which state was missing. |
| NOT APPLICABLE | The step is not part of the flow the app / backend actually presented **and** the requirement marks it conditional. If the requirement says the step is mandatory and it is missing, that is FAIL or NEEDS MORE EVIDENCE, not NOT APPLICABLE. |
| NOT RUN | In scope and possible, but not executed (e.g. waiting for approval). |

- A tool reporting "Success" is not proof; verify the resulting screen.
- PASS and FAIL need the test case to have been driven on the device (`device_executed: true`). An
  API or code check alone is not a device result.
- Missing documentation never becomes PASS or an assumed expected result.
- A test case that Gate 1 holds back is not executed; if it is recorded, it is BLOCKED with the
  readiness reason.

## 2. Completion metrics

- **In scope** = total − NOT APPLICABLE.
- **Execution coverage** = (PASS + FAIL) ÷ in scope.
- **Pass rate** = PASS ÷ (PASS + FAIL).
- BLOCKED, NOT TESTED, NOT RUN and NEEDS MORE EVIDENCE count as not verified and are always shown
  separately.
- When reclassifying an earlier result, keep `original_status` and add a `revision_log` entry with
  the reason and the source.

## 3. Pre-run check statuses

PASS, FAIL, PARTIAL, NOT CAPTURED. A field that could not be read is `Not captured`, never guessed.

## 4. Owners

| Owner | Use when |
|---|---|
| Backend | a correct request gets a wrong response: server error, a failure where the requirement says the action succeeds, wrong or missing data, an untranslated value, a bad image URL, a timeout |
| Flutter or React Native (the app, named after `project.framework`) | the expected request is never sent or is wrong, or a correct response is shown wrongly (old, wrong or missing data, no or wrong error message, an app exception, a fallback image in place of a valid URL) |
| Shared | the API contract and the client usage disagree and both sides are partly right; state each side's part |
| Product | the requirement is missing, incomplete, or two sources conflict |
| Environment | device offline, app not installed, account invalid, ADB connection lost, test data missing |
| Unknown | not decided yet |

Never Unknown on a FAIL: use NEEDS MORE EVIDENCE instead. The triage procedure is in
`triage.md`.

## 5. Severity

Critical, Major, Minor, Low (in that sort order). The meaning of each value is in `triage.md`.
Observations default to `Info` and are never a FAIL.

## 6. Every FAIL record must have

| Field | Content |
|---|---|
| `steps` | Steps to reproduce, from the entry screen. |
| `expected` / `actual` | Expected quoted from the approved requirement; actual as seen on screen. |
| `evidence` | At least one screenshot of the failing state, saved at the moment of failure. |
| `api` and/or `code_evidence` | API line + `evidence_excerpt` for data or server problems; `code_evidence` `[{file, note, snippet}]` for app-side problems (file:line + what it does). |
| `owner` + `severity` | From section 4 and section 5; never Unknown on a FAIL. |
| `refs` | Requirement and/or decision IDs, using the project's ID patterns. |

## 7. Other vocabularies (defined elsewhere; never redefine them here)

| Vocabulary | Defined in |
|---|---|
| Readiness per requirement × document type | `04-readiness-gate.md` (available) |
| Test-case readiness (READY / BLOCKED + reason) | `04-readiness-gate.md` (available) |
| Draft statement classes | `05-doc-drafting.md` (available) |
| Test-case review classes | `08-test-case-review.md` (available) |
| Performance classes | `11-performance.md` (available) |

The same word can mean different things in two vocabularies. Always say which one is meant:

- **NOT APPLICABLE** as a test result (a conditional step that the app did not present) is not
  NOT APPLICABLE as a readiness state (a requirement does not depend on that document type).
- **BLOCKED** as a test result is not BLOCKED as a test-case readiness state, though the second one
  produces the first one when the test case is recorded.

## Changelog

| rules-version | Date | Change | Kind |
|---|---|---|---|
| 1 | 2026-12-10 | Initial version (M1). | semantic |
| 1 | 2026-12-10 | Pointers only (M3): `triage.md` is now available. No rule changed. | editorial |
| 1 | 2026-12-10 | Pointers only (M16): readiness, drafting, review and performance references are available. No rule changed. | editorial |

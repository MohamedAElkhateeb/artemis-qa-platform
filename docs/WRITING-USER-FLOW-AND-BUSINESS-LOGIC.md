# Writing the User Flow and Business Logic documents (for Flutter QA)

Arabic version: [WRITING-USER-FLOW-AND-BUSINESS-LOGIC.ar.md](WRITING-USER-FLOW-AND-BUSINESS-LOGIC.ar.md).

The `artemis-flutter-qa` plugin tests your app **against your own requirement documents**. Two of them
matter most: the **User Flow** and the **Business Logic**. This guide explains what they are, why the
tool needs them, how to write them so the tool can use them, and what to do if you have none yet.
Details and every command: sections C.4–C.7 of
[`artemis-flutter-qa/COLLEAGUE-QUICKSTART.md`](artemis-flutter-qa/COLLEAGUE-QUICKSTART.md).

## 1. What they are

| Document (`kind` in the profile) | Decides | Never decides |
|---|---|---|
| **Business Logic** (`business_logic`) | rules, validations, calculations, permissions, states, outcomes, messages | screen sequence (unless the User Flow is silent) |
| **User Flow** (`user_flow`) | screen sequence, navigation, interactions, entry and exit, Back | rules and calculations |
| Product decisions (`decisions`, optional) | updates or overrides earlier requirements, only within what the decision states | anything it does not mention |
| API documentation (`api`, optional) | the backend contract: endpoints, fields, status codes, error shape | expected UI behaviour |
| Code and what the app does today | the current implementation only | **never an expected result** |

In short: the **User Flow** says *where the user goes and how*; the **Business Logic** says *what
must be true* when they get there.

## 2. Why the tool needs them

- Claude takes every **expected result** of a test only from a statement in these documents that a
  person has **approved**. What the code or the app currently does is never used as "expected" —
  otherwise a bug would be tested as correct.
- A test case is linked to its rules by the **statement IDs** it cites (for example `ORD-01`). A test
  case that cites no ID is **BLOCKED**: there is nothing to compare the screen with.
- Before a run, the readiness gate decides per statement: READY (approved, unchanged, no placeholder,
  no open conflict) or not. Only test cases whose statements — and the decisions that cite them
  (section 5) — are all READY run.

## 3. Format rules (the tool checks these)

1. **Markdown files** (`.md`), anywhere in your project, for example `docs/business-logic.md` and
   `docs/user-flow.md`. The text can be English or Arabic; the files are read as UTF-8. Markdown is
   the only supported format: project discovery lists `.md` files only, and the statement blocks come
   from Markdown headings, tables and lists. Word (`.docx`), PDF or pages in a wiki are not read;
   their content has to be in Markdown files in the project first.
2. **Every statement has a stable ID** with a prefix, written in Latin letters and digits, for example
   `ORD-01` for Business Logic about orders and `UF-01` for User Flow. IDs are never renumbered or reused.
3. **Write the ID first on its line — that is where it is defined.** Only Markdown markup may come
   before it: spaces, a list marker (`-`, `*`, `+`, `1.`), a heading's `#`, a table's `|`, a quote's
   `>`, or bold / code markup (`**`, `` ` ``). Definitions: `- **ORD-01** …`, `## UF-01 Open orders`,
   `| ORD-01 | … |`. Not a definition: `- Rule ORD-01: …` (or in Arabic `- القاعدة ORD-01 …`) — an ID
   anywhere else in a line is only a *citation*. A cited ID that no registered document defines is
   MISSING, even though the index still counts it among the document's IDs.
4. **One statement = one block**: a heading with its section, a table row, or a list item. Keep one
   rule per block; the whole block is what gets approved.
5. **Define each ID once.** The same ID defined in two different files is CONFLICTING. Defined twice
   in the **same** file, it is not reported: only the first definition is used and the second is
   ignored.
6. **No placeholders in a statement you want tested.** `TBD`, `TBC`, `TODO`, `to be decided`,
   `to be confirmed`, `to be defined` (in any letter case) make it PARTIAL — even when it is approved.
   Only these words and the project's own `partial_markers` (in `readiness.toml`, next to
   `project.toml`) are detected; a placeholder in Arabic or another wording is detected only after it
   is added to `partial_markers`.
7. **Changing a statement needs a new approval.** Each block has a hash; when the text changes the
   approval becomes outdated. After any edit of a document, the index must be rebuilt
   (`index_sources.py`, section 9); until then the readiness check stops with "changed after the
   index was built".

## 4. Examples

From the plugin's synthetic example project (`plugins/artemis-flutter-qa/tests/fixtures/app_b/docs/`,
a made-up shop app). Both are **excerpts**: the full files also have a status line, `ORD-05` under
`## Payment`, and `UF-03`.

**Business Logic** (`docs/business-logic.md`, excerpt):

```markdown
# ShopLite - Business Logic

## Orders list

- **ORD-01** The Orders screen lists the customer's orders, newest first, 20 per page.
- **ORD-02** Each order shows its number, date, total including VAT, and status.

## Cancellation

- **ORD-03** An order in status New can be cancelled from the order details screen. The app asks for confirmation first.
- **ORD-04** A cancellation fee applies after 24 hours. The fee amount is TBD.
```

`ORD-04` contains `TBD`, so it stays PARTIAL and cannot give an expected result until the amount is
written (the plugin's own tests check exactly this).

**User Flow** (`docs/user-flow.md`, excerpt):

```markdown
# ShopLite - User Flow

## UF-01 Open orders

Home -> tap "Orders" in the bottom bar -> Orders list.

## UF-02 Order details

Orders list -> tap an order -> Order details. Back returns to the list at the same position.
```

Here each heading with its text is one statement.

## 5. What to write

Write per feature (Orders, Payments, Profile, …), short and testable.

**User Flow** — for each journey:
- where it starts (screen, tab, button);
- the steps, screen by screen (`Screen A -> tap "X" -> Screen B`);
- what Back does, and where the journey ends;
- where an action is available and where it is not.

**Business Logic** — for each feature:
- rules and conditions (who can do what, in which state);
- validations and the exact messages shown;
- calculations and amounts (totals, VAT, fees, limits);
- states and their transitions (New → Cancelled …);
- what comes from the backend instead of being fixed in the app.

**Product decisions** (optional, `docs/decisions.md`, IDs like `DEC-01`): a later decision that
changes a Business Logic or User Flow statement, citing the ID it changes. A decision that cites an
ID is linked to it: every test case that cites that ID also needs the decision to be READY, otherwise
it stays BLOCKED. In the example project `DEC-01` cites `ORD-02`, so a test of `ORD-02` also needs
`DEC-01` approved.

## 6. Register them in the project profile

The project profile is `.qa/project.toml` (or `.qa/<app>/project.toml` when one repo has several
apps), made at onboarding from the plugin's template (QUICKSTART C.3). The documents go under
`[sources]`:

```toml
[sources]
docs = [
  { id = "bl", kind = "business_logic", path = "docs/business-logic.md", id_patterns = ['\bORD-\d{2}\b'], status_hint = "unknown" },
  { id = "uf", kind = "user_flow", path = "docs/user-flow.md", id_patterns = ['\bUF-\d{2}\b'], status_hint = "unknown" },
  { id = "decisions", kind = "decisions", path = "docs/decisions.md", id_patterns = ['\bDEC-\d{2}\b'], status_hint = "unknown" },
]
```

- `id_patterns`: a regular expression for your IDs, with `\b` on both sides, in **single quotes**
  (`'...'`) so the backslashes stay literal. Several prefixes → several patterns.
- `status_hint`: `unknown`, or `observed` if the document was written from the code or by using the
  app (then it can guide test steps but never give an expected result). There is no `approved` hint.
- `path` may be a glob, for example `docs/features/*.md`.
- A document without `id_patterns` is indexed with 0 IDs, so none of its statements is indexed or
  can be approved. The commented User Flow example in the plugin's `templates/project.toml` has no
  `id_patterns`; take the patterns from the snippet above.

## 7. Approval

- A person who is allowed to approve requirements (for example the product owner) approves **each
  statement by its ID**, for example "ORD-01 approved".
- Claude records one row per ID in `.qa/approvals.md` (next to `project.toml`), with the
  statement's hash. A general
  "everything is approved", a range or a list in one row is not accepted.
- A line like "Status: approved" inside your document is **not** an approval for the tool.
- If a statement is edited later, its approval is outdated and must be given again.

## 8. You have no documents yet

Claude can draft the statements of **one feature at a time** from the code, the app and the API
calls, for a person to approve. Each draft row is marked with where it came from (for example
OBSERVED from code, or a question for Product), and nothing is a requirement until it is approved
by ID. Claude never edits your original documents. Ask for it during onboarding, naming the
feature.

## 9. Check before the first run

Claude runs these and shows you the result:

```
index_sources.py --out <package>/index/sources.json
readiness_check.py check
```

On the example project, before any approval, the output is below. The counts are for the full
fixture files, not the excerpts in section 4 (for example `5 IDs` = `ORD-01` to `ORD-05`; the catalog
line is the example's test cases).

```
doc bl: 1 file(s), 4 sections, 5 IDs
doc uf: 1 file(s), 4 sections, 3 IDs
doc decisions: 1 file(s), 1 sections, 2 IDs
catalog existing: 1 file(s), 1 sections, 3 IDs
```

```
test cases 3: READY 0, BLOCKED 3; requirements READY 0, PARTIAL 0, MISSING 0, CONFLICTING 0, OUTDATED/UNKNOWN APPROVAL 4; NOT APPLICABLE 0
Q (needed by 1, alone unblocks 1): Approve ORD-01 (bl, docs/business-logic.md:7, hash bc36c7d26245) as a requirement? (no approval record)
```

- **0 IDs** for a document → it has no `id_patterns`, its `id_patterns` do not match your IDs, or it
  has no IDs.
- **MISSING** with "cited but defined in no registered source" → the ID is not first on its line
  anywhere (section 3, rule 3), or the file that defines it is not matched by the source's `path`.
- **BLOCKED** with "Approve … as a requirement?" → that statement still needs approval by ID.
- After approvals, re-run; READY test cases can be run. After a document edit, rebuild the index
  first.

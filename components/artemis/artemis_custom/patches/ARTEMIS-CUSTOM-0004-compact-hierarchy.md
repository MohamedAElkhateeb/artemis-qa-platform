# ARTEMIS-CUSTOM-0004 — Compact output for `get_ui_hierarchy`

| Field | Value |
|---|---|
| Patch id | ARTEMIS-CUSTOM-0004 |
| Upstream base | `351ca8422f7b5b54e80a9c1ce03a222e02415b6b` |
| Status | Included in `custom-1.1.0` |
| Upstream candidate | Yes — opt-in, default output unchanged |

## Problem

`artemis-adb get_ui_hierarchy` returns every node of the UIAutomator dump as JSON, with every
attribute: about twenty fields per node, including layout containers that carry no text and no
state. An AI client that reads it to find tap targets pays for all of it on every step.

On a synthetic order-list screen of 58 nodes the JSON is about 32,700 characters. The same
screen as one line per useful element is about 2,200 characters (about 93 % smaller), with the
same pixel bounds and every state a tester checks.

`mobile_get_device_state(hierarchy)` is already compact, but it is not a replacement: it uses
normalised 0–1000 coordinates and omits `clickable`, `enabled`, `checked`, `password` and
elements without text, such as an icon button.

## Change

`get_ui_hierarchy` takes an optional `compact: bool = False`.

- `compact=False` (the default, and what every existing client sends): output is unchanged,
  byte for byte.
- `compact=True`: `artemis/mcp/compact_hierarchy.py` formats the same element list:
  - a header with the element counts, the screen size (largest right and bottom edge of all
    elements) and the packages on screen (the app, the keyboard, the system UI);
  - one line per element that has text, content-desc, hint, resource-id or a flag:
    `<index> <Class> "<text>" desc="…" hint="…" [l,t][r,b] id=<id> <flags>`.
  - `index` is the position in the full list. Bounds are the device pixels of the full list.
  - Flags are written only when unusual: `clickable`, `long-clickable`, `checkable`,
    `checked`, `scrollable`, `password`, `focused`, `selected`, `disabled`, `hidden`.
  - Text is JSON-quoted. Text over 300 characters is cut and marked, and the full list has it.
  - Widgets whose presence matters by itself are always kept, even with no text or flag:
    `ProgressBar` (the screen is loading), `EditText`, `Switch`, `CheckBox`, `RadioButton`,
    `ToggleButton`, `SeekBar`, `RatingBar`, `WebView`.
  - Only elements with none of these are dropped: empty layout containers.

The tool schema gains the `compact` property. The pinned fixture
`tests/fixtures/action_surfaces/adb_server_manifest.json` is updated in the same commit.

## Files

| File | Change |
|---|---|
| `artemis/mcp/adb_server.py` | `compact` parameter, modification notice |
| `artemis/mcp/compact_hierarchy.py` | new: the compact formatter |
| `tests/fixtures/action_surfaces/adb_server_manifest.json` | `get_ui_hierarchy` schema and description |
| `tests/unit/custom/test_custom_0004_compact_hierarchy.py` | new custom tests |

## Tests

`tests/unit/custom/test_custom_0004_compact_hierarchy.py` checks that:

- text, content-desc, hint, resource-id, bounds and every flag are kept, and only empty
  containers are dropped;
- a progress bar, an empty input field and a web view are kept with no text;
- each line's index and bounds match the full list;
- quotes, new lines, non-Latin text and emoji survive; long text is marked;
- other element shapes (real booleans, `parsed_bounds` only, missing fields) are handled;
- the tool's default output is still `json.dumps(elements)`, and compact output is opt-in.

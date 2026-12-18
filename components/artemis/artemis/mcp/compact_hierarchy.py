# Copyright (c) Mohamed A. Elkhateeb
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""ARTEMIS-CUSTOM-0004: compact text form of the UI element list.

``get_ui_hierarchy(compact=True)`` returns this instead of the full JSON list. Each kept
element is one line:

    <index> <Class> "<text>" desc="<content-desc>" hint="<hint>" [l,t][r,b] id=<id> <flags>

* ``index`` is the element's position in the full list, so a line can be matched with
  ``get_ui_hierarchy()`` output.
* Bounds are the device pixels of the full list, unchanged.
* Flags are written only when they differ from the usual value: ``clickable``,
  ``long-clickable``, ``checkable``, ``checked``, ``scrollable``, ``password``,
  ``focused``, ``selected``, ``disabled`` (enabled is false) and ``hidden``
  (visible-to-user is false).
* An element is dropped only when it has no text, content-desc, hint, resource-id and
  no flag, and is not a widget whose presence matters by itself (a progress bar shows that
  the screen is loading; an input field, switch, check box or web view can be empty): a
  layout container that carries nothing to read or act on.

The header gives the element counts, the screen size (the largest right and bottom edge of
all elements, dropped ones included) and the packages on screen.
"""

from collections import Counter
from collections.abc import Iterable
import json
import re
from typing import Any

FORMAT = "compact-hierarchy v1"
FLAGS = (
    "clickable",
    "long-clickable",
    "checkable",
    "checked",
    "scrollable",
    "password",
    "focused",
    "selected",
)
MAX_LABEL = 300
#: Kept even with no text and no flag: their presence alone tells the tester something.
STATE_WIDGETS = (
    "ProgressBar",
    "SeekBar",
    "RatingBar",
    "EditText",
    "Switch",
    "SwitchCompat",
    "CheckBox",
    "RadioButton",
    "ToggleButton",
    "WebView",
)
_EDGES = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")


def _is(value: Any, expected: bool) -> bool:
    if isinstance(value, bool):
        return value is expected
    return isinstance(value, str) and value.strip().lower() == ("true" if expected else "false")


def _bounds(element: dict) -> str:
    bounds = element.get("bounds")
    if isinstance(bounds, str) and bounds.strip():
        return bounds.replace(" ", "")
    parsed = element.get("parsed_bounds")
    if isinstance(parsed, dict) and all(k in parsed for k in ("left", "top", "right", "bottom")):
        return f"[{parsed['left']},{parsed['top']}][{parsed['right']},{parsed['bottom']}]"
    return "[?]"


def _quote(value: Any) -> str:
    text = str(value)
    if len(text) > MAX_LABEL:
        text = f"{text[:MAX_LABEL]}...(+{len(text) - MAX_LABEL} chars, see the full list)"
    return json.dumps(text, ensure_ascii=False)


def _short_id(resource_id: str) -> str:
    return resource_id.split(":id/", 1)[-1]


def compact_elements(elements: Iterable[Any]) -> str:
    """Return the compact text form of a flat element list (see the module docstring)."""
    items = list(elements)
    packages: Counter[str] = Counter()
    lines: list[str] = []
    width = height = 0
    for index, element in enumerate(items):
        if not isinstance(element, dict):
            continue
        edges = _EDGES.fullmatch(_bounds(element))
        if edges:
            width = max(width, int(edges.group(3)))
            height = max(height, int(edges.group(4)))
        package = element.get("package")
        if isinstance(package, str) and package:
            packages[package] += 1
        text = str(element.get("text") or "")
        desc = str(element.get("content-desc") or element.get("accessibilityText") or "")
        hint = str(element.get("hint") or "")
        resource_id = str(element.get("resource-id") or "")
        flags = [name for name in FLAGS if _is(element.get(name), True)]
        if _is(element.get("enabled"), False):
            flags.append("disabled")
        if _is(element.get("visible-to-user"), False):
            flags.append("hidden")
        short_class = str(element.get("class") or "?").rsplit(".", 1)[-1]
        if not (text or desc or hint or resource_id or flags or short_class in STATE_WIDGETS):
            continue
        parts = [str(index), short_class]
        if text:
            parts.append(_quote(text))
        if desc and desc != text:
            parts.append("desc=" + _quote(desc))
        if hint and hint != text:
            parts.append("hint=" + _quote(hint))
        parts.append(_bounds(element))
        if resource_id:
            parts.append("id=" + _short_id(resource_id))
        parts.extend(flags)
        lines.append(" ".join(parts))
    screen = f" Screen {width}x{height}." if width and height else ""
    head = [
        f"{FORMAT}: {len(lines)} of {len(items)} elements.{screen} Index = position in the full"
        " list; bounds in device pixels [left,top][right,bottom]."
    ]
    if packages:
        head.append(
            "packages: " + ", ".join(f"{name} ({count})" for name, count in packages.most_common())
        )
    return "\n".join(head + lines)

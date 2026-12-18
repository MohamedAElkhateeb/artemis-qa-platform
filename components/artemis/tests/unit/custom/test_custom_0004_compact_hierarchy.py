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

"""ARTEMIS-CUSTOM-0004: get_ui_hierarchy(compact=True).

The compact form must keep everything a tester reads or acts on (text, content-desc,
hint, resource-id, pixel bounds, state flags) and drop only empty layout containers.
"""

import json

import pytest

from artemis.mcp.compact_hierarchy import FORMAT, MAX_LABEL, compact_elements

PKG = "com.example.shoplite"


def _el(cls="android.view.View", bounds="[0,0][10,10]", **attrs):
    base = {
        "index": "0",
        "text": "",
        "resource-id": "",
        "class": cls,
        "package": PKG,
        "content-desc": "",
        "checkable": "false",
        "checked": "false",
        "clickable": "false",
        "enabled": "true",
        "focusable": "false",
        "focused": "false",
        "scrollable": "false",
        "long-clickable": "false",
        "password": "false",
        "selected": "false",
        "visible-to-user": "true",
        "bounds": bounds,
    }
    base.update({k.replace("_", "-"): v for k, v in attrs.items()})
    return base


def _lines(elements):
    return compact_elements(elements).splitlines()


def test_keeps_what_a_tester_reads_and_drops_empty_containers():
    elements = [
        {"rotation": "0"},  # the <hierarchy> root as parsed from uiautomator XML
        _el("android.widget.FrameLayout", "[0,0][1080,2400]"),
        _el(bounds="[180,140][900,220]", content_desc="My orders"),
        _el(
            "android.widget.Button", "[760,380][1032,480]", content_desc="Details", clickable="true"
        ),
        _el(
            "android.widget.EditText",
            "[48,600][1032,700]",
            text="qa@example.com",
            resource_id="com.example.shoplite:id/email",
            hint="Email",
            focused="true",
        ),
        _el(
            "android.widget.EditText",
            "[48,720][1032,820]",
            text="\u2022\u2022\u2022\u2022",
            password="true",
        ),
        _el("android.widget.CheckBox", "[48,840][120,900]", checkable="true", checked="true"),
        _el("android.widget.Button", "[48,920][1032,1020]", text="Pay", enabled="false"),
        _el(bounds="[0,270][1080,2190]", scrollable="true"),
        _el("android.widget.ImageButton", "[960,100][1060,200]", clickable="true"),
    ]
    lines = _lines(elements)
    assert lines[0].startswith(f"{FORMAT}: 8 of 10 elements. Screen 1080x2400.")
    assert lines[1] == f"packages: {PKG} (9)"
    assert lines[2:] == [
        '2 View desc="My orders" [180,140][900,220]',
        '3 Button desc="Details" [760,380][1032,480] clickable',
        '4 EditText "qa@example.com" hint="Email" [48,600][1032,700] id=email focused',
        '5 EditText "\u2022\u2022\u2022\u2022" [48,720][1032,820] password',
        "6 CheckBox [48,840][120,900] checkable checked",
        '7 Button "Pay" [48,920][1032,1020] disabled',
        "8 View [0,270][1080,2190] scrollable",
        "9 ImageButton [960,100][1060,200] clickable",
    ]


def test_state_widgets_are_kept_without_text():
    elements = [
        _el("android.widget.FrameLayout", "[0,0][1080,2400]"),
        _el("android.widget.ProgressBar", "[490,1150][590,1250]"),
        _el("android.widget.EditText", "[48,600][1032,700]"),
        _el("android.webkit.WebView", "[0,200][1080,2200]"),
        _el("android.widget.ImageView", "[0,0][100,100]"),
    ]
    assert _lines(elements)[2:] == [
        "1 ProgressBar [490,1150][590,1250]",
        "2 EditText [48,600][1032,700]",
        "3 WebView [0,200][1080,2200]",
    ]


def test_index_and_bounds_match_the_full_list():
    elements = [_el(bounds=f"[{i},{i}][{i + 5},{i + 5}]", text=f"row {i}") for i in range(5)]
    elements.insert(2, _el())  # an empty container shifts nothing
    for line in _lines(elements)[2:]:
        index = int(line.split(" ", 1)[0])
        assert elements[index]["bounds"] in line
        assert json.dumps(elements[index]["text"]) in line


def test_text_is_quoted_and_long_text_is_marked():
    tricky = 'He said "hi"\nnew line \u0645\u0631\u062d\u0628\u0627 \U0001f4e6'
    long_text = "x" * (MAX_LABEL + 25)
    lines = _lines([_el(text=tricky), _el(text=long_text)])
    assert json.loads(lines[2].split(" ", 2)[2].rsplit(" ", 1)[0]) == tricky
    assert "...(+25 chars, see the full list)" in lines[3]


def test_desc_equal_to_text_is_not_repeated():
    (line,) = _lines([_el(text="Home", content_desc="Home", selected="true")])[2:]
    assert line == '0 View "Home" [0,0][10,10] selected'


def test_other_element_shapes():
    elements = [
        {
            "class": "Button",
            "text": "OK",
            "clickable": True,
            "enabled": False,
            "parsed_bounds": {"left": 1, "top": 2, "right": 3, "bottom": 4},
        },
        {"accessibilityText": "Close", "visible-to-user": "false"},
        "not a dict",
    ]
    lines = _lines(elements)
    assert lines[0].startswith(f"{FORMAT}: 2 of 3 elements. Screen 3x4.")
    assert lines[1:] == [
        '0 Button "OK" [1,2][3,4] clickable disabled',
        '1 ? desc="Close" [?] hidden',
    ]


def test_empty_list():
    assert compact_elements([]).startswith(f"{FORMAT}: 0 of 0 elements. Index")


@pytest.mark.asyncio
async def test_tool_default_is_unchanged_and_compact_is_opt_in(monkeypatch):
    from artemis.mcp import adb_server

    elements = [_el("android.widget.FrameLayout"), _el(text="Order #1042", clickable="true")]

    class _Controller:
        async def get_ui_elements(self):
            return elements

    monkeypatch.setattr(adb_server, "_get_controller", lambda device_serial=None: _Controller())
    assert await adb_server.get_ui_hierarchy(None) == json.dumps(elements)
    assert await adb_server.get_ui_hierarchy(None, compact=False) == json.dumps(elements)
    assert await adb_server.get_ui_hierarchy(None, compact=True) == compact_elements(elements)

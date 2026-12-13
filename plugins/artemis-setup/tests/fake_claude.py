# Copyright (c) 2026 ExProtectionProduects. All rights reserved.
# Proprietary — internal use only. See LICENSE at the repository root.

"""Minimal stand-in for `claude mcp add-json/remove --scope user` used by the tests.

Edits <CLAUDE_CONFIG_DIR>/.claude.json the same way the real CLI does
(verified 2026-12-13 against Claude Code: top-level "mcpServers").
"""

import json
import os
from pathlib import Path
import sys


def main(argv):
    cfg = Path(os.environ["CLAUDE_CONFIG_DIR"]) / ".claude.json"
    data = json.loads(cfg.read_text(encoding="utf-8")) if cfg.is_file() else {}
    servers = data.setdefault("mcpServers", {})
    if argv[:1] == ["--version"]:
        print("0.0.0 (fake)")
        return 0
    if argv[:2] == ["mcp", "add-json"]:
        name, payload = argv[2], argv[3]
        if name in servers:
            print(f"MCP server {name} already exists in user config", file=sys.stderr)
            return 1
        servers[name] = json.loads(payload)
    elif argv[:2] == ["mcp", "remove"]:
        name = argv[2]
        if name not in servers:
            print(f'No MCP server named "{name}" in user scope', file=sys.stderr)
            return 1
        del servers[name]
    else:
        print(f"unsupported: {argv}", file=sys.stderr)
        return 2
    cfg.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

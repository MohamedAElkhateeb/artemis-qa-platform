> **Superseded (2026-12-13):** this document comes from the former standalone `artemis-setup` repository.
> Both plugins now come from the single `artemis-platform` marketplace (`docs/INSTALL.md` at the
> repository root); the marketplace URLs, install ids and `ref` below name deleted repositories.
> Kept for history; the original text follows unchanged.

# Integration with `artemis-flutter-qa` (Phase E — proposal, not applied)

Status: **proposal only.** The `artemis-flutter-qa` repository was not modified.
It still has seven staged documentation changes from earlier work, and they are
left exactly as they are. Applying anything below needs a separate, explicit
approval.

## How the two plugins fit together today

- `artemis-flutter-qa` declares no MCP servers. Its skill calls the user-scope
  servers `artemis` and `artemis-adb` by name, and its install reference
  (`references/01-install.md`) tells the user to register them by hand.
- `artemis-setup` creates exactly those two user-scope registrations, from the
  company release. No QA change is needed for the QA plugin to *work*.
- `device_gate.py` method (a) needs `list_devices` / `select_device`, which
  exist only in the company release (EXCP-0001). With `artemis-setup` installed,
  method (a) is always available.

## Option 1 — two marketplaces (works now, no QA change)

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-setup
claude plugin install artemis-setup@artemis-setup
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
claude plugin install artemis-flutter-qa@artemis-flutter-qa
```

Then run `/artemis-setup:setup` once.

## Option 2 — one marketplace with a dependency (recommended later; needs QA approval)

Claude Code plugin dependencies install automatically only **within the same
marketplace**. Cross-marketplace dependencies need
`allowCrossMarketplaceDependenciesOn`. The cleaner route is therefore to list
`artemis-setup` inside the `artemis-flutter-qa` marketplace, using a git source
pinned to a tag or commit of the `artemis-setup` repository, and to declare the
dependency in the QA plugin.

Proposed changes, to be applied only with approval and after the seven staged QA
changes are committed by their owner:

1. `artemis-flutter-qa/.claude-plugin/marketplace.json`: add an entry.

   ```json
   {
     "name": "artemis-setup",
     "source": {
       "source": "git-subdir",
       "url": "https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-setup",
       "path": "plugins/artemis-setup",
       "ref": "v1.0.0"
     },
     "description": "Installs and registers the company ARTEMIS release.",
     "category": "development"
   }
   ```

2. `plugins/artemis-flutter-qa/.claude-plugin/plugin.json`: add
   `"dependencies": ["artemis-setup"]` and bump the version.

3. `references/01-install.md`: replace the manual install section with
   `/artemis-setup:setup` and `/artemis-setup:verify`.

4. `skills/flutter-qa/SKILL.md`: when the `artemis` / `artemis-adb` tools are
   missing, point to `/artemis-setup:check` instead of manual steps.

Before relying on Option 2, check these empirically:

- that `git-subdir` with Azure DevOps URLs works with Git Credential Manager on a
  colleague machine;
- that installing `artemis-flutter-qa` pulls in `artemis-setup`.

Neither has been tested yet.

## What does not change

- The QA plugin stays QA-only. It never installs or registers ARTEMIS itself.
- The user rules (`~/.claude/rules/artemis.md`) are not touched by either
  plugin.

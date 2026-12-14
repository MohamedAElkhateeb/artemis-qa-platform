# Migration into the artemis-platform monorepo (2026-12-13)

Three repositories were combined into this one without flattening or rewriting history.

## Method: subtree merges (original commit SHAs preserved)

Each source was merged with `git merge -s ours --allow-unrelated-histories <source commit>` plus
`git read-tree --prefix=<target>/`. The merge commit's second parent is the untouched source
commit, so every original commit — including the full Google ARTEMIS history — is in this
repository **with its original SHA**. Nothing was rewritten (`git filter-repo` was not used,
because rewritten SHAs would break the provenance of the Reviewer-approved ARTEMIS merge and the
merge base needed for future upstream syncs).

- `git log -- components/artemis/<file>` stops at the import merge; use
  `git log --follow` or look at the second parent (`git log 7114736^2 -- <file>`) for older
  history. `git blame` follows the move.
- The merge commits carry `git-subtree-dir` / `git-subtree-split` trailers, so `git subtree`
  recognises them (`git subtree merge --prefix=components/artemis …` for upstream syncs).

## Source commit mapping

| Source | Source commit | Monorepo commit | Target | Verification |
|---|---|---|---|---|
| — (new) | — | `aa12fb1` | root `.gitattributes`, `.gitignore`, `README.md` | — |
| `Common Project/artemis` `main` (PR 2391 merge, Reviewer Team approved, completed) | `d890187aabfcaadfd50f26dbf900303211d1e241` | `71147367640309b6cc4045f6e1a9a55e5ebf92b4` (tag `artemis-excp-1.0.0`) | `components/artemis/` | tree `1a58a985d68a03d4a36f53f54d4875bca202e23a` = `d890187a^{tree}` = `fc62780^{tree}` |
| local `artemis-setup` `main` (never pushed; the Azure repo `artemis-setup` was empty) | `fd81898` (full SHA in the merge commit) | `9c47735` | `plugins/artemis-setup/` (verbatim), repository files → `docs/artemis-setup/` | `plugins/artemis-setup` tree identical to the source |
| `Common Project/artemis-flutter-qa` `main` (release 1.0.0) | `9e42ea31678961e755d92a60dc94abe9815f2f2c` | `e1705cc` | `plugins/artemis-flutter-qa/` (verbatim), repository files → `docs/artemis-flutter-qa/` | `plugins/artemis-flutter-qa` tree identical to the source |
| the 7 changes that were **staged but never committed** in the local `artemis-flutter-qa` working copy | index on top of `9e42ea3` | `04fe20c` | `docs/artemis-flutter-qa/` | blobs identical to the staged index entries |
| — (monorepo work) | — | commits after `04fe20c` | marketplace, setup adaptation, root docs, gate | see `CHANGELOG.md` |

Branches of `Common Project/artemis` that are contained: `main` (`d890187a`),
`excp/release-1.0.0` (`fc62780`, an ancestor of `d890187a`), `upstream/main` (`351ca84`, Google
base). The EXCP patch commits keep their SHAs: `afd2a8c` (EXCP-0001), `7428763` (EXCP-0002),
`643b10c` (EXCP-0003), `a5aa106`, `066373a`, `fc62780`.

## Where the repository-level files went

| Former path | New path |
|---|---|
| artemis: everything | `components/artemis/…` (unchanged) |
| artemis-setup `plugins/artemis-setup/` | `plugins/artemis-setup/` |
| artemis-setup `README.md`, `INSTALL.md`, `MAINTAINING.md`, `CHANGELOG.md`, `LICENSE`, `docs/*` | `docs/artemis-setup/…` |
| artemis-flutter-qa `plugins/artemis-flutter-qa/` | `plugins/artemis-flutter-qa/` |
| artemis-flutter-qa `README.md`, `INSTALL.md`, `MAINTAINING.md`, `CHANGELOG.md`, `COLLEAGUE-QUICKSTART.md`, `COLLEAGUE-TRIAL.md`, `LICENSE`, `docs/*` | `docs/artemis-flutter-qa/…` |
| both: `.claude-plugin/marketplace.json` | `docs/<name>/legacy-marketplace.json`; replaced by the root `.claude-plugin/marketplace.json` |
| both: `MANIFEST.sha256` | `docs/<name>/legacy-MANIFEST.sha256` (describes the old layout) |
| both: `.gitattributes`, `.gitignore` | merged into the root files (scoped so `components/artemis` keeps upstream behaviour) |

Imported guides that describe the old separate marketplaces got a "Superseded" note at the top in
a later commit; their original text follows unchanged.

## What changed functionally

- **artemis-setup** installs ARTEMIS from this repository: pin schema 2 with `subdir`
  (`components/artemis`) and `subdir_tree`; the install refuses any checkout whose ARTEMIS tree is
  not the reviewed release. Marketplace id `artemis-setup@artemis-platform`.
- **artemis-flutter-qa**: no change to `plugins/artemis-flutter-qa/`. Marketplace id
  `artemis-flutter-qa@artemis-platform`. Version 1.0.0 is byte-identical to the former repository's
  release; its `plugin.json` `homepage` / `repository` still named that repository. Version 1.0.1
  points them, its README and its install reference at artemis-platform.
- **ARTEMIS**: no change to `components/artemis/`.

## Former repositories

`Common Project/artemis`, `artemis-flutter-qa` and the empty `artemis-setup` were **deleted on
2026-12-13**, after this monorepo was merged to `main` (PR 2395, Reviewer Team approved, merge
`dddb863`), tagged, and re-validated from Azure. artemis-platform is now the only repository; every
commit of the former repositories that matters is in its history with the original SHA (see the
mapping above).

Backups were taken and verified on the maintainer's machine:

- before the migration: git bundles of all three local repositories, a mirror of the QA working
  copy with its staged index, the staged changes as a patch, a SHA-256 manifest;
- before the deletion: mirrors and bundles of the Azure `artemis` (including `d890187a`) and
  `artemis-flutter-qa` repositories, the `ls-remote` output of all three, and the PR 2391 record.

Restoring a deleted repository from the Azure DevOps recycle bin was not tested.

## Rebuild

The import is reproducible from the recorded source commits with the commands above: fetch each
source commit, create the skeleton commit, three subtree merges, then the staged-changes commit,
and compare every tree listed here. The maintainer's build script that did this is not part of the
repository; the source commits are now reachable only from this repository's history (second
parents of the import merges) and from the maintainer's backups.

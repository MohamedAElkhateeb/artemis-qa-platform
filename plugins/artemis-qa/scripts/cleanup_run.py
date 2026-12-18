#!/usr/bin/env python3
"""Final validation and cleanup (stage 22): dry-run first; never touches a run's evidence or results.

Usage (from the project root; add --app <app> in a monorepo):
  python -I -B -X utf8 <skill>/scripts/cleanup_run.py            dry run: list what would be removed, check git safety
  python -I -B -X utf8 <skill>/scripts/cleanup_run.py --apply    remove exactly the listed items (run the dry run first)

Removable (temporary only):
  - <runs.dir>/_staging/ contents (device_state.json, evidence/ENV-CHECK) left from an ENV-CHECK that was never
    turned into a run. Staging is only a hand-over area: init_run.py moves what a run needs out of it. Run the
    cleanup at the end of a session, never between the ENV-CHECK capture and init_run.py create.
  - stray temporary files `.results-*.tmp` left by an interrupted append_result.py, in any run folder.
  - __pycache__ folders inside the skill (the Core must not carry them).
Never removed: anything under a run folder's evidence/, results.json, run_env.json, scope.md, report/, perf/,
Postman/, final reports, the project package (.qa) and any file outside runs.dir and the skill.
Git safety (D14), always reported: runs.dir must be git-ignored and no file under it may be tracked; on a clean
clone without the ignore rule, init_run.py refuses to create a run, and this check says why.
Exit codes: 0 ok (dry run listed / items removed) | 1 git safety problem | 2 profile problem.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402

PROTECTED_NAMES = {'evidence', 'results.json', 'run_env.json', 'scope.md', 'report', 'perf', 'Postman'}


def git(root, *args):
    try:
        p = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True, encoding='utf-8',
                           env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'})
        return p.returncode, p.stdout
    except OSError:
        return None, ''


def git_safety(root, runs):
    problems = []
    code, _ = git(root, 'rev-parse', '--is-inside-work-tree')
    if code != 0:
        return ['not a git work tree (or git missing): cannot prove run data stays untracked']
    code, _ = git(root, 'check-ignore', '-q', runs + '/')
    if code != 0:
        problems.append(f'{runs}/ is not git-ignored: run data could be committed. Add an ignore rule for it '
                        '(with the owner\'s approval); until then init_run.py refuses to create a run')
    _, out = git(root, 'ls-files', '--', runs)
    tracked = [x for x in out.splitlines() if x.strip()]
    if tracked:
        problems.append(f'{len(tracked)} file(s) under {runs}/ are tracked by git (for example {tracked[0]})')
    return problems


def protected(path, runs_abs):
    rel = os.path.relpath(os.path.abspath(path), runs_abs)
    parts = rel.replace('\\', '/').split('/')
    in_run = parts and parts[0].startswith('run-')
    return in_run and any(p in PROTECTED_NAMES for p in parts[1:])


def candidates(root, runs):
    runs_abs = os.path.abspath(os.path.join(root, runs))
    items = []
    staging = os.path.join(runs_abs, '_staging')
    if os.path.isdir(staging):
        items += [os.path.join(staging, n) for n in sorted(os.listdir(staging))]
    items += sorted(glob.glob(os.path.join(runs_abs, 'run-*', '.results-*.tmp')))
    for d, dirs, _files in os.walk(SKILL):
        if '__pycache__' in dirs:
            items.append(os.path.join(d, '__pycache__'))
    safe = [p for p in items if not protected(p, runs_abs)]
    return safe, runs_abs


def main(argv=None):
    ap = argparse.ArgumentParser(description='Cleanup (dry run first) and git safety check')
    ap.add_argument('--apply', action='store_true')
    qa_profile.add_profile_args(ap)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        profile = qa_profile.profile_from_args(a)
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    runs = profile['runs']['dir'].replace('\\', '/').strip('/')
    items, runs_abs = candidates(a.root, runs)
    for p in items:
        rel = os.path.relpath(p, a.root).replace('\\', '/')
        if a.apply:
            if os.path.isdir(p):
                shutil.rmtree(p)
            elif os.path.exists(p):
                os.remove(p)
            print(f'removed {rel}')
        else:
            print(f'would remove {rel}')
    if not items:
        print('nothing to clean')
    elif not a.apply:
        print(f'dry run: {len(items)} item(s); nothing removed. Re-run with --apply to remove exactly these.')
    problems = git_safety(a.root, runs)
    for p in problems:
        print(f'GIT SAFETY: {p}')
    if not problems:
        print(f'git safety: {runs}/ is ignored and nothing under it is tracked')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())

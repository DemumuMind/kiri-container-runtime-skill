# Source-driven skill audit

Use this when asked to audit this skill's repository against live upstream, after a Kiri version bump, or after a batch of documentation edits. Audit content and behavior, not just test status.

## 1. Establish truth

- List tracked files with `git ls-files`. For each, read the last commit date with `git log -1 --format=%cI -- <file>` and sort oldest to newest.
- Do not use filesystem mtime: a fresh clone or checkout resets it and makes every file look recent.
- Record `git status --short`, HEAD and commit count before changing anything.
- Compare the repository with the installed skill copy: `diff -q` for `SKILL.md` and `diff -qr` for `references/`, `scripts/`, `templates/` and `tests/`. Remove `__pycache__` first; bytecode differences are noise.

## 2. Resolve live upstream

- Run `python3 <skill_dir>/scripts/kiri_facts.py` with `GITHUB_TOKEN` or `GH_TOKEN` when available. Require `mode=live` and no failed sources before making version claims.
- Compare the docs with the live CLI and release, not with memory: `kiri --help`, `kiri builder`, `kiri update --check`, `kiri usb --help`, plus `features_docs` and the latest release notes from `resolved_urls`.
- Treat every old version number, old docs URL and old command form as stale until checked against those sources.

## 3. Check the repository

- Run the unit tests, the Markdown gate (opening fences have a language, fences close, relative links resolve) and YAML parsing for every workflow and template.
- Run `bash -n` on shell scripts and `git diff --check` before committing.
- Exercise `kiri_apply.py --mode auto` on three temporary projects: empty, compose-only, and a README that references OrbStack. Assert the mode, blockers, artifacts and per-profile verification.
- Exercise `kiri_workflow.py` on all four tasks. Assert `create` reports `mode`/`blockers` for adopt/migrate without compose, and that `test`, `debug`, `optimize` do not report adoption blockers.
- Run `kiri-doctor.sh` and a Compose smoke with a unique `-p`; tear it down and verify no leftover container.

## 4. Check CI and templates

- Inspect `gh run list`, then `gh run view <id> --log-failed`. Read the workflow's `MODE`, `VERSION`, `UPDATE` and `FAILED` outputs.
- Manually dispatch the live workflow and require success, `mode=live`, empty `FAILED` and no false open issue.
- Validate template YAML and exercise its commands locally. A template that has not run on the target runner is unverified, not proven.
- Keep the CI template and the live workflow aligned on action majors, token, service/context setup and tests.

## 5. Sync and report

- Clone into `/tmp`, run tests and live checks from the clone, then remove it.
- Sync the installed skill copy and re-run the source diff; clean bytecode caches.
- Report oldest files separately from content-stale files. An old `LICENSE`, a Linux-only helper or a stable test is not stale just because its commit date is old.
- Report residual limitations explicitly: platform-specific commands, fixed repository refs and anything not executed on the target runner.

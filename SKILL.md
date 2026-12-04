---
name: kiri-container-runtime
description: Build, test, debug and optimize containerized apps on Kiri.
version: 1.3.2
author: DemumuMind (leamanfo), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [kiri, containers, docker, runtime, source-of-truth, agent-workflow, agent-workflows, testing, debugging, optimization, devops, infrastructure, sre, platform-engineering, ci-cd, observability]
    related_skills: []
---

# Kiri Container Runtime Skill

This is the complete agent contract for Kiri, a Rust container runtime that serves the Docker Engine API. One call gives the agent everything needed to act: live upstream facts, local engine state, the current project stage, risks, ordered next actions and verification. It covers four recurring workflows — create, test, debug and optimize — with the same gates and the same explicit engine context. Complexity and project phase do not change the contract — only the stage and the task do.

Truth rule: live sources discovered at run time beat every file in this skill. `references/` are pattern notes, not authority. Never edit this skill to bump a version or a docs URL.

## Secrets

One access point: `scripts/kiri_secrets.py`. It reads the real process
environment first, then `KIRI_ENV_FILE` or `.env` at the skill root. Local
tokens belong only in that file (git-ignored) or an external file; CI passes
`GITHUB_TOKEN` from the workflow token. Keep one shape: `.env.example` is the
only committed template. Do not duplicate tokens in scripts, templates, docs,
or commit messages.

Don't use for Docker Desktop or OrbStack internals, general Kubernetes administration, or rootless container setups. Kiri's Linux daemon is rootful and the `kiri` group is root-equivalent.

## Agent contract (read first)

1. **First call, always:** `python3 <skill_dir>/scripts/kiri_brief.py`. Resolve `<skill_dir>` with `search_files(target='files')` if unknown. Never hardcode a home directory.
2. **Read the brief in this order:** `stage` → `signals` → `risks` → `next_actions` → `verification` → `freshness`. Do not ask the operator which stage it is; the brief detects it.
3. **Execute `next_actions` in order.** One change per iteration, then re-run the brief. Batch only independent reads.
4. **Finish with `verification`.** A task is not done until the listed checks pass. Never claim success from a command that was not run.
5. **Ask only when the brief cannot answer:** a value only the operator holds (image, port, credentials) or an irreversible external action (public share, deletion, deploy). Assume everything else.
6. **Degraded mode is honest mode.** If `freshness.mode` is `degraded`, name the failed sources and rely on local `kiri --help` only.

In shell examples, `$SKILL_DIR` is the same directory as `<skill_dir>`; set it
once in the project shell and keep the placeholder in prose.

## Task workflows

For a project task, call the planner after the brief:

```bash
python3 <skill_dir>/scripts/kiri_workflow.py --task create|test|debug|optimize --project <path>
```

It returns ordered steps with a `gate` for each step and a `verification` list;
the `create` task also returns `mode` and `blockers`. For `create`, resolve every blocker before writing: pass `--compose` for adopt/migrate without a detected compose file and `--migration-target` for migrate. Do not write until `blockers` is empty. Use `create` for a new or
adopted project, `test` for a runnable image and tests, `debug` for a failing
service, and `optimize` for measured size, resource or vulnerability
improvements. The full playbooks are in
`references/agent-workflows.md`; the planner is a plan, not an executor.

## When to Use

- Install, upgrade, start, stop or diagnose Kiri.
- Create, test, debug or optimize a containerized application through a reusable workflow.
- Run containers, Compose stacks, builds and migrations on any project stage.
- Fix a host where `docker` reaches the wrong engine.
- Work in CI, on a greenfield repo, or on a host with live production workloads.
- Bootstrap or operate a single-host deployment: reverse proxy, TLS, volumes, backups, logs, alerts, rollout and rollback.
- Use native verbs: `kiri k8s`, `kiri machine`, `kiri share`, `kiri diag`, `kiri engine`, `kiri doctor`, `kiri scan`, `kiri registry`, `kiri storage`, `kiri forge`.

## Stage map

The brief's `classify()` applies this fixed priority. Higher stages are blockers.

| Priority | Stage | Signal | Playbook |
| --- | --- | --- | --- |
| 1 | `install_required` | no binary | `references/workflows.md` |
| 2 | `upgrade_available` | upstream newer than local | same |
| 3 | `engine_stopped` | binary, service inactive | same |
| 4 | `engine_unreachable` | service active, API not reachable | same |
| 5 | `ci_runner` | CI env var | same |
| 6 | `incident` | ERROR/FATAL/PANIC/CRITICAL lines in `kiri diag logs` | same |
| 7 | `migration` | another engine owns the socket | same |
| 8 | `workload_running` | running containers | same |
| 9 | `ready_idle` | images present | same |
| 10 | `greenfield` | empty engine | same |

`ci_runner` outranks `incident` because CI must fail fast on a bad runner; incident playbook still applies if its checks are needed.

## Project adoption contract (YAML)

For "rewrite a project for Kiri", "add Kiri to an existing project" or "start with Kiri as default", load the declarative contract first:

```bash
python3 <skill_dir>/scripts/kiri_apply.py --project <path> --mode auto
```

`templates/project-adoption.yaml` defines three profiles — `greenfield`, `adopt`, `migrate` — with detection signals, required values, ordered steps, safety rules and verification. `kiri_apply.py` parses it with stdlib only, evaluates each profile's `detect.any` rules against project signals, prints a JSON plan, and with `--write` creates `kiri.project.yaml`; for greenfield with `--image`/`--port` it also creates `docker-compose.kiri.yaml`. It never overwrites existing files without `--force`. Ask the operator only for values the contract marks as required (image, port, compose path, migration target); a detected compose file fills `compose` automatically.

## Universal procedure

1. **Brief.** Run `kiri_brief.py`. Completion: JSON with `stage`, `risks`, `next_actions` and `verification` present.
2. **Resolve live facts.** `scripts/kiri_facts.py` discovers site, docs, release API, installer and checksum feed from GitHub metadata and the homepage. `freshness.resolved_urls` is the only source of command/platform truth. Completion: every source has `ok` or a named error.
3. **Clear blockers.** Execute earlier stages first. Completion: `stage` moved past install/engine/context problems.
4. **Choose the engine explicitly.** Use `docker --context kiri ...` in every script. `DOCKER_HOST` overrides contexts; `kiri <docker-command>` clears `DOCKER_CONTEXT` and forces Kiri. Completion: `docker --context kiri info --format '{{.ServerVersion}} {{.OperatingSystem}}'` contains `Kiri`.
5. **Smoke before work.** `docker --context kiri run --rm alpine echo KIRI_OK` → `KIRI_OK`, exit 0. Completion criterion is the output, not the exit code alone.
6. **Do the work through the stage playbook.** Single container, Compose, multi-project, k3s or machine: all use the same stage gates. Check current verb support in `resolved_urls` before native commands.
7. **Verify and report.** Run the brief's `verification` list. Report stage, source mode, commands actually run and their results.

## Command grammar

| Intent | Form | Notes |
| --- | --- | --- |
| Container lifecycle | `docker --context kiri run\|ps\|logs\|exec\|stop\|rm ...` | Docker CLI aimed at Kiri's socket |
| Compose | `docker --context kiri compose -p <project> -f <file> ...` | Always name the project on shared hosts |
| Task plan | `python3 <skill_dir>/scripts/kiri_workflow.py --task <create\|test\|debug\|optimize> --project <path>` | JSON steps with gates; plan only |
| Builds | `docker --context kiri build ...` (BuildKit) or `kiri build` (Forge, current default) | Check `kiri builder`; add `--load` with BuildKit when the image must be runnable |
| Kiri features | `kiri share\|k8s\|machine\|diag\|engine\|doctor\|scan\|registry\|storage\|forge\|build-with` | Native verbs; verify platform in live docs |
| Context repair | `bash <skill_dir>/scripts/kiri-context.sh` | Linux/systemd; macOS uses `kiri setup` |
| Health | `bash <skill_dir>/scripts/kiri-doctor.sh` | Real smoke container, fail=0 |

## Complexity tiers

| Tier | Examples | Contract change |
| --- | --- | --- |
| Single container | one-off image, debug shell | same stages; one container at a time |
| Compose stack | app + db + cache | `-p <project>`, verify each service |
| Multi-project host | several repos, shared engine | port table, project names, no cross-project down |
| CI ephemeral | runner, smoke, teardown | `templates/github-actions.yml`, `always` cleanup |
| Cluster / machine | `kiri k8s`, `kiri machine` | verify live platform support, then same gates |
| Migration | Docker Desktop/OrbStack to Kiri | keep old engine until smoke and one workload pass |
| Incident | failing engine or workload | `incident` stage, one fix per iteration |

## DevOps and infrastructure contract

Use this layer when Kiri is part of a deployed service rather than a local dev loop. The full playbook is `references/devops.md`; the short contract is:

1. **Baseline the host.** Non-root deploy user, `kiri` group only for root-equivalent operators, firewall closed except intended ports, time sync, log rotation, disk alerts.
2. **Record the deployment.** Project name, pinned image tag, Compose file, volume names, published ports, env-file location. A deploy without a rollback tag is incomplete.
3. **Expose deliberately.** Reverse proxy in front; bind app ports to `127.0.0.1` when proxied; never expose the engine socket, admin panels or databases. `kiri share` is temporary and public.
4. **Protect state.** Named volumes for data; native database dump plus volume backup; restore test into a scratch volume; never `compose down -v` in production.
5. **Observe.** Healthcheck, `docker --context kiri stats --no-stream`, `kiri diag logs --errors`, host systemd/disk/memory and an external alert path. A green container is not a health claim.
6. **Roll out and roll back.** Build immutable tags, run the CI smoke gate, `pull` + `up -d --no-deps <service>`, verify one real request, keep the previous tag ready.
7. **Upgrade the engine in a window.** Package upgrade does not restart the engine; record a `kiri diag report`, restart deliberately, then re-run the brief and smoke test.
8. **Recover by layer.** Host → engine → network → app → storage; one fix per iteration, then re-run the brief.

Kiri is a single-host runtime, not a scheduler or CRI. Multi-node orchestration, GPU workloads and hostile-code sandboxing are outside its contract.

## Failure protocol

1. Re-run the brief. 2. Match `references/failures.md`. 3. Read live docs if the command may have changed. 4. Apply one fix. 5. Re-run brief and smoke. 6. If still failing, capture `kiri diag report --out <path>` before deeper changes.

## Pitfalls

- **A CI smoke needs `KIRI_LITE=1` and `kiri host-access`.** The full installer pulls GUI dependencies and can 404 on a runner mirror; after a lite install run `sudo kiri host-access "$(id -un)"` before the first `docker --context kiri` command. `systemctl enable --now kiri` alone leaves the socket unreachable. See `references/integrations.md`.
- **An empty CLI default must not erase a detected compose path.** When merging values, let explicit or detected compose override an empty value; `dict.setdefault` does nothing when the key already exists as `None`.
- **`DOCKER_HOST` overrides contexts.** Unset it or pass `--context kiri` on every call. `kiri <docker-command>` clears `DOCKER_CONTEXT` and forces Kiri's socket.
- **The Linux package does not run `kiri setup`.** Create the `kiri` context once; the engine socket is `/run/kiri/docker.sock`.
- **`kiri` group membership is not retroactive.** A new login is required after `usermod -aG kiri`; the group is root-equivalent.
- **`kiri update --check` checks the Kiri release on Linux.** It reports the installed version; `kiri update --forge` updates Forge separately. Use `kiri_facts.py` for a source-backed comparison.
- **`kiri build` uses Forge by default; `docker build` uses BuildKit.** Check `kiri builder`; use `kiri builder use buildkit` to switch `kiri build` back, and add `--load` to BuildKit builds that must be runnable.
- **`--add-host name:host-gateway` can fail with BuildKit's docker-container driver.** Use the bridge gateway address directly or `DOCKER_BUILDKIT=0`.
- **The help text is platform-specific.** Do not infer macOS or Windows support from the Linux help; resolve the live platform matrix from `freshness.resolved_urls`.
- **A `docker build` that reports success does not guarantee a local image.** With the BuildKit docker-container driver, the result stays in build cache unless the build uses `--load` (or `--output type=docker`); a following `docker run <tag>` then tries to pull that tag and fails. Add `--load` to every candidate-image build and verify with `docker image inspect <tag>`. This is the exact gap a staged release gate hits after its build step looks green.
- **`docker --context kiri info` reports `27.5.1 Kiri`, not the package version.** That is the Docker API server version. Check the installed package with `dpkg-query -W kiri` on Linux (or the platform package manager); `kiri_facts.py` does this and compares it with the release feed.
- **Skill-owned paths must stay skill-owned.** In CI, check out the skill separately and export `SKILL_DIR`; invoke `$SKILL_DIR/scripts` and `$SKILL_DIR/templates` paths. Never copy `python3 scripts/...` into a project template — the working directory is the project, not the skill, so the relative path fails on first use.
- **A CI template is not the live workflow.** Keep `templates/github-actions.yml` in sync with `.github/workflows/` (action majors, token, service/context setup, tests). A stale template is worse than none.
- **Kiri is not a CRI runtime and not a hostile-code sandbox.** Containers share the host kernel; GPU passthrough is absent.
- **A package upgrade does not restart the engine.** Restart in a maintenance window, then run the brief and smoke test.
- **`kiri share` is a public endpoint.** Require authentication and release the share when done.
- **GitHub API 403 rate limit is not a dead source.** Set `GITHUB_TOKEN` or `GH_TOKEN`; the resolver sends it only to `api.github.com`. Without a token, `degraded` is the correct state.
- **Incident means uppercase severity.** A `WARN` line containing `error=` is not an incident; only `ERROR`/`FATAL`/`PANIC`/`CRITICAL` lines count.

## Safety boundaries

- `kiri` group is root-equivalent; never add untrusted accounts.
- Not a sandbox for hostile code; containers share the host kernel.
- `kiri share` is public: require authentication and release it when done.
- Never run `compose down` without `-p` on a shared host.
- Never edit this skill to refresh facts. Override bootstrap only with `KIRI_BOOTSTRAP_REPO`.

## Verification

- `python3 <skill_dir>/scripts/kiri_brief.py` exits 0 with a named stage and no unresolved blockers.
- `python3 <skill_dir>/scripts/kiri_facts.py` reports source statuses and local/upstream comparison.
- `bash <skill_dir>/scripts/kiri-doctor.sh` ends with `SUMMARY ... fail=0` and smoke container `KIRI_DOCTOR_OK`.
- `docker --context kiri compose -f <skill_dir>/templates/compose-smoke.yaml up -d` logs `KIRI_COMPOSE_OK` and removes cleanly.
- `python3 -m unittest discover -s <skill_dir>/tests -v` passes.

## References

- `references/workflows.md` — all stages with commands and completion criteria.
- `references/agent-workflows.md` — create, test, debug and optimize loops.
- `references/audit.md` — source-driven audit procedure for this repository.
- `references/adoption.md` — how agents use the YAML contract on real projects.
- `references/failures.md` — symptom → check → fix → verify matrix.
- `references/integrations.md` — CI, SDKs, systemd, builds, multi-project hosts, public exposure.
- `references/devops.md` — DevOps/infrastructure: host baseline, deployment, backups, observability, rollout and incident.
- `references/container-build-disk.md` — build context, Dockerfile cache, Compose limits and disk hygiene.
- `references/cli.md` — command patterns; live docs win.
- `references/linux.md` — Linux socket, context, group and upgrade patterns.
- `references/platforms.md` — platform caveats; live docs win.
- `scripts/kiri_brief.py` — single entry point and stage classifier.
- `scripts/kiri_workflow.py` — create/test/debug/optimize workflow planner.
- `scripts/kiri_facts.py` — cross-platform live source resolver.
- `scripts/kiri_secrets.py` — single secret access point (`GITHUB_TOKEN`/`GH_TOKEN`).
- `scripts/kiri-doctor.sh`, `scripts/kiri-context.sh` — POSIX helpers.
- `templates/compose-smoke.yaml`, `templates/github-actions.yml` — checked skeletons.
- `templates/project-adoption.yaml`, `scripts/kiri_apply.py`, `tests/test_apply.py` — declarative project adoption.
- `tests/test_facts.py`, `tests/test_brief.py` — source relocation, degraded network, stage priority.
- `tests/test_workflow.py` — create/test/debug/optimize planner contracts.

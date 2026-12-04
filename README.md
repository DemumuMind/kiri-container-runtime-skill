[English](README.md) | [Русский](README.ru.md)

# Kiri Container Runtime Skill

An agent skill for AI coding agents: create, test, debug and optimize containerized applications on the [Kiri](https://runkiri.com/) runtime with consistent, reusable workflows. It covers run, inspect, Compose, builds, local domains, Kubernetes and diagnostics with Docker-compatible commands.

The skill does not hardcode a release version or documentation URLs as truth. On every use, `scripts/kiri_facts.py` discovers the official site, docs, release API and checksum feed from GitHub repository metadata, verifies each source, and compares upstream with the local install. If sources move, the skill follows them without a file edit.

## Why use it

- **Docker-compatible workflow:** `docker --context kiri ...` and `kiri ...` for container lifecycle, Compose and builds.
- **Current without rewrites:** versions and source addresses are resolved at runtime, not frozen in the text.
- **Cross-platform guidance:** Linux runs on the host kernel, macOS uses a small Linux VM, Windows runs inside WSL2. The live docs decide the current command matrix.
- **Safe operations:** explicit engine selection, context checks, smoke containers, token-free diagnostics and honest failure modes.
- **Agent-ready:** one `kiri_brief.py` call returns stage, risks, next actions and verification; `SKILL.md` is a strict operating contract.
- **Agent workflows:** create, test, debug and optimize loops share one planner, one engine context and one verification rule.
- **Current release coverage:** Forge builds, `kiri engine`, `kiri doctor`, `kiri scan`, `kiri registry` and `kiri storage` are covered alongside the stable Docker-compatible path.
- **Declarative adoption:** `templates/project-adoption.yaml` plus `scripts/kiri_apply.py` cover greenfield, adding Kiri to an existing project, and migration with no hardcoded project assumptions.
- **DevOps/infrastructure layer:** host baseline, reverse proxy, TLS, backups, observability, rollout and rollback, incident runbooks.
- **Stage-aware:** install, upgrade, stopped engine, broken context, CI, incident, migration, live workload, idle and greenfield all have their own playbook.

## Install

With the [Agent Skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add DemumuMind/kiri-container-runtime-skill
```

For Hermes Agent, copy the directory into your skills tree:

```bash
git clone https://github.com/DemumuMind/kiri-container-runtime-skill.git
mkdir -p ~/.hermes/skills/software-development
cp -R kiri-container-runtime-skill ~/.hermes/skills/software-development/kiri-container-runtime
```

Restart the agent session so the skill catalog reloads.

## Requirements

| Requirement | Why |
| --- | --- |
| Python 3 standard library | Runs the source resolver; no pip packages |
| Internet access | Needed for live checks; offline mode is reported as `degraded` |
| `GITHUB_TOKEN` or `GH_TOKEN` (optional) | Avoids the anonymous GitHub API rate limit; used only for `api.github.com` requests |
| One local env file | Copy `.env.example` to `.env` (git-ignored) or set `KIRI_ENV_FILE`; only `scripts/kiri_secrets.py` reads it |
| Kiri installed | The `kiri` binary and engine are the subject of the skill |
| Docker CLI with contexts | The `kiri` context targets the engine socket |
| POSIX shell | Needed by the optional health-check and context scripts |

## Secrets

One access point: `scripts/kiri_secrets.py`. It reads a real process environment
first, then `KIRI_ENV_FILE` or `.env` at the skill root. Local tokens live only
in that file (git-ignored) or an external file; CI injects `GITHUB_TOKEN` from
the workflow token. Do not duplicate tokens in scripts, templates, README files
or commit messages. `.env.example` is the only committed shape.

```bash
# run from the skill root
cp .env.example .env
# edit .env locally; never commit it
```

Install Kiri from the official site discovered by the resolver, or with the documented installer:

```bash
curl -fsSL https://runkiri.com/install.sh | bash
```

## Quick start

Set `SKILL_DIR` to the directory where the skill was installed (the Hermes path
is shown as the default). Run the commands from the project you are adopting.
In the rest of this README and in `SKILL.md`, `<skill_dir>` means the same
directory; `$SKILL_DIR` is only the shell form of that path.

```bash
export SKILL_DIR="${SKILL_DIR:-$HOME/.hermes/skills/software-development/kiri-container-runtime}"

# 1. One call for the whole picture: stage, risks, next actions, verification
python3 "$SKILL_DIR/scripts/kiri_brief.py"

# 2. Deep source check when needed
python3 "$SKILL_DIR/scripts/kiri_facts.py"

# 2b. Project adoption plan (greenfield / adopt / migrate)
python3 "$SKILL_DIR/scripts/kiri_apply.py" --project . --mode auto
# add --write once blockers are resolved

# 3. Work through the Kiri context
docker --context kiri run --rm alpine echo KIRI_OK
docker --context kiri compose -f "$SKILL_DIR/templates/compose-smoke.yaml" up -d
docker --context kiri compose -f "$SKILL_DIR/templates/compose-smoke.yaml" down
```

The agent reads `stage` first, follows `next_actions` in order, and finishes with `verification`. It asks the operator only for values the brief cannot know (image, port, credentials) or before irreversible external actions.

## Agent workflows

One planner returns an ordered, gated plan for the four recurring loops:

```bash
python3 "$SKILL_DIR/scripts/kiri_workflow.py" --task create --project .
python3 "$SKILL_DIR/scripts/kiri_workflow.py" --task test --project . --image app:test --command "pytest -q"
python3 "$SKILL_DIR/scripts/kiri_workflow.py" --task debug --project .
python3 "$SKILL_DIR/scripts/kiri_workflow.py" --task optimize --project . --image app:candidate
```

- **Create** — plan adoption (returns `mode` and `blockers`), write the contract, build and start with an explicit project name. Pass `--compose` for adopt/migrate and `--migration-target` for migrate when the plan asks.
- **Test** — build a runnable image, run the suite in a fresh container, verify the image is local.
- **Debug** — stage → containers → logs → shell only if needed → diagnostics → redacted report.
- **Optimize** — choose Forge or BuildKit, measure size/resources, scan, change one variable, repeat.

The full gates are in [`references/agent-workflows.md`](references/agent-workflows.md). The planner never executes commands or edits the project.

## Repository layout

| Path | Purpose |
| --- | --- |
| `SKILL.md` | Agent contract: first call, stage map, procedure, safety, verification |
| `references/workflows.md` | Stage-by-stage playbooks with completion criteria |
| `references/agent-workflows.md` | Create, test, debug and optimize loops with gates |
| `references/audit.md` | Source-driven audit procedure for this repository |
| `references/adoption.md` | How agents use the YAML contract on real projects |
| `references/failures.md` | Symptom → check → fix → verify matrix |
| `references/integrations.md` | CI, SDKs, systemd, builds, multi-project hosts, public exposure |
| `references/devops.md` | DevOps/infrastructure runbook: host, deploy, backup, observe, rollout, recover |
| `references/container-build-disk.md` | Build context, Dockerfile cache, Compose limits and disk hygiene |
| `references/cli.md` | Command patterns; verify against the live CLI docs |
| `references/linux.md` | Linux socket, context, group and upgrade patterns |
| `references/platforms.md` | Platform caveats; live docs are authoritative |
| `scripts/kiri_brief.py` | One-call state brief: stage, risks, next actions, verification |
| `scripts/kiri_workflow.py` | Create/test/debug/optimize workflow planner |
| `scripts/kiri_facts.py` | Dynamic source discovery and version drift check |
| `scripts/kiri_secrets.py` | Single secret access: process env, then `KIRI_ENV_FILE`/`.env` |
| `.env.example` | Commit-safe shape for local secrets; real `.env` is ignored |
| `scripts/kiri-doctor.sh` | Health check plus a real smoke container |
| `scripts/kiri-context.sh` | Idempotent Docker context creation and selection |
| `templates/compose-smoke.yaml` | Minimal Compose end-to-end stack |
| `templates/project-adoption.yaml` | Declarative contract for greenfield/adopt/migrate |
| `scripts/kiri_apply.py` | YAML reader, profile detector and plan/writer |
| `templates/github-actions.yml` | CI skeleton with fail-fast stage check |
| `tests/test_facts.py` | Source-relocation and degraded-network tests |
| `tests/test_brief.py` | Stage-priority and agent-contract tests |
| `tests/test_workflow.py` | Create/test/debug/optimize planner tests |
| `tests/test_apply.py` | YAML parsing, detection and safe writes |
| `.github/workflows/source-watch.yml` | Scheduled upstream drift check |
| `.github/workflows/ci.yml` | Unit tests, Python compile and YAML validation on push |
| `.github/workflows/kiri-smoke.yml` | Manual Kiri smoke proof on a GitHub-hosted runner |
| `.github/workflows/kiri-smoke-reusable.yml` | Shared smoke job called by the local workflow and the template |

## How freshness works

The only bootstrap value is the upstream GitHub repository identity (`KIRI_BOOTSTRAP_REPO` overrides it if the repository moves). Repository metadata supplies the homepage, default branch and release API. The homepage supplies links to docs, installer and checksums. Each source is hashed, every resolved URL is printed under `discovery.resolved_urls`, and the upstream version is compared with the local install.

A release bump or a new docs domain needs no skill edit. If a discovered CLI link starts returning 404, the resolver tries the docs subdomain, `/docs/cli/` and `/cli/` on the same host before reporting `degraded`. If the bootstrap itself fails, `mode` becomes `degraded`, the failed source is named, and the agent falls back to local `kiri --help` without presenting stale facts as current.

## DevOps and infrastructure

Kiri is a single-host runtime, not an orchestrator. The DevOps layer covers what happens around the container:

| Area | What the skill provides |
| --- | --- |
| Host baseline | Non-root deploy user, `kiri` group scope, firewall, log rotation, disk alerts |
| Deployment | Compose project naming, pinned tags, reverse proxy, localhost-bound ports |
| State | Named volumes, native database dumps, off-host backups, restore tests |
| Observability | Healthchecks, `kiri stats`, engine logs, host metrics, alert paths |
| Delivery | CI smoke gate, immutable tags, `up -d --no-deps`, rollback tag |
| Upgrade | Package upgrade without silent engine restart; maintenance window and verification |
| Incident | Layer-by-layer recovery, one fix per iteration, redacted `kiri diag report` |

The full runbook lives in [`references/devops.md`](references/devops.md). It explicitly marks the limits: no multi-node scheduler, no CRI backend, no GPU passthrough, no hostile-code sandbox.

## Tests

```bash
python3 -m unittest discover -s "$SKILL_DIR/tests" -v
```

The suite simulates a future upstream with a different docs domain and a newer release, plus a total network failure.

## Keywords

kiri container runtime, runkiri, kiri skill, agent skill, docker desktop alternative, orbstack alternative, containers, docker cli, compose, buildx, linux containers, rust runtime, agent workflows, create, test, debug, optimize, devops agent, infrastructure, platform engineering, sre, ci-cd, observability, self-hosted, hermes agent skill.

## License

MIT — DemumuMind.

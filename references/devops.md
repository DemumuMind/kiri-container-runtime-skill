# DevOps and infrastructure playbook

Kiri is a container runtime for one host, not an orchestrator. Use this reference when the task is hosting, deploying, exposing, backing up, observing, upgrading or recovering a service on a machine where Kiri is the engine. The runtime contract remains `SKILL.md`; this file adds the infrastructure layer.

## Scope and honest limits

| Area | Kiri position |
| --- | --- |
| Single host | Native fit: one daemon on the host kernel (Linux) or one small VM (macOS) |
| Compose stacks | Supported; use `-p <project>` on shared hosts |
| Multi-node orchestration | Not a scheduler; use k3s/Kubernetes separately if needed |
| CRI for kubelet | No; `kiri k8s` is a bundled single-node k3s, not a CRI backend |
| Hostile-code sandbox | No; containers share the kernel |
| GPU workloads | Not supported |
| Rootless | No on Linux; the `kiri` group is root-equivalent |

## Host baseline

1. Dedicated non-root deploy user; membership in `kiri` only for accounts that may run root-equivalent containers.
2. `kiri.service` enabled, engine reachable through the `kiri` context.
3. Firewall: only the intended application ports; do not expose the engine socket or admin panels.
4. Directory contract: app at `/srv/<project>`, data in named volumes, secrets in root-readable env files outside the repo.
5. Log rotation for containers and host services; disk alerts before volumes fill.
6. Time sync and a working DNS resolver; container DNS depends on the host.

## Deployment topology

| Pattern | Use when | Notes |
| --- | --- | --- |
| Single Compose project | One app plus database/cache | `docker --context kiri compose -p <project> -f compose.yaml up -d` |
| Reverse proxy container | Several HTTP services on one host | Caddy/Traefik/nginx in its own Compose project or systemd unit |
| Host reverse proxy | Proxy already managed by systemd | Proxy reaches published ports on `127.0.0.1` |
| Kiri share | Temporary demo only | Public endpoint; require auth and release after use |
| k3s | Local multi-service orchestration | Verify current support in live docs; not a general cluster runtime |

Rules:

- Publish app ports on `127.0.0.1` when a reverse proxy is in front: `-p 127.0.0.1:8078:8078`.
- One project name per repo and environment: `<project>-prod`, `<project>-stage`.
- Pin image tags for production; never deploy `:latest` without a rollback tag.
- Healthchecks must exist before any rollout; a green container status is not a health claim.

## State and backups

Named volumes are the default for databases and uploads. Bind mounts are for code and config read-only where possible.

```bash
# Inspect volume location and usage
docker --context kiri volume ls
docker --context kiri system df

# Backup a named volume with a throwaway container
docker --context kiri run --rm \
  -v <project>_data:/data:ro \
  -v /srv/backups:/backup \
  alpine tar czf /backup/<project>-$(date +%F).tar.gz -C /data .
```

Rules:

- Back up the database with its native dump when possible, not only the volume files (SQLite WAL, Postgres WAL).
- Restore into a scratch volume and verify before touching production.
- Keep backups off the host; test restore on a schedule.
- Never run `compose down -v` on production.

## Observability

| Signal | Source |
| --- | --- |
| Container state | `docker --context kiri ps -a`, health status |
| Resource use | `docker --context kiri stats --no-stream` |
| Engine events | `kiri diag logs --errors -n 100` |
| App health | HTTP `/healthz` from the container or host |
| Host health | systemd, disk, memory, load, firewall |
| Rollout state | image tag and compose revision in `kiri.project.yaml` |

- Alert on: healthcheck failing, restart loop, disk > 80 %, memory pressure, certificate expiry.
- Logs go to the host's log pipeline; do not rely on `docker logs` as the only store.
- Run `kiri diag report --out <path>` before changing a failing engine.

## CI/CD and rollout

1. Build and tag immutably: `<app>:<git-sha>`; keep the previous tag.
2. Run the smoke gate from `templates/github-actions.yml` before deploy.
3. Deploy by pulling the pinned tag and recreating only the changed service:

```bash
docker --context kiri compose -p <project> -f compose.yaml pull app
docker --context kiri compose -p <project> -f compose.yaml up -d --no-deps app
```

4. Verify healthcheck and one real request, then move traffic.
5. Rollback by redeploying the previous tag; never rebuild the old image in a hurry.

## Upgrade and rollback

- Package upgrade does not restart the running engine; schedule `sudo systemctl restart kiri` in a maintenance window.
- Before upgrade: record `kiri.project.yaml`, image tags and `kiri diag report`.
- After upgrade: run the brief, smoke container and one workload check.
- If the new engine fails, reinstall the previous package version and restore the engine; containers may need recreation from Compose.

## Security hardening

- Treat `kiri` group membership as root on the host.
- Run untrusted images only inside a separate VM or a stronger sandbox; Kiri is not one.
- Secrets: env files with `0600`, never committed, never in Compose literals.
- Drop capabilities you do not need; keep `no-new-privileges` and `--read-only` where the app allows.
- Do not expose `/run/kiri/docker.sock` or `/run/docker.sock` over TCP.
- Do not put an admin panel behind `kiri share`.

## Incident runbook

1. `python3 <skill_dir>/scripts/kiri_brief.py` — stage and signals.
2. `kiri diag logs --errors -n 100`; `systemctl status kiri --no-pager`.
3. Identify one failing layer: host, engine, network, app, storage.
4. Apply one fix; re-run brief and healthcheck.
5. If rollback is safer than debugging, roll back the app tag first, then the engine.
6. Capture timeline, image tag, `kiri diag report` and the command results.

## Infrastructure anti-patterns

- One Compose project name for every stack on the host.
- `compose down` without `-p` on a shared host.
- `:latest` in production with no previous tag.
- Backing up only volume files while the database is running with WAL.
- Publishing databases or admin ports to the internet.
- Treating Kiri as a multi-node scheduler or a CRI runtime.
- Adding every deploy user to the `kiri` group.

## Checklist

- [ ] Engine healthy and context explicit
- [ ] Compose project name and pinned tags recorded
- [ ] Healthcheck passes and one real request succeeds
- [ ] Data volume and backup verified
- [ ] Logs and alerts reach the host pipeline
- [ ] Upgrade and rollback commands written down
- [ ] Firewall exposes only intended ports
- [ ] Secrets are outside the repo and mode `0600`

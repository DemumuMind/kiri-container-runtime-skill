# Kiri CLI reference — pattern snapshot from the last audit

Patterns, not truth. Resolve the current verb list and platform matrix with
`python3 <skill_dir>/scripts/kiri_facts.py` and the `cli_docs`/`features_docs`
URLs it returns. The local `kiri --help` is the final check for a Linux host.
Two classes of commands:

1. **Docker verbs** — `kiri run`, `kiri ps`, `kiri exec`, `kiri logs`, `kiri build`, `kiri compose`, `kiri pull`, `kiri images`, etc. The `kiri` binary sets `DOCKER_HOST` to Kiri's socket, clears `DOCKER_CONTEXT`, then executes the Docker CLI. They accept normal Docker flags.
2. **Kiri-native verbs** — the rest of the list below.

## Verb map from `kiri --help` (Linux, last audit)

```text
kiri COMMAND            Docker's commands on Kiri: run, ps, exec, logs, stop, rm,
                        images, pull, build, compose, ...
kiri start              start Kiri after a Stop (the window's Start)
kiri engine start | stop | restart | status [--json]
                        start, stop, restart or inspect Kiri's engine
kiri daemon             the engine; serves the Docker Engine API on Kiri's socket
kiri bridge [--socket PATH]      WSL2 endpoint of kiri-win.exe
kiri ui [--start] [--view containers|images|volumes|networks|builds]
                        the window
kiri build-with [docker|kiri|status]
                        which builder plain `docker build` uses
kiri builder [use forge|buildkit | check | update]
                        which builder `kiri build` uses; Forge updates
kiri forge [check | update | ARGS...]
                        Forge (kiri-forge) updates and standalone CLI
kiri domains [set [--http N] [--https N] | reset]
                        the *.kiri.local routers' ports
kiri storage [status | reclaim]
                        storage location, disk usage, VM disk reclaim
kiri registry [insecure|mirror] [list | add X... | remove X...]
                        daemon.json insecure registries and Docker Hub mirrors
kiri scan [--json] [--history] <image>
                        known vulnerabilities in an image, via Grype
kiri update --check | --forge [-y|--yes]
                        check for a newer Kiri or update Forge
kiri doctor [--json]    whether Kiri works here, and what to run when a part doesn't
kiri diag logs [-f] [--ui|--engine|--cli] [--errors] [-n N]
kiri diag report [--out PATH] [--send]
kiri PORT [NAME]        share a local port; same as `kiri share PORT`
kiri share PORT|CONTAINER [--name N] | share login | logout | status
                        share reserve NAME | names | release NAME
kiri k8s start [--use] | stop | status | delete | set [--lan on|off] [--tls-san NAME,...] [--port N] [--version TAG|default] [--k3s-arg ARG]... [--clear-k3s-args]
kiri usb [list] | attach DEVICE | detach DEVICE | helper remove
kiri machine create NAME [--distro D] | list | shell NAME | stop | delete NAME
kiri raw run [--rm] [-e KEY=VALUE]... IMAGE [COMMAND...]
kiri raw pull IMAGE | raw images | raw rmi IMAGE...
```

`kiri setup`, `kiri import`, `kiri bench` and `kiri boot` are platform-specific
(Mac-oriented). Do not infer them from the Linux help text.

## Docker verbs in practice

Run a short-lived container:

```bash
kiri run --rm alpine echo hello
docker --context kiri run --rm alpine echo hello
```

Both forms are equivalent when no `DOCKER_HOST` overrides the context. Prefer the explicit `--context kiri` form in scripts so the target engine cannot drift.

Long-lived service with published port:

```bash
kiri run -d --name web -p 8080:80 nginx:alpine
kiri ps
kiri logs -f web
kiri exec -it web sh
kiri stop web && kiri rm web
```

Compose (up/down/ps/logs/exec):

```bash
kiri compose -f <skill_dir>/templates/compose-smoke.yaml up -d
kiri compose -f <skill_dir>/templates/compose-smoke.yaml ps
kiri compose -f <skill_dir>/templates/compose-smoke.yaml logs
kiri compose -f <skill_dir>/templates/compose-smoke.yaml down
```

Builds have two paths in the current release:

- `kiri build` uses **Forge** by default; `kiri builder use buildkit` switches back.
- `docker build` / `docker buildx build` uses BuildKit in a Kiri container.

```bash
kiri build -t myapp .
kiri builder              # Forge vs BuildKit for `kiri build`
kiri builder use buildkit # switch `kiri build` back to BuildKit
kiri build-with           # which builder plain `docker build` uses
kiri build-with kiri      # force plain `docker build` onto Kiri's builder
```

When a candidate image must be runnable after a `docker build`, add `--load` and verify with `docker image inspect`, because BuildKit's docker-container driver can leave the result in cache.

## Native verbs worth knowing

- `kiri doctor --json` checks the install; `kiri engine status --json` inspects the engine without waking a sleeping VM.
- `kiri scan <image>` scans an image with Grype; `kiri registry` edits insecure registries and mirrors; `kiri storage reclaim` frees disk space.
- `kiri share 3000` exposes a local port at a random `runkiri.cloud` address; `--name myapp` uses a reserved name. `share status --json` reports active shares. This is a public endpoint — do not expose a service with credentials or an unauthenticated admin panel.
- `kiri k8s start --use` starts a single-node k3s cluster in one container, ready in about 20 seconds, and installs a `kiri` kubectl context. It is not a CRI runtime for an external kubelet.
- `kiri machine create dev --distro ubuntu` creates a long-lived Linux machine; `machine shell dev` opens a shell in it.
- `kiri diag logs --errors -n 50` shows warnings and errors from the engine and CLI. `kiri diag report --out <path>` collects a redacted bundle; `--send` also uploads it.
- `kiri update --check` reports the installed Kiri version and available updates; `kiri update --forge` updates Forge separately.

## Unsupported or absent on Linux

- GPU passthrough is not implemented.
- Kiri is not a CRI runtime; `kiri k8s` is a bundled k3s, not a general kubelet backend.
- The `kiri` group is root-equivalent — treat it like the old `docker` group.

Detailed flags live in the local Docker CLI help (`kiri run --help` prints `docker run` help). Current feature matrix: the `features_docs` URL from `kiri_facts.py`; do not treat this file as the authority.

# Container build and disk hygiene for Kiri projects

Use this when a Kiri-hosted service repeatedly rebuilds, writes a large database, or must stay
bounded on a small VM. The Docker CLI is only the client; build and runtime limits are set by the
Dockerfile, Compose file and the Kiri daemon.

## Build stage

- Add a `.dockerignore` before optimizing the Dockerfile. Exclude `.git`, `target`, `data`,
  `*.sqlite3*`, `*.log`, `.env`, `.env.*`, local caches, exports and session artifacts. The build
  context then stops shipping gigabytes the image never uses.
- Pin the Dockerfile frontend and use BuildKit cache mounts for package-manager state when building with `docker build` / `docker compose build`. `kiri build` uses Forge by default in 0.3.0; Forge reads the folder in place and its cache behavior is not BuildKit's. Check `kiri builder` and switch with `kiri builder use buildkit` when you specifically need BuildKit:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM rust:1-slim-bookworm AS builder
WORKDIR /src
ENV CARGO_INCREMENTAL=0 CARGO_PROFILE_RELEASE_DEBUG=0 CARGO_TARGET_DIR=/target
RUN --mount=type=cache,target=/root/.cargo/registry \
    --mount=type=cache,target=/root/.cargo/git \
    cargo build --release --features tui --locked && strip /target/release/pvh
```

- Copy the final binary from `CARGO_TARGET_DIR`, not the default in-tree `target/`. Keep the final
  stage to the binary, CA certs, config/JSON assets and the auxiliary binary the product actually
  runs. Remove downloaded archives in the same `RUN` that installs them, otherwise the archive
  stays in the image layer forever.
- Prefer canonical product env names (`PVH_*`, or the project's real prefix) in the final image;
  keep a legacy alias only in the application's env resolver, not duplicated in the image.
- Add OCI labels with title and source so the artifact identifies itself.

## Runtime limits

Bound the service in Compose. Use the `logging` block; old-style `log_driver`/`log_opt` keys fail
current Compose schema validation.

```yaml
services:
  app:
    restart: unless-stopped
    init: true
    mem_limit: 512m
    cpus: 1.0
    pids_limit: 128
    stop_grace_period: 10s
    security_opt:
      - no-new-privileges:true
    logging:
      driver: json-file
      options:
        max-size: 10m
        max-file: "3"
```

Keep named volumes for state, but audit them: a crawler that stores raw gzip bodies can grow a
SQLite file many times larger than the code. Bound or prune reproducible raw bodies; keep only
parsed links and metadata.

## Verification

1. Render and validate the Compose file with explicit vars; do not accept warnings about blank
   image args as a green gate.
2. Build through the project's engine wrapper — `DOCKER_HOST=unix:///run/kiri/docker.sock docker compose -p <project> -f <file> build` when the repo keeps all state local, otherwise `docker --context kiri compose ...`. `kiri build` uses Forge and `docker compose build` uses BuildKit; check `kiri builder` before attributing cache behavior. BuildKit writes client-side ref metadata under `~/.docker/buildx/refs`; after an optimization-only BuildKit smoke, purge the project's refs again and re-list Kiri objects, because the build recreates them. Forge has no BuildKit refs to purge.
3. Start, wait for health, and probe the real port: `/healthz` or the product's own smoke route.
4. Inspect the running container for the limits you declared (`HostConfig.Memory`, `NanoCpus`,
   `PidsLimit`, `LogConfig`) and record the image size.
5. If the task was optimization only, tear down the smoke container, image, volume and network
   afterwards and re-list Kiri objects. Report the numbers you observed, not the intended limits.

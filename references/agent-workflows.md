# Agent workflows: create, test, debug, optimize

One planner, four reusable loops. Each loop starts from the same live facts and
the same explicit engine context, and ends with a verification gate.

```bash
python3 <skill_dir>/scripts/kiri_workflow.py --task create --project .
python3 <skill_dir>/scripts/kiri_workflow.py --task test --project . --image app:test --command "pytest -q"
python3 <skill_dir>/scripts/kiri_workflow.py --task debug --project .
python3 <skill_dir>/scripts/kiri_workflow.py --task optimize --project . --image app:candidate
```

The planner returns JSON with `signals`, ordered `steps` (each with a `gate`) and
`verification`. The `create` task also returns `mode` and `blockers`. It never
runs commands or edits the project. Use `kiri_brief.py` first when host state is
unknown.

## Create

Goal: a project that starts on Kiri with a recorded, repeatable contract.

1. `kiri_workflow.py --task create` → read `steps`, `mode` and `blockers`.
2. `kiri_apply.py --project . --mode auto` → inspect `mode`, `blockers`, `artifacts`.
3. Resolve only the blockers the plan names (image, port, compose path,
   migration target). For `adopt`/`migrate` without a detected compose file,
   pass `--compose`; never use the generated overlay as a substitute for a
   missing existing compose. For `migrate`, pass `--migration-target`.
4. `kiri_apply.py ... --write` → record `kiri.project.yaml`.
5. Build and start with an explicit `-p <project>`.
6. Gate: `compose ps` shows the expected services and the brief is no longer
   `install_required` or `engine_stopped`.

Do not rewrite an existing compose file. For `adopt`, use the detected compose
file; for `greenfield`, use the generated `docker-compose.kiri.yaml`.

## Test

Goal: prove the built image, not just the build log.

1. Build a runnable candidate: `docker --context kiri build --load -t <image> .`.
   `--load` is required when the BuildKit docker-container driver is in use.
2. Confirm the image exists: `docker --context kiri image inspect <image>`.
3. Run the suite in a fresh container: `docker --context kiri run --rm <image> <test command>`.
4. If the project has a test service, use `compose -p <project> run --rm test`
   and tear it down afterwards.
5. Gate: test command exits 0 and the image inspect returns one record.

Never put secrets in the image or command line. Pass them as runtime environment
from the operator's secret store.

## Debug

Goal: identify the failing layer before changing configuration.

1. `kiri_brief.py` → `stage`, `signals`, `risks`.
2. `docker --context kiri ps -a` → identify the service and restart state.
3. `docker --context kiri logs --tail 200 <service>` → first real error.
4. `docker --context kiri exec -it <service> sh` only when logs are insufficient.
5. `kiri diag logs --errors -n 100` → engine and CLI errors.
6. `docker --context kiri stats --no-stream` → CPU, memory and I/O.
7. `kiri diag report --out <path>` before deeper changes.

Gate: one layer (host, engine, network, app, storage) is named, one fix is
applied, and the brief is re-run. Do not run `compose down` on a shared host
without a project name.

## Optimize

Goal: improve a measured property, not a feeling.

1. `kiri builder` → record whether `kiri build` uses Forge or BuildKit.
2. Build the candidate:
   - `kiri build -t <image> .` for Forge;
   - `docker --context kiri build --load -t <image> .` for BuildKit.
3. `docker --context kiri image inspect <image>` → size and layers.
4. `docker --context kiri stats --no-stream` → CPU, memory, I/O.
5. `kiri scan --json <image>` → known vulnerabilities.
6. `docker --context kiri system df` → reclaimable disk.
7. Change one variable (base image, layer order, cache mount, limits) and repeat.

Gate: the before/after numbers are recorded and the image still passes the test
loop. Keep the previous tag for rollback.

## Shared rules

- Use `docker --context kiri` explicitly; `DOCKER_HOST` overrides contexts.
- Name every Compose project with `-p`.
- One change per iteration, then re-run `kiri_brief.py`.
- Never commit `.env` or real tokens; use `kiri_secrets.py` locally and the
  workflow `GITHUB_TOKEN` in CI.
- Tear down smoke containers and keep no orphan networks.
- A command that was not run is not verification.

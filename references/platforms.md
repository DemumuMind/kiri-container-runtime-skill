# Platform matrix and Linux caveats

Source of truth: the live `cli_docs` and `features_docs` URLs returned by
`<skill_dir>/scripts/kiri_facts.py`, plus the local `kiri --help`. The table
below is verified on Linux at the last audit; use the live docs for macOS and Windows.

| Capability | Linux (last audit) | Notes |
|---|---|---|
| Docker verbs (`run`, `ps`, `exec`, `logs`, `build`, `compose`, `pull`, `images`) | yes | `docker --context kiri` or `kiri ...` |
| `kiri start` / `kiri engine start\|stop\|restart\|status` | yes | Engine lifecycle; `--json` for status |
| `kiri doctor` | yes | Install diagnosis; `--json` |
| `kiri scan` | yes | Grype image scan; `--history`, `--json` |
| `kiri registry` | yes | Insecure registries and Docker Hub mirrors |
| `kiri storage` | yes | Storage location and reclaim |
| `kiri domains` | yes, help present | Local-name routing is documented primarily for macOS; verify live docs |
| `kiri share PORT` | yes | Public endpoint; require auth and release it |
| `kiri k8s` | yes | Single-node k3s; not a CRI backend |
| `kiri usb` | list, attach, detach | USB support also exists on macOS and Windows; verify live docs |
| `kiri machine` | create, list, shell, stop, delete | Long-lived Linux machine |
| `kiri ui` | full x86-64 package | `--view containers\|images\|volumes\|networks\|builds` |
| `kiri setup` | no | macOS setup path |
| `kiri import`, `kiri bench`, `kiri boot` | not in Linux help | Mac-oriented; do not infer from Linux |
| `kiri update --check` | yes | Reports installed Kiri version; `--forge` updates Forge separately |
| `kiri build-with`, `kiri builder`, `kiri forge` | yes | `kiri build` uses Forge by default; `docker build` uses BuildKit |
| `kiri raw` | yes (testing) | Separate guest, no daemon |

## Platform notes

The Linux package is a `.deb` or `.rpm`; the full package includes the Docker
CLI, Compose and buildx. Do not assume a verb behaves the same on macOS or
Windows just because it appears in the Linux help. Resolve the live platform
table before building a workflow around `kiri import`, `kiri setup`, or any
other host-specific feature.

## Mac-specific notes (for context only)

On Mac, Kiri boots a small Linux VM with Apple's Virtualization framework and
talks to a Rust agent over vsock. The VM returns unused memory and sleeps when
idle. Container files are visible in Finder under `~/Kiri`. amd64 images run
through Rosetta. Local names such as `<name>.kiri.local` and HTTPS from Kiri's
own CA are Mac features. None of that applies to Linux hosts, where containers
run on the host kernel.

## Known cross-platform issues

- `docker build --add-host name:host-gateway` can fail with the docker-container BuildKit driver. On Linux use the bridge gateway address (`172.18.0.1` by default) or `DOCKER_BUILDKIT=0`.
- GPU support is absent on every platform.
- A `kiri`-group member is root-equivalent on Linux. On Mac, all containers share one VM; that VM is a real wall against the host, but containers inside it are not isolated from each other beyond normal Linux primitives.
- `kiri build` uses Forge by default; plain `docker build` still uses BuildKit. Check `kiri builder` before relying on BuildKit cache behavior.

# Changelog

Notable changes to this sandbox (called claudecontainer before the harness split).
Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Entries marked **rebuild** touch a file baked into the image - run `./build.sh` before
the change takes effect.

## Unreleased

### Added

- **git-over-SSH through the proxy** (**rebuild**): direct outbound :22 stays firewalled,
  but `entrypoint.sh` now writes a system ssh config (`/etc/ssh/ssh_config.d/agentcontainer.conf`) pinning every non-loopback ssh connection to the loopback
  egress proxy via a `ProxyCommand` helper (`image/ssh-proxy-connect.py`: HTTP CONNECT +
  raw relay). The mitmproxy addon already allowlisted CONNECTs by host and port, so SSH
  enforcement is unchanged - a target becomes reachable once an allowlist entry opens
  port 22 for it (`github.com:22`; ports are global, the domain check still applies) -
  and each connect is logged like any other flow. SSH stays end-to-end encrypted (the
  proxy tunnels bytes; `--inspect` can't and needn't decrypt it). Keys and known_hosts
  are the user's: mount them in with `run.sh --mount <key>:<same path>:ro` (the
  generated ssh config adds `IdentityFile ~/.ssh/id_{ed25519,ecdsa,rsa}` so a key
  at the session `$HOME` is offered - ssh's default identity list would otherwise
  only look in the passwd home `/home/dev`). ssh to loopback addresses (a nested
  container's published port on 127.0.0.1) bypasses the proxy. No new flags;
  no `run.sh`/`run.ps1` change.

- `--add-host NAME:IP` (repeatable) and `EXTRA_HOSTS` in `config/run.local.sh` /
  `config/run.local.ps1`: appends entries to the **container's** `/etc/hosts` via docker
  `--add-host`, for names the DNS the container inherits doesn't resolve - e.g. a
  corporate VPN's DNS knows the company's domains but not your own domain served by a
  local k8s box (the host's hosts file and split-DNS setup are never consulted from
  inside the container's network namespace). IP may be IPv4, IPv6, or docker's
  `host-gateway`; same name twice, the later entry wins. Name pins, not a resolver: the
  container's `resolv.conf` stays as it is, and the domain still needs an
  `allowed-domains.txt` entry to be reachable. `run.sh`, `run.ps1` and `doctor.py`
  updated together. No rebuild.

- `examples/` - optional starting-point configs for the harnesses themselves
  (`claude/settings.json`, `opencode/opencode.jsonc`, `hermes/config.yaml`):
  permission/allowlist rules following the sandbox model - local file and shell
  work free, sandbox-tampering denied, MCP writes asking, read-only MCP verbs
  allowed after pattern review - plus a stricter variant per tool. Docs only:
  nothing reads or installs them, and no rebuild.

### Changed

- `run.sh --allow-container` on macOS: the missing-socket refusal now explains the
  Docker Desktop situation instead of just naming a path that never exists there by
  default - `~/.docker/run/docker.sock` is a proxy a container can't bind-mount, and
  enabling "Allow the default Docker socket to be used" makes the canonical
  `/var/run/docker.sock` check pass, with Docker Desktop mounting its VM's own daemon
  socket for the flag (root-equivalent over the VM, not over macOS). `docs/macos.md`
  and `README.md` corrected to match: the flag works on a Mac with that setting, it
  was never fundamentally impossible. No rebuild.

- `--allow-container` now overrides the nested-Docker flags instead of refusing the
  combination. A `WITH_DOCKER=1` default in `config/run.local.sh` made
  `--allow-container` unusable - the standing default and the one-shot host-socket
  session were mutually exclusive, with no per-session escape. Passing
  `--allow-container` is deliberate either way, so it now wins: `run.sh`/`run.ps1`
  print a notice and boot the session unprivileged with the host socket mounted,
  no nested `dockerd` (`--with-docker`/`--sysbox` included). No rebuild.

- `--env-file`/`--env`: the refused-name list now also covers the interpreter startup
  hooks `PYTHONPATH`, `PYTHONSTARTUP`, `PERL5OPT` and `PERLLIB` (`PYTHONHOME` too, see
  below) - docker hands the env file to `entrypoint.sh`'s root phase too, which runs
  `python3` for `--trust-workdir`, so these can load agent-planted code as root just
  like `LD_*`/`OPENSSL_*` did (the perl names are defence in depth: nothing in the root
  phase runs perl today). And an env file inside the mounted project directory is now refused outright
  instead of only warned about: the session can rewrite it and docker feeds the rewritten
  file to a later session's root startup phase. `run.sh`, `run.ps1` and `doctor.py`
  updated together. No rebuild.

- `--trust-workdir`'s root-phase `python3` now runs with `-I` instead of `-P`, and
  `PYTHONHOME` joins the refused env names (`run.sh`, `run.ps1`, `doctor.py`,
  `tools/flowaudit.py`). `-P` still honoured `PYTHONHOME`/`PYTHONPATH`, so an env file
  pointing `PYTHONHOME` into the project made root load agent-planted stdlib modules;
  `-I` ignores every `PYTHON*` variable. **rebuild**

- `.gitattributes` added - `docs/windows.md`'s "Line endings" section has always
  listed it as one of the three CRLF defenses, but the file never existed. It does
  what the doc promises: `* text=auto eol=lf` plus `*.ps1 text eol=crlf`, so a
  Windows checkout with `core.autocrlf=true` can no longer convert shell scripts,
  `harness.conf` or the allowlists to CRLF before the Dockerfile's CR-strip even
  sees them. No rebuild.

### Added

- **macOS is a documented host.** `build.sh`, `run.sh`, `doctor.py` and `tools/` run
  unchanged on the Mac and the container runs in Docker Desktop's Linux VM. `README.md`
  Requirements and the new `docs/macos.md` say what differs there: Docker Desktop only
  shares `/Users`, `/Volumes`, `/private` and `/tmp` with its VM, sysbox can't be
  installed into that VM, `--allow-container` needs Docker Desktop's "Allow the default
  Docker socket to be used" setting (the flag then mounts the VM's daemon socket, not one
  on macOS), `--loopback-socket` is Linux-only, and `--host-network`
  shares the VM's namespace while skipping the nftables firewall. `doctor.py` no longer
  calls Darwin an unsupported host: it reports the host plus those VM caveats, phrases a
  daemon that isn't answering for Docker Desktop (no `systemctl`, no `docker` group),
  treats a missing `sysbox-runc` as expected there as it already did on Windows, and warns
  when the session project sits outside the default shared folders. No rebuild.

- `run.sh --trust-workdir` (and `run.ps1`): stops the "trust this folder?" prompt from
  resetting every session. Claude Code keeps that answer as
  `projects["<path>"].hasTrustDialogAccepted` in `~/.claude.json`, which is a `staged`
  file without `--allow-config` - the copy is writable in the container, but the answer
  is discarded on exit, so every fresh folder asks again. Mounting the file rw would let
  a session persist the rest of it (personal MCP servers, permission grants) into the
  host's own `claude`, so instead `entrypoint.sh` sets only that one flag - for the
  session's folder, resolved by `run.sh` to the git repo root (the main checkout in a
  worktree, `$PWD` outside a repo) - in the container's copy, which stays discarded.
  Which file and key is harness-specific, so it's a new `harness.conf` key,
  `trust=<staged file>:<json path with {} for the folder>` (only `claude` has one;
  `harnesses/README.md`), read by all three readers. Ignored, with a warning, together
  with `--allow-config` (there the answer persists on its own) and for a harness without
  a `trust` entry. Trade-off to know: the session never sees the dialog's list of what
  the folder's settings grant, since the dialog never appears. **rebuild**
  (`image/entrypoint.sh` + `harnesses/claude/harness.conf`).

- **rebuild** `claude-sandboxed`: a read-write `--mount` that is a Unix socket turns on
  `allowAllUnixSockets`, so sandboxed Bash can connect to it (before, seccomp blocked
  `socket(AF_UNIX)` and only `allowWrite` was set). Docker/containerd sockets stay denied
  unless Docker was requested. Needed for Agent-Fleet's Orca CLI proxy.

- `tools/flowaudit.py`: scheduled LLM security analysis of the `--proxy-logs`
  session logs. `flowaudit` starts one headless sandbox session
  (`run.sh --harness opencode -- run --auto <prompt>`) per batch: the audited
  session logs are mounted read-only, `flowlog.py` is mounted into the
  container so the agent can drill past the pre-computed digest
  (summary/hosts/errors/denies), and the prompt template
  (`config/flowaudit-prompt.md`, gitignored, seeded from the `.example`) tells
  it to write `report.md` ending in `VERDICT: clean|suspicious|malicious`.
  Each run lands in `~/.local/state/agentcontainer/audits/<UTC ts>/`
  (prompt.md, digest.txt, run-output.txt, meta.json, report.md); the audit's
  own proxy logs go to `audits/session-logs/` via `--proxy-logs=`, so an audit
  never audits itself. `state.json` tracks audited sessions, so a plain
  `flowaudit` (cron / systemd timer) only covers new ones; `list` shows the
  audit state, `--dry-run` builds the digest without a container, `--model`
  picks the model, `--env NAME[=VALUE]` passes the model provider's key (or
  any other variable) into the analysis session, `--max-sessions N` caps one
  batch to the N oldest pending sessions (default 20) so a backlog drains
  batch by batch instead of overloading one analysis session; on `--timeout`
  the still-running container is stopped by its `agentcontainer.audit` label.
  Exit code 0 clean, 1 findings, 2 run failed - what cron mail and
  `OnFailure=` alert on. Stdlib Python, host-side, not in the image.
  No rebuild.
- `tools/flowaudit.py suggest`: allowlist suggestions from the flow logs. Host-side
  aggregation of every deny event (per host+port: denial count, sessions, methods,
  first/last, plus whether the host is already in the baked allowlists - then it
  can only be a session `--allow-list` override), triaged by a headless session
  with flowlog drill-down. Writes `suggestions.md` + `suggestions.txt`
  (`ALLOW`/`KEEP-DENIED`/`REVIEW`/`OVERRIDE`); flowaudit parses the latter into a
  mergeable `suggested-allowed-domains.txt` and never edits `config/allowed-domains.txt`
  itself - merging and rebuilding stay the operator's call. Prompt template
  `config/flowallow-prompt.md` (seeded from the `.example`). Exit 0 nothing to add,
  1 suggestions pending, 2 failed. No rebuild.
- `doctor.py`: a setup check for the host, for the "why won't this start" case.
  `./doctor.py [harness...]` (or `--all`) reads the same config `run.sh` reads -
  `config/run.local.sh` (sourced the way `run.sh` sources it),
  `harnesses/<name>/harness.conf`, the docker env file, the allowlists - and asks docker
  what it knows (daemon reachable, image present and newer than its inputs, sysbox
  registered, rootless/Podman affecting the UID remap). Findings are split into what
  would stop a session (image not built, `ENV_FILE` pointing at a missing file,
  `CONTAINER_UID=0`, a `CA_CERTS` entry that isn't a file, `~/.claude.json` being a
  directory, an env file setting a reserved name like `HTTPS_PROXY`) and what is worth
  fixing (a stale image, a typo'd setting in `run.local.sh`, an `EXTRA_MOUNTS` source
  that no longer exists, `*.example.com` in an allowlist, a 644 env file, CRLF config
  files), each with the command that fixes it. `--fix` does the safe repairs: seed
  `config/allowed-domains.txt`/`config/extra-setup.sh` from their `.example`, create the
  harness's state dirs and staged files, chmod 600 the env file, chmod +x the scripts.
  `--quiet` shows only the problems, `--json` is for scripting. Exit code 0 unless
  something blocks a session (`--strict`: also on warnings). Stdlib Python, host-side
  only: it never starts a container and never writes without `--fix`. No rebuild.
- `run.sh`/`run.ps1` run without a TTY when stdin or stdout isn't a terminal (`docker
  run -i` instead of `-it`). An SDK or ACP client driving the harness over pipes
  (`claude --output-format stream-json`, `opencode acp`, `claude -p` in a script) now
  gets clean stdout, stderr apart, and stdin's EOF. Before, `docker run -t` refused to
  start without a terminal. Interactive use is unchanged. No rebuild.
- `--env` variables are visible to Claude Code's Bash sandbox (`claude-sandboxed`); only
  `--env-file` names (secrets) stay hidden from shell commands. `run.sh` passes the
  env-file names separately as `AGENTCONTAINER_SECRET_ENV_KEYS`; without it (older
  `run.sh`) every name is hidden as before. **rebuild** (`entrypoint.sh`,
  `claude-sandboxed`).
- `run.sh`/`run.ps1` **`--sink <dir>`** (or `$SINK_DIR` in `run.local.sh`/`run.local.ps1`):
  records each finished session as a queryable result under `<dir>`, instead of leaving
  only the raw terminal transcript. On session end the run script writes
  `<dir>/<session>/record.json` (git delta: commits made, files changed, diffstat, exit
  code, timing, harness, proxy-log dir) and `<dir>/<session>/changes.patch`, and appends a
  one-line summary to `<dir>/index.jsonl`. The session id is the `fleet.session` docker
  label when present (so Agent-Fleet's `fleet session show <SID>` finds it), else a
  timestamped id. The record is written by the run script *after* the container exits, so
  it reflects what the agent actually committed - not something the agent wrote about
  itself. Off by default; the default (no `--sink`) path is unchanged (`exec docker run`).
  Host-side only: no new sandbox egress, no change to `entrypoint.sh`. New host-side
  collector `tools/sessionlog.py` (stdlib Python, runs on the host, not in the image).
  No rebuild. `run.ps1` mirrors the flag but is not exercised on Windows here.
- `run.sh`/`run.ps1` **`--env NAME=VALUE`** (repeatable): one variable for this session,
  same name rules as `--env-file` (the sandbox's own names are refused), kept through the
  drop to `dev` via `AGENTCONTAINER_ENV_KEYS`. No rebuild.
- `run.sh` **`--loopback-socket PORT:SOCKET`** (repeatable) *(needs rebuild)*: makes
  `127.0.0.1:PORT` inside the container a byte-for-byte forward to the host Unix socket
  `SOCKET` (new `image/loopback-forward.py`, started by `entrypoint.sh` as `dev`). For
  tools that report to a fixed loopback port; Agent-Fleet uses it for Orca's agent status
  hooks. Adds no egress route - the far end of the socket decides what it accepts.
  Refused with `--host-network`. Linux only: `run.ps1` refuses it.
- Hermes *(needs rebuild)*: `hermes-session` honours **`HERMES_SESSION_OVERLAY=<dir>`**:
  `<dir>/plugins/*` are linked into the session's plugins dir next to the shared ones,
  and `<dir>/config.yaml` is merged into a session copy of the shared `config.yaml`
  (mappings recursively, lists by appending, comments kept). The host's `~/.hermes` is
  untouched. Agent-Fleet uses it to enable Orca's status plugin per session.
- `--inspect` now logs WebSocket traffic too *(needs rebuild)*: `inspect-proxy.py`
  enforced the allowlist on WS upgrades (CONNECT + the upgrade GET) but never logged
  the messages, so WS payloads silently bypassed the JSONL flow log. New
  `websocket_start`/`websocket_message` hooks write one `websocket` record per
  upgraded connection (`tools/flowlog.py` counts it like a connect) plus one
  `ws_message` record per message - direction, opcode, and the body redacted like
  HTTP bodies: text frames through `redact_body` (JSON messages included), binary
  frames as a byte count only.

### Fixed

- `run.ps1 --mount` (and `EXTRA_MOUNTS`): a UNC host path in a `host:container[:ro]`
  spec (`--mount \\wsl.localhost\Ubuntu\home\me:/data`) passed the spec regex and the
  `Test-Path` check, then died inside the Docker daemon with an opaque error - the
  documented UNC refusal only fired for bare specs (by accident, via the container-path
  translation) and for the project directory. `Add-MountSpec` now refuses any UNC host
  part with the same wording as the project-directory refusal. No rebuild.
- `run.ps1 --allow-list` / `--ca-cert` / `--proxy-logs=<path>`: those refusals didn't
  cover these flags - a UNC path passed `Test-Path` and died in the Docker daemon the
  same way (or, for `--proxy-logs`, in the container-path translation). The refusal now
  lives in `Add-Bind`, the single choke point every bind mount passes through, with the
  flag named in the message. No rebuild.
- `run.ps1 --allow-config`: the harness.conf `config` entries were not mounted at all,
  so a config outside the harness's state dirs (opencode's `~\.config\opencode`) was
  simply absent from the session - it now mounts them read-write like `run.sh` does.
  No rebuild.
- `image/entrypoint.sh` *(needs rebuild)*: `ALLOW_CONTAINER=1` without a Docker socket
  actually mounted (a hand-rolled `docker run` with a stale env instead of `run.sh`)
  died in the `stat /var/run/docker.sock` group lookup - `set -e` gave no context
  for why the entrypoint exited. It now checks the socket is there first and
  refuses to start with a clear error.
- `run.ps1` git-worktree mount: the git-dir validation checked `HEAD` and `objects`
  but not the `refs` directory, so a git dir with a missing `refs/` mounted read-write
  on Windows where `run.sh` warns and skips. It now requires `refs` too, and an empty
  `<gitdir>/gitdir` back-link file no longer crashes on the null read - it degrades to
  the same warning as `run.sh`. No rebuild.

### Changed

- opencode harness: upgraded to **OpenCode 2** (`npm install -g @opencode/cli`; the
  `opencode-ai` package is the V1 line and stays at 1.19.x). **rebuild**. No mount or
  allowlist changes: V2 reads the same config/state locations (`~/.config/opencode`,
  `~/.local/share/opencode`), still talks to `opencode.ai`/`models.opencode.ai`, and
  `OPENCODE_DISABLE_AUTOUPDATE` (the install.sh wrapper) is still honoured. V1 config
  files keep working unmodified; only custom V1 plugins and server-API integrations
  need porting. The default command is now `opencode --standalone`: V2's CLI otherwise
  starts a *background service* and writes `service.json` into `~/.config/opencode` -
  a write into the read-only config mount that fails with EROFS (a private in-process
  server is also the right fit for a `--rm` container). Behavior note: V2 allows access outside the project directory by
  default (V1 prompted first) - still confined to the container's mounts, but see the
  `external_directory` permission in `harnesses/opencode/harness.conf` to restore the
  prompt. V2's CLI talks to its background service over loopback HTTP; `entrypoint.sh`
  already excludes loopback from the proxy env (now also `::1`, per V2's docs).
- `claude-sandboxed` (Bash sandbox) *(needs rebuild)*: **read-write extra mounts are
  writable from sandboxed shell commands.** `run.sh`/`run.ps1` pass the container paths
  of the read-write `--mount`/`EXTRA_MOUNTS` entries as `AGENTCONTAINER_RW_MOUNTS`;
  they become `sandbox.filesystem.allowWrite` and `permissions.additionalDirectories`.
  Before, only `$PWD` was writable and rw mounts behaved read-only in Bash.
- `claude-sandboxed` (Bash sandbox) *(needs rebuild)*: **`docker` works in sandboxed
  shell commands with `--allow-container` or `--with-docker`/`--sysbox`.** The socket
  paths are no longer denied, Unix sockets are allowed (`allowAllUnixSockets`) and
  `~/.docker` is writable. Before, those flags were unusable from Bash with the default
  sandbox on. Docker is root over the daemon's host, so these sessions are no longer
  contained by the Bash sandbox - which those opt-in flags already implied. Without
  them nothing changes.

- `run.sh`/`run.ps1`: **git worktrees work inside the container.** When `$PWD/.git` is
  a file (a `git worktree`), the main repo's git dir (`git rev-parse --git-common-dir`)
  is mounted read-write at its own path; before, git inside the container found no
  repository. Read-write is required (commits write objects and refs), so a session in
  a worktree can also change the main repo's refs and `.git` (hooks, config - the same
  exposure a plain repo's `$PWD/.git` has); the main working tree stays unmounted. The
  mount happens only when git's back-link (`<common>/worktrees/<name>/gitdir`) points at
  this worktree's `.git`: the `.git` file and `commondir` are writable by an earlier
  session and could otherwise point the next session's mount at `$HOME`. No rebuild.
- `run.sh`/`run.ps1` **`--`**: ends the run script's own flags; everything after it is
  forwarded to the harness verbatim, including positional args (`run.sh -- "fix the
  bug"`) that would otherwise replace the harness command, and args that look like run
  script flags. **rebuild** (`image/entrypoint.sh` strips the `--`).
- `run.sh`/`run.ps1` **`--label key=value`** (repeatable): docker label on the session
  container, metadata only - lets an orchestrator (Agent-Fleet) find its sessions with
  `docker ps --filter label=...`. No rebuild.
- `doctor.py` on a Windows host now reports what `run.ps1` would actually do, instead of
  Linux answers with a caveat. It dot-sources `config\run.local.ps1` the way `run.ps1`
  does (same variables seeded first) rather than looking for `config/run.local.sh`, and
  the hints quote `.\build.ps1` and `config\run.local.ps1`. The findings that were wrong
  on Windows are gone: a **drive letter in the project path** (`run.ps1` mounts with
  `docker run --mount type=bind,source=...,target=...`, so the colon that splits
  `run.sh`'s `-v host:container` is no problem - what `run.ps1` refuses is a path with no
  drive letter, i.e. UNC or `\\wsl.localhost`, and a path containing `,`, and those are
  what it reports now), and **CRLF in `harness.conf`** (`run.ps1` reads it with
  `[IO.File]::ReadAllLines`, and the Dockerfile strips CRs on COPY). The env file's
  mode check, `chmod +x`/exec-bit checks and "bash is not on PATH" are Linux-only;
  sysbox is reported as unavailable on Docker Desktop rather than missing; an
  unreachable daemon gets the Docker Desktop hint (start it, Linux-containers mode,
  `docker context use desktop-linux`) instead of `systemctl start docker`; and a
  reachable engine in Windows-containers mode is a blocking finding, since the image is
  Ubuntu. No rebuild.

### Fixed

- `run.sh` on macOS: the git worktree mount resolved its paths with GNU `realpath -e`
  and `realpath -m`, which macOS doesn't ship at all, so every worktree session printed
  "its git dir links don't check out" and started without the main repo's git dir
  mounted - git found no repository in the container. The three calls now go through a
  `resolve_path` helper in portable bash (`cd -P` + `pwd`, last component allowed to be
  missing), which also resolves `..` and symlinks the way the GNU flags did. No rebuild.
- `doctor.py`: `trust=` in a `harness.conf` was reported as an unknown key, although
  `--trust-workdir` made it a documented key (`harnesses/README.md`) that both `run.sh`
  and `entrypoint.sh` read.
- `image/entrypoint.sh` *(needs rebuild)*: directories Docker creates under `$HOME` as
  parents of bind mounts (`~/.local`, `~/.local/state` from `--proxy-logs`, `~/.config`
  from a `~/.config/...` mount, ...) are now chowned to `dev`, not just `$HOME` itself.
  They stayed root-owned, so `uvx` couldn't create `~/.local/share/uv` and every
  `uvx`-launched MCP server (e.g. `mcp-atlassian`) failed to start with "Permission denied"
  whenever proxy logs were on.
- `image/entrypoint.sh` *(needs rebuild)*: a forwarded flag that repeats one of the harness
  `command=` defaults is no longer passed twice. Forwarded args already come last ("last
  one wins"), but opencode v2's parser *refuses* a repeated flag ("Invalid value for flag
  `--standalone`: 2 occurrences") instead of overriding it. Orca's chat-to-terminal
  migration re-runs the chat's saved launch command, which for opencode already carries the
  `--standalone` Orca adds for the v2 API, so it collided with this harness's
  `command=opencode --standalone` and the migrated session died on the CLI's help text.
  Applies to every harness (any default can collide with a saved launch command): the
  default's copy of a repeated flag is dropped - one word, never a guessed value word after
  it - and the entrypoint names it on stderr. Only the caller's flag words count (prompts
  and args after the caller's own `--` don't), and a default with quotes or backslashes is
  left alone. A full command override (`run.sh bash`) never uses the default, so it stays
  as it was.
- `harnesses/claude/harness.conf` *(needs rebuild)*: the defaults now read
  `--permission-mode=auto` (one word), so `run.sh --permission-mode manual` drops it
  cleanly under the rule above. Valued flags in a `command=` default should use this form.

### Added

- `run.sh`/`run.ps1`: **`ALLOW_INTERNET=1`** in `config/run.local.sh`/`.ps1` makes
  `--allow-internet` the default on that machine, like `WITH_DOCKER`/`INSPECT`/
  `PROXY_LOGS` before it - previously the flag was the only way, and an
  `ALLOW_INTERNET=1` sitting in `run.local.sh` was silently ignored. No rebuild.
- `image/inspect-proxy.py` *(needs rebuild)*: every logged body dict now carries
  `"bytes"` - the true size before redaction/truncation. Previously a buffered text
  body over the 64K log cap was counted at its truncated length, so `flowlog`'s
  `out`/`in` byte columns undercounted large request bodies (LLM prompts).
- `tools/flowlog.py`: host-side analysis of the `--proxy-logs` session logs (stdlib-only
  Python). `flowlog` summarizes the newest session (hosts, status codes, denials, bytes);
  `hosts`, `flows`, `show N`, `grep PAT`, `errors` and `denies` dig in. Takes a log file,
  a session dir/name, or nothing (newest under `~/.local/state/agentcontainer/logs/`);
  `--all` merges every session in that directory (per-session overview, session column).
  Tables are aligned with box-drawing borders; `--sort COL` / `--desc` order them by any
  column (numeric largest-first by default); byte counts split into `out` (requests
  sent) and `in` (responses received).
- `build.sh`/`build.ps1` **`--cached`**: reuse Docker's layer cache instead of the
  default `--no-cache` - fast when only this repo's own files changed. The Dockerfile now
  copies `entrypoint.sh` and the proxy addon last, so editing them doesn't rerun any
  install step under `--cached`. Nothing already cached is updated (packages, the
  harness release), so a plain build is still the way to update.
- `run.sh`/`run.ps1` **`--proxy-logs[=PATH]` / `--no-proxy-logs`**: mirror the session's
  proxy logs (mitmdump's own log + the addon's JSONL flow log) out of the container into a
  per-session host directory (`~/.local/state/agentcontainer/logs/<timestamp>-<harness>/`
  on Linux, `%LOCALAPPDATA%\agentcontainer\logs\...` on Windows; base dir via `PATH` or
  `PROXY_LOG_DIR`), mounted read-write at `/var/log/agentcontainer`. `entrypoint.sh`
  tails the `/tmp` files as `dev` into the mount, so the copies are host-user owned.
  The base dir is additionally mounted read-write at its own path, so a `run.sh`
  started from inside a sandbox can write its sessions' logs into the host tree too.
  `PROXY_LOGS=1` in `config/run.local.sh`/`.ps1` makes it the default. **rebuild**
  (`image/entrypoint.sh`); the run scripts apply without one.
- `run.sh`/`run.ps1` **`--inspect`**: opt-in TLS interception for one session - mitmproxy
  decrypts/re-encrypts HTTPS with a throwaway CA generated inside the container and
  installed into the container's trust store only (host untouched;
  `NODE_EXTRA_CA_CERTS`/`CURL_CA_BUNDLE`/`REQUESTS_CA_BUNDLE` wired up). The flow log then
  records full request/response detail including message bodies, redacted before writing
  by `image/redact_secrets.py`: JSON/form bodies, query strings and headers by field name
  (`*_token`, `password`, `client_secret`, `x-api-key`, `sig`, ...), then ~30 token
  shapes ported from the MIT-licensed gitleaks/betterleaks rule sets (Anthropic, OpenAI,
  Google, GitHub, GitLab, Slack, AWS, Azure, npm, PyPI, Hugging Face, Stripe, JWT, PEM
  private keys, `user:pass@` URLs, ...) plus `name=value`/`Bearer` context in free text.
  The logged `url` is rebuilt from the redacted query (no userinfo, path scrubbed). By default HTTPS is only tunneled (allowlist still enforced), so
  bodies are never seen unless this is on. Adds a failure mode to every HTTPS call and
  breaks TLS-pinning services - deliberately off by default. `INSPECT=1` in
  `config/run.local.sh`/`.ps1` makes it the default. **rebuild** (`image/entrypoint.sh`,
  `image/inspect-proxy.py`, `image/Dockerfile`).
- `run.sh`/`run.ps1` **`--ca-cert PATH`** (repeatable) and a `CA_CERTS` list in
  `config/run.local.sh`/`.ps1`: import extra root CA certificate files into the
  container's trust store at session start. Bind-mounts each file read-only under
  `/etc/agentcontainer/ca-certs/`; `entrypoint.sh` copies them into the system store and
  runs `update-ca-certificates`, and points `NODE_EXTRA_CA_CERTS`/`CURL_CA_BUNDLE`/
  `REQUESTS_CA_BUNDLE`/`SSL_CERT_FILE` at it. An internal host signed by a private root CA
  (e.g. a corporate CA) - checked by the in-container clients in the default tunnel mode,
  by mitmproxy's upstream validation under `--inspect` - otherwise fails with `ERR_SECURE_CONNECT_FAIL` /
  `SELF_SIGNED_CERT_IN_CHAIN` until that root is trusted here. Personal and session-
  scoped - nothing baked into the image, and only the container's store changes (the
  host's trust store is never touched). PEM (also bundles) and DER files are accepted;
  unreadable ones are skipped with a message. Relative paths work, and equal basenames from
  different directories don't collide. `SSL_CERT_FILE` matters for tools with compiled-in
  roots (uv/uvx, many Rust/Go binaries). **rebuild**
  (`image/entrypoint.sh`); the run scripts apply without one.

### Changed

- `--env-file`: the dynamic loader's `LD_*` variables, `GCONV_PATH` and `OPENSSL_*` are
  now refused (`run.sh` and `run.ps1`). Docker passes env-file variables to the
  container's root startup phase as well, and e.g. `LD_LIBRARY_PATH` or `OPENSSL_CONF`
  pointing into the agent-writable project would make root load a planted library (the
  root phase runs `openssl`/`update-ca-certificates` for `--ca-cert` and `--inspect`).
  No rebuild needed.
- The nftables egress firewall no longer lets root traffic bypass the proxy unless
  `--with-docker` is on (the nested `dockerd` is the only root process that needs direct
  egress). **rebuild** (`image/entrypoint.sh`)
- mitmproxy validates upstream chains against the `ca-certificates.crt` bundle instead of
  the hashed `/etc/ssl/certs` directory, so a `--ca-cert` file holding a whole chain
  (root + intermediate) is trusted under `--inspect` too. **rebuild** (`image/entrypoint.sh`)
- mitmdump runs with `flow_detail=0`: `mitmdump.log` (and its `--proxy-logs` copy) no
  longer lists every request with its full, unredacted URL - the flow log has the
  redacted record. **rebuild** (`image/entrypoint.sh`)
- `--inspect` only holds a body in memory when it is going to be logged: non-text bodies
  (archives, wheels, images, model files, ...) stream straight through and are logged as a
  byte count, server-sent events stream as they arrive (instead of in one burst at the
  end), and text bodies over 4 MB stream with only their first ~96 KB kept for the log.
  The allowlist check moved to the request-headers stage, so a streamed body never goes
  to a host that isn't allowed. **rebuild** (`image/inspect-proxy.py`, `image/entrypoint.sh`)
- `WITH_DOCKER`, `BASH_SANDBOX`, `INSPECT`, `PROXY_LOGS` and `PROXY_LOG_DIR` (and the
  deprecated `SQUID_LOGS` / `SQUID_LOG_DIR`) are no longer read from the calling shell's
  environment - only from `config/run.local.sh`/`.ps1` or their flags (`--with-docker`,
  `--no-bash-sandbox`, `--inspect`, `--proxy-logs`). An unrelated `export WITH_DOCKER=1`
  or `INSPECT=1` in your shell no longer starts a privileged nested Docker or TLS
  interception. `HARNESS`, `CONTAINER_UID`/`CONTAINER_GID` and `ENV_FILE` are still read
  from the environment. `--help` now says whether nested Docker came from the flag or
  from `run.local`. No rebuild needed.
- The container no longer keeps a root process running for the session:
  `entrypoint.sh` drops to `dev` with `setpriv` + `env -i` (an environment rebuilt like
  sudo's `env_reset` gave it) instead of `sudo`, which stayed behind as a root parent
  plus a root pseudo-terminal relay. The `sudo` package is removed from the image.
  `run.sh`/`run.ps1` now pass `docker run --init`, so docker-init is PID 1 and forwards
  signals/reaps orphans. Matters most for Bash-sandbox sessions, which run with
  `systempaths=unconfined` (writable `/proc/sys` for root). The harness now talks to
  the container's terminal directly instead of through sudo's pseudo-terminal, and the
  `SUDO_*` variables are gone from its environment. **rebuild** (`image/entrypoint.sh`,
  `image/Dockerfile`)

- The egress proxy is now **mitmproxy instead of squid**. `mitmdump` (installed in a
  dedicated `/opt/mitmproxy` venv on the image's Python 3.14) listens on
  `127.0.0.1:3128`; a bundled addon (`image/inspect-proxy.py`) enforces the allowlist and
  logs flows as JSONL. The friendly allowlist format is unchanged (leading `.` = subdomain,
  bare host, bare IPv4/CIDR, optional `:port`), but domain, IP/CIDR and port enforcement now
  live in the addon rather than squid ACLs, and the assembled list is baked to
  `/etc/agentcontainer/allowed-hosts.txt` (override via `--allow-list` at
  `/etc/agentcontainer/allowed-hosts.override.txt`). HTTPS is **tunneled by default**
  (allowlist still enforced, bodies never seen); `--inspect` opts into decryption. The
  session waits until the proxy is listening (up to 30 s) and refuses to start with the
  proxy's log if it fails to come up; the allowlist hooks fail closed on any error.
  IPv6 allowlist entries work (`fd00::10`, `fd00::/64`; with a port: `[fd00::10]:8080`). Flags
  renamed: `--squid-mitm`→`--inspect`, `--squid-logs`→`--proxy-logs`; `--squid-debug` is
  **dropped** (mitmproxy's own log level covers it). Env: `SQUID_MITM`→`INSPECT`,
  `SQUID_LOGS`→`PROXY_LOGS`, `SQUID_LOG_DIR`→`PROXY_LOG_DIR`,
  `SQUID_ALLOW_INTERNET`→`AGENTCONTAINER_ALLOW_INTERNET`. The previously released
  `--squid-logs[=PATH]` / `--no-squid-logs` flags and `SQUID_LOGS` / `SQUID_LOG_DIR`
  settings still work as **deprecated aliases** (with a warning) in `run.sh` and `run.ps1`. mitmdump
  runs as a dedicated unprivileged `agentproxy` system user with a clean environment
  (`setpriv` + `env -i`, no capabilities), so `--env-file` variables such as `PYTHONPATH`
  or `SSLKEYLOGFILE` can't reach it; the firewall accepts that user's uid.
  **rebuild** (`image/Dockerfile`, `image/entrypoint.sh`, `image/inspect-proxy.py`;
  `image/redact_secrets.py`; `image/squid.conf` and `image/mitm-certgen.py` removed).
- Egress is now **enforced, not just proxied**: `entrypoint.sh` installs an nftables
  output-chain firewall (loopback, Docker bridges, established flows, the
  proxy's `agentproxy` uid and root pass; everything else - `dev` included - is rejected), closing the
  `curl --noproxy`, raw-socket, direct-DNS and resolve-then-connect bypasses.
  `run.sh`/`run.ps1` add `--cap-add NET_ADMIN` (container-netns-scoped) for it.
  `--allow-internet` now also drops the firewall (full internet, its stated purpose);
  `--host-network` skips it so the rules can never touch the host's ruleset, and now
  warns loudly about the host-loopback access it grants. **rebuild**
  (`image/Dockerfile`, `image/entrypoint.sh`); the run scripts apply without one.
- The egress allowlist now accepts **bare IPv4/CIDR entries** (`10.10.10.81:8896`),
  matched by the proxy addon - a domain-only match never matches a request aimed at
  a raw IP, so tools configured with an IP host (e.g. a self-hosted model server on
  the LAN) were silently unreachable once traffic actually went through the proxy.
  **rebuild** (`image/inspect-proxy.py`, `image/entrypoint.sh`)
- Documented a known Bash-sandbox leak in nested (sysbox) mode: sandboxed commands can
  read `/proc/<pid>/environ` of Claude Code and its MCP servers (container `/proc`,
  same UID), so `--env-file` variables are exposed to sandboxed shell commands there.
  (`harnesses/claude/claude-sandboxed` header, README, `docs/quickstart-claude.md`)
  **rebuild** (header comment only)
- **git-over-SSH support removed**: the `SSH_AUTH_SOCK` agent-forwarding mount is gone
  from both `run.sh` and `run.ps1` (outbound :22 falls into the firewall reject).
  Pushing is a host-side operation; inside the container use HTTPS remotes with
  `gh auth`.

- Default posture: a session now runs **unprivileged with no Docker at all**. The nested
  `dockerd` and `--privileged` are opt-in via the new `run.sh --with-docker` (uses the
  `sysbox-runc` runtime when the host has it registered, `--privileged` otherwise);
  `--sysbox` implies `--with-docker` and forces sysbox. `--allow-container` (host
  socket) needs no privileges and is now mutually exclusive with both. `WITH_DOCKER=1`
  in `run.local.sh`/`run.local.ps1` makes it standing. `run.sh --help` shows what the
  session gets. **rebuild** (`image/entrypoint.sh`); the run scripts apply without one.
- The Bash sandbox is **on by default** for every harness that defines a
  `sandboxed_command` (claude today): a session starts it unless you pass
  `--no-bash-sandbox` or set `BASH_SANDBOX=0`. `--bash-sandbox` stays as an explicit
  opt-in (refused for harnesses without one); harnesses that have no
  `sandboxed_command` (hermes, opencode) run their plain `command` as before.
  **rebuild** (`image/entrypoint.sh`)
- `dev` has **no `sudo` inside the container** anymore (the NOPASSWD sudoers entry is
  gone; `entrypoint.sh` still drops from root PID 1 to `dev` via sudo, which doesn't
   need an entry). As a replacement for the old `sudo tail` advice, the proxy logs are
   world-readable: `tail /tmp/mitmdump.log`. **rebuild** (`image/Dockerfile`,
  `image/entrypoint.sh`)
- Hermes harness: `~/.hermes/installs` (the dependency environment Hermes prepares on
  first launch and then *executes*) is no longer symlinked into the container's session
  home by `hermes-session` - it's container-local now, prepared per session. Sharing it
  rw let a session plant code that the host's native hermes would run from the shared
  `~/.hermes`. Cost: `installs/` is re-downloaded per session. **rebuild**
  (`harnesses/hermes/`)
- Claude harness: `~/.claude/shell-snapshots` is no longer shared read-write with the
  host. Claude Code sources those snapshots in every later Bash session, native host
  runs included, so a session could hand the host a file to execute. It's now covered by
  a container-local tmpfs (new `harness.conf` key `tmpfs`, see below): writable in the
  session, discarded on exit. **rebuild** (`harnesses/claude/`, `image/entrypoint.sh`)
- `run.sh --bash-sandbox` (claude): the generated settings now also deny `Edit` on the
  project's own `.claude/settings.json`, `.claude/settings.local.json` and `.mcp.json`.
  Those live in the writable project mount, where the read-only config mounts can't
  reach them, and the host's own `claude` trusts them on the next run in that folder.
  Note: only the sandboxed mode gets these rules; with `--no-bash-sandbox` the project
  settings stay writable. **rebuild** (`harnesses/claude/claude-sandboxed`)

### Fixed

- `.venv` auto-activation in zsh never worked in images built without BuildKit (no
  `docker buildx`, i.e. the legacy builder): the Dockerfile wrote `/etc/zsh/zshenv.venv`
  and the `/etc/environment` proxy lines with `RUN` heredocs, which that builder doesn't
  support, so both came out empty without an error. The snippet is now a real file
  (`image/zshenv.venv`) and the proxy lines a `printf`. **rebuild** (`image/Dockerfile`)
- The Bash sandbox (default-on `sandboxed_command`, Claude's bubblewrap) refused to start
  in the default unprivileged container. It only worked under `--sysbox`/`--privileged`:
  Docker's default seccomp profile reserves unshare/mount for `CAP_SYS_ADMIN`, and its
  masked `/proc` paths block a fresh procfs. `run.sh`/`run.ps1` now add
  `--security-opt seccomp=lib/seccomp-userns.json` (Docker's default profile plus
  `clone`/`unshare`/`mount`/`umount2`/`pivot_root`/`setns`) and
  `--security-opt systempaths=unconfined` to sandboxed sessions without `--with-docker`.
  `claude-sandboxed`'s refusal message now names `--no-bash-sandbox` (**rebuild** for that
  message only).

- Hermes harness: starting a second `run.sh --harness hermes` session while one is
  already running failed with `Error: Gateway connection failed; no local fallback`.
  Hermes runs one gateway daemon per Hermes home, discovered through
  `gateway.lock`/`gateway.sock` at the home's root and dialed over loopback TCP;
  with `~/.hermes` bind-mounted into every container, session 2 found session 1's
  gateway inside another network namespace and couldn't reach it. `hermes` in the
  container is now a wrapper that runs each session with a container-local
  `~/.hermes-session` home, symlinking everything but the gateway runtime files,
  `state.db` and `logs` from the shared `~/.hermes` - config, `.env`, `auth.json`,
  skills, hooks, cron, memories and transcripts stay shared; each container runs
  its own gateway with its own session store (Hermes enforces one writer per
  `state.db`), so `--continue` only sees the sessions of that container.
  **rebuild** (`harnesses/hermes/`)
- Claude harness: `claude-sandboxed` aborted at startup with
  `cannot create /tmp/agentcontainer/claude-sandbox-settings.json: Permission denied`.
  The shared `/tmp/agentcontainer` scratch dir is created root-owned by the proxy addon
  when it opens `flows.jsonl`, so the harness (running as `dev` after the privilege drop)
  couldn't write its per-session `--settings` file there. `entrypoint.sh` now pre-creates
  `/tmp/agentcontainer` world-writable with the sticky bit (`1777`) as root, so `dev` can
  add its own files but cannot unlink or rename the root-owned proxy log.
  **rebuild** (`image/entrypoint.sh`)

- `tools/flowaudit.py`: the analysis session's `--env` values (typically the model API
  key) and the full audit prompt - a digest embedding log excerpts - were passed as argv
  to `run.sh`, world-readable to every local user via `ps`/`/proc`. The values now go
  into a 0600 temp file beside the audit dir, passed via `--env-file` (the env file
  `run.sh` would have used anyway is merged in, so the `~/.config/agentcontainer.env`
  default keeps working, and the `--env` lines still win); the prompt travels on the
  `prompt.md` the audit dir already gets, argv carrying only a one-line instruction to
  read it. The `--env` names are now also pre-checked against run.sh's refused list
  before a container starts. No rebuild.

### Added

- `harness.conf` key `tmpfs` (space-separated, relative to `$HOME`): paths mounted as
  container-local tmpfs on top of a `state` dir - writable inside the session, never
  reach the host, discarded on exit. For state the tool must write *and* later executes.
  Parsed by `run.sh`, `run.ps1` and `entrypoint.sh` (which chowns the root-owned mounts
  to dev); listed by `--help`. Format documented in `harnesses/README.md`. **rebuild**
  (`image/entrypoint.sh`; the run scripts apply without a rebuild)
- `run.sh --bash-sandbox` (or `BASH_SANDBOX=1` in `config/run.local.sh`): starts the
  harness's new `harness.conf` key `sandboxed_command` instead of `command`. For Claude
  Code that's `claude-sandboxed`, which turns on Claude Code's own Bash sandbox
  (bubblewrap) inside the container: shell commands get no direct network access (only
  the allowlisted domains, via Claude Code's proxy) and can't read the login token or
  the backups of `~/.claude.json` (which may predate moving tokens to `--env-file`). Works under `--sysbox` in a nested mode (shared `/proc`, a `bwrap`
  wrapper adding the ipc/uts/cgroup namespaces sysbox requires, Docker sockets denied as
  files instead of seccomp); refuses to start if bubblewrap doesn't work at all. Opt-in,
  nothing changes without it. **rebuild** (claude image: bubblewrap, socat,
  `claude-sandboxed`, `/usr/local/bin/bwrap` wrapper; `entrypoint.sh`)
- `run.sh --env-file FILE` (or `ENV_FILE=` in `config/run.local.sh`): passes a docker
  env file into the session, e.g. tokens MCP servers reference as `${VAR}`, so they
  don't have to sit in plaintext in `~/.claude.json`. Variables the sandbox relies on
   (proxy settings, `HOME`, `HOST_*`, `INSPECT`, `PROXY_LOGS`, `AGENTCONTAINER_*`, ...) are refused.
  With `--bash-sandbox`, shell commands don't see them. **rebuild** (`entrypoint.sh`)
- Default env file: without `--env-file`/`ENV_FILE`, `~/.config/agentcontainer.env` is
  passed in if it exists. `--no-env-file` (or `ENV_FILE=off`) skips it. `run.sh` warns if
  the env file is accessible by other users or lies inside the mounted `$PWD`.
- Both flags in `run.ps1` too (`$BASH_SANDBOX`, `$ENV_FILE` in `run.local.ps1`), untested.

- Third harness: [opencode](https://opencode.ai) (`./build.sh opencode`,
  `run.sh --harness opencode`). Sessions and logins live in `~/.local/share/opencode`
  and `~/.local/state/opencode`; `~/.config/opencode` is read-only unless
  `--allow-config`, and `~/.cache/opencode` (downloaded LSP servers, npm packages) stays
  inside the container.
- Second harness: [Hermes Agent](https://github.com/NousResearch/hermes-agent)
  (`./build.sh hermes`, `run.sh --harness hermes`). Its state and config live in
  `~/.hermes`; the install itself is baked into the image under `/opt/hermes`.
- Allowlist entries can name a port (`llm.example.lan:8080`), which opens that port in
  the egress proxy on top of 80/443 - for self-hosted model servers and the like.
  Works in `config/allowed-domains.txt` (rebuild) and `--allow-list` files.
- `harness.conf` key `owned`: image paths re-chowned to `dev` at startup when `dev` is
  remapped to a different UID (needs a rebuild of every image, since it's read by
  `entrypoint.sh`).

- `build.sh`/`build.ps1` create `allowed-domains.txt` from `allowed-domains.txt.example`
  if it's missing (like `extra-setup.sh`), instead of failing the build.
- Windows support through Docker Desktop (WSL2 backend), untested so far:
  `setup.ps1` installs WSL2, Docker Desktop (via winget, falling back to Docker's own
  installer) and Git for Windows; `build.ps1` checks
  WSL2 and Docker (and starts Docker Desktop) before building; `run.ps1` is `run.sh`
  with the same flags, except `--sysbox`. Per-machine config goes in `run.local.ps1`.
  See `docs/windows.md`.
- CRLF line endings are stripped from `entrypoint.sh`, `inspect-proxy.py`,
  `allowed-domains.txt` and `extra-setup.sh` at build time, and from `--allow-list`
  files at startup. `.gitattributes` keeps tracked files LF. **rebuild**

- `run.sh --allow-config`: lets a session write Claude Code's configuration back to the
  host. Without it, config is now read-only (see Changed).
- `dev` inside the container now takes the invoking host user's UID/GID at startup
  (`run.sh` passes `HOST_UID`/`HOST_GID`, `entrypoint.sh` remaps), so mounted files
  stay owned by the host user even when their UID isn't 1000. Skipped for host root,
  rootless Docker and Podman. Override with `CONTAINER_UID`/`CONTAINER_GID` in
  `run.local.sh` (or the environment), or `CONTAINER_UID=off`; `run.sh --help` shows
  the result. **rebuild**
- README: first-run instructions for hosts without Claude Code installed (pre-create
  `~/.claude`/`~/.claude.json`, log in once with `--allow-config`).

### Changed

- **rebuild** `run.sh --allow-internet` now also drops the proxy's port restrictions, so any
  host (bare IPs included) is reachable on any port, e.g. a Kubernetes API server on
  `:6443`. Previously only 80/443 plus allowlisted ports worked.
- **rebuild** Renamed from Devcontainer to Agent-Container. The repo now lives at
  [github.zhaw.ch/Security-Operations-Center/Agent-Container](https://github.zhaw.ch/Security-Operations-Center/Agent-Container).
  Images are now `agentcontainer:<harness>` (was `devcontainer:<harness>`), labeled
  `project=agentcontainer`, with the baked-in config under `/etc/agentcontainer/`. Run
  `./build.sh` to build the new images, then remove the old ones with
  `docker rmi $(docker images -q --filter label=project=devcontainer)`.
- **Repository restructured, Claude Code split out into a "harness".** The sandbox
  moved from `claudecontainer/` to the repo root: `build.sh`/`run.sh` (and the `.ps1`
   scripts) at the top, `Dockerfile`/`entrypoint.sh`/`inspect-proxy.py` in `image/`,
  personal files in `config/`, `windows-common.ps1` in `lib/`. Everything
  Claude-specific now lives in `harnesses/claude/` (`install.sh`, `harness.conf`,
  `allowed-domains.txt`), and the sandbox reads it from there - see
  `harnesses/README.md` for adding another harness. **rebuild**
- Images are now `devcontainer:<harness>` (was `claudecontainer:latest`), one per
  harness. `build.sh` builds all of them, or the ones named; `run.sh --harness <name>`
  (or `HARNESS=` in `config/run.local.sh`/the environment) picks one, default `claude`.
  Remove the old image with `docker rmi claudecontainer:latest`.
- **Moving your personal files:** `run.local.sh`, `run.local.ps1`, `extra-setup.sh` and
  `allowed-domains.txt` now live in `config/`. `CLAUDE_CONFIG_RO_PATHS` is now
  `EXTRA_CONFIG_RO_PATHS`, with paths relative to `$HOME` (`statusline.sh` becomes
  `.claude/statusline.sh`).
- The egress allowlist is assembled at build time from `image/allowed-domains.txt`
  (shared defaults), `harnesses/<name>/allowed-domains.txt` and your
  `config/allowed-domains.txt`, which now only needs your own additions instead of the
  whole list. `--allow-list` still replaces the whole list for one session. **rebuild**
- `run.sh` now creates the harness's state directories and staged files (`~/.claude`,
  `~/.claude.json`) if they're missing, like `run.ps1` already did, and refuses to start
  with a clear message when the image hasn't been built.
- **Claude Code config is read-only by default.** `settings.json`,
  `settings.local.json`, `CLAUDE.md`, `keybindings.json`, `agents/`, `commands/`,
  `skills/`, `hooks/`, `plugins/` and `output-styles/` under `~/.claude` are mounted
  `:ro` (where they exist); `~/.claude.json` is copied into the container from a
  read-only mount, so in-session edits to it are discarded on exit. Session state (transcripts, history,
  `.credentials.json`) stays writable. Extend the list from
  `run.local.sh` via `CLAUDE_CONFIG_RO_PATHS+=(...)`. **rebuild**
- **Claude starts in auto permission mode** (`--permission-mode auto`) inside the
  container. Override per session with `run.sh --permission-mode manual`. **rebuild**

## 2026-10-01

### Fixed

- `run.sh` works with macOS's bash 3.2: an empty argument list no longer trips
  `set -u` ("unbound variable").

## 2026-09-30

### Changed

- README restructured and trimmed. Sysbox install instructions (Ubuntu/Debian and Arch)
  moved to `docs/sysbox.md`.

## 2026-09-28

### Added

- `extra-setup.sh`: optional, gitignored per-machine build hook for extra apt/npm/uv
  packages or custom MCP server dependencies. Runs as root late in the build.
  `build.sh` seeds a no-op copy from `extra-setup.sh.example` if missing. **rebuild**

## 2026-09-20

### Added

- `run.sh --sysbox`: run with the `sysbox-runc` runtime instead of `--privileged`, for
  user-namespace isolation around the nested `dockerd`. Sysbox must already be
  installed; `run.sh` refuses to start if the runtime isn't registered.
- README note that Claude flags need their leading dashes (`run.sh --remote-control`,
  not `run.sh remote-control`, which fails with `sudo: remote-control: command not found`).

## 2026-09-19

### Added

- `run.sh --allow-container`: mounts the **host's** Docker socket instead of starting a
  nested `dockerd`. Containers started this way are siblings on the host daemon.
  Root-equivalent host access, off by default. **rebuild**

## 2026-09-16

### Added

- `run.sh --allow-internet`: drops squid's domain allowlist for one session. Port
  restrictions (HTTP on 80, CONNECT to 443) and proxy logging stay in place. Mutually
  exclusive with `--allow-list`. **rebuild**

## 2026-09-01

### Added

- `run.sh --mount <path|host:container[:ro]>`: one-off extra bind mounts for a single
  session, on top of `EXTRA_MOUNTS`. Repeatable; a bare path mounts read-write at the
  same path.

## 2026-08-31

### Added

- `run.sh --allow-list <path>`: replaces the egress allowlist for one session without
  touching the image. **rebuild**

## 2026-08-18

### Changed

- `build.sh` always builds with `--no-cache` and prunes the dangling images it leaves
  behind (scoped by a `project=claudecontainer` image label). **rebuild**
- `build.sh` no longer builds with `--network host`.

## 2026-08-08

### Added

- `run.sh --host-network`: opt-in host networking for VPNs that block the bridge network.
- `run.sh --help`: lists flags plus this machine's resolved mounts and network mode.
- Bun in the image (needed by the official Telegram plugin). **rebuild**

### Changed

- **Containers use Docker's bridge network by default** instead of `--network host`.
- `~/.claude` and `~/.claude.json` are mounted at the host's `$HOME` path, and `dev`'s
  `$HOME` is set to match. Fixes `cache-miss` errors for plugins installed on the host. **rebuild**

## 2026-08-07

Initial release.

### Added

- Disposable Ubuntu 24.04 image with Claude Code, Node 22, Python 3.14, uv, `gh`,
  Docker-in-Docker and zsh. Projects' `.venv` is activated automatically.
- `run.sh`: starts a `--rm` container scoped to `$PWD`, mounts the Claude Code login and
  forwards the host's ssh-agent. Args starting with `-` go to `claude`; anything else
  replaces the command.
- `run.local.sh` (gitignored, from `run.local.sh.example`): standing per-machine
  `EXTRA_MOUNTS`.
- Squid egress proxy with a domain allowlist. Proxy settings are applied to env (both
  casings), apt and git. The allowlist lives in `allowed-domains.txt` (gitignored, from
  `allowed-domains.txt.example`).

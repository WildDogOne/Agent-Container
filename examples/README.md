# Example agent configs

Starting points for the tools' *own* config files - Claude Code's
`~/.claude/settings.json`, opencode's `~/.config/opencode/opencode.jsonc`, Hermes's
`~/.hermes/config.yaml`. Nothing here is required: the sandbox is already safe with
factory defaults, because the boundary is the container, not the agent's settings.
These files add the second layer - the agent declining to do things it doesn't need
to do, and asking before actions that leave the sandbox for real.

## Who enforces what

| Layer | Enforced by | What it stops |
|---|---|---|
| Egress | mitmproxy allowlist + nftables firewall (`image/`) | any connection to unlisted hosts or ports - `curl --noproxy` included |
| Filesystem | mounts (`harnesses/*/harness.conf`) | access to anything outside the project and the tool's own state; config writes that would reach the host |
| Agent config (this folder) | the tool itself | the agent *choosing* to read a `.env`, call a write-capable MCP tool on a hunch, or dismantle the sandbox from inside |

The first two are enforced. The third is a net plus an approval UX - treat it as
aiming the agent, not as the security boundary.

## The model these examples follow

The container is fresh, disposable, holds no host secrets, and can only reach the
allowlisted domains. Given that:

- **Local file and shell work is free.** No prompt for editing the project or
  running builds and tests - that's what the session is for, and it can't escape.
- **Dismantling the sandbox is denied.** Rules against touching `nft`, killing
  `mitmdump`, `systemctl`... A tripwire more than a control: the nftables rules
  survive anyway (they're root-owned), but the intent shows up in the session.
- **Anything that pushes data out asks.** MCP tools are the real door: a Jira edit,
  an SOAR incident change, a workflow deploy leaves the container whether or not
  the network allowed the connection. Those get a prompt.
- **Read-only MCP verbs are allowed.** `get`/`list`/`search`/`describe`-style calls
  only pull data in - the same direction as a web fetch, which the allowlist
  already gates. *Verify the pattern against your servers' actual tool lists
  before trusting it* - a verb in a name is a convention, not a guarantee.
- **Secret-ish files are gated.** Reading a project's `.env` asks; the Claude and
  opencode examples deny the agentcontainer env file and `~/.ssh` outright (they're
  not mounted anyway - the rules are tripwires). Hermes has no file-deny rules;
  its net there is `redact_secrets`, which masks key-shaped strings in tool output.
- **Secrets never live in these config files.** MCP credentials come from the env
  file `run.sh` passes (`--env-file`, default `~/.config/agentcontainer.env`) via
  each tool's env-reference syntax (`{env:VAR}` in opencode, `${env:VAR}` in
  Hermes; Claude Code takes MCP env from `.mcp.json` references).

## Open vs strict

The example files are the **open** profile: full local freedom, MCP writes ask.
To tighten them:

| | Open (as written) | Strict |
|---|---|---|
| Claude Code | session runs `--permission-mode=auto` (the `harness.conf` default) | start with `run.sh --permission-mode manual` so everything outside the allow list prompts; widen the `allow` list for the routine you do |
| opencode | first permission rule: `{ "action": "*", "resource": "*", "effect": "allow" }` | change it to `"effect": "ask"` and add explicit allows for the local work you use (the file comments show the shape) |
| Hermes | toolsets trimmed to local work; MCP servers `trust: untrusted` | also replace `tools.exclude` blacklists with `tools.include` whitelists |

And for the other direction - if you want *more* freedom than the open profile,
drop the MCP ask rules: inside the container the proxy allowlist still gates which
hosts an MCP call can reach at all.

## The files

| Example | Copy to | Mounted as | Editing it |
|---|---|---|---|
| `claude/settings.json` | `~/.claude/settings.json` | read-only (`config` in `harness.conf`) | edit on the host, or run once with `--allow-config` |
| `opencode/opencode.jsonc` | `~/.config/opencode/opencode.jsonc` | read-only | same |
| `hermes/config.yaml` | `~/.hermes/config.yaml` | read-only | same (Hermes's own setup flows also save here with `--allow-config`) |

They're examples, not shipped defaults - the sandbox never reads them, and nothing
copies them into place. They only take effect where you put them yourself.

## Caveats

- **MCP servers need egress.** A remote MCP server (or one that fetches packages at
  start) must have its domain in the allowlist (`config/allowed-domains.txt` +
  rebuild, or `--allow-list` for one session) or it just fails to connect.
- **Project-level config is outside all this.** A `.claude/settings.json` or
  `.mcp.json` inside the *project* sits in the writable project mount, not under
  these read-only user-level files - the session can change it there. The
  default (Bash-sandboxed) session's permission rules deny such edits to the
  file tools, but a redirect from sandboxed Bash can still rewrite them, and
  with `--no-bash-sandbox` those deny rules don't exist at all. Keep the safety
  rules at user level, where the mounts protect them.
- **Claude Code specifics.** The harness always passes `--permission-mode=auto`,
  which overrides `defaultMode` in the settings file - that key only matters for
  native host runs. And `claude-sandboxed` generates its own
  `sandbox.filesystem.denyRead` list per session; whether a user settings entry
  merges with it or gets replaced isn't documented, so treat the file's
  `deny` permission rules as the load-bearing layer and the `sandbox` block as
  belt-and-braces for native runs.
- **Hermes `trust: untrusted` keys off `readOnlyHint`**, an annotation the server
  itself supplies. It's a floor, not a ceiling: a lying server can only skip
  approval for tools it claims are read-only, never gain access - so mark anything
  you don't fully control `untrusted`.
